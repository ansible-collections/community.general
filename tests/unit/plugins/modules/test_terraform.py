# Copyright (c) 2019, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import terraform


def test_terraform_without_argument(capfd):
    with set_module_args({}):
        with pytest.raises(SystemExit):
            terraform.main()

    out, err = capfd.readouterr()
    assert not err
    assert json.loads(out)["failed"]
    assert "project_path" in json.loads(out)["msg"]


@pytest.mark.parametrize("plan_rc, changed", [(0, False), (2, True)])
def test_main_planned_reports_pending_changes(tmp_path, monkeypatch, capfd, plan_rc, changed):
    bin_path = tmp_path / "terraform"
    bin_path.write_text("")
    commands = []

    def fake_run_command(self, cmd, check_rc=False, cwd=None, **kwargs):
        commands.append(cmd)
        if cmd[1] == "plan":
            return plan_rc, "", ""
        return 0, "{}", ""

    monkeypatch.setattr(terraform, "get_version", lambda bin_path: "1.5.0")
    monkeypatch.setattr(
        terraform, "get_workspace_context", lambda *args, **kwargs: {"current": "default", "all": ["default"]}
    )
    monkeypatch.setattr(terraform, "preflight_validation", lambda *args, **kwargs: None)
    monkeypatch.setattr(terraform.AnsibleModule, "run_command", fake_run_command)

    with set_module_args(
        {
            "project_path": str(tmp_path),
            "binary_path": str(bin_path),
            "state": "planned",
            "plan_file": str(tmp_path / "out.tfplan"),
        }
    ):
        with pytest.raises(SystemExit):
            terraform.main()

    result = json.loads(capfd.readouterr()[0])
    assert result["changed"] is changed
    assert [cmd[1] for cmd in commands] == ["plan", "output"]
