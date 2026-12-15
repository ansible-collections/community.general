# Copyright (c) 2026, Amirhosein Shaerpour (shaerpourr@gmail.com)
# Copyright (c) 2026, Helia Sahebghadam (helya.sah@gmail.com)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
from types import SimpleNamespace

import gitlab
import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import gitlab_user_access_token


@pytest.fixture
def module_args():
    return {
        "api_url": "https://gitlab.example.invalid",
        "api_token": "fake-api-token",
        "user": "testuser",
        "name": "test-token",
        "scopes": ["api", "read_api"],
        "expires_at": "2027-12-31",
    }


@pytest.fixture
def existing_token(mocker, module_args):
    attrs = {
        "id": 691,
        "name": module_args["name"],
        "scopes": module_args["scopes"],
        "expires_at": module_args["expires_at"],
        "revoked": False,
    }
    return SimpleNamespace(**attrs, _attrs=attrs, delete=mocker.Mock())


@pytest.fixture
def created_token(mocker, existing_token):
    attrs = dict(existing_token._attrs, id=692, token="new-token-secret")
    return SimpleNamespace(**attrs, _attrs=attrs, delete=mocker.Mock())


@pytest.fixture
def gitlab_instance(mocker, created_token):
    user = SimpleNamespace(id=1, personal_access_tokens=mocker.Mock())
    user.personal_access_tokens.create.return_value = created_token
    instance = mocker.Mock()
    instance.users.list.return_value = [user]
    instance.personal_access_tokens.list.return_value = []
    mocker.patch.object(gitlab_user_access_token, "gitlab_authentication", return_value=instance)
    return instance


@pytest.fixture
def run_module(capsys, module_args, gitlab_instance):
    def run(**overrides):
        with set_module_args(dict(module_args, **overrides)), pytest.raises(SystemExit):
            gitlab_user_access_token.main()
        return json.loads(capsys.readouterr().out)

    return run


@pytest.mark.parametrize("token_format", ["current", "old"])
def test_find_access_token(gitlab_instance, existing_token, token_format):
    if token_format == "old":
        del existing_token.revoked
        del existing_token._attrs["revoked"]
    gitlab_instance.personal_access_tokens.list.return_value = [existing_token]
    access_token = gitlab_user_access_token.GitLabUserAccessToken(None, gitlab_instance)

    assert access_token.find_access_token("testuser", "test-token")
    assert access_token.access_token_object is existing_token
    gitlab_instance.users.list.assert_called_once_with(search="testuser")
    gitlab_instance.personal_access_tokens.list.assert_called_once_with(user_id=1, get_all=True)


@pytest.mark.parametrize("token_state", ["missing", "revoked", "different_name"])
def test_find_access_token_negative(gitlab_instance, existing_token, token_state):
    if token_state == "revoked":
        existing_token.revoked = True
    elif token_state == "different_name":
        existing_token.name = "another-token"
    if token_state != "missing":
        gitlab_instance.personal_access_tokens.list.return_value = [existing_token]
    access_token = gitlab_user_access_token.GitLabUserAccessToken(None, gitlab_instance)

    assert not access_token.find_access_token("testuser", "test-token")
    assert access_token.access_token_object is None


@pytest.mark.parametrize("no_log", [False, True])
def test_create_access_token(run_module, gitlab_instance, created_token, module_args, no_log):
    result = run_module(_ansible_no_log=no_log)

    assert result["changed"]
    assert result["msg"] == "Successfully created access token"
    expected_token = "VALUE_SPECIFIED_IN_NO_LOG_PARAMETER" if no_log else created_token.token
    assert result["access_token"] == dict(created_token._attrs, token=expected_token)
    assert created_token._attrs["token"] == created_token.token
    if no_log:
        assert created_token.token not in json.dumps(result)
    gitlab_instance.users.list.assert_called_with(search=module_args["user"])
    gitlab_instance.users.list.return_value[0].personal_access_tokens.create.assert_called_once_with(
        {name: module_args[name] for name in ("name", "scopes", "expires_at")}
    )


@pytest.mark.parametrize("recreate", ["never", "always", "state_change"])
@pytest.mark.parametrize("token_state", ["missing", "matching", "different"])
def test_present_check_mode(run_module, gitlab_instance, existing_token, recreate, token_state):
    if token_state != "missing":
        gitlab_instance.personal_access_tokens.list.return_value = [existing_token]
    if token_state == "different":
        existing_token.scopes = ["read_api"]

    result = run_module(recreate=recreate, _ansible_check_mode=True)

    assert result["changed"]
    assert result["msg"] == "Successfully created access token"
    assert result["access_token"] == {}
    existing_token.delete.assert_not_called()
    gitlab_instance.users.list.return_value[0].personal_access_tokens.create.assert_not_called()


