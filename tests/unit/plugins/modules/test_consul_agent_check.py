# Copyright (c) 2027, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import consul_agent_check


@pytest.fixture
def request_mock(mocker, monkeypatch):
    for key in ("ADDR", "SSL", "SSL_VERIFY", "TOKEN"):
        monkeypatch.delenv(f"CONSUL_HTTP_{key}", raising=False)
    monkeypatch.delenv("CONSUL_CACERT", raising=False)
    return mocker.patch.object(consul_agent_check.ConsulAgentCheckModule, "_request")


def run_module(capsys, **options):
    with set_module_args({"name": "worker", **options}), pytest.raises(SystemExit):
        consul_agent_check.main()
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize(
    ("options", "fields"),
    [
        ({"os_service": "Worker Service"}, {"OSService": "Worker Service"}),
        ({"tcp": "localhost:80"}, {"Tcp": "localhost:80"}),
    ],
)
def test_register(request_mock, capsys, options, fields):
    request_mock.side_effect = [({}, {}), (None, {}), ({"worker": {"CheckID": "worker"}}, {})]
    result = run_module(capsys, interval="30s", service_id="app", **options)
    assert result["changed"]
    request_mock.assert_any_call(
        "PUT", "agent/check/register", data={"Name": "worker", "ServiceID": "app", "Interval": "30s", **fields}
    )


@pytest.mark.parametrize(
    ("details", "changed"),
    [
        ({"OSService": "app"}, False),
        ({"OSService": "app", "Interval": "30s"}, True),
        ({"Definition": {"OSService": "app"}}, False),
        ({"Definition": {"OSService": "old"}}, True),
        ({"Definition": {}}, True),
    ],
)
def test_existing_check(request_mock, capsys, details, changed):
    check = {"Name": "worker", "CheckID": "worker", "Interval": "1m0s", "Type": "os_service", **details}
    request_mock.side_effect = [({"worker": check}, {}), ({}, {})]
    result = run_module(capsys, os_service="app", interval="60s")
    assert result["changed"] is changed
    if changed:
        request_mock.assert_called_with(
            "PUT", "agent/check/register", data={"Name": "worker", "Interval": "60s", "OSService": "app"}
        )
    else:
        request_mock.assert_called_once_with("GET", "agent/checks")


@pytest.mark.parametrize(
    "options",
    [
        {},
        {"interval": "30s", "ttl": "10s"},
        {"interval": "30s", "tcp": "localhost:80"},
        {"interval": "30s", "http": "http://localhost"},
        {"interval": "30s", "args": ["true"]},
    ],
)
def test_invalid_os_service(request_mock, capsys, options):
    result = run_module(capsys, os_service="app", **options)
    assert result["failed"]
    assert "os_service" in result["msg"]
    request_mock.assert_not_called()


@pytest.mark.parametrize("definition, changed", [({}, True), ({"OSService": "nginx"}, False)])
def test_repeat_os_service_with_explicit_id(request_mock, capsys, definition, changed):
    check = {
        "Name": "worker",
        "CheckID": "nginx-check",
        "ServiceID": "nginx",
        "Notes": "Nginx Check",
        "Interval": "1m0s",
        "Definition": definition,
    }
    request_mock.side_effect = [({"nginx-check": check}, {}), ({}, {})]
    result = run_module(
        capsys, id="nginx-check", service_id="nginx", notes="Nginx Check", interval="60s", os_service="nginx"
    )
    assert result["changed"] is changed
    if changed:
        request_mock.assert_called_with(
            "PUT",
            "agent/check/register",
            data={
                "Name": "worker",
                "ID": "nginx-check",
                "ServiceID": "nginx",
                "Notes": "Nginx Check",
                "Interval": "60s",
                "OSService": "nginx",
            },
        )
    else:
        request_mock.assert_called_once_with("GET", "agent/checks")


def test_unsupported_os_service(request_mock, capsys):
    request_mock.side_effect = [({}, {}), consul_agent_check.RequestError(500, b"not implemented")]
    result = run_module(capsys, os_service="Spooler", interval="30s")
    assert result["failed"]
    assert "does not implement OSService checks" in result["msg"]
