# Copyright (c) 2026 Ansible project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import crypttab


@pytest.fixture
def run_module(capfd):
    def run(**kwargs):
        with set_module_args(kwargs):
            with pytest.raises(SystemExit):
                crypttab.main()
        return json.loads(capfd.readouterr().out)

    return run


ADD_ENTRY = dict(name="luks-home", state="present", backing_device="/dev/sda1", opts="discard")


@pytest.mark.parametrize(
    "args, changed",
    [
        (ADD_ENTRY, True),
        (dict(name="luks-home", state="opts_absent", opts="discard"), False),
        (dict(name="luks-home", state="absent"), False),
    ],
)
def test_check_mode_does_not_create_missing_file(run_module, tmp_path, args, changed):
    directory = tmp_path / "etc"

    result = run_module(path=str(directory / "crypttab"), _ansible_check_mode=True, **args)

    assert not result.get("failed")
    assert result["changed"] is changed
    assert not directory.exists()


def test_check_mode_does_not_modify_existing_file(run_module, tmp_path):
    path = tmp_path / "crypttab"
    path.write_text("luks-root /dev/sda2 none discard\n")

    result = run_module(path=str(path), _ansible_check_mode=True, **ADD_ENTRY)

    assert result["changed"] is True
    assert path.read_text() == "luks-root /dev/sda2 none discard\n"


def test_add_entry_creates_missing_file(run_module, tmp_path):
    path = tmp_path / "etc" / "crypttab"

    result = run_module(path=str(path), **ADD_ENTRY)

    assert result["changed"] is True
    assert path.read_text() == "luks-home /dev/sda1 none discard\n"

    result = run_module(path=str(path), **ADD_ENTRY)

    assert result["changed"] is False
