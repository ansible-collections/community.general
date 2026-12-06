# Copyright (c) 2026, Alexei Znamensky <russoz@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import netcup_dns


class FakeDNSRecord:
    """Mimics the parts of nc_dnsapi.DNSRecord used by the module."""

    def __init__(self, hostname, type, destination, priority=None, id=None):
        self.hostname = hostname
        self.type = type
        self.destination = destination
        self.priority = priority
        self.id = id

    def __eq__(self, other):
        return (
            isinstance(other, FakeDNSRecord)
            and self.hostname == other.hostname
            and self.type == other.type
            and self.destination == other.destination
        )


BASE_ARGS = dict(api_key="key", api_password="password", customer_id=123, domain="example.com")


@pytest.fixture
def api(mocker):
    mocker.patch.object(netcup_dns, "HAS_NCDNSAPI", True)
    mocker.patch.object(netcup_dns, "DNSRecord", FakeDNSRecord, create=True)
    nc_dnsapi = mocker.patch.object(netcup_dns, "nc_dnsapi", create=True)
    api = nc_dnsapi.Client.return_value.__enter__.return_value
    api.add_dns_record.side_effect = lambda domain, record: api.dns_records.return_value + [record]
    api.delete_dns_records.side_effect = lambda domain, records: [
        r for r in api.dns_records.return_value if r not in records
    ]
    return api


@pytest.fixture
def deprecate(mocker):
    return mocker.patch.object(netcup_dns.AnsibleModule, "deprecate")


def run_module(capfd, args):
    with set_module_args(dict(BASE_ARGS, **args)):
        with pytest.raises(SystemExit):
            netcup_dns.main()
    out, dummy = capfd.readouterr()
    return json.loads(out)


@pytest.mark.parametrize(
    "existing, args, expect_deprecation",
    [
        pytest.param(
            [FakeDNSRecord("www", "A", "192.0.2.1")],
            dict(record="www", type="CNAME", value="target.example.com"),
            True,
            id="cname_over_a",
        ),
        pytest.param(
            [FakeDNSRecord("www", "CNAME", "target.example.com")],
            dict(record="www", type="AAAA", value="2001:db8::1"),
            True,
            id="aaaa_over_cname",
        ),
        pytest.param(
            [FakeDNSRecord("www", "CNAME", "old.example.com")],
            dict(record="www", type="CNAME", value="target.example.com"),
            True,
            id="second_cname",
        ),
        pytest.param(
            [FakeDNSRecord("www", "CNAME", "old.example.com")],
            dict(record="www", type="CNAME", value="target.example.com", solo=True),
            False,
            id="cname_replaced_with_solo",
        ),
        pytest.param(
            [FakeDNSRecord("www", "CNAME", "old.example.com"), FakeDNSRecord("www", "TXT", "foo")],
            dict(record="www", type="CNAME", value="target.example.com", solo=True),
            True,
            id="cname_with_solo_over_txt",
        ),
        pytest.param(
            [FakeDNSRecord("mail", "A", "192.0.2.1")],
            dict(record="www", type="CNAME", value="target.example.com"),
            False,
            id="cname_other_name",
        ),
        pytest.param(
            [FakeDNSRecord("www", "A", "192.0.2.1")],
            dict(record="www", type="A", value="192.0.2.2"),
            False,
            id="a_over_a",
        ),
    ],
)
def test_cname_conflict_on_add(capfd, api, deprecate, existing, args, expect_deprecation):
    api.dns_records.return_value = existing

    result = run_module(capfd, args)

    assert result["changed"] is True
    api.add_dns_record.assert_called_once()
    assert deprecate.called is expect_deprecation
    if expect_deprecation:
        assert deprecate.call_args.kwargs == dict(version="16.0.0", collection_name="community.general")


def test_cname_conflict_check_mode(capfd, api, deprecate):
    api.dns_records.return_value = [FakeDNSRecord("www", "A", "192.0.2.1")]

    result = run_module(capfd, dict(record="www", type="CNAME", value="target.example.com", _ansible_check_mode=True))

    assert result["changed"] is True
    api.add_dns_record.assert_not_called()
    deprecate.assert_called_once()


def test_existing_conflict_not_reported(capfd, api, deprecate):
    api.dns_records.return_value = [
        FakeDNSRecord("www", "A", "192.0.2.1"),
        FakeDNSRecord("www", "CNAME", "target.example.com"),
    ]

    result = run_module(capfd, dict(record="www", type="CNAME", value="target.example.com"))

    assert result["changed"] is False
    api.add_dns_record.assert_not_called()
    deprecate.assert_not_called()
