# Copyright (c) 2026, Nicolai Buchwitz <nb@tipi-net.de>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import netcup_dns


class FakeDNSRecord:
    def __init__(self, hostname, type, destination, priority=None, id=None, ttl=None):
        self.hostname = hostname
        self.type = type
        self.destination = destination
        self.priority = priority
        self.id = id
        self.ttl = ttl
        self.deleterecord = False

    def __eq__(self, other):
        same_id = not self.id or not other.id or self.id == other.id
        return same_id and (self.hostname, self.type, self.destination) == (
            other.hostname,
            other.type,
            other.destination,
        )


@pytest.fixture
def lib(mocker):
    mocker.patch.object(netcup_dns, "HAS_NCDNSAPI", True)
    mocker.patch.object(netcup_dns, "DNSRecord", FakeDNSRecord, create=True)
    return mocker.patch.object(netcup_dns, "nc_dnsapi", create=True)


@pytest.fixture
def api(lib):
    """API with one record whose ID differs between requests."""
    api = lib.CloudDNSClient.return_value.__enter__.return_value
    api.dns_records.return_value = [FakeDNSRecord("www", "CNAME", "example.com", id="a", ttl=3600)]
    api.dns_record.side_effect = lambda domain, record: (
        FakeDNSRecord("www", "CNAME", "example.com", id="b", ttl=3600)
        if record.destination.rstrip(".") == "example.com"
        else None
    )
    api.update_dns_records.return_value = []
    api.delete_dns_record.return_value = []
    return api


def run_module(capfd, **args):
    module_args = {"api_key": "key", "domain": "example.com", "name": "www", "type": "CNAME", "_ansible_diff": True}
    module_args.update(args)
    with set_module_args(module_args):
        with pytest.raises(SystemExit):
            netcup_dns.main()
    return json.loads(capfd.readouterr().out)


def test_existing_record_with_trailing_dot(capfd, api):
    result = run_module(capfd, value="example.com.")

    assert result["changed"] is False
    api.update_dns_records.assert_not_called()


def test_add_record(capfd, lib, api):
    result = run_module(capfd, value="example.org", ttl=300)

    assert result["changed"] is True
    lib.CloudDNSClient.assert_called_once_with("key", 5)
    api.update_dns_records.assert_called_once()
    assert [r.ttl for r in api.update_dns_records.call_args.args[1]] == [300]


def test_solo_replaces_record_in_one_request(capfd, api):
    result = run_module(capfd, value="example.org", solo=True)

    assert result["changed"] is True
    api.update_dns_records.assert_called_once()
    assert [(r.destination, r.deleterecord) for r in api.update_dns_records.call_args.args[1]] == [
        ("example.com", True),
        ("example.org", False),
    ]
    before, after = (result["diff"][k]["example.com"] for k in ("before", "after"))
    assert [r["value"] for r in before] == ["example.com"]
    assert [r["value"] for r in after] == ["example.org"]


@pytest.mark.parametrize("ttl,changed", [(300, True), (3600, False)])
def test_ttl_of_existing_record(capfd, api, ttl, changed):
    result = run_module(capfd, value="example.com", ttl=ttl)

    assert result["changed"] is changed
    assert [r["ttl"] for r in result["diff"]["after"]["example.com"]] == [ttl]
    updates = [[(r.id, r.ttl) for r in c.args[1]] for c in api.update_dns_records.call_args_list]
    assert updates == ([[("a", ttl)]] if changed else [])


def test_delete_record_with_trailing_dot(capfd, api):
    result = run_module(capfd, value="example.com.", state="absent")

    assert result["changed"] is True
    assert result["diff"]["after"] == {"example.com": []}
    api.delete_dns_record.assert_called_once()


def test_legacy_api(capfd, lib):
    api = lib.Client.return_value.__enter__.return_value
    api.dns_records.return_value = []
    api.add_dns_record.return_value = [FakeDNSRecord("www", "CNAME", "example.com", id="1")]

    result = run_module(capfd, value="example.com", customer_id=123, api_password="password")

    assert result["changed"] is True
    lib.Client.assert_called_once_with(123, "key", "password", 5)
    lib.CloudDNSClient.assert_not_called()
    api.dns_record.assert_not_called()


def test_old_library(capfd, lib):
    del lib.CloudDNSClient

    result = run_module(capfd, value="example.com")

    assert result["failed"] is True
    assert "nc-dnsapi >= 1.0.0" in result["msg"]
