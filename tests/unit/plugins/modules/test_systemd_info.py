# Copyright (c) 2026 Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    exit_json,
)

from ansible_collections.community.general.plugins.modules import systemd_info


def run_main(monkeypatch, patch_ansible_module_uthelper, **params):
    commands = []

    def run_command(self, args, **kwargs):
        commands.append(args)
        if "--version" in args:
            return 0, "systemd 255 (255.4)\n", ""
        if "list-units" in args:
            return 0, "podman.service loaded active running Podman\n", ""
        return 0, "LoadState=loaded\nActiveState=active\nSubState=running\nMainPID=42\n", ""

    monkeypatch.setattr(systemd_info.AnsibleModule, "get_bin_path", lambda self, name, *args, **kwargs: f"/bin/{name}")
    monkeypatch.setattr(systemd_info.AnsibleModule, "run_command", run_command)
    monkeypatch.setattr(systemd_info.AnsibleModule, "exit_json", exit_json)
    with patch_ansible_module_uthelper(params):
        with pytest.raises(AnsibleExitJson) as result:
            systemd_info.main()
    return result.value.args[0], commands


@pytest.mark.parametrize(
    "params, scope_flag",
    [({}, []), ({"scope": "system"}, []), ({"scope": "user"}, ["--user"])],
)
def test_scope(params, scope_flag, monkeypatch, patch_ansible_module_uthelper):
    result, commands = run_main(monkeypatch, patch_ansible_module_uthelper, **params)

    assert result["units"]["podman.service"]["activestate"] == "active"
    assert len(commands) == 3
    for command in commands:
        assert command[: 1 + len(scope_flag)] == ["/bin/systemctl", *scope_flag]
        assert ("--user" in command) is bool(scope_flag)
