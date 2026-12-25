# Copyright (c) Ansible project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import ilo_redfish_config

MANAGER_URI = "/redfish/v1/Managers/1/"
NIC_URI = "/redfish/v1/Managers/1/EthernetInterfaces/1/"
RESPONSES = {
    "/redfish/v1/": {"Managers": {"@odata.id": "/redfish/v1/Managers/"}},
    "/redfish/v1/Managers/": {"Members": [{"@odata.id": MANAGER_URI}]},
    MANAGER_URI: {"EthernetInterfaces": {"@odata.id": "/redfish/v1/Managers/1/EthernetInterfaces/"}},
    "/redfish/v1/Managers/1/EthernetInterfaces/": {"Members": [{"@odata.id": NIC_URI}]},
    NIC_URI: {
        "IPv4Addresses": [{"Address": "192.0.2.10"}],
        "DHCPv4": {"UseNTPServers": True, "UseDomainName": True},
        "DHCPv6": {"UseNTPServers": False, "UseDomainName": False},
    },
}

COMMANDS = [
    ("SetNTPServers", "StaticNTPServers", "192.0.2.1"),
    ("SetDNSserver", "DNSServers", "192.0.2.1"),
    ("SetDomainName", "DomainName", "example.com"),
    ("SetWINSReg", "WINSRegistration", None),
]


@pytest.fixture
def patch_request(mocker):
    utils = "ansible_collections.community.general.plugins.module_utils._redfish_utils.RedfishUtils"

    def get_request(self, uri, *args, **kwargs):
        return {"ret": True, "data": RESPONSES[uri[len(self.root_uri) :]]}

    mocker.patch(f"{utils}.get_request", autospec=True, side_effect=get_request)
    return mocker.patch(f"{utils}.patch_request", return_value={"ret": True, "changed": True})


def run_module(capsys, baseuri, command, name, value):
    args = {
        "category": "Manager",
        "command": command,
        "baseuri": baseuri,
        "username": "admin",
        "password": "secret",
        "attribute_name": name,
        "attribute_value": value,
    }
    with set_module_args(args), pytest.raises(SystemExit):
        ilo_redfish_config.main()
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("command, name, value", COMMANDS)
def test_nic_found(patch_request, capsys, command, name, value):
    result = run_module(capsys, "192.0.2.10", command, name, value)

    assert result["changed"] is True
    assert result["ilo_redfish_config"][command]["msg"] == f"Modified {name}"
    assert patch_request.called


@pytest.mark.parametrize("command, name, value", COMMANDS)
def test_nic_not_found(patch_request, capsys, command, name, value):
    result = run_module(capsys, "ilo.example.com", command, name, value)

    assert result["failed"] is True
    assert result["msg"] == "Manager NIC with address 'ilo.example.com' not found"
    assert not patch_request.called


def test_request_error_fails(patch_request, capsys):
    patch_request.return_value = {"ret": False, "msg": "HTTP Error 400"}
    result = run_module(capsys, "192.0.2.10", "SetWINSReg", "WINSRegistration", None)

    assert result["failed"] is True
    assert result["msg"] == "HTTP Error 400"
