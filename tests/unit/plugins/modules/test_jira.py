# Copyright (c) 2026, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import base64
import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import jira

BASE_ARGS = {
    "uri": "https://jira.example.com",
    "token": "token",
    "operation": "attach",
    "issue": "TEST-1",
}


@pytest.fixture
def post_mock(mocker):
    return mocker.patch.object(jira.JIRA, "post", autospec=True, return_value={})


def run_module(capsys, args):
    with set_module_args(dict(BASE_ARGS, **args)):
        with pytest.raises(SystemExit):
            jira.main()
    return json.loads(capsys.readouterr().out)


def posted_body(post_mock):
    assert post_mock.call_count == 1
    return post_mock.call_args.args[2]


def test_attach_content_with_nonexistent_filename(capsys, post_mock):
    content = base64.b64encode(b"report body").decode()
    result = run_module(capsys, {"attachment": {"filename": "report.txt", "content": content}})

    assert not result.get("failed"), result
    assert result["changed"] is True
    body = posted_body(post_mock)
    assert "filename=report.txt" in body
    assert "\r\nreport body\r\n" in body


def test_attach_empty_content(capsys, post_mock, tmp_path):
    path = tmp_path / "report.txt"
    path.write_text("file body")
    result = run_module(capsys, {"attachment": {"filename": str(path), "content": ""}})

    assert not result.get("failed"), result
    body = posted_body(post_mock)
    assert "file body" not in body


def test_attach_file(capsys, post_mock, tmp_path):
    path = tmp_path / "report.txt"
    path.write_text("file body")
    result = run_module(capsys, {"attachment": {"filename": str(path)}})

    assert not result.get("failed"), result
    assert result["changed"] is True
    assert "\r\nfile body\r\n" in posted_body(post_mock)


def test_attach_missing_file(capsys, post_mock, tmp_path):
    result = run_module(capsys, {"attachment": {"filename": str(tmp_path / "missing.txt")}})

    assert result["failed"] is True
    assert "The provided filename does not exist" in result["msg"]
    assert post_mock.call_count == 0
