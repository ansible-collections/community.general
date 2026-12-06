# Copyright (c) 2026, Alexey Immoreev <lexx92@mail.ru>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
import plistlib
from datetime import datetime
from pathlib import Path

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
    assert osx_defaults.OSXDefaults.deep_merge(base, update) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ({"a": 1}, {"a": 1}),
        ({10: {"b": [1, {20: 2}]}}, {"10": {"b": [1, {"20": 2}]}}),
    ],
)
def test_stringify_keys(value, expected):
    assert osx_defaults.OSXDefaults.stringify_keys(value) == expected


@pytest.fixture
def run_defaults(mocker, capsys, patch_ansible_module_uthelper):
    def run(current, params, text=None):
        writes = []

        def run_command(args, **kwargs):
            assert args[0] == "defaults"
            if args[1] == "read-type":
                if current is None:
                    return 1, "", ""
                return 0, "Type is dictionary" if isinstance(current, dict) else "Type is array", ""
            if args[1] == "export":
                domain = {"example.key": current, "example": {"key": "wrong key"}}
                Path(args[-1]).write_bytes(plistlib.dumps(domain, fmt=plistlib.FMT_BINARY))
            elif args[1] == "read":
                assert text is not None
                return 0, text, ""
            else:
                assert args[:4] == ["defaults", "write", "example.domain", "example.key"]
                assert kwargs == {"expand_user_and_vars": False}
                writes.append(args[4:])
            return 0, "", ""

        mocker.patch.object(osx_defaults.AnsibleModule, "get_bin_path", side_effect=lambda name, **kwargs: name)
        mocker.patch.object(osx_defaults.AnsibleModule, "run_command", side_effect=run_command)
        with patch_ansible_module_uthelper(dict(domain="example.domain", key="example.key", **params)):
            with pytest.raises(SystemExit):
                osx_defaults.main()
        return json.loads(capsys.readouterr().out), writes

    return run


@pytest.mark.parametrize(
    ("dict_mode", "current", "value", "expected"),
    [
        ("replace", None, {"60": {"parameters": [32, 49]}}, {"60": {"parameters": [32, 49]}}),
        ("replace", {"a": {"b": 1}}, {"a": {"b": True}}, {"a": {"b": True}}),
        ("replace", {"a": {"b": True}}, {"a": {"b": True}}, None),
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
            ["-dict-add", "settings", plistlib.dumps({"profile": {"old": True, "new": True}, "options": [3]}).decode()],
        ),
        (
            "recursive_add",
            {"settings": {"enabled": 1}},
            {"settings": {"enabled": True}},
            ["-dict-add", "settings", plistlib.dumps({"enabled": True}).decode()],
        ),
        (
            "recursive_add",
            {"keep": datetime(2026, 1, 1, microsecond=500000), "text": "a\rb"},
            {"new": 1},
            ["-dict-add", "new", plistlib.dumps(1).decode()],
        ),
        (
            "recursive_add",
            {"settings": {"keep": "x", "new": True}},
            {"settings": {"new": True}},
            None,
        ),
    ],
)
def test_dict_mode(dict_mode, current, value, expected, run_defaults):
    result, writes = run_defaults(current, {"type": "dict", "dict_mode": dict_mode, "value": value})
    assert result["changed"] is (expected is not None)
    if isinstance(expected, dict):
        expected = [plistlib.dumps(expected).decode("utf-8")]
    assert writes == ([] if expected is None else [expected])


@pytest.mark.parametrize("current,changed", [(None, True), ([{"id": True}], True), ([{"id": 1}], False)])
def test_array_of_dicts(current, changed, run_defaults):
    value = [{"id": 1}]
    result, writes = run_defaults(current, {"type": "array", "value": value})
    assert result["changed"] is changed
    assert writes == ([[plistlib.dumps(value).decode("utf-8")]] if changed else [])


def test_array_read_and_flat_compatibility(run_defaults):
    params = {"type": "array", "state": "list"}
    nested = [{"Name": "ABC", "ID": 252}]
    assert run_defaults(nested, params)[0]["value"] == nested
    text = "(\n    1,\n    2\n)"
    assert run_defaults([1, 2], params, text)[0]["value"] == ["1", "2"]
    result, writes = run_defaults([1, 2], {"type": "array", "value": ["2", "1", "1"]}, text)
    assert not result["changed"]
    assert not writes


def test_append_to_stored_nested_array(run_defaults):
    params = {"type": "array", "array_add": True, "value": [1, "new", 1]}
    current = [{"a": 1}, True, "new"]
    result, writes = run_defaults(current, params)
    assert result["changed"]
    assert writes == [["-array-add", plistlib.dumps(1).decode("utf-8")]]
    result, writes = run_defaults(current + [1], params)
    assert not result["changed"]
    assert not writes


@pytest.mark.parametrize("check_mode", [True, False])
@pytest.mark.parametrize(
    "current,params,message",
    [
        (None, {"type": "array", "array_add": True, "value": [{}]}, "array_add does not support nested"),
        ([{}], {"type": "array", "array_add": True, "value": [[]]}, "array_add does not support nested"),
        (None, {"type": "dict", "value": {"invalid": None}}, "Unable to encode"),
        (None, {"type": "array", "value": [[None]]}, "Unable to encode"),
        (
            {"outer": {"keep": "a\rb"}},
            {"type": "dict", "dict_mode": "recursive_add", "value": {"outer": {"new": 1}}},
            "would change",
        ),
        (
            {"outer": {"keep": datetime(2026, 1, 1, microsecond=500000)}},
            {"type": "dict", "dict_mode": "recursive_add", "value": {"outer": {"new": 1}}},
            "would change",
        ),
        (
            {"outer": {"keep": datetime(2026, 1, 1)}},
            {"type": "dict", "dict_mode": "recursive_add", "value": {"outer": {"new": 1}}},
            "Cannot guarantee date precision",
        ),
    ],
)
def test_invalid_write(current, params, message, check_mode, run_defaults):
    result, writes = run_defaults(current, dict(params, _ansible_check_mode=check_mode))
    assert result["failed"]
    assert message in result["msg"]
    assert not writes
