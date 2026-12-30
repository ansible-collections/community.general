# Copyright (c) 2023, Michal Opala <mopala@opennebula.io>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import textwrap

import pytest

from ansible_collections.community.general.plugins.module_utils import _opennebula
from ansible_collections.community.general.plugins.module_utils._opennebula import OpenNebulaModule, flatten, render

FLATTEN_VALID = [
    ([[[1]], [2], 3], False, [1, 2, 3]),
    ([[[1]], [2], 3], True, [1, 2, 3]),
    ([[1]], False, [1]),
    ([[1]], True, 1),
    (1, False, [1]),
    (1, True, 1),
]

RENDER_VALID = [
    (
        {
            "NIC": {"NAME": "NIC0", "NETWORK_ID": 0},
            "CPU": 1,
            "MEMORY": 1024,
        },
        textwrap.dedent("""
            CPU="1"
            MEMORY="1024"
            NIC=[NAME="NIC0",NETWORK_ID="0"]
        """).strip(),
    ),
    (
        {
            "NIC": [
                {"NAME": "NIC0", "NETWORK_ID": 0},
                {"NAME": "NIC1", "NETWORK_ID": 1},
            ],
            "CPU": 1,
            "MEMORY": 1024,
        },
        textwrap.dedent("""
            CPU="1"
            MEMORY="1024"
            NIC=[NAME="NIC0",NETWORK_ID="0"]
            NIC=[NAME="NIC1",NETWORK_ID="1"]
        """).strip(),
    ),
    (
        {
            "EMPTY_VALUE": None,
            "SCHED_REQUIREMENTS": 'CLUSTER_ID="100"',
            "BACKSLASH_ESCAPED": "this is escaped: \\n; this isn't: \"\nend",
        },
        textwrap.dedent("""
            BACKSLASH_ESCAPED="this is escaped: \\\\n; this isn't: \\"
            end"
            SCHED_REQUIREMENTS="CLUSTER_ID=\\"100\\""
        """).strip(),
    ),
]


@pytest.mark.parametrize("to_flatten,extract,expected_result", FLATTEN_VALID)
def test_flatten(to_flatten, extract, expected_result):
    result = flatten(to_flatten, extract)
    assert result == expected_result, repr(result)


@pytest.mark.parametrize("to_render,expected_result", RENDER_VALID)
def test_render(to_render, expected_result):
    result = render(to_render)
    assert result == expected_result, repr(result)


class NewOneServer:
    def __init__(self, uri, session, timeout=None, https_verify=True, **options):
        self.https_verify = https_verify
        self.options = options


class OldOneServer:
    def __init__(self, uri, session, timeout=None, **options):
        if "https_verify" in options:
            # xmlrpc.client.ServerProxy rejects options it does not know
            raise TypeError("got an unexpected keyword argument 'https_verify'")
        self.options = options


def create_one_client(mocker, monkeypatch, server_class, validate_certs):
    monkeypatch.delenv("PYTHONHTTPSVERIFY", raising=False)
    monkeypatch.setattr(_opennebula, "HAS_PYONE", True)
    monkeypatch.setattr(_opennebula, "OneServer", server_class, raising=False)
    module = OpenNebulaModule.__new__(OpenNebulaModule)
    module.module = mocker.Mock(
        params=dict(
            api_url="https://localhost/RPC2",
            api_username="user",
            api_password="password",
            validate_certs=validate_certs,
            wait_timeout=300,
        )
    )
    return module.create_one_client()


@pytest.mark.parametrize("validate_certs", [True, False])
def test_validate_certs(mocker, monkeypatch, validate_certs):
    client = create_one_client(mocker, monkeypatch, NewOneServer, validate_certs)
    assert client.https_verify is validate_certs
    assert client.options == {}


@pytest.mark.parametrize("validate_certs", [True, False])
def test_validate_certs_old_pyone(mocker, monkeypatch, validate_certs):
    client = create_one_client(mocker, monkeypatch, OldOneServer, validate_certs)
    assert ("context" in client.options) is not validate_certs
