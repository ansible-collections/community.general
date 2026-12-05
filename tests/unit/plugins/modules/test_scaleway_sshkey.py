# Copyright (c) 2026, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.module_utils._scaleway import Response, Scaleway
from ansible_collections.community.general.plugins.modules import scaleway_sshkey

PROJECT_1 = "951df375-e094-4d26-97c1-ba548eeb9c42"
PROJECT_2 = "3f709602-5e6c-4619-b80c-e8432fe0e0e0"
KEY_DATA = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFakeKeyDataForUnitTests"
OTHER_KEY_DATA = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOtherFakeKeyData"
PUB_KEY = f"{KEY_DATA} user@host"


def make_response(status, body=None):
    info = {"status": status, "msg": "HTTP Error"}
    if body is not None:
        info["body"] = json.dumps(body)
    return Response(None, info)


def make_key(key_id, public_key, project_id):
    return {"id": key_id, "name": f"key-{key_id}", "public_key": public_key, "project_id": project_id}


def list_responses(*keys):
    return [
        make_response(200, {"total_count": len(keys), "ssh_keys": list(keys)}),
        make_response(200, {"total_count": len(keys), "ssh_keys": []}),
    ]


@pytest.fixture
def scw_get(mocker):
    return mocker.patch.object(Scaleway, "get")


@pytest.fixture
def scw_post(mocker):
    return mocker.patch.object(Scaleway, "post")


@pytest.fixture
def scw_delete(mocker):
    return mocker.patch.object(Scaleway, "delete")


def run_module(capfd, **params):
    args = {"api_token": "notrealtoken", "ssh_pub_key": PUB_KEY}
    args.update(params)
    with set_module_args(args):
        with pytest.raises(SystemExit):
            scaleway_sshkey.main()
    out, dummy = capfd.readouterr()
    return json.loads(out)


def test_present_creates_key(capfd, scw_get, scw_post, scw_delete):
    existing = make_key("k1", OTHER_KEY_DATA, PROJECT_1)
    created = make_key("k2", PUB_KEY, PROJECT_1)
    scw_get.side_effect = list_responses(existing)
    scw_post.return_value = make_response(200, created)

    result = run_module(capfd, project_id=PROJECT_1)

    assert not result.get("failed")
    assert result["changed"] is True
    assert result["data"] == {"ssh_public_keys": [{"key": OTHER_KEY_DATA}, {"key": PUB_KEY}]}
    assert all(call.kwargs["path"] == "iam/v1alpha1/ssh-keys" for call in scw_get.call_args_list)
    assert scw_get.call_args_list[0].kwargs["params"]["project_id"] == PROJECT_1
    scw_post.assert_called_once_with(
        "iam/v1alpha1/ssh-keys",
        data={"public_key": PUB_KEY, "name": "user@host", "project_id": PROJECT_1},
    )
    scw_delete.assert_not_called()


def test_present_key_without_comment_uses_default_name(capfd, scw_get, scw_post):
    scw_get.side_effect = list_responses()
    scw_post.return_value = make_response(200, make_key("k1", KEY_DATA, PROJECT_1))

    result = run_module(capfd, project_id=PROJECT_1, ssh_pub_key=KEY_DATA)

    assert result["changed"] is True
    assert scw_post.call_args.kwargs["data"]["name"] == "ansible"


def test_present_key_exists(capfd, scw_get, scw_post):
    scw_get.side_effect = list_responses(make_key("k1", f"{KEY_DATA} other-comment", PROJECT_1))

    result = run_module(capfd, project_id=PROJECT_1)

    assert not result.get("failed")
    assert result["changed"] is False
    scw_post.assert_not_called()


def test_present_check_mode(capfd, scw_get, scw_post):
    scw_get.side_effect = list_responses()

    result = run_module(capfd, project_id=PROJECT_1, _ansible_check_mode=True)

    assert result["changed"] is True
    scw_post.assert_not_called()


def test_present_create_error(capfd, scw_get, scw_post):
    scw_get.side_effect = list_responses()
    scw_post.return_value = make_response(400, {"message": "invalid argument(s)", "type": "invalid_arguments"})

    result = run_module(capfd, project_id=PROJECT_1)

    assert result["failed"] is True
    assert "400" in result["msg"]
    assert "invalid argument(s)" in result["msg"]


def test_absent_deletes_key_from_all_projects(capfd, scw_get, scw_post, scw_delete):
    other = make_key("k1", OTHER_KEY_DATA, PROJECT_1)
    scw_get.side_effect = list_responses(other, make_key("k2", PUB_KEY, PROJECT_1), make_key("k3", PUB_KEY, PROJECT_2))
    scw_delete.return_value = make_response(204)

    result = run_module(capfd, state="absent")

    assert not result.get("failed")
    assert result["changed"] is True
    assert result["data"] == {"ssh_public_keys": [{"key": OTHER_KEY_DATA}]}
    assert "project_id" not in scw_get.call_args_list[0].kwargs["params"]
    assert [call.args[0] for call in scw_delete.call_args_list] == [
        "iam/v1alpha1/ssh-keys/k2",
        "iam/v1alpha1/ssh-keys/k3",
    ]
    scw_post.assert_not_called()


def test_absent_key_not_present(capfd, scw_get, scw_delete):
    scw_get.side_effect = list_responses(make_key("k1", OTHER_KEY_DATA, PROJECT_1))

    result = run_module(capfd, state="absent", project_id=PROJECT_1)

    assert not result.get("failed")
    assert result["changed"] is False
    scw_delete.assert_not_called()


def test_absent_check_mode(capfd, scw_get, scw_delete):
    scw_get.side_effect = list_responses(make_key("k1", PUB_KEY, PROJECT_1))

    result = run_module(capfd, state="absent", _ansible_check_mode=True)

    assert result["changed"] is True
    scw_delete.assert_not_called()


def test_absent_delete_error(capfd, scw_get, scw_delete):
    scw_get.side_effect = list_responses(make_key("k1", PUB_KEY, PROJECT_1))
    scw_delete.return_value = make_response(403, {"message": "insufficient permissions", "type": "permissions_denied"})

    result = run_module(capfd, state="absent")

    assert result["failed"] is True
    assert "403" in result["msg"]
    assert "insufficient permissions" in result["msg"]


def test_list_error(capfd, scw_get, scw_post):
    scw_get.return_value = make_response(401, {"message": "authentication is denied", "type": "denied_authentication"})

    result = run_module(capfd, project_id=PROJECT_1)

    assert result["failed"] is True
    assert "authentication is denied" in result["msg"]
    assert "401" in result["msg"]
    scw_post.assert_not_called()
