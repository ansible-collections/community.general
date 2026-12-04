# Copyright (c) 2026 Aleksandr Gabidullin <qualittv@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible.module_utils.basic import AnsibleModule
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import drweb_ctl_info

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
            drweb_ctl_info.main()
        assert exc.value.code == expected_exit
        return json.loads(capfd.readouterr().out)

    return run


@pytest.mark.parametrize(
    "params,stdout,args,key,expected",
    [
        ({"command": "license"}, "License: active\n", ["license"], "license", {"License": "active"}),
        (
            {"command": "appinfo", "_ansible_check_mode": True},
            "Version = 13.0.0\n",
            ["appinfo"],
            "appinfo",
            {"Version": "13.0.0"},
        ),
        (
            {"command": "baseinfo"},
            "Records: 1234567\n",
            ["baseinfo"],
            "baseinfo",
            {"Records": "1234567", "loaded": True},
        ),
        ({"command": "baseinfo"}, "Virus databases are not loaded\n", ["baseinfo"], "baseinfo", {"loaded": False}),
        ({"command": "threats"}, "Threats:\n/tmp/sample\n", ["threats"], "threats", ["/tmp/sample"]),
        ({"command": "quarantine"}, "Quarantine:\n/tmp/sample\n", ["quarantine"], "quarantine", ["/tmp/sample"]),
        ({"command": "log", "lines": 3}, "one\ntwo\nthree\n", ["log", "-s", "3"], "log_lines", ["one", "two", "three"]),
    ],
)
def test_info_queries(run_command, run_module, params, stdout, args, key, expected):
    run_command.side_effect = [(0, stdout, ""), VERSION]
    result = run_module(dict(params))
    assert result["changed"] is False
    assert result["drweb_version"] == "13.0.0"
    assert result[key] == expected
    assert [c.args[0] for c in run_command.call_args_list] == [[BIN, *args], [BIN, "--version"]]


@pytest.mark.parametrize(
    "parameter,stdout,expected_args,expected",
    [
        (" Update.LogLevel ", "Other.Key = ignored\nUpdate.LogLevel: info\n", ["Update.LogLevel"], "info"),
        ("Update.LogLevel", "Update.LogLevel = \n", ["Update.LogLevel"], ""),
        ("Update.LogLevel", "Other.Key = ignored\n", ["Update.LogLevel"], None),
        (None, "\nUpdate.LogLevel = info\nOther.Key: debug\n", [], "Update.LogLevel = info\nOther.Key: debug"),
    ],
)
def test_cfshow(run_command, run_module, parameter, stdout, expected_args, expected):
    run_command.side_effect = [(0, stdout, ""), VERSION]
    params = {"command": "cfshow"}
    if parameter is not None:
        params["parameter"] = parameter
    result = run_module(params)
    assert result["cfvalue"] == expected
    assert run_command.call_args_list[0].args[0] == [BIN, "cfshow", *expected_args]


@pytest.mark.parametrize("parameter", ["", " \t "])
def test_cfshow_rejects_blank_parameter(run_command, run_module, parameter):
    result = run_module({"command": "cfshow", "parameter": parameter}, expected_exit=1)
    assert result["msg"] == "'parameter' must not be empty when command=cfshow"
    run_command.assert_not_called()


def test_log_rejects_invalid_lines(run_command, run_module):
    result = run_module({"command": "log", "lines": 0}, expected_exit=1)
    assert result["msg"] == "'lines' must be greater than zero when command=log"
    run_command.assert_not_called()


@pytest.mark.parametrize(
    "params,args,stderr,expected_message",
    [
        ({"command": "baseinfo"}, ["baseinfo"], "database unavailable", "database unavailable"),
        ({"command": "cfshow"}, ["cfshow"], "", "drweb-ctl cfshow failed"),
        ({"command": "cfshow", "parameter": "Key"}, ["cfshow", "Key"], "permission denied", "permission denied"),
    ],
)
def test_failed_command(run_command, run_module, params, args, stderr, expected_message):
    run_command.side_effect = [(2, "partial output", stderr)]
    result = run_module(dict(params), expected_exit=1)
    assert result["failed"] is True
    assert result["msg"] == expected_message
    assert result["rc"] == 2
    assert result["stdout"] == "partial output"
    assert result["stderr"] == stderr
    run_command.assert_called_once_with([BIN, *args], check_rc=False)


@pytest.mark.parametrize("check_mode", [False, True])
def test_scan(run_command, run_module, tmp_path, check_mode):
    path = str(tmp_path)
    run_command.side_effect = [(0, "Total: 100 Infected: 2 Suspicious: 1\n", ""), VERSION]
    result = run_module({"command": "scan", "path": path, "_ansible_check_mode": check_mode})
    assert result["changed"] is False
    assert result["cmd"] == [BIN, "scan", path]
    assert result["scan_result"]["scanned"] == 100
    assert result["scan_result"]["infected"] == 2
    assert result["scan_result"]["suspicious"] == 1
    assert [call.args[0] for call in run_command.call_args_list] == [[BIN, "scan", path], [BIN, "--version"]]


@pytest.mark.parametrize(
    "summary, scanned, infected, suspicious, raw_summary",
    [
        ("Scanned: 12 INFECTED: 3 Suspicious: 4", 12, 3, 4, "Scanned: 12 INFECTED: 3 Suspicious: 4"),
        (
            "Total: 9 Infected: 1 Suspicious: 0\nTotal: 30 Infected: 8 Suspicious: 7",
            9,
            1,
            0,
            "Total: 9 Infected: 1 Suspicious: 0",
        ),
        ("Total:12 Infected:3 Suspicious:4", 0, 0, 0, ""),
        ("Total: 12 Uninfected: 3 Suspicious: 4", 0, 0, 0, ""),
    ],
)
def test_scan_summary_format(run_command, run_module, tmp_path, summary, scanned, infected, suspicious, raw_summary):
    stdout = f"Scanning files\n{summary}\nScan finished\n"
    run_command.side_effect = [(0, stdout, ""), VERSION]
    result = run_module({"command": "scan", "path": str(tmp_path)})
    assert result["scan_result"] == {
        "scanned": scanned,
        "infected": infected,
        "suspicious": suspicious,
        "raw_summary": raw_summary,
    }
    assert result["stdout"] == stdout


def test_scan_missing_file(run_command, run_module, tmp_path):
    path = str(tmp_path / "missing")
    result = run_module({"command": "scan", "path": path}, expected_exit=1)
    assert result["msg"] == f"Scan path does not exist: {path}"
    run_command.assert_not_called()
