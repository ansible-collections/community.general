# Copyright (c) 2026, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import consul


def deregister(service_id, token=None):
    """Model the py-consul 1.5 and 1.6 standalone service API."""


@pytest.mark.parametrize("legacy", [True, False], ids=["nested-agent", "standalone-agent"])
@pytest.mark.parametrize(
    "token_args", [{}, {"token": None}, {"token": "acl-token"}], ids=["omitted", "null", "supplied"]
)
def test_deregister_service(mocker, capfd, legacy, token_args):
    library = mocker.patch.object(consul, "consul", create=True)
    mocker.patch.object(consul, "python_consul_installed", True)
    library.Consul = mocker.Mock(spec=["Agent"] if legacy else [])
    client = library.Consul.return_value
    service = client.agent.service
    if not legacy:
        service.deregister = mocker.create_autospec(deregister)
    client.agent.services.return_value = {"web": {"ID": "web", "Service": "web", "Port": 80, "Tags": []}}

    with set_module_args({"state": "absent", "service_id": "web", **token_args}):
        with pytest.raises(SystemExit):
            consul.main()

    result = json.loads(capfd.readouterr().out)
    assert result["changed"] is True
    assert result["id"] == "web"
    token = token_args.get("token")
    if legacy:
        client.http.put.assert_called_once_with(
            library.base.CB.bool.return_value,
            "/v1/agent/service/deregister/web",
            params={"token": token} if token else {},
        )
        service.deregister.assert_not_called()
    else:
        service.deregister.assert_called_once_with("web", token=token)
        client.http.put.assert_not_called()
