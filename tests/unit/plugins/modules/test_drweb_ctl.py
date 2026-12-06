# Copyright (c) 2026 Aleksandr Gabidullin <qualittv@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible.module_utils.basic import AnsibleModule
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import drweb_ctl

BIN = "/opt/drweb.com/bin/drweb-ctl"
VERSION = (0, "Dr.Web for Unix 13.0.0\n", "")


@pytest.fixture
def run_command(mocker):
    mocker.patch.object(AnsibleModule, "get_bin_path", return_value=BIN)
    return mocker.patch.object(AnsibleModule, "run_command", side_effect=AssertionError("unexpected command"))


@pytest.fixture
def run_module(capfd):
    def run(params, *, expected_exit=0):
        with set_module_args(params), pytest.raises(SystemExit) as exc:
            drweb_ctl.main()
        assert exc.value.code == expected_exit
        return json.loads(capfd.readouterr().out)

    return run


@pytest.mark.parametrize("command", ["update", "reload"])
@pytest.mark.parametrize("check_mode", [False, True])
def test_state_command(run_command, run_module, command, check_mode):
    run_command.side_effect = [VERSION] if check_mode else [(0, "Done\n", ""), VERSION]
    result = run_module({"command": command, "_ansible_check_mode": check_mode})
    assert result["changed"] is True
    assert result["cmd"] == [BIN, command]
    assert result["drweb_version"] == "13.0.0"
    if check_mode:
        run_command.assert_called_once_with([BIN, "--version"], check_rc=False)
    else:
        assert [c.args[0] for c in run_command.call_args_list] == [[BIN, command], [BIN, "--version"]]


@pytest.mark.parametrize("check_mode", [False, True])
@pytest.mark.parametrize("current", ["info", "debug", None])
def test_cfset(run_command, run_module, current, check_mode):
    parameter = "Update.LogLevel"
    desired = "debug"
    changed = current != desired
    stdout = "Other.Key = ignored\n"
    if current is not None:
        stdout += f"{parameter}: {current}\n"
    responses = [(0, stdout, "")]
    expected_commands = [[BIN, "cfshow", parameter]]
    cmd = [BIN, "cfset", parameter, desired]
    if changed and not check_mode:
        expected_commands.append(cmd)
        responses.append((0, "", ""))
    expected_commands.append([BIN, "--version"])
    responses.append(VERSION)
    run_command.side_effect = responses
    params = {"command": "cfset", "parameter": f" {parameter} ", "value": desired, "_ansible_check_mode": check_mode}
    result = run_module(params)
    assert result["changed"] is changed
    assert result["drweb_version"] == "13.0.0"
    if changed:
        assert result["cmd"] == cmd
    else:
        assert "cmd" not in result
    assert result["current_value"] == current
    assert result["desired_value"] == desired
    assert [c.args[0] for c in run_command.call_args_list] == expected_commands


@pytest.mark.parametrize("parameter", ["", " \t "])
def test_cfset_rejects_blank_parameter(run_command, run_module, parameter):
    result = run_module({"command": "cfset", "parameter": parameter, "value": "debug"}, expected_exit=1)
    assert result["msg"] == "'parameter' must not be empty when command=cfset"
    run_command.assert_not_called()


def test_cfset_fails_if_cfshow_fails(run_command, run_module):
    run_command.side_effect = [(2, "partial output", "cannot read configuration")]
    result = run_module({"command": "cfset", "parameter": "Update.LogLevel", "value": "debug"}, expected_exit=1)
    assert result["rc"] == 2
    assert result["msg"] == "cannot read configuration"
    run_command.assert_called_once_with([BIN, "cfshow", "Update.LogLevel"], check_rc=False)


def test_unavailable_version(run_command, run_module):
    run_command.side_effect = [(0, "Done\n", ""), (1, "", "version unavailable")]
    result = run_module({"command": "update"})
    assert result["drweb_version"] == "unknown"
