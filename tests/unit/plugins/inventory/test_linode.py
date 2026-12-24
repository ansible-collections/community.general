# Copyright 2018 Luke Murphy <lukewm@riseup.net>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest

linode_apiv4 = pytest.importorskip("linode_api4")

from ansible.errors import AnsibleError
from ansible.inventory.data import InventoryData
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar
from linode_api4.objects import Instance, IPAddress, IPv6Range, MappedObject

from ansible_collections.community.general.plugins.inventory.linode import InventoryModule


@pytest.fixture(scope="module")
def inventory():
    plugin = InventoryModule()
    plugin.templar = Templar(loader=DataLoader())
    return plugin


def test_missing_access_token_lookup(inventory):
    loader = DataLoader()
    inventory._options = {"access_token": None}
    with pytest.raises(AnsibleError) as error_message:
        inventory._build_client(loader)
        assert "Could not retrieve Linode access token" in error_message


def test_verify_file_yml(tmp_path, inventory):
    file = tmp_path / "foobar.linode.yml"
    file.touch()
    assert inventory.verify_file(str(file)) is True


def test_verify_file_yaml(tmp_path, inventory):
    file = tmp_path / "foobar.linode.yaml"
    file.touch()
    assert inventory.verify_file(str(file)) is True


def test_verify_file_bad_config_yml(inventory):
    assert inventory.verify_file("foobar.linode.yml") is False


def test_verify_file_bad_config_yaml(inventory):
    assert inventory.verify_file("foobar.linode.yaml") is False


def test_verify_file_bad_config(inventory):
    assert inventory.verify_file("foobar.wrongcloud.yml") is False


def make_ip(address, ip_type, public):
    return IPAddress(
        None,
        address,
        {
            "address": address,
            "gateway": None,
            "subnet_mask": "255.255.255.0",
            "prefix": 24 if ip_type == "ipv4" else 64,
            "type": ip_type,
            "public": public,
            "rdns": None,
            "region": "us-east",
        },
    )


def get_api_hostvars(ipv6_extra):
    instance = Instance(None, 123, {"id": 123, "label": "test-instance", "group": "", "tags": []})
    instance._set(
        "_ips",
        MappedObject(
            ipv4={
                "public": [make_ip("192.0.2.10", "ipv4", True)],
                "private": [make_ip("192.168.0.10", "ipv4", False)],
            },
            ipv6=dict(
                slaac=make_ip("2001:db8::1", "ipv6", True),
                link_local=make_ip("fe80::1", "ipv6", False),
                **ipv6_extra,
            ),
        ),
    )

    plugin = InventoryModule()
    plugin.inventory = InventoryData()
    plugin.inventory.add_host("test-instance")
    plugin._options = {"ip_style": "api"}
    plugin.instances = [instance]

    plugin._add_hostvars_for_instances()

    hostvars = plugin.inventory.get_host("test-instance").get_vars()
    assert [i["address"] for i in hostvars["ipv4"]] == ["192.0.2.10", "192.168.0.10"]
    assert [i["address"] for i in hostvars["ipv6"]] == ["2001:db8::1", "fe80::1"]
    return hostvars


def test_add_hostvars_for_instances_ip_style_api_ranges():
    ipv6_range = IPv6Range(
        None,
        "2001:db8:1::",
        {"range": "2001:db8:1::", "prefix": 64, "region": "us-east", "route_target": "2001:db8::1"},
    )

    hostvars = get_api_hostvars({"ranges": [ipv6_range]})

    assert hostvars["ranges"] == [
        {"range": "2001:db8:1::", "prefix": 64, "region": "us-east", "route_target": "2001:db8::1"}
    ]


def test_add_hostvars_for_instances_ip_style_api_pools():
    hostvars = get_api_hostvars({"pools": []})

    assert "ranges" not in hostvars