@pytest.mark.parametrize("recreate", ["never", "state_change"])
@pytest.mark.parametrize("no_log", [False, True])
def test_existing_access_token(run_module, gitlab_instance, existing_token, recreate, no_log):
    gitlab_instance.personal_access_tokens.list.return_value = [existing_token]

    result = run_module(recreate=recreate, _ansible_no_log=no_log)

    assert not result["changed"]
    assert result["msg"] == "Access token already exists"
    assert result["access_token"] == existing_token._attrs
    assert "token" not in result["access_token"]
    existing_token.delete.assert_not_called()
    gitlab_instance.users.list.return_value[0].personal_access_tokens.create.assert_not_called()


@pytest.mark.parametrize("changed_option, value", [("scopes", ["read_api"]), ("expires_at", "2027-06-30")])
@pytest.mark.parametrize("recreate", ["always", "state_change"])
@pytest.mark.parametrize("no_log", [False, True])
def test_recreate_changed_access_token(
    run_module, gitlab_instance, existing_token, created_token, module_args, changed_option, value, recreate, no_log
):
    gitlab_instance.personal_access_tokens.list.return_value = [existing_token]
    created_token._attrs[changed_option] = value

    result = run_module(recreate=recreate, _ansible_no_log=no_log, **{changed_option: value})

    assert result["changed"]
    assert result["msg"] == "Successfully created access token"
    expected_token = "VALUE_SPECIFIED_IN_NO_LOG_PARAMETER" if no_log else created_token.token
    assert result["access_token"] == dict(created_token._attrs, token=expected_token)
    assert created_token._attrs["token"] == created_token.token
    if no_log:
        assert created_token.token not in json.dumps(result)
    existing_token.delete.assert_called_once_with()
    expected_args = {name: module_args[name] for name in ("name", "scopes", "expires_at")}
    expected_args[changed_option] = value
    gitlab_instance.users.list.return_value[0].personal_access_tokens.create.assert_called_once_with(expected_args)


def test_recreate_unchanged_access_token(run_module, gitlab_instance, existing_token, created_token, module_args):
    gitlab_instance.personal_access_tokens.list.return_value = [existing_token]

    result = run_module(recreate="always")

    assert result["changed"]
    assert result["msg"] == "Successfully created access token"
    assert result["access_token"] == created_token._attrs
    existing_token.delete.assert_called_once_with()
    gitlab_instance.users.list.return_value[0].personal_access_tokens.create.assert_called_once_with(
        {name: module_args[name] for name in ("name", "scopes", "expires_at")}
    )


@pytest.mark.parametrize("changed_option, value", [("scopes", ["read_api"]), ("expires_at", "2027-06-30")])
def test_changed_access_token_without_recreation(run_module, gitlab_instance, existing_token, changed_option, value):
    gitlab_instance.personal_access_tokens.list.return_value = [existing_token]

    result = run_module(**{changed_option: value})

    assert not result["changed"]
    assert result["msg"] == "Access token already exists"
    assert result["access_token"] == existing_token._attrs
    existing_token.delete.assert_not_called()
    gitlab_instance.users.list.return_value[0].personal_access_tokens.create.assert_not_called()


def test_revoke_access_token(run_module, gitlab_instance, existing_token):
    gitlab_instance.personal_access_tokens.list.return_value = [existing_token]

    result = run_module(state="absent")

    assert result["changed"]
    assert result["msg"] == "Successfully deleted access token test-token"
    existing_token.delete.assert_called_once_with()
    gitlab_instance.users.list.return_value[0].personal_access_tokens.create.assert_not_called()


@pytest.mark.parametrize("check_mode", [False, True])
def test_revoke_missing_access_token(run_module, gitlab_instance, check_mode):
    result = run_module(state="absent", _ansible_check_mode=check_mode)

    assert not result["changed"]
    assert result["msg"] == "Access token does not exists"
    gitlab_instance.users.list.return_value[0].personal_access_tokens.create.assert_not_called()


def test_missing_user(run_module, gitlab_instance):
    gitlab_instance.users.list.return_value = []

    result = run_module()

    assert result["failed"]
    assert result["msg"] == "User [testuser] does not exist"
    gitlab_instance.personal_access_tokens.list.assert_not_called()


@pytest.mark.parametrize("expires_at", ["2027-13-01", "not-a-date"])
def test_invalid_expiration_date(run_module, gitlab_instance, expires_at):
    result = run_module(expires_at=expires_at)

    assert result["failed"]
    assert result["msg"] == "Argument expires_at is not in required format YYYY-MM-DD"
    gitlab_instance.users.list.assert_not_called()
    gitlab_instance.personal_access_tokens.list.assert_not_called()


def test_create_access_token_error(run_module, gitlab_instance):
    create = gitlab_instance.users.list.return_value[0].personal_access_tokens.create
    create.side_effect = gitlab.exceptions.GitlabCreateError("Permission denied", response_code=403)

    result = run_module()

    assert result["failed"]
    assert "Failed to create access token" in result["msg"]
    assert "Permission denied" in result["msg"]
