# Copyright (c) 2026, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import dnsmadeeasy

DOMAIN_ID = "1234"
RECORDS_URL = f"dns/managed/{DOMAIN_ID}/records"
RECORDS = [
    {"id": 1, "name": "test", "type": "A", "value": "127.0.0.1", "ttl": 1800},
    {"id": 2, "name": "www", "type": "CNAME", "value": "test", "ttl": 1800},
]
BASE_ARGS = {
    "account_key": "key",
    "account_secret": "secret",
    "domain": DOMAIN_ID,
}


@pytest.fixture
def query_mock(mocker):
    def query(self, resource, method, data=None):
        if resource == RECORDS_URL and method == "GET":
            return {"data": RECORDS}
        return {}

    return mocker.patch.object(dnsmadeeasy.DME2, "query", autospec=True, side_effect=query)


def run_module(capsys, args):
    with set_module_args(dict(BASE_ARGS, **args)):
        with pytest.raises(SystemExit):
            dnsmadeeasy.main()
    return json.loads(capsys.readouterr().out)


def non_get_calls(query_mock):
    return [c.args[1:3] for c in query_mock.call_args_list if c.args[2] != "GET"]


def test_fetch_all_records(capsys, query_mock):
    result = run_module(capsys, {"state": "present"})

    assert not result.get("failed"), result
    assert result["changed"] is False
    assert result["result"] == RECORDS
    assert non_get_calls(query_mock) == []


def test_fetch_record_without_value(capsys, query_mock):
    result = run_module(capsys, {"state": "present", "record_name": "www", "record_type": "CNAME"})

    assert not result.get("failed"), result
    assert result["changed"] is False
    assert result["result"]["record"] == RECORDS[1]
    assert non_get_calls(query_mock) == []


def test_delete_record_without_value(capsys, query_mock):
    result = run_module(capsys, {"state": "absent", "record_name": "www", "record_type": "CNAME"})

    assert not result.get("failed"), result
    assert result["changed"] is True
    assert non_get_calls(query_mock) == [(f"{RECORDS_URL}/2", "DELETE")]
