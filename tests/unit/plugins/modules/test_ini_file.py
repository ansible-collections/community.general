# Copyright (c) 2023 Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or
# https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
from configparser import ConfigParser

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import ini_file


def do_test(option, ignore_spaces, newline, before, expected_after, expected_changed, expected_msg):
    section_lines = [before]
    changed_lines = [0]
    changed, msg = ini_file.update_section_line(
        option, None, section_lines, 0, changed_lines, ignore_spaces, newline, None
    )
    assert section_lines[0] == expected_after
    assert changed == expected_changed
    assert changed_lines[0] == 1
    assert msg == expected_msg


def test_ignore_spaces_comment():
    oldline = ";foobar=baz"
    newline = "foobar = baz"
    do_test("foobar", True, newline, oldline, newline, True, "option changed")


def test_ignore_spaces_changed():
    oldline = "foobar=baz"
    newline = "foobar = freeble"
    do_test("foobar", True, newline, oldline, newline, True, "option changed")


def test_ignore_spaces_unchanged():
    oldline = "foobar=baz"
    newline = "foobar = baz"
    do_test("foobar", True, newline, oldline, oldline, False, None)


def test_no_ignore_spaces_changed():
    oldline = "foobar=baz"
    newline = "foobar = baz"
    do_test("foobar", False, newline, oldline, newline, True, "option changed")


def test_no_ignore_spaces_unchanged():
    newline = "foobar=baz"
    do_test("foobar", False, newline, newline, newline, False, None)


@pytest.fixture
def run_ini(tmp_path, mocker, capsys):
    mocker.patch.object(ini_file.AnsibleModule, "tmpdir", str(tmp_path))

    def run(expected_rc=0, **params):
        args = dict(path=str(tmp_path / "api.fact"), section="api", option="token", _ansible_diff=True)
        with set_module_args({**args, **params}), pytest.raises(SystemExit) as exc:
            ini_file.main()
        result = json.loads(capsys.readouterr().out)
        assert exc.value.code == expected_rc, result
        return result

    return run


@pytest.mark.parametrize("no_extra_spaces, separator", [(True, "="), (False, " = ")])
def test_multiline_roundtrip(run_ini, tmp_path, no_extra_spaces, separator):
    path = tmp_path / "api.fact"
    value = "header\nfirst\nsecond"
    params = dict(value=value, multiline_indent=3, no_extra_spaces=no_extra_spaces)
    assert run_ini(**params)["changed"]
    content = path.read_text()
    assert content.endswith(f"[api]\ntoken{separator}header\n   first\n   second\n")
    parser = ConfigParser()
    parser.read_string(content)
    assert parser["api"]["token"] == value
    assert not run_ini(**params)["changed"]
    assert path.read_text() == content


def test_multiline_update_and_remove(run_ini, tmp_path):
    path = tmp_path / "api.fact"
    neighbors = "other = keep\n  # comment\n[next]\ntoken = keep\n"
    original = "[api]\ntoken = start\n  old\n  tail\n" + neighbors
    path.write_text(original)
    params = dict(multiline_indent=2, ignore_spaces=True, value="start\nnew")
    expected = "[api]\ntoken = start\n  new\n" + neighbors
    preview = run_ini(**params, _ansible_check_mode=True)
    assert preview["changed"]
    assert preview["diff"]["before"] == original
    assert preview["diff"]["after"] == expected
    assert path.read_text() == original
    assert run_ini(**params)["changed"]
    assert path.read_text() == expected
    parser = ConfigParser()
    parser.read_string(path.read_text())
    assert parser["api"]["token"] == params["value"]
    assert parser["api"]["other"] == "keep"
    assert not run_ini(**params)["changed"]
    assert run_ini(multiline_indent=2, state="absent")["changed"]
    assert path.read_text() == "[api]\n" + neighbors
    assert not run_ini(multiline_indent=2, state="absent")["changed"]


