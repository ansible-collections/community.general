# Copyright (c) Contributors to the Ansible project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from unittest.mock import patch

import pytest
from ansible.module_utils import basic
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    exit_json,
    fail_json,
    set_module_args,
)

from ansible_collections.community.general.plugins.module_utils._mh.deco import no_handle_exceptions
from ansible_collections.community.general.plugins.modules import kernel_blacklist


@pytest.fixture
def patch_module():
    with patch.multiple(basic.AnsibleModule, exit_json=exit_json, fail_json=fail_json):
        with no_handle_exceptions(AnsibleExitJson, AnsibleFailJson):
            yield


def test_present_check_mode_does_not_create_file(patch_module, tmp_path):
    bl_file = tmp_path / "blacklist-ansible.conf"
    args = {"name": "aaaa", "state": "present", "blacklist_file": str(bl_file), "_ansible_check_mode": True}
    with set_module_args(args):
        with pytest.raises(AnsibleExitJson) as exc:
            kernel_blacklist.main()

    assert exc.value.args[0]["changed"] is True
    assert not bl_file.exists()


def test_present_creates_file(patch_module, tmp_path):
    bl_file = tmp_path / "blacklist-ansible.conf"
    with set_module_args({"name": "aaaa", "state": "present", "blacklist_file": str(bl_file)}):
        with pytest.raises(AnsibleExitJson) as exc:
            kernel_blacklist.main()

    assert exc.value.args[0]["changed"] is True
    assert bl_file.read_text() == "blacklist aaaa\n"


@pytest.mark.parametrize("check_mode", [False, True])
def test_absent_missing_file_is_unchanged(patch_module, tmp_path, check_mode):
    bl_file = tmp_path / "blacklist-ansible.conf"
    args = {"name": "aaaa", "state": "absent", "blacklist_file": str(bl_file), "_ansible_check_mode": check_mode}
    with set_module_args(args):
        with pytest.raises(AnsibleExitJson) as exc:
            kernel_blacklist.main()

    assert exc.value.args[0]["changed"] is False
    assert not bl_file.exists()
