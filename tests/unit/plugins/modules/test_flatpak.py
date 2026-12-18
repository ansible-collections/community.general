# Copyright (c) 2026 Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    exit_json,
    fail_json,
)

from ansible_collections.community.general.plugins.modules import flatpak


def run_main(monkeypatch, patch_ansible_module_uthelper, update_stdout="", **params):
    commands = []

    def run_command(self, args, **kwargs):
        commands.append(args)
        if args[1:] == ["--version"]:
            return 0, "Flatpak 1.14.4\n", ""
        if args[1] == "update":
            return 0, update_stdout, ""
        return 0, "", ""

    monkeypatch.setattr(flatpak.AnsibleModule, "get_bin_path", lambda self, name, *args, **kwargs: name)
    monkeypatch.setattr(flatpak.AnsibleModule, "run_command", run_command)
    monkeypatch.setattr(flatpak.AnsibleModule, "exit_json", exit_json)
    monkeypatch.setattr(flatpak.AnsibleModule, "fail_json", fail_json)
    with patch_ansible_module_uthelper(params):
        with pytest.raises((AnsibleExitJson, AnsibleFailJson)) as result:
            flatpak.main()
    return result.value.args[0], commands


@pytest.mark.parametrize("method", ["system", "user"])
@pytest.mark.parametrize(
    "update_stdout, changed",
    [("Nothing to do.\n", False), ("Nothing to update.\n", False), ("Updating org.gnome.Calculator\n", True)],
)
def test_update_all(method, update_stdout, changed, monkeypatch, patch_ansible_module_uthelper):
    result, commands = run_main(
        monkeypatch, patch_ansible_module_uthelper, update_stdout, state="latest_all", method=method
    )

    assert result["changed"] is changed
    assert commands[-1] == ["flatpak", "update", f"--{method}", "--noninteractive"]
    assert not any(command[1] in ("install", "list") for command in commands)


def test_update_all_check_mode(monkeypatch, patch_ansible_module_uthelper):
    result, commands = run_main(
        monkeypatch, patch_ansible_module_uthelper, state="latest_all", _ansible_check_mode=True
    )

    assert result["changed"] is True
    assert not any(command[1] == "update" for command in commands)


@pytest.mark.parametrize(
    "params, message",
    [
        (dict(state="latest_all", name=["org.gnome.Calculator"]), "cannot be used"),
        (dict(state="latest_all", from_url="https://example.com/app.flatpakref"), "cannot be used"),
        (dict(state="latest_all", from_file="/tmp/app.flatpak"), "cannot be used"),
    ],
)
def test_update_all_invalid_options(params, message, monkeypatch, patch_ansible_module_uthelper):
    result, commands = run_main(monkeypatch, patch_ansible_module_uthelper, **params)

    assert message in result["msg"]
    assert not any(command[1] in ("install", "update", "uninstall") for command in commands)


@pytest.mark.parametrize("state", ["present", "absent", "latest"])
def test_name_is_required_without_latest_all(state, monkeypatch, patch_ansible_module_uthelper):
    result, commands = run_main(monkeypatch, patch_ansible_module_uthelper, state=state)

    assert "missing: name" in result["msg"]
    assert not commands
