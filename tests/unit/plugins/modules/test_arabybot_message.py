# Copyright (c) 2026, ArabyBot <support@arabybot.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
from unittest.mock import Mock

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    exit_json,
    fail_json,
    set_module_args,
)

from ansible_collections.community.general.plugins.modules import arabybot_message

TEMPLATE = {
    "api_key": "abk_secret",
    "to": "201001234567",
    "template": "deployment_finished",
    "language": "en",
    "variables": ["web1", "2.4.0"],
}
TEXT = {"api_key": "abk_secret", "to": "201001234567", "text": "The backup is complete."}


@pytest.fixture(autouse=True)
def module_exits(monkeypatch):
    monkeypatch.setattr(arabybot_message.AnsibleModule, "exit_json", exit_json)
    monkeypatch.setattr(arabybot_message.AnsibleModule, "fail_json", fail_json)


@pytest.fixture
def fetch_url(monkeypatch):
    fetch = Mock()
    monkeypatch.setattr(arabybot_message, "fetch_url", fetch)
    accept(fetch)
    return fetch


def accept(fetch, status=202, **answer):
    content = json.dumps({"success": True, "id": 48213, "status": "accepted", **answer}).encode()
    fetch.return_value = (Mock(read=Mock(return_value=content)), {"status": status, "msg": "OK"})


def refuse(fetch, status, body, msg="HTTP Error"):
    # as fetch_url() does it: the response has been read and closed, its content is in "body"
    fetch.return_value = (Mock(read=Mock(return_value=b"")), {"status": status, "msg": msg, "body": body})


def run(args):
    with set_module_args(args):
        arabybot_message.main()


def sent(fetch):
    fetch.assert_called_once()
    return fetch.call_args.args[1], json.loads(fetch.call_args.kwargs["data"])


def test_template(fetch_url):
    with pytest.raises(AnsibleExitJson) as exc:
        run(TEMPLATE)

    result = exc.value.args[0]
    assert result["changed"] is True
    assert result["message_id"] == 48213
    assert result["status"] == "accepted"
    assert result["duplicate"] is False
    assert sent(fetch_url) == (
        "https://app.arabybot.com/api/v1/messages/template",
        {
            "to": "201001234567",
            "template": "deployment_finished",
            "language": "en",
            "variables": ["web1", "2.4.0"],
        },
    )
    assert fetch_url.call_args.kwargs["method"] == "POST"
    assert fetch_url.call_args.kwargs["timeout"] == 30
    assert fetch_url.call_args.kwargs["headers"]["Authorization"] == "Bearer abk_secret"


def test_text_with_sender_and_reference(fetch_url):
    with pytest.raises(AnsibleExitJson) as exc:
        run({**TEXT, "sender": "201112223334", "reference": "backup-1", "timeout": 5})

    assert exc.value.args[0]["changed"] is True
    assert sent(fetch_url) == (
        "https://app.arabybot.com/api/v1/messages/text",
        {
            "to": "201001234567",
            "text": "The backup is complete.",
            "from": "201112223334",
            "reference": "backup-1",
        },
    )
    assert fetch_url.call_args.kwargs["timeout"] == 5


def test_message_already_sent_is_no_change(fetch_url):
    accept(fetch_url, status=200, duplicate=True)
    with pytest.raises(AnsibleExitJson) as exc:
        run({**TEXT, "reference": "backup-1"})

    assert exc.value.args[0]["changed"] is False
    assert exc.value.args[0]["duplicate"] is True


def test_check_mode_sends_nothing(fetch_url):
    with pytest.raises(AnsibleExitJson) as exc:
        run({**TEMPLATE, "_ansible_check_mode": True})

    assert exc.value.args[0]["changed"] is True
    fetch_url.assert_not_called()


def test_refusal_of_the_api(fetch_url):
    body = json.dumps({"success": False, "error_code": "TEMPLATE_NOT_FOUND", "message_en": "No such template."})
    refuse(fetch_url, 404, body.encode())
    with pytest.raises(AnsibleFailJson) as exc:
        run(TEMPLATE)

    result = exc.value.args[0]
    assert result["error_code"] == "TEMPLATE_NOT_FOUND"
    assert result["msg"] == "The message was not sent (HTTP status 404): No such template."


@pytest.mark.parametrize("body", ["", b"<html>Bad gateway</html>", b"[]"])
def test_failure_without_a_json_object(fetch_url, body):
    refuse(fetch_url, 502, body, msg="HTTP Error 502: Bad Gateway")
    with pytest.raises(AnsibleFailJson) as exc:
        run(TEXT)

    result = exc.value.args[0]
    assert "error_code" not in result
    assert result["msg"] == "The message was not sent (HTTP status 502): HTTP Error 502: Bad Gateway"


def test_no_connection(fetch_url):
    fetch_url.return_value = (None, {"status": -1, "msg": "Request failed: timed out"})
    with pytest.raises(AnsibleFailJson) as exc:
        run(TEXT)

    assert exc.value.args[0]["msg"] == "The message was not sent (HTTP status -1): Request failed: timed out"


def test_success_status_without_success_in_the_answer(fetch_url):
    accept(fetch_url, status=200, success=False, message="Try again.")
    with pytest.raises(AnsibleFailJson) as exc:
        run(TEXT)

    assert "Try again." in exc.value.args[0]["msg"]


@pytest.mark.parametrize(
    "args",
    [
        {"api_key": "abk_secret", "to": "201001234567"},
        {**TEMPLATE, "text": "Both"},
        {**TEXT, "variables": ["web1"]},
        {**TEXT, "language": "en"},
    ],
    ids=["neither", "both", "variables with text", "language with text"],
)
def test_wrong_options(fetch_url, args):
    with pytest.raises(AnsibleFailJson):
        run(args)
    fetch_url.assert_not_called()
