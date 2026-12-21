# Copyright (c) 2026, Amirhosein Shaerpour (shaerpourr@gmail.com)
# Copyright (c) 2026, Helia Sahebghadam (helya.sah@gmail.com)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import gitlab
import pytest

from ansible_collections.community.general.plugins.modules.gitlab_user_access_token import GitLabUserAccessToken

# python-gitlab 3.1+ is needed for python-gitlab access tokens api
PYTHON_GITLAB_MINIMAL_VERSION = (3, 1)


def python_gitlab_version_match_requirement():
    return tuple(map(int, gitlab.__version__.split("."))) >= PYTHON_GITLAB_MINIMAL_VERSION


def _dummy(x):
    """Dummy function.  Only used as a placeholder for toplevel definitions when the test is going
    to be skipped anyway"""
    return x


pytestmark = []
try:
    from .gitlab import (
        GitlabModuleTestCase,
        resp_create_user_access_tokens,
        resp_list_user_access_tokens,
        resp_revoke_user_access_tokens,
        resp_search_user,
    )

except ImportError:
    pytestmark.append(pytest.mark.skip("Could not load gitlab module required for testing"))
    # Need to set these to something so that we don't fail when parsing
    GitlabModuleTestCase = object  # type: ignore
    resp_list_user_access_tokens = _dummy
    resp_create_user_access_tokens = _dummy
    resp_revoke_user_access_tokens = _dummy
    resp_search_user = _dummy

# Unit tests requirements
try:
    from httmock import with_httmock  # noqa
except ImportError:
    pytestmark.append(pytest.mark.skip("Could not load httmock module required for testing"))
    with_httmock = _dummy


class TestGitlabUserAccessToken(GitlabModuleTestCase):
    @with_httmock(resp_search_user)
    def setUp(self):
        super().setUp()
        if not python_gitlab_version_match_requirement():
            self.skipTest(
                f"python-gitlab {'.'.join(map(str, PYTHON_GITLAB_MINIMAL_VERSION))}+ is needed for gitlab_user_access_token"
            )

        self.moduleUtil = GitLabUserAccessToken(module=self.mock_module, gitlab_instance=self.gitlab_instance)

    @with_httmock(resp_search_user)
    @with_httmock(resp_list_user_access_tokens)
    def test_find_access_token(self):
        user = self.gitlab_instance.users.list(username="john_smith")[0]
        self.assertIsNotNone(user)

        rvalue = self.moduleUtil.find_access_token(user.username, "token-1")
        self.assertIsNone(rvalue)
        self.assertIsNotNone(self.moduleUtil.access_token_object)
        self.assertEqual(self.moduleUtil.access_token_object.id, 4354)
        self.assertFalse(self.moduleUtil.access_token_object.revoked)

    @with_httmock(resp_search_user)
    @with_httmock(resp_list_user_access_tokens)
    def test_find_access_token_old_format(self):
        user = self.gitlab_instance.users.list(username="john_smith")[0]
        self.assertIsNotNone(user)

        rvalue = self.moduleUtil.find_access_token(user.username, "token-2")
        self.assertIsNone(rvalue)
        self.assertIsNotNone(self.moduleUtil.access_token_object)
        self.assertEqual(self.moduleUtil.access_token_object.id, 4104)
        self.assertTrue(hasattr(self.moduleUtil.access_token_object, "revoked"))

    @with_httmock(resp_search_user)
    @with_httmock(resp_list_user_access_tokens)
    def test_find_revoked_access_token(self):
        user = self.gitlab_instance.users.list(username="john_smith")[0]
        self.assertIsNotNone(user)

        rvalue = self.moduleUtil.find_access_token(user.username, "token-3")
        self.assertIsNone(rvalue)
        self.assertIsNone(self.moduleUtil.access_token_object)

    @with_httmock(resp_search_user)
    @with_httmock(resp_list_user_access_tokens)
    def test_find_access_token_negative(self):
        user = self.gitlab_instance.users.list(username="john_smith")[0]
        self.assertIsNotNone(user)

        rvalue = self.moduleUtil.find_access_token(user.username, "nonexisting")
        self.assertIsNone(rvalue)
        self.assertIsNone(self.moduleUtil.access_token_object)

    @with_httmock(resp_search_user)
    @with_httmock(resp_create_user_access_tokens)
    def test_create_access_token(self):
        user = self.gitlab_instance.users.list(username="john_smith")[0]
        self.assertIsNotNone(user)

        rvalue = self.moduleUtil.create_access_token(
            user.username, {"name": "tokenXYZ", "scopes": ["api"], "expires_at": "2027-12-31"}
        )
        self.assertIsNone(rvalue, None)
        self.assertIsNotNone(self.moduleUtil.access_token_object)

    @with_httmock(resp_search_user)
    @with_httmock(resp_list_user_access_tokens)
    @with_httmock(resp_revoke_user_access_tokens)
    def test_revoke_access_token(self):
        user = self.gitlab_instance.users.list(username="john_smith")[0]
        self.assertIsNotNone(user)

        rvalue = self.moduleUtil.find_access_token(user.username, "token-2")
        self.assertEqual(rvalue, None)
        self.assertIsNotNone(self.moduleUtil.access_token_object)

        rvalue = self.moduleUtil.access_token_object.delete()
        self.assertEqual(rvalue, None)
