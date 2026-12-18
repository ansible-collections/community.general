# Copyright (c) 2023, Poh Wei Sheng <weisheng-p@hotmail.sg>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import io
import json
import types
import unittest
from unittest.mock import (
    MagicMock,
    mock_open,
    patch,
)
from urllib.error import HTTPError

import pytest
from ansible.errors import AnsibleError, AnsibleOptionsError
from ansible.plugins.loader import lookup_loader

ENCODE_RESULT = "Foobar"
PRIVATE_KEY = "private_key"


class MockJWT(MagicMock):
    def encode(self, payload, key, alg):
        return ENCODE_RESULT


class serialization(MagicMock):
    def load_pem_private_key(self, key_bytes, password):
        return PRIVATE_KEY


class MockResponse(MagicMock):
    response_token = "Bar"

    def read(self):
        return json.dumps(
            {
                "token": self.response_token,
            }
        ).encode("utf-8")


class TestLookupModule(unittest.TestCase):
    def test_get_token_with_file_with_pyjwt(self):
        pyjwt = types.ModuleType("jwt")
        pyjwt.encode = MagicMock(return_value=ENCODE_RESULT)
        with (
            patch.multiple(
                "ansible_collections.community.general.plugins.lookup.github_app_access_token",
                create=True,
                open=mock_open(read_data="foo_bar"),
                open_url=MagicMock(return_value=MockResponse()),
                jwt=pyjwt,
                HAS_JWT=True,
                HAS_PYTHON_JWT=False,
                HAS_CRYPTOGRAPHY=True,
                serialization=serialization(),
            ),
        ):
            lookup = lookup_loader.get("community.general.github_app_access_token")
            self.assertListEqual(
                [MockResponse.response_token],
                lookup.run([], key_path="key", app_id="app_id", installation_id="installation_id", token_expiry=600),
            )

    def test_get_token_with_fact_with_pyjwt(self):
        pyjwt = types.ModuleType("jwt")
        pyjwt.encode = MagicMock(return_value=ENCODE_RESULT)
        with (
            patch.multiple(
                "ansible_collections.community.general.plugins.lookup.github_app_access_token",
                create=True,
                open=mock_open(read_data="foo_bar"),
                open_url=MagicMock(return_value=MockResponse()),
                jwt=pyjwt,
                HAS_JWT=True,
                HAS_PYTHON_JWT=False,
                HAS_CRYPTOGRAPHY=True,
                serialization=serialization(),
            ),
        ):
            lookup = lookup_loader.get("community.general.github_app_access_token")
            self.assertListEqual(
                [MockResponse.response_token],
                lookup.run(
                    [], app_id="app_id", installation_id="installation_id", private_key="foo_bar", token_expiry=600
                ),
            )

    def test_get_token_with_python_jwt(self):
        with (
            patch.multiple(
                "ansible_collections.community.general.plugins.lookup.github_app_access_token",
                create=True,
                open=mock_open(read_data="foo_bar"),
                open_url=MagicMock(return_value=MockResponse()),
                HAS_JWT=True,
                HAS_PYTHON_JWT=True,
                jwk_from_pem=MagicMock(return_value="private_key"),
                jwt_instance=MockJWT(),
            ),
        ):
            lookup = lookup_loader.get("community.general.github_app_access_token")
            self.assertListEqual(
                [MockResponse.response_token],
                lookup.run([], key_path="key", app_id="app_id", installation_id="installation_id", token_expiry=600),
            )

    def test_get_token_with_fact_with_python_jwt(self):
        with (
            patch.multiple(
                "ansible_collections.community.general.plugins.lookup.github_app_access_token",
                create=True,
                open=mock_open(read_data="foo_bar"),
                open_url=MagicMock(return_value=MockResponse()),
                HAS_JWT=True,
                HAS_PYTHON_JWT=True,
                jwk_from_pem=MagicMock(return_value="private_key"),
                jwt_instance=MockJWT(),
            ),
        ):
            lookup = lookup_loader.get("community.general.github_app_access_token")
            self.assertListEqual(
                [MockResponse.response_token],
                lookup.run(
                    [], app_id="app_id", installation_id="installation_id", private_key="foo_bar", token_expiry=600
                ),
            )


