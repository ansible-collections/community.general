# Copyright (c) 2027, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from types import SimpleNamespace

import pytest
from ansible.module_utils import basic
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    exit_json,
    set_module_args,
)

from ansible_collections.community.general.plugins.modules import pids


class ProcessError(Exception):
    pass


@pytest.fixture
def psutil(mocker):
    mocker.patch.object(basic.AnsibleModule, "exit_json", exit_json)
    mocker.patch.object(pids.deps, "validate")
    package = mocker.patch.object(pids, "psutil", create=True)
    package.Error = ProcessError
    package.__version__ = "5.3.0"
    return package


def run_module(**args):
    with set_module_args(args), pytest.raises(AnsibleExitJson) as result:
        pids.main()
    return result.value.args[0]


@pytest.mark.parametrize("version", ["1.2.1", "2.0.0", "5.3.0"])
def test_owner_apis(mocker, psutil, version):
    psutil.__version__ = version
    attrs = dict(name="python", cmdline=[], username="root", uids=SimpleNamespace(real=0))
    proc = SimpleNamespace(pid=42)
    if version == "5.3.0":
        proc.info = dict(name="python", cmdline=[])
    for key, value in attrs.items():
        setattr(proc, key, value if version == "1.2.1" else mocker.Mock(return_value=value))
    psutil.process_iter.return_value = [proc]
    result = run_module(name="Python")
    assert result["pids"] == [42]
    assert result["pid_details"] == [dict(pid=42, user="root", uid=0)]
    psutil.Process.assert_not_called()


def test_pattern_owner_failures(mocker, psutil):
    info = dict(name="app", exe=None, cmdline=[])
    other = SimpleNamespace(pid=1, info=dict(info, name="other"), username=mocker.Mock(), uids=mocker.Mock())
    psutil.process_iter.return_value = [
        other,
        SimpleNamespace(pid=8, info=info, username=mocker.Mock(return_value="alice")),
        SimpleNamespace(
            pid=3,
            info=info,
            username=mocker.Mock(side_effect=KeyError),
            uids=lambda: SimpleNamespace(real=10),
        ),
        SimpleNamespace(
            pid=5,
            info=info,
            username=mocker.Mock(side_effect=ProcessError),
            uids=mocker.Mock(side_effect=ProcessError),
        ),
    ]
    result = run_module(pattern="APP", ignore_case=True)
    assert result["pids"] == [8, 3, 5]
    assert result["pid_details"] == [
        dict(pid=8, user="alice", uid=None),
        dict(pid=3, user=None, uid=10),
        dict(pid=5, user=None, uid=None),
    ]
    other.username.assert_not_called()
    other.uids.assert_not_called()
    psutil.process_iter.assert_called_once_with(attrs=("name", "exe", "cmdline"))


def test_no_matches(mocker, psutil):
    psutil.__version__ = "2.0.0"
    psutil.process_iter.return_value = [SimpleNamespace(name=mocker.Mock(side_effect=ProcessError))]
    result = run_module(name="missing")
    assert result["pids"] == result["pid_details"] == []
