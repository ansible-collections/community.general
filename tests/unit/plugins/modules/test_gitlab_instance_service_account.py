# Copyright (c) 2026, Amirhosein Shaerpour (shaerpourr@gmail.com)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import gitlab_instance_service_account


@pytest.mark.parametrize("email_first", [False, True])
@pytest.mark.parametrize("check_mode", [False, True])
def test_conflicting_username_and_email(mocker, capsys, email_first, check_mode):
    username_account = SimpleNamespace(
        id=1,
        username="test-account",
        email="first@example.invalid",
        name="First account",
        save=mocker.Mock(),
    )
    email_account = SimpleNamespace(
        id=2,
        username="other-account",
        email="second@example.invalid",
        name="Second account",
        save=mocker.Mock(),
    )
    accounts = (email_account, username_account) if email_first else (username_account, email_account)
    manager = mocker.Mock()
    manager.list.return_value = iter(accounts)
    mocker.patch.object(
        gitlab_instance_service_account, "gitlab_authentication", return_value=SimpleNamespace(service_accounts=manager)
    )
    args = {
        "api_url": "https://gitlab.example.invalid",
        "api_token": "fake-token",
        "username": username_account.username,
        "email": email_account.email,
        "name": "Requested name",
        "_ansible_check_mode": check_mode,
    }

    with set_module_args(args), pytest.raises(SystemExit):
        gitlab_instance_service_account.main()

    result = json.loads(capsys.readouterr().out)
    assert result["failed"]
    assert "username and email match different instance service accounts" in result["msg"]
    manager.create.assert_not_called()
    username_account.save.assert_not_called()
    email_account.save.assert_not_called()
