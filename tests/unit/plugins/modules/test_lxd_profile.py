# Copyright (c) 2027, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
from copy import deepcopy
from unittest.mock import call

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import lxd_profile

URL = "/1.0/profiles/demo?project=test"
GET = call.do("GET", URL, ok_error_codes=[404])
PROFILE = {
    "name": "demo",
    "description": "original",
    "config": {"limits.cpu": "2", "limits.memory": "1GB"},
    "devices": {"eth0": {"type": "nic", "parent": "br0"}},
}
EMPTY = {"name": "demo", "description": "", "config": {}, "devices": {}}
RENAMED = dict(PROFILE, name="new")
REPLACEMENT = {"description": "updated", "config": {}, "devices": {}}
MERGED = {
    "description": "original",
    "config": {"limits.cpu": "4", "limits.memory": "1GB"},
    "devices": {"eth0": {"type": "nic", "parent": "br1"}},
}


@pytest.fixture(params=[True, False], ids=["check", "real"])
def check_mode(request):
    return request.param


@pytest.fixture
def client(mocker):
    client = mocker.patch.object(lxd_profile, "LXDClient").return_value
    client.debug = False
    return client


def run_module(capfd, client, check_mode, before, options, diff=True):
    response = {"type": "error", "error_code": 404}
    if before:
        response = {"type": "sync", "metadata": dict(before, used_by=["instance"], extra="ignored")}
    original = deepcopy(response)
    client.do.return_value = response
    args = {
        "url": "unix:/test.socket",
        "name": "demo",
        "project": "test",
        "trust_password": "test-password",
        "_ansible_check_mode": check_mode,
        "_ansible_diff": diff,
        **options,
    }
    with pytest.raises(SystemExit), set_module_args(args):
        lxd_profile.main()
    assert response == original
    return json.loads(capfd.readouterr().out)


@pytest.mark.parametrize(
    "before, options, after, actions, writes",
    [
        ({}, {}, EMPTY, ["create"], [call.do("POST", "/1.0/profiles?project=test", {"name": "demo"})]),
        (
            {},
            {"description": "original", "config": PROFILE["config"], "devices": PROFILE["devices"]},
            PROFILE,
            ["create"],
            [call.do("POST", "/1.0/profiles?project=test", PROFILE)],
        ),
        ({}, {"state": "absent"}, {}, [], []),
        (PROFILE, {"state": "absent"}, {}, ["delete"], [call.do("DELETE", URL)]),
        (PROFILE, {"description": "original"}, PROFILE, [], []),
        (PROFILE, {"new_name": "new"}, RENAMED, ["rename"], [call.do("POST", URL, {"name": "new"})]),
        (
            PROFILE,
            {"new_name": "new", "description": "updated"},
            dict(REPLACEMENT, name="new"),
            ["rename", "apply_profile_configs"],
            [call.do("POST", URL, {"name": "new"}), call.do("PUT", "/1.0/profiles/new?project=test", REPLACEMENT)],
        ),
        (
            PROFILE,
            {"merge_profile": True, "config": {"limits.cpu": "4"}, "devices": {"eth0": {"parent": "br1"}}},
            dict(MERGED, name="demo"),
            ["apply_profile_configs"],
            [call.do("PUT", URL, MERGED)],
        ),
        (
            PROFILE,
            {"merge_profile": True, "config": {"limits.cpu": "2"}, "devices": {"eth0": {"parent": "br0"}}},
            PROFILE,
            [],
            [],
        ),
    ],
)
def test_profile(capfd, client, check_mode, before, options, after, actions, writes):
    result = run_module(capfd, client, check_mode, before, options)
    assert result["changed"] is bool(actions)
    assert result["actions"] == actions
    assert result["old_state"] == ("present" if before else "absent")
    assert result["diff"] == {"before": before, "after": after}
    assert client.method_calls == ([GET] if check_mode else [call.authenticate("test-password"), GET, *writes])


def test_no_diff(capfd, client, check_mode):
    result = run_module(capfd, client, check_mode, PROFILE, {"config": {}}, diff=False)
    assert result["changed"] is True
    assert "diff" not in result
    if check_mode:
        assert client.method_calls == [GET]


def test_missing_rename_source(capfd, client, check_mode):
    result = run_module(capfd, client, check_mode, {}, {"new_name": "new"})
    assert result["failed"] is True
    assert result["changed"] is False
    assert "new_name must not be set" in result["msg"]
    assert client.method_calls == ([GET] if check_mode else [call.authenticate("test-password"), GET])


def test_check_mode_connection_error(capfd, client):
    client.debug = True
    client.logs = []
    client.do.side_effect = lxd_profile.LXDClientException("cannot connect")
    args = {"name": "demo", "trust_password": "test-password", "_ansible_check_mode": True, "_ansible_verbosity": 4}
    with pytest.raises(SystemExit), set_module_args(args):
        lxd_profile.main()
    result = json.loads(capfd.readouterr().out)
    assert result["failed"] is True
    assert result["msg"] == "cannot connect"
    assert client.method_calls == [call.do("GET", "/1.0/profiles/demo", ok_error_codes=[404])]
