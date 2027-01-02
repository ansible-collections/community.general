# Copyright (c) Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest
from ansible.module_utils.basic import AnsibleModule
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import zypper
from ansible_collections.community.general.plugins.modules.zypper import split_name_version

from .uthelper import RunCommandMock, UTHelper

NAME_VERSION = [
    ("nmap", ("nmap", "")),
    ("docker>=1.10", ("docker", ">=1.10")),
    ("apache=2.4", ("apache", "=2.4")),
    ("foo>1", ("foo", ">1")),
    # https://github.com/ansible-collections/community.general/issues/6564
    ("crash-kmp-default<7.2.1_k4.12.14_122.127", ("crash-kmp-default", "<7.2.1_k4.12.14_122.127")),
    ("crash-kmp-default<=7.2.1_k4.12.14_122.127-8.19.2", ("crash-kmp-default", "<=7.2.1_k4.12.14_122.127-8.19.2")),
    ("pkg=1:2.3.4-5.el8", ("pkg", "=1:2.3.4-5.el8")),
]


@pytest.mark.parametrize("name, expected", NAME_VERSION, ids=lambda x: x if isinstance(x, str) else "")
def test_split_name_version(name, expected):
    prefix, pname, version = split_name_version(name)
    assert (pname, version) == expected
    assert prefix == ""


PREFIXED_NAME_VERSION = [
    ("-nmap", ("-", "nmap", "")),
    ("~nmap", ("-", "nmap", "")),
    ("+docker>=1.10", ("+", "docker", ">=1.10")),
]


@pytest.mark.parametrize("name, expected", PREFIXED_NAME_VERSION, ids=lambda x: x if isinstance(x, str) else "")
def test_split_name_version_with_prefix(name, expected):
    assert split_name_version(name) == expected


@pytest.fixture(autouse=True)
def transactional_updates(mocker, request):
    # keep the command line deterministic regardless of the host filesystem;
    # test cases with an id starting with "transactional_" run as on a transactional system
    mocker.patch.object(
        zypper, "transactional_updates", return_value=request.node.name.startswith("test_transactional_")
    )


NOT_INSTALLED = (104, "<stream><search-result><solvable-list/></search-result></stream>", "")
INSTALLED = (
    0,
    """<stream><search-result><solvable-list>
    <solvable status="installed" name="nmap" kind="package" edition="7.92-1.1" arch="x86_64" repository="x"/>
    </solvable-list></search-result></stream>""",
    "",
)
SUCCESS = (0, "<stream/>", "")

RECOMMENDS_DEFAULT = [
    pytest.param({}, [NOT_INSTALLED, SUCCESS], True, True, id="unset"),
    pytest.param({"disable_recommends": True}, [NOT_INSTALLED, SUCCESS], True, False, id="disable-true"),
    pytest.param({"disable_recommends": False}, [NOT_INSTALLED, SUCCESS], False, False, id="disable-false"),
    pytest.param({"install_recommends": True}, [NOT_INSTALLED, SUCCESS], False, False, id="install-true"),
    pytest.param({"install_recommends": False}, [NOT_INSTALLED, SUCCESS], True, False, id="install-false"),
    pytest.param({}, [INSTALLED], False, True, id="unset-already-installed"),
    pytest.param({"state": "absent"}, [INSTALLED, SUCCESS], False, False, id="unset-absent"),
]


@pytest.mark.parametrize("args, command_results, no_recommends, default_deprecated", RECOMMENDS_DEFAULT)
def test_recommends_default_deprecation(mocker, capfd, args, command_results, no_recommends, default_deprecated):
    mocker.patch.object(AnsibleModule, "get_bin_path", return_value="/testbin/zypper")
    run_command = mocker.patch.object(AnsibleModule, "run_command", side_effect=command_results)
    deprecate = mocker.patch.object(AnsibleModule, "deprecate")

    with set_module_args({"name": "nmap", **args}), pytest.raises(SystemExit) as exc:
        zypper.main()

    assert exc.value.code == 0
    assert run_command.call_count == len(command_results)
    assert ("--no-recommends" in run_command.call_args.args[0]) == no_recommends
    # setting disable_recommends triggers its own deprecation, only look for the one about the default
    assert any("by default" in str(call) for call in deprecate.call_args_list) == default_deprecated


UTHelper.from_module(zypper, __name__, mocks=[RunCommandMock])