def test_get_token_with_client_id_alias(mocker):
    pyjwt = types.ModuleType("jwt")
    encode_mock = MagicMock(return_value=ENCODE_RESULT)
    pyjwt.encode = encode_mock
    module = "ansible_collections.community.general.plugins.lookup.github_app_access_token"
    mocker.patch.multiple(
        module,
        create=True,
        open=mock_open(read_data="foo_bar"),
        open_url=MagicMock(return_value=MockResponse()),
        jwt=pyjwt,
        HAS_JWT=True,
        HAS_PYTHON_JWT=False,
        HAS_CRYPTOGRAPHY=True,
        serialization=serialization(),
    )

    lookup = lookup_loader.get("community.general.github_app_access_token")
    result = lookup.run(
        [], key_path="key", client_id="Iv1.a1b2c3d4e5f6g7h8", installation_id="installation_id", token_expiry=600
    )

    assert result == [MockResponse.response_token]
    assert encode_mock.call_args.args[0]["iss"] == "Iv1.a1b2c3d4e5f6g7h8"


class MockInstallationResponse(MagicMock):
    installation_id = 42

    def read(self):
        return json.dumps({"id": self.installation_id}).encode("utf-8")


@pytest.fixture
def mock_open_url(mocker):
    pyjwt = types.ModuleType("jwt")
    pyjwt.encode = MagicMock(return_value=ENCODE_RESULT)
    open_url = MagicMock()
    mocker.patch.multiple(
        "ansible_collections.community.general.plugins.lookup.github_app_access_token",
        create=True,
        open=mock_open(read_data="foo_bar"),
        open_url=open_url,
        jwt=pyjwt,
        HAS_JWT=True,
        HAS_PYTHON_JWT=False,
        HAS_CRYPTOGRAPHY=True,
        serialization=serialization(),
    )
    return open_url


def test_get_token_with_owner_and_repo(mock_open_url):
    mock_open_url.side_effect = [MockInstallationResponse(), MockResponse()]

    lookup = lookup_loader.get("community.general.github_app_access_token")
    result = lookup.run([], key_path="key", app_id="app_id", owner="octo-org", repo="octo-repo")

    assert result == [MockResponse.response_token]
    installation_call, token_call = mock_open_url.call_args_list
    assert installation_call.args[0] == "https://api.github.com/repos/octo-org/octo-repo/installation"
    assert installation_call.kwargs["method"] == "GET"
    assert installation_call.kwargs["headers"]["Authorization"] == f"Bearer {ENCODE_RESULT}"
    assert token_call.args[0] == "https://api.github.com/app/installations/42/access_tokens"
    assert token_call.kwargs["method"] == "POST"


def test_get_token_with_owner_and_repo_on_enterprise_server(mock_open_url):
    mock_open_url.side_effect = [MockInstallationResponse(), MockResponse()]

    lookup = lookup_loader.get("community.general.github_app_access_token")
    lookup.run(
        [],
        key_path="key",
        app_id="app_id",
        owner="octo-org",
        repo="octo-repo",
        github_url="https://github.example.com/api/v3/",
    )

    installation_call, token_call = mock_open_url.call_args_list
    assert installation_call.args[0] == "https://github.example.com/api/v3/repos/octo-org/octo-repo/installation"
    assert token_call.args[0] == "https://github.example.com/api/v3/app/installations/42/access_tokens"


def test_get_token_fails_when_app_is_not_installed_on_repo(mock_open_url):
    mock_open_url.side_effect = HTTPError(
        "https://api.github.com/repos/octo-org/octo-repo/installation",
        404,
        "Not Found",
        {},
        io.BytesIO(b'{"message": "Not Found"}'),
    )

    lookup = lookup_loader.get("community.general.github_app_access_token")
    with pytest.raises(AnsibleError, match="installed on repository octo-org/octo-repo"):
        lookup.run([], key_path="key", app_id="app_id", owner="octo-org", repo="octo-repo")

    assert mock_open_url.call_count == 1


@pytest.mark.parametrize(
    "options, message",
    [
        ({}, "One of installation_id or owner and repo is required"),
        ({"installation_id": "64209", "owner": "octo-org", "repo": "octo-repo"}, "mutually exclusive"),
        ({"installation_id": "64209", "owner": "octo-org"}, "mutually exclusive"),
        ({"owner": "octo-org"}, "owner and repo must be used together"),
        ({"repo": "octo-repo"}, "owner and repo must be used together"),
    ],
)
def test_installation_options_are_validated(mock_open_url, options, message):
    lookup = lookup_loader.get("community.general.github_app_access_token")
    with pytest.raises(AnsibleOptionsError, match=message):
        lookup.run([], key_path="key", app_id="app_id", **options)

    mock_open_url.assert_not_called()