@pytest.mark.parametrize("state", ["present", "absent"])
def test_multiline_preserves_valueless_neighbor(run_ini, tmp_path, state):
    path = tmp_path / "api.fact"
    original = "[api]\ntoken = old\n  enabled\n"
    path.write_text(original)
    params = dict(state=state, allow_no_value=True)
    if state == "present":
        params["value"] = "new"
    result = run_ini(expected_rc=1, multiline_indent=2, **params)
    assert "allow_no_value" in result["msg"]
    assert path.read_text() == original
    assert run_ini(**params)["changed"]
    assert path.read_text() == ("[api]\ntoken = new\n  enabled\n" if state == "present" else "[api]\n  enabled\n")


@pytest.mark.parametrize("neighbor", ["  other = keep\n", "  other: keep\n"])
def test_multiline_preserves_indented_assignment(run_ini, tmp_path, neighbor):
    path = tmp_path / "api.fact"
    original = "[api]\ntoken = old\n  tail\n" + neighbor
    path.write_text(original)
    parser = ConfigParser()
    parser.read_string(original)
    assert parser["api"]["token"] == "old\ntail\n" + neighbor.strip()
    for action in (dict(value="new\nbody"), dict(state="absent")):
        result = run_ini(expected_rc=1, multiline_indent=2, **action)
        assert "Ambiguous" in result["msg"]
        assert path.read_text() == original


def test_multiline_carriage_returns(run_ini, tmp_path):
    path = tmp_path / "api.fact"
    params = dict(multiline_indent=2, values=["start\rmiddle\r\nend", "start\nmiddle\nend"])
    assert run_ini(**params)["changed"]
    assert path.read_bytes().endswith(b"token = start\n  middle\n  end\n")
    parser = ConfigParser()
    parser.read_string(path.read_text())
    assert parser["api"]["token"] == "start\nmiddle\nend"
    assert not run_ini(**params)["changed"]


def test_multiline_section_has_values(run_ini, tmp_path):
    path = tmp_path / "api.fact"
    first = "[api]\nname = same\n  first\ntoken = keep\n"
    path.write_text(first)
    params = dict(multiline_indent=2, section_has_values=[dict(option="name", value="same\rsecond")])
    assert run_ini(**params, value="new")["changed"]
    created = path.read_text()
    assert created.startswith(first)
    parser = ConfigParser()
    parser.read_string(created[len(first) :])
    assert parser["api"]["name"] == "same\nsecond"
    assert not run_ini(**params, value="new")["changed"]
    assert run_ini(**params, value="updated")["changed"]
    assert path.read_text() == created.replace("token = new", "token = updated")


def test_multiline_nonexclusive(run_ini, tmp_path):
    path = tmp_path / "api.fact"
    params = dict(multiline_indent=2, exclusive=False)
    values = ["same\none", "same\ntwo"]
    assert run_ini(**params, values=values)["changed"]
    assert not run_ini(**params, values=values)["changed"]
    assert run_ini(**params, value=values[0], state="absent")["changed"]
    assert path.read_text().endswith("[api]\ntoken = same\n  two\n")


def test_multiline_default(run_ini, tmp_path):
    assert run_ini(value="start\nnext")["changed"]
    assert (tmp_path / "api.fact").read_text().endswith("token = start\nnext\n")


@pytest.mark.parametrize(
    "indent, value, message",
    [
        (-1, "start", "non-negative"),
        (10**30, "start", "cannot exceed"),
        (2, "start\nother = keep", "Continuation lines"),
        (2, "start\nother: keep", "Continuation lines"),
        (2, "start\rother: keep", "Continuation lines"),
    ],
)
def test_invalid_continuation(run_ini, tmp_path, indent, value, message):
    result = run_ini(expected_rc=1, multiline_indent=indent, value=value)
    assert message in result["msg"]
    assert not (tmp_path / "api.fact").exists()
