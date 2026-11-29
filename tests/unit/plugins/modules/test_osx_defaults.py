# Copyright (c) 2026, Alexey Immoreev <lexx92@mail.ru>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
import plistlib
from pathlib import Path
from unittest.mock import call

import pytest

from ansible_collections.community.general.plugins.modules import osx_defaults


@pytest.mark.parametrize(
    ("base", "update", "expected"),
    [
        ({}, {"a": 1}, {"a": 1}),
        ({"a": 1, "b": 2}, {"a": 3}, {"a": 3, "b": 2}),
        ({"outer": {"keep": "x"}}, {"outer": {"new": "y"}}, {"outer": {"keep": "x", "new": "y"}}),
        ({"outer": {"keep": "x"}}, {"outer": "replaced"}, {"outer": "replaced"}),
        ({"list": [1, 2]}, {"list": [3]}, {"list": [3]}),
    ],
)
def test_deep_merge(base, update, expected):
    assert osx_defaults.OSXDefaults._deep_merge(base, update) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ({"a": 1}, {"a": 1}),
        ({10: {"b": [1, {20: 2}]}}, {"10": {"b": [1, {"20": 2}]}}),
    ],
)
def test_stringify_keys(value, expected):
    assert osx_defaults.OSXDefaults._stringify_keys(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ({"a": 1}, True),
        ([{"a": 1}], True),
        (["a", 1], False),
        ("a", False),
    ],
)
def test_has_nested_value(value, expected):
    assert osx_defaults.OSXDefaults._has_nested_value(value) is expected


@pytest.mark.parametrize(
    ("dict_mode", "current", "value", "expected"),
    [
        (
            "add",
            {"General": False, "keep": "x"},
            {"General": True, "nested": {"key": "legacy"}},
            ["-dict-add", "General", "-bool", "TRUE", "nested", "-string", "{'key': 'legacy'}"],
        ),
        (
            "add",
            None,
            {"General": True},
            ["-dict", "General", "-bool", "TRUE"],
        ),
        (
            "recursive_add",
            {"settings": {"profile": {"old": True}, "options": [1, 2]}, "data": b"\x00"},
            {"settings": {"profile": {"new": True}, "options": [3]}},
            {"settings": {"profile": {"old": True, "new": True}, "options": [3]}, "data": b"\x00"},
        ),
        (
            "recursive_add",
            {"settings": {"enabled": 1}},
            {"settings": {"enabled": True}},
            {"settings": {"enabled": True}},
        ),
        (
            "recursive_add",
            {"settings": {"keep": "x", "new": True}},
            {"settings": {"new": True}},
            None,
        ),
    ],
)
def test_dict_mode(dict_mode, current, value, expected, mocker, capsys, patch_ansible_module_uthelper):
    def run_command(args, **kwargs):
        if args[1] == "read-type":
            return (1, "", "") if current is None else (0, "Type is dictionary", "")
        if args[1] == "export":
            Path(args[-1]).write_bytes(plistlib.dumps({"example.key": current}))
        if args[1] == "-extract":
            return 0, json.dumps(current), ""
        return 0, "", ""

    mocker.patch.object(osx_defaults.AnsibleModule, "get_bin_path", side_effect=lambda name, **kwargs: name)
    command = mocker.patch.object(osx_defaults.AnsibleModule, "run_command", side_effect=run_command)
    with patch_ansible_module_uthelper(
        {"domain": "example.domain", "key": "example.key", "type": "dict", "dict_mode": dict_mode, "value": value}
    ):
        with pytest.raises(SystemExit) as exit_info:
            osx_defaults.main()

    assert exit_info.value.code == 0
    assert json.loads(capsys.readouterr().out)["changed"] is (expected is not None)
    writes = [invocation for invocation in command.call_args_list if invocation.args[0][1] == "write"]
    if expected is None:
        assert not writes
        return
    if isinstance(expected, dict):
        expected = [plistlib.dumps(expected).decode("utf-8")]
    assert writes == [
        call(["defaults", "write", "example.domain", "example.key"] + expected, expand_user_and_vars=False)
    ]
