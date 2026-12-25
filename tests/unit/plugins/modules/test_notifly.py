# Copyright (c) 2026, Amin Dhouib (@AminDhouib)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import io
import json

import pytest
from ansible.module_utils.basic import AnsibleModule
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    exit_json,
    fail_json,
    set_module_args,
)

from ansible_collections.community.general.plugins.modules import notifly

URL = "https://api.notifly.io/v1/events/trigger"
API_KEY = "nfly_test_0123456789"
TRANSACTION_ID = "txn_wyufXnXYxHgHKMv4n3G9N"

PROCESSED = {"data": {"acknowledged": True, "status": "processed", "transactionId": TRANSACTION_ID}}

ARGS = {
    "api_key": API_KEY,
    "workflow": "ansible-run",
    "to": "john-test",
}


def reply(body, status=201):
    raw = body if isinstance(body, str) else json.dumps(body)
    return io.BytesIO(raw.encode("utf-8")), {
        "status": status,
        "msg": "HTTP Error" if status >= 400 else "OK",
        "body": raw,
    }


@pytest.fixture(autouse=True)
def patch_module(mocker):
    mocker.patch.multiple(AnsibleModule, exit_json=exit_json, fail_json=fail_json)


@pytest.fixture
def fetch_url_mock(mocker):
    mock = mocker.patch.object(notifly, "fetch_url")
    mock.return_value = reply(PROCESSED)
    return mock


def run_module(**args):
    with set_module_args({**ARGS, **args}):
        with pytest.raises(AnsibleExitJson) as exc:
            notifly.main()
    return exc.value.args[0]


def run_module_failing(**args):
    with set_module_args({**ARGS, **args}):
        with pytest.raises(AnsibleFailJson) as exc:
            notifly.main()
    return exc.value.args[0]


def sent_body(fetch_url_mock):
    return json.loads(fetch_url_mock.call_args.kwargs["data"])


def test_trigger(fetch_url_mock):
    result = run_module()

    assert result["changed"] is True
    assert result["status"] == "processed"
    assert result["transaction_id"] == TRANSACTION_ID
    fetch_url_mock.assert_called_once()
    assert fetch_url_mock.call_args.args[1] == URL
    assert fetch_url_mock.call_args.kwargs["method"] == "POST"
    headers = fetch_url_mock.call_args.kwargs["headers"]
    assert headers["Authorization"] == f"ApiKey {API_KEY}"
    assert headers["Content-Type"] == "application/json"
    assert sent_body(fetch_url_mock) == {"name": "ansible-run", "to": "john-test", "payload": {}}


def test_check_mode_sends_nothing(fetch_url_mock):
    result = run_module(_ansible_check_mode=True)

    assert result["changed"] is True
    assert "transaction_id" not in result
    fetch_url_mock.assert_not_called()


def test_payload_is_passed_on(fetch_url_mock):
    payload = {"host": "test-1", "status": "failed", "checks": {"disk": 91, "services": ["nginx", "db"]}}

    run_module(payload=payload)

    assert sent_body(fetch_url_mock)["payload"] == payload


def test_to_as_dictionary(fetch_url_mock):
    to = {"subscriberId": "john-test", "email": "john@example.com"}

    run_module(to=to)

    assert sent_body(fetch_url_mock)["to"] == to


def test_to_as_list(fetch_url_mock):
    to = ["john-test", {"subscriberId": "test2"}]

    run_module(to=to)

    assert sent_body(fetch_url_mock)["to"] == to


def test_transaction_id_is_not_sent_when_not_set(fetch_url_mock):
    run_module()

    assert "transactionId" not in sent_body(fetch_url_mock)


def test_transaction_id_is_sent(fetch_url_mock):
    run_module(transaction_id="deploy-1.2.3")

    assert sent_body(fetch_url_mock)["transactionId"] == "deploy-1.2.3"


def test_timeout(fetch_url_mock):
    run_module(timeout=5)

    assert fetch_url_mock.call_args.kwargs["timeout"] == 5


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        ({"data": {"acknowledged": False, "status": "trigger_not_active"}}, "status: trigger_not_active"),
        ({"data": {"acknowledged": True, "status": "no_workflow_active_steps_defined"}}, "no_workflow_active_steps"),
        ({"data": {"acknowledged": False, "status": "invalid_recipients"}}, "status: invalid_recipients"),
        ({"data": {"acknowledged": False, "status": "error", "error": ["no subscriber"]}}, "no subscriber"),
        ({"data": {"acknowledged": False, "status": "processed"}}, "status: processed"),
        ({}, "status: None"),
    ],
)
def test_fails_when_the_workflow_did_not_run(fetch_url_mock, answer, reason):
    fetch_url_mock.return_value = reply(answer)

    result = run_module_failing()

    assert "did not run workflow 'ansible-run'" in result["msg"]
    assert reason in result["msg"]
    assert API_KEY not in result["msg"]


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (401, {"statusCode": 401, "message": "Invalid API key"}, "HTTP 401: Invalid API key"),
        (404, {"statusCode": 404, "message": "Workflow was not found"}, "HTTP 404: Workflow was not found"),
        (
            429,
            {"statusCode": 429, "message": ["Too many requests", "retry later"]},
            "HTTP 429: Too many requests; retry later",
        ),
        (500, "<html>Internal Server Error</html>", "HTTP 500: HTTP Error"),
    ],
)
def test_http_errors(fetch_url_mock, status, body, expected):
    fetch_url_mock.return_value = reply(body, status=status)

    result = run_module_failing()

    assert result["msg"] == f"Notifly API error: {expected}"


def test_connection_error(fetch_url_mock):
    fetch_url_mock.return_value = (None, {"status": -1, "msg": "Request failed: <urlopen error timed out>"})

    result = run_module_failing()

    assert "Could not reach" in result["msg"]
    assert API_KEY not in result["msg"]


@pytest.mark.parametrize("body", ["<html>Welcome</html>", "[1, 2]"])
def test_answer_is_not_a_json_object(fetch_url_mock, body):
    fetch_url_mock.return_value = reply(body)

    result = run_module_failing()

    assert "not a JSON object" in result["msg"]


def test_api_key_is_never_returned(mocker, fetch_url_mock):
    no_log_values = []

    def exit_json_recording_secrets(self, **kwargs):
        no_log_values.extend(self.no_log_values)
        exit_json(**kwargs)

    mocker.patch.object(AnsibleModule, "exit_json", exit_json_recording_secrets)

    result = run_module()

    assert API_KEY in no_log_values
    assert API_KEY not in json.dumps(result)
