# Copyright (c) 2019, Guillaume Martinez (lunik@tiwabbit.fr)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
import typing as t
import unittest
from unittest.mock import Mock

import gitlab
from httmock import (
    response,  # noqa
    urlmatch,  # noqa
)


class FakeAnsibleModule:
    def __init__(self, module_params=None):
        self.check_mode = False
        self.params = module_params if module_params else {}
        self.warn = Mock()

    def fail_json(self, **args):
        pass

    def exit_json(self, **args):
        pass


class GitlabModuleTestCase(unittest.TestCase):
    def setUp(self):
        self.mock_module = FakeAnsibleModule()

        self.gitlab_instance = gitlab.Gitlab("http://localhost", private_token="private_token", api_version=4)


def python_gitlab_module_version():
    return gitlab.__version__


def python_gitlab_version_match_requirement():
    return "2.3.0"


deleted_user_key_ids: list[str] = []
user_state_changes: list[str] = []
created_user_keys: list[dict[str, t.Any]] = []


"""
USER API
"""


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users", method="get", query="username=[A-Za-z0-9_]+")
def resp_search_user(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id": 1, "username": "john_smith", "name": "John Smith", "state": "active",'
        '"avatar_url": "http://localhost:3000/uploads/user/avatar/1/cd8.jpeg",'
        '"web_url": "http://localhost:3000/john_smith"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users", method="get")
def resp_find_user(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id": 1, "username": "john_smith", "name": "John Smith", "state": "active",'
        '"avatar_url": "http://localhost:3000/uploads/user/avatar/1/cd8.jpeg",'
        '"web_url": "http://localhost:3000/john_smith"}, {"id": 2,'
        '"username": "jack_smith", "name": "Jack Smith", "state": "blocked",'
        '"avatar_url": "http://gravatar.com/../e32131cd8.jpeg",'
        '"web_url": "http://localhost:3000/jack_smith"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users", method="get")
def resp_find_user_mixed_case(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id": 1, "username": "John_Smith", "name": "John Smith", "state": "blocked",'
        '"avatar_url": "http://localhost:3000/uploads/user/avatar/1/cd8.jpeg",'
        '"web_url": "http://localhost:3000/John_Smith"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users", method="post")
def resp_create_user(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1, "username": "john_smith", "name": "John Smith", "state": "active",'
        '"avatar_url": "http://localhost:3000/uploads/user/avatar/1/cd8.jpeg",'
        '"web_url": "http://localhost:3000/john_smith","created_at": "2012-05-23T08:00:58Z",'
        '"bio": null, "location": null, "public_email": "john@example.com", "skype": "",'
        '"linkedin": "", "twitter": "", "website_url": "", "organization": ""}'
    )
    content = content.encode("utf-8")
    return response(201, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users/1", method="get")
def resp_get_user(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1, "username": "john_smith", "name": "John Smith",'
        '"state": "active",'
        '"avatar_url": "http://localhost:3000/uploads/user/avatar/1/cd8.jpeg",'
        '"web_url": "http://localhost:3000/john_smith",'
        '"created_at": "2012-05-23T08:00:58Z", "bio": null, "location": null,'
        '"public_email": "john@example.com", "skype": "", "linkedin": "",'
        '"twitter": "", "website_url": "", "organization": "", "is_admin": false}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users/1", method="get")
def resp_get_missing_user(url, request):
    headers = {"content-type": "application/json"}
    content = "{}"
    content = content.encode("utf-8")
    return response(404, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users/1", method="delete")
def resp_delete_user(url, request):
    headers = {"content-type": "application/json"}
    content = "{}"
    content = content.encode("utf-8")
    return response(204, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users/1", method="delete")
def resp_delete_missing_user(url, request):
    headers = {"content-type": "application/json"}
    content = "{}"
    content = content.encode("utf-8")
    return response(404, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path=r"/api/v4/users/[0-9]+/(un)?block", method="post")
def resp_change_user_state(url, request):
    user_state_changes.append(url.path)
    headers = {"content-type": "application/json"}
    content = "true"
    content = content.encode("utf-8")
    return response(201, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path=r"/api/v4/users/[0-9]+/unblock", method="post")
def resp_unblock_user_forbidden(url, request):
    headers = {"content-type": "application/json"}
    content = '{"message": "403 Forbidden - LDAP blocked users cannot be unblocked by the API"}'
    content = content.encode("utf-8")
    return response(403, content, headers, None, 5, request)


"""
USER SSHKEY API
"""


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users/1/keys", method="get")
def resp_get_user_keys(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id": 1, "title": "Public key",'
        '"key": "ssh-rsa AAAAB3NzaC1yc2EAAAABJQAAAIEAiPWx6WM4lhHNedGfBpPJNPpZ7yKu+dnn1SJejgt4596'
        "k6YjzGGphH2TUxwKzxcKDKKezwkpfnxPkSMkuEspGRt/aZZ9wa++Oi7Qkr8prgHc4soW6NUlfDzpvZK2H5E7eQa"
        'SeP3SAwGmQKUFHCddNaP0L+hM7zhFNzjFvpaMgJw0=",'
        '"created_at": "2014-08-01T14:47:39.080Z"},{"id": 3,'
        '"title": "Another Public key",'
        '"key": "ssh-rsa AAAAB3NzaC1yc2EAAAABJQAAAIEAiPWx6WM4lhHNedGfBpPJNPpZ7yKu+dnn1SJejgt4596'
        "k6YjzGGphH2TUxwKzxcKDKKezwkpfnxPkSMkuEspGRt/aZZ9wa++Oi7Qkr8prgHc4soW6NUlfDzpvZK2H5E7eQaS"
        'eP3SAwGmQKUFHCddNaP0L+hM7zhFNzjFvpaMgJw0=",'
        '"created_at": "2014-08-01T14:47:39.080Z"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users/1/keys", method="post")
def resp_create_user_keys(url, request):
    if request.body:
        created_user_keys.append(json.loads(request.body))
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1, "title": "Private key",'
        '"key": "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQDA1YotVDm2mAyk2tPt4E7AHm01sS6JZmcUdRuSuA5z'
        "szUJzYPPUSRAX3BCgTqLqYx//UuVncK7YqLVSbbwjKR2Ez5lISgCnVfLVEXzwhv+xawxKWmI7hJ5S0tOv6MJ+Ixy"
        "Ta4xcKwJTwB86z22n9fVOQeJTR2dSOH1WJrf0PvRk+KVNY2jTiGHTi9AIjLnyD/jWRpOgtdfkLRc8EzAWrWlgNmH"
        "2WOKBw6za0az6XoG75obUdFVdW3qcD0xc809OHLi7FDf+E7U4wiZJCFuUizMeXyuK/SkaE1aee4Qp5R4dxTR4TP9"
        'M1XAYkf+kF0W9srZ+mhF069XD/zhUPJsvwEF",'
        '"created_at": "2014-08-01T14:47:39.080Z"}'
    )
    content = content.encode("utf-8")
    return response(201, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path=r"/api/v4/users/1/keys/[0-9]+", method="delete")
def resp_delete_user_key(url, request):
    deleted_user_key_ids.append(url.path.rsplit("/", 1)[1])
    headers = {"content-type": "application/json"}
    content = "{}"
    content = content.encode("utf-8")
    return response(204, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users/1/keys", method="get")
def resp_get_user_duplicate_keys(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id": 1, "title": "Public key",'
        '"key": "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQDA1YotVDm2mAyk2tPt4E7AHm01sS6JZmcU'
        "dRuSuA5zszUJzYPPUSRAX3BCgTqLqYx//UuVncK7YqLVSbbwjKR2Ez5lISgCnVfLVEXzwhv+"
        "xawxKWmI7hJ5S0tOv6MJ+IxyTa4xcKwJTwB86z22n9fVOQeJTR2dSOH1WJrf0PvRk+KVNY2j"
        "TiGHTi9AIjLnyD/jWRpOgtdfkLRc8EzAWrWlgNmH2WOKBw6za0az6XoG75obUdFVdW3qcD0x"
        'c809OHLi7FDf+E7U4wiZJCFuUizMeXyuK/SkaE1aee4Qp5R4dxTR4TP9M1XAYkf+kF0W9srZ+mhF069XD/zhUPJsvwEF",'
        '"created_at": "2014-08-01T14:47:39.080Z"},'
        '{"id": 3, "title": "Public key",'
        '"key": "ssh-rsa AAAAB3NzaC1yc2EAAAABJQAAAIEAiPWx6WM4lhHNedGfBpPJNPpZ7yKu+dnn1SJejgt4596'
        "k6YjzGGphH2TUxwKzxcKDKKezwkpfnxPkSMkuEspGRt/aZZ9wa++Oi7Qkr8prgHc4soW6NUlfDzpvZK2H5E7eQa"
        'SeP3SAwGmQKUFHCddNaP0L+hM7zhFNzjFvpaMgJw0=",'
        '"created_at": "2014-08-01T14:47:39.080Z"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


"""
GROUP API
"""


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups", method="get")
def resp_find_group(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id": 1, "name": "Foobar Group", "path": "foo-bar",'
        '"description": "An interesting group", "visibility": "public",'
        '"lfs_enabled": true, "avatar_url": "http://localhost:3000/uploads/group/avatar/1/foo.jpg",'
        '"web_url": "http://localhost:3000/groups/foo-bar", "request_access_enabled": false,'
        '"full_name": "Foobar Group", "full_path": "foo-bar",'
        '"file_template_project_id": 1, "parent_id": null, "projects": []}, {"id": 2, "name": "BarFoo Group", "path": "bar-foor",'
        '"description": "An interesting group", "visibility": "public",'
        '"lfs_enabled": true, "avatar_url": "http://localhost:3000/uploads/group/avatar/2/bar.jpg",'
        '"web_url": "http://localhost:3000/groups/bar-foo", "request_access_enabled": false,'
        '"full_name": "BarFoo Group", "full_path": "bar-foo",'
        '"file_template_project_id": 1, "parent_id": null, "projects": []}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups/1", method="get")
def resp_get_group(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1, "name": "Foobar Group", "path": "foo-bar",'
        '"description": "An interesting group", "visibility": "public",'
        '"lfs_enabled": true, "avatar_url": "http://localhost:3000/uploads/group/avatar/1/foo.jpg",'
        '"web_url": "http://localhost:3000/groups/foo-bar", "request_access_enabled": false,'
        '"full_name": "Foobar Group", "full_path": "foo-bar",'
        '"project_creation_level": "maintainer", "subgroup_creation_level": "maintainer",'
        '"require_two_factor_authentication": true,'
        '"file_template_project_id": 1, "parent_id": null, "projects": [{"id": 1,"description": null, "default_branch": "master",'
        '"ssh_url_to_repo": "git@example.com:diaspora/diaspora-client.git",'
        '"http_url_to_repo": "http://example.com/diaspora/diaspora-client.git",'
        '"web_url": "http://example.com/diaspora/diaspora-client",'
        '"readme_url": "http://example.com/diaspora/diaspora-client/blob/master/README.md",'
        '"tag_list": ["example","disapora client"],"name": "Diaspora Client",'
        '"name_with_namespace": "Diaspora / Diaspora Client","path": "diaspora-client",'
        '"path_with_namespace": "diaspora/diaspora-client","created_at": "2013-09-30T13:46:02Z",'
        '"last_activity_at": "2013-09-30T13:46:02Z","forks_count": 0,'
        '"avatar_url": "http://example.com/uploads/project/avatar/4/uploads/avatar.png",'
        '"star_count": 0}]}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups/foo-bar", method="get")
def resp_get_group_by_name(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1, "name": "Foobar Group", "path": "foo-bar",'
        '"description": "An interesting group", "visibility": "public",'
        '"lfs_enabled": true, "avatar_url": "http://localhost:3000/uploads/group/avatar/1/foo.jpg",'
        '"web_url": "http://localhost:3000/groups/foo-bar", "request_access_enabled": false,'
        '"full_name": "Foobar Group", "full_path": "foo-bar",'
        '"project_creation_level": "maintainer", "subgroup_creation_level": "maintainer",'
        '"require_two_factor_authentication": true,'
        '"file_template_project_id": 1, "parent_id": null, "projects": [{"id": 1,"description": null, "default_branch": "master",'
        '"ssh_url_to_repo": "git@example.com:diaspora/diaspora-client.git",'
        '"http_url_to_repo": "http://example.com/diaspora/diaspora-client.git",'
        '"web_url": "http://example.com/diaspora/diaspora-client",'
        '"readme_url": "http://example.com/diaspora/diaspora-client/blob/master/README.md",'
        '"tag_list": ["example","disapora client"],"name": "Diaspora Client",'
        '"name_with_namespace": "Diaspora / Diaspora Client","path": "diaspora-client",'
        '"path_with_namespace": "diaspora/diaspora-client","created_at": "2013-09-30T13:46:02Z",'
        '"last_activity_at": "2013-09-30T13:46:02Z","forks_count": 0,'
        '"avatar_url": "http://example.com/uploads/project/avatar/4/uploads/avatar.png",'
        '"star_count": 0}]}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups/1", method="get")
def resp_get_missing_group(url, request):
    headers = {"content-type": "application/json"}
    content = "{}"
    content = content.encode("utf-8")
    return response(404, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/namespaces/1", method="get")
def resp_get_namespace(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1, "name": "Foobar Group", "path": "foo-bar", "kind": "group",'
        '"full_path": "foo-bar", "parent_id": null, "web_url": "http://localhost:3000/groups/foo-bar"}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups", method="post")
def resp_create_group(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1, "name": "Foobar Group", "path": "foo-bar",'
        '"description": "An interesting group", "visibility": "public",'
        '"lfs_enabled": true, "avatar_url": "http://localhost:3000/uploads/group/avatar/1/foo.jpg",'
        '"web_url": "http://localhost:3000/groups/foo-bar", "request_access_enabled": false,'
        '"full_name": "Foobar Group", "full_path": "foo-bar",'
        '"file_template_project_id": 1, "parent_id": null,'
        '"project_creation_level": "developer", "subgroup_creation_level": "maintainer",'
        '"require_two_factor_authentication": true}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups", method="post")
def resp_create_subgroup(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 2, "name": "BarFoo Group", "path": "bar-foor",'
        '"description": "An interesting group", "visibility": "public",'
        '"lfs_enabled": true, "avatar_url": "http://localhost:3000/uploads/group/avatar/2/bar.jpg",'
        '"web_url": "http://localhost:3000/groups/foo-bar/bar-foo", "request_access_enabled": false,'
        '"full_name": "BarFoo Group", "full_path": "foo-bar/bar-foo",'
        '"file_template_project_id": 1, "parent_id": 1,'
        '"project_creation_level": "noone",'
        '"require_two_factor_authentication": true}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users/1", method="delete")
def resp_delete_group(url, request):
    headers = {"content-type": "application/json"}
    content = "{}"
    content = content.encode("utf-8")
    return response(204, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups/1/access_tokens", method="get")
def resp_list_group_access_tokens(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id":689,"name":"test-token","revoked":true,"created_at":"2025-06-02T09:18:01.484Z",'
        '"description":null,"scopes":["read_repository","write_repository"],"user_id":1779,'
        '"last_used_at":null,"active":false,"expires_at":"2025-07-02","access_level":40,'
        '"resource_type":"group","resource_id":1730},'
        '{"id":690,"name":"test-token","revoked":true,"created_at":"2025-06-02T09:36:30.650Z",'
        '"description":null,"scopes":["read_repository","write_repository"],"user_id":1780,'
        '"last_used_at":null,"active":false,"expires_at":"2025-07-02","access_level":40,'
        '"resource_type":"group","resource_id":1730},'
        '{"id":691,"name":"test-token","revoked":false,"created_at":"2025-06-02T09:39:18.252Z",'
        '"description":null,"scopes":["read_repository","write_repository"],"user_id":1781,'
        '"last_used_at":null,"active":false,"expires_at":"2025-07-02","access_level":40,'
        '"resource_type":"group","resource_id":1730},'
        '{"id":695,"name":"test-token-no-revoked","created_at":"2025-06-02T09:39:18.252Z",'
        '"description":null,"scopes":["read_repository","write_repository"],"user_id":1781,'
        '"last_used_at":null,"active":false,"expires_at":"2025-07-02","access_level":40,'
        '"resource_type":"group","resource_id":1730},'
        '{"id":692,"name":"test-token-two","revoked":true,"created_at":"2025-06-02T09:41:18.442Z",'
        '"description":null,"scopes":["read_repository","write_repository"],"user_id":1782,'
        '"last_used_at":null,"active":false,"expires_at":"2025-07-02","access_level":40,'
        '"resource_type":"group","resource_id":1730},'
        '{"id":693,"name":"test-token-three","revoked":true,"created_at":"2025-06-02T09:50:00.976Z"'
        ',"description":null,"scopes":["read_repository","write_repository"],"user_id":1783,'
        '"last_used_at":null,"active":false,"expires_at":"2025-06-04","access_level":40,'
        '"resource_type":"group","resource_id":1730},'
        '{"id":694,"name":"test-token-three","revoked":true,"created_at":"2025-06-02T09:56:45.779Z"'
        ',"description":null,"scopes":["read_repository","write_repository"],"user_id":1784,'
        '"last_used_at":null,"active":false,"expires_at":"2025-06-04","access_level":40,'
        '"resource_type":"group","resource_id":1730}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups/1/access_tokens", method="post")
def resp_create_group_access_tokens(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"user_id" : 1, "scopes" : ["api"], "name" : "token1", "expires_at" : "2021-01-31",'
        '"id" : 1, "active" : false, "created_at" : "2021-01-20T22:11:48.151Z", "revoked" : true,'
        '"access_level": 40, "token": "Der423FErcdv35qEEWc"}'
    )
    content = content.encode("utf-8")
    return response(201, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups/1/access_tokens/[0-9]+", method="delete")
def resp_revoke_group_access_tokens(url, request):
    headers = {"content-type": "application/json"}
    content = ""
    content = content.encode("utf-8")
    return response(204, content, headers, None, 5, request)


"""
GROUP MEMBER API
"""


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups/1/members/1", method="get")
def resp_get_member(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1, "username": "raymond_smith", "name": "Raymond Smith", "state": "active",'
        '"avatar_url": "https://www.gravatar.com/avatar/c2525a7f58ae3776070e44c106c48e15?s=80&d=identicon",'
        '"web_url": "http://192.168.1.8:3000/root", "expires_at": "2012-10-22T14:13:35Z", "access_level": 30}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups/1/members", method="get")
def resp_find_member(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id": 1, "username": "raymond_smith", "name": "Raymond Smith", "state": "active",'
        '"avatar_url": "https://www.gravatar.com/avatar/c2525a7f58ae3776070e44c106c48e15?s=80&d=identicon",'
        '"web_url": "http://192.168.1.8:3000/root", "expires_at": "2012-10-22T14:13:35Z", "access_level": 30},{'
        '"id": 2, "username": "john_doe", "name": "John Doe","state": "active",'
        '"avatar_url": "https://www.gravatar.com/avatar/c2525a7f58ae3776070e44c106c48e15?s=80&d=identicon",'
        '"web_url": "http://192.168.1.8:3000/root","expires_at": "2012-10-22T14:13:35Z",'
        '"access_level": 30}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups/1/members", method="post")
def resp_add_member(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1, "username": "raymond_smith", "name": "Raymond Smith",'
        '"state": "active",'
        '"avatar_url": "https://www.gravatar.com/avatar/c2525a7f58ae3776070e44c106c48e15?s=80&d=identicon",'
        '"web_url": "http://192.168.1.8:3000/root", "expires_at": "2012-10-22T14:13:35Z",'
        '"access_level": 30}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups/1/members/1", method="put")
def resp_update_member(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1, "username": "raymond_smith", "name": "Raymond Smith",'
        '"state": "active",'
        '"avatar_url": "https://www.gravatar.com/avatar/c2525a7f58ae3776070e44c106c48e15?s=80&d=identicon",'
        '"web_url": "http://192.168.1.8:3000/root", "expires_at": "2012-10-22T14:13:35Z",'
        '"access_level": 10}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


"""
DEPLOY KEY API
"""


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/deploy_keys", method="get")
def resp_find_project_deploy_key(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id": 1,"title": "Public key",'
        '"key": "ssh-rsa AAAAB3NzaC1yc2EAAAABJQAAAIEAiPWx6WM4lhHNedGfBpPJNPpZ7yKu+dnn1SJejgt4596k6YjzGGphH2TUxwKzxc'
        'KDKKezwkpfnxPkSMkuEspGRt/aZZ9wa++Oi7Qkr8prgHc4soW6NUlfDzpvZK2H5E7eQaSeP3SAwGmQKUFHCddNaP0L+hM7zhFNzjFvpaMgJw0=",'
        '"created_at": "2013-10-02T10:12:29Z"},{"id": 3,"title": "Another Public key",'
        '"key": "ssh-rsa AAAAB3NzaC1yc2EAAAABJQAAAIEAiPWx6WM4lhHNedGfBpPJNPpZ7yKu+dnn1SJejgt4596k6YjzGGphH2TUxwKzxc'
        'KDKKezwkpfnxPkSMkuEspGRt/aZZ9wa++Oi7Qkr8prgHc4soW6NUlfDzpvZK2H5E7eQaSeP3SAwGmQKUFHCddNaP0L+hM7zhFNzjFvpaMgJw0=",'
        '"created_at": "2013-10-02T11:12:29Z"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/deploy_keys/1", method="get")
def resp_get_project_deploy_key(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1,"title": "Public key",'
        '"key": "ssh-rsa AAAAB3NzaC1yc2EAAAABJQAAAIEAiPWx6WM4lhHNedGfBpPJNPpZ7yKu+dnn1SJejgt4596k6YjzGGphH2TUxwKzxc'
        'KDKKezwkpfnxPkSMkuEspGRt/aZZ9wa++Oi7Qkr8prgHc4soW6NUlfDzpvZK2H5E7eQaSeP3SAwGmQKUFHCddNaP0L+hM7zhFNzjFvpaMgJw0=",'
        '"created_at": "2013-10-02T10:12:29Z"}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/deploy_keys", method="post")
def resp_create_project_deploy_key(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1,"title": "Public key",'
        '"key": "ssh-rsa AAAAB3NzaC1yc2EAAAABJQAAAIEAiPWx6WM4lhHNedGfBpPJNPpZ7yKu+dnn1SJejgt4596k6YjzGGphH2TUxwKzxc'
        'KDKKezwkpfnxPkSMkuEspGRt/aZZ9wa++Oi7Qkr8prgHc4soW6NUlfDzpvZK2H5E7eQaSeP3SAwGmQKUFHCddNaP0L+hM7zhFNzjFvpaMgJw0=",'
        '"created_at": "2013-10-02T10:12:29Z"}'
    )
    content = content.encode("utf-8")
    return response(201, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/deploy_keys/1", method="delete")
def resp_delete_project_deploy_key(url, request):
    headers = {"content-type": "application/json"}
    content = "{}"
    content = content.encode("utf-8")
    return response(204, content, headers, None, 5, request)


"""
PROJECT API
"""


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/version", method="get")
def resp_get_gitlab_version(url, request):
    headers = {"content-type": "application/json"}
    content = '{"version": "15.0.0", "revision": "abcdef0"}'
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects", method="get")
def resp_find_project(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id": 1,"description": null, "default_branch": "master", "merge_method": "merge",'
        '"ssh_url_to_repo": "git@example.com:diaspora/diaspora-client.git",'
        '"http_url_to_repo": "http://example.com/diaspora/diaspora-client.git",'
        '"web_url": "http://example.com/diaspora/diaspora-client",'
        '"readme_url": "http://example.com/diaspora/diaspora-client/blob/master/README.md",'
        '"tag_list": ["example","disapora client"],"name": "Diaspora Client",'
        '"name_with_namespace": "Diaspora / Diaspora Client","path": "diaspora-client",'
        '"path_with_namespace": "diaspora/diaspora-client","created_at": "2013-09-30T13:46:02Z",'
        '"last_activity_at": "2013-09-30T13:46:02Z","forks_count": 0,'
        '"avatar_url": "http://example.com/uploads/project/avatar/4/uploads/avatar.png",'
        '"star_count": 0}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1", method="get")
def resp_get_project(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1,"description": null, "default_branch": "master", "merge_method": "merge",'
        '"ssh_url_to_repo": "git@example.com:diaspora/diaspora-client.git",'
        '"http_url_to_repo": "http://example.com/diaspora/diaspora-client.git",'
        '"web_url": "http://example.com/diaspora/diaspora-client",'
        '"readme_url": "http://example.com/diaspora/diaspora-client/blob/master/README.md",'
        '"tag_list": ["example","disapora client"],"name": "Diaspora Client",'
        '"name_with_namespace": "Diaspora / Diaspora Client","path": "diaspora-client",'
        '"path_with_namespace": "diaspora/diaspora-client","created_at": "2013-09-30T13:46:02Z",'
        '"last_activity_at": "2013-09-30T13:46:02Z","forks_count": 0,'
        '"avatar_url": "http://example.com/uploads/project/avatar/4/uploads/avatar.png",'
        '"star_count": 0}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/foo-bar%2Fdiaspora-client", method="get")
def resp_get_project_by_name(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1,"description": null, "default_branch": "master", "merge_method": "merge",'
        '"ssh_url_to_repo": "git@example.com:diaspora/diaspora-client.git",'
        '"http_url_to_repo": "http://example.com/diaspora/diaspora-client.git",'
        '"web_url": "http://example.com/diaspora/diaspora-client",'
        '"readme_url": "http://example.com/diaspora/diaspora-client/blob/master/README.md",'
        '"tag_list": ["example","disapora client"],"name": "Diaspora Client",'
        '"name_with_namespace": "Diaspora / Diaspora Client","path": "diaspora-client",'
        '"path_with_namespace": "diaspora/diaspora-client","created_at": "2013-09-30T13:46:02Z",'
        '"last_activity_at": "2013-09-30T13:46:02Z","forks_count": 0,'
        '"avatar_url": "http://example.com/uploads/project/avatar/4/uploads/avatar.png",'
        '"star_count": 0}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path=r"/api/v4/projects/.*missing-project$", method="get")
def resp_get_missing_project(url, request):
    headers = {"content-type": "application/json"}
    content = "{}"
    content = content.encode("utf-8")
    return response(404, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1", method="put")
def resp_update_project(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1,"description": null, "default_branch": "master", "merge_method": "merge",'
        '"ssh_url_to_repo": "git@example.com:diaspora/diaspora-client.git",'
        '"http_url_to_repo": "http://example.com/diaspora/diaspora-client.git",'
        '"web_url": "http://example.com/diaspora/diaspora-client",'
        '"readme_url": "http://example.com/diaspora/diaspora-client/blob/master/README.md",'
        '"tag_list": ["example","disapora client"],"name": "Diaspora Client",'
        '"name_with_namespace": "Diaspora / Diaspora Client","path": "diaspora-client",'
        '"path_with_namespace": "diaspora/diaspora-client","created_at": "2013-09-30T13:46:02Z",'
        '"last_activity_at": "2013-09-30T13:46:02Z","forks_count": 0,'
        '"avatar_url": "http://example.com/uploads/project/avatar/4/uploads/avatar.png",'
        '"star_count": 0}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups/1/projects", method="get")
def resp_find_group_project(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id": 1,"description": null, "default_branch": "master", "merge_method": "merge",'
        '"ssh_url_to_repo": "git@example.com:diaspora/diaspora-client.git",'
        '"http_url_to_repo": "http://example.com/diaspora/diaspora-client.git",'
        '"web_url": "http://example.com/diaspora/diaspora-client",'
        '"readme_url": "http://example.com/diaspora/diaspora-client/blob/master/README.md",'
        '"tag_list": ["example","disapora client"],"name": "Diaspora Client",'
        '"name_with_namespace": "Diaspora / Diaspora Client","path": "diaspora-client",'
        '"path_with_namespace": "diaspora/diaspora-client","created_at": "2013-09-30T13:46:02Z",'
        '"last_activity_at": "2013-09-30T13:46:02Z","forks_count": 0,'
        '"avatar_url": "http://example.com/uploads/project/avatar/4/uploads/avatar.png",'
        '"star_count": 0}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/groups/1/projects/1", method="get")
def resp_get_group_project(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1,"description": null, "default_branch": "master", "merge_method": "merge",'
        '"ssh_url_to_repo": "git@example.com:diaspora/diaspora-client.git",'
        '"http_url_to_repo": "http://example.com/diaspora/diaspora-client.git",'
        '"web_url": "http://example.com/diaspora/diaspora-client",'
        '"readme_url": "http://example.com/diaspora/diaspora-client/blob/master/README.md",'
        '"tag_list": ["example","disapora client"],"name": "Diaspora Client",'
        '"name_with_namespace": "Diaspora / Diaspora Client","path": "diaspora-client",'
        '"path_with_namespace": "diaspora/diaspora-client","created_at": "2013-09-30T13:46:02Z",'
        '"last_activity_at": "2013-09-30T13:46:02Z","forks_count": 0,'
        '"avatar_url": "http://example.com/uploads/project/avatar/4/uploads/avatar.png",'
        '"star_count": 0}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects", method="post")
def resp_create_project(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1,"description": null, "default_branch": "master", "merge_method": "merge",'
        '"ssh_url_to_repo": "git@example.com:diaspora/diaspora-client.git",'
        '"http_url_to_repo": "http://example.com/diaspora/diaspora-client.git",'
        '"web_url": "http://example.com/diaspora/diaspora-client",'
        '"readme_url": "http://example.com/diaspora/diaspora-client/blob/master/README.md",'
        '"tag_list": ["example","disapora client"],"name": "Diaspora Client",'
        '"name_with_namespace": "Diaspora / Diaspora Client","path": "diaspora-client",'
        '"path_with_namespace": "diaspora/diaspora-client","created_at": "2013-09-30T13:46:02Z",'
        '"last_activity_at": "2013-09-30T13:46:02Z","forks_count": 0,'
        '"avatar_url": "http://example.com/uploads/project/avatar/4/uploads/avatar.png",'
        '"star_count": 0}'
    )
    content = content.encode("utf-8")
    return response(201, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/archive", method="post")
def resp_archive_project(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1,"description": null, "default_branch": "master", "merge_method": "merge",'
        '"ssh_url_to_repo": "git@example.com:diaspora/diaspora-client.git",'
        '"http_url_to_repo": "http://example.com/diaspora/diaspora-client.git",'
        '"archived": true,'
        '"web_url": "http://example.com/diaspora/diaspora-client",'
        '"readme_url": "http://example.com/diaspora/diaspora-client/blob/master/README.md",'
        '"tag_list": ["example","disapora client"],"name": "Diaspora Client",'
        '"name_with_namespace": "Diaspora / Diaspora Client","path": "diaspora-client",'
        '"path_with_namespace": "diaspora/diaspora-client","created_at": "2013-09-30T13:46:02Z",'
        '"last_activity_at": "2013-09-30T13:46:02Z","forks_count": 0,'
        '"avatar_url": "http://example.com/uploads/project/avatar/4/uploads/avatar.png",'
        '"star_count": 0}'
    )
    content = content.encode("utf-8")

    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/unarchive", method="post")
def resp_unarchive_project(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1,"description": null, "default_branch": "master", "merge_method": "merge",'
        '"ssh_url_to_repo": "git@example.com:diaspora/diaspora-client.git",'
        '"http_url_to_repo": "http://example.com/diaspora/diaspora-client.git",'
        '"archived": false,'
        '"web_url": "http://example.com/diaspora/diaspora-client",'
        '"readme_url": "http://example.com/diaspora/diaspora-client/blob/master/README.md",'
        '"tag_list": ["example","disapora client"],"name": "Diaspora Client",'
        '"name_with_namespace": "Diaspora / Diaspora Client","path": "diaspora-client",'
        '"path_with_namespace": "diaspora/diaspora-client","created_at": "2013-09-30T13:46:02Z",'
        '"last_activity_at": "2013-09-30T13:46:02Z","forks_count": 0,'
        '"avatar_url": "http://example.com/uploads/project/avatar/4/uploads/avatar.png",'
        '"star_count": 0}'
    )
    content = content.encode("utf-8")

    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1", method="delete")
def resp_delete_project(url, request):
    headers = {"content-type": "application/json"}
    content = "{}"
    content = content.encode("utf-8")

    return response(204, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/protected_branches/master", method="get")
def resp_get_protected_branch(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1, "name": "master", "push_access_levels": [{"access_level": 40, "access_level_description": "Maintainers"}],'
        '"merge_access_levels": [{"access_level": 40, "access_level_description": "Maintainers"}],'
        '"allow_force_push":false, "code_owner_approval_required": false}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/protected_branches/master", method="get")
def resp_get_protected_branch_not_exist(url, request):
    headers = {"content-type": "application/json"}
    content = ""
    content = content.encode("utf-8")
    return response(404, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/protected_branches/master", method="delete")
def resp_delete_protected_branch(url, request):
    headers = {"content-type": "application/json"}
    content = ""
    content = content.encode("utf-8")
    return response(204, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/access_tokens", method="get")
def resp_list_project_access_tokens(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id":689,"name":"test-token","revoked":true,"created_at":"2025-06-02T09:18:01.484Z",'
        '"description":null,"scopes":["read_repository","write_repository"],"user_id":1779,'
        '"last_used_at":null,"active":false,"expires_at":"2025-07-02","access_level":40,'
        '"resource_type":"project","resource_id":1730},'
        '{"id":690,"name":"test-token","revoked":true,"created_at":"2025-06-02T09:36:30.650Z",'
        '"description":null,"scopes":["read_repository","write_repository"],"user_id":1780,'
        '"last_used_at":null,"active":false,"expires_at":"2025-07-02","access_level":40,'
        '"resource_type":"project","resource_id":1730},'
        '{"id":691,"name":"test-token","revoked":false,"created_at":"2025-06-02T09:39:18.252Z",'
        '"description":null,"scopes":["read_repository","write_repository"],"user_id":1781,'
        '"last_used_at":null,"active":false,"expires_at":"2025-07-02","access_level":40,'
        '"resource_type":"project","resource_id":1730},'
        '{"id":695,"name":"test-token-no-revoked","created_at":"2025-06-02T09:39:18.252Z",'
        '"description":null,"scopes":["read_repository","write_repository"],"user_id":1781,'
        '"last_used_at":null,"active":false,"expires_at":"2025-07-02","access_level":40,'
        '"resource_type":"group","resource_id":1730},'
        '{"id":692,"name":"test-token-two","revoked":true,"created_at":"2025-06-02T09:41:18.442Z",'
        '"description":null,"scopes":["read_repository","write_repository"],"user_id":1782,'
        '"last_used_at":null,"active":false,"expires_at":"2025-07-02","access_level":40,'
        '"resource_type":"project","resource_id":1730},'
        '{"id":693,"name":"test-token-three","revoked":true,"created_at":"2025-06-02T09:50:00.976Z"'
        ',"description":null,"scopes":["read_repository","write_repository"],"user_id":1783,'
        '"last_used_at":null,"active":false,"expires_at":"2025-06-04","access_level":40,'
        '"resource_type":"project","resource_id":1730},'
        '{"id":694,"name":"test-token-three","revoked":true,"created_at":"2025-06-02T09:56:45.779Z"'
        ',"description":null,"scopes":["read_repository","write_repository"],"user_id":1784,'
        '"last_used_at":null,"active":false,"expires_at":"2025-06-04","access_level":40,'
        '"resource_type":"project","resource_id":1730}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/access_tokens", method="post")
def resp_create_project_access_tokens(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"user_id" : 1, "scopes" : ["api"], "name" : "token1", "expires_at" : "2021-01-31",'
        '"id" : 1, "active" : false, "created_at" : "2021-01-20T22:11:48.151Z", "revoked" : true,'
        '"access_level": 40, "token": "Der423FErcdv35qEEWc"}'
    )
    content = content.encode("utf-8")
    return response(201, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/access_tokens/[0-9]+", method="delete")
def resp_revoke_project_access_tokens(url, request):
    headers = {"content-type": "application/json"}
    content = ""
    content = content.encode("utf-8")
    return response(204, content, headers, None, 5, request)


"""
PERSONAL ACCESS TOKEN API
"""


@urlmatch(
    scheme="http", netloc="localhost", path=r"/api/v4/personal_access_tokens", method="get", query="user_id=[0-9]+"
)
def resp_list_user_access_tokens(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id":4354,"name":"token-1","revoked":false,"created_at":"2026-12-21T05:35:19.383Z","description":"","scopes":["api"],'
        '"user_id":1,"last_used_at":"2026-12-21T06:02:10.384Z","last_used_ips":[],"active":true,"granular":false,"expires_at":"2027-01-31"},'
        '{"id":4104,"name":"token-2","revoked":false,"created_at":"2026-12-02T11:10:50.019Z","description":"","scopes":["api"],'
        '"user_id":1,"last_used_at":"2026-12-08T05:56:28.372Z","last_used_ips":[],"active":true,"granular":false,"expires_at":"2027-01-31"},'
        '{"id": 4231,"name": "token-3","revoked": true,"created_at": "2026-12-15T06:23:25.378Z","description": null,"scopes": ["api"],'
        '"user_id": 1,"last_used_at": null,"last_used_ips": [],"active": false,"granular": false,"expires_at": "2027-01-31"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/users/1/personal_access_tokens", method="post")
def resp_create_user_access_tokens(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id":4365,"name":"token-4","revoked":false,"created_at":"2026-12-21T07:59:32.392Z","description":"",'
        '"scopes":["api"],"user_id":1,"last_used_at":null,"last_used_ips":[],"active":true,"granular":false,'
        '"expires_at":"2027-01-20","token":"glpat-myrandomtoken.00.randomtoken"}'
    )
    content = content.encode("utf-8")
    return response(201, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/personal_access_tokens/[0-9]+", method="delete")
def resp_revoke_user_access_tokens(url, request):
    headers = {"content-type": "application/json"}
    content = ""
    return response(204, content, headers, None, 5, request)


"""
HOOK API
"""


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/hooks", method="get")
def resp_find_project_hook(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '[{"id": 1,"url": "http://example.com/hook","project_id": 3,'
        '"push_events": true,"push_events_branch_filter": "",'
        '"branch_filter_strategy": "wildcard","issues_events": true,'
        '"confidential_issues_events": true,"merge_requests_events": true,'
        '"tag_push_events": true,"note_events": true,"job_events": true,'
        '"pipeline_events": true,"wiki_page_events": true,"enable_ssl_verification": true,'
        '"created_at": "2012-10-12T17:04:47Z"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/hooks/1", method="get")
def resp_get_project_hook(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1,"url": "http://example.com/hook","project_id": 3,'
        '"push_events": true,"push_events_branch_filter": "",'
        '"branch_filter_strategy": "wildcard","issues_events": true,'
        '"confidential_issues_events": true,"merge_requests_events": true,'
        '"tag_push_events": true,"note_events": true,"job_events": true,'
        '"pipeline_events": true,"wiki_page_events": true,"enable_ssl_verification": true,'
        '"created_at": "2012-10-12T17:04:47Z"}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/hooks", method="post")
def resp_create_project_hook(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"id": 1,"url": "http://example.com/hook","project_id": 3,'
        '"push_events": true,"push_events_branch_filter": "",'
        '"branch_filter_strategy": "wildcard","issues_events": true,'
        '"confidential_issues_events": true,"merge_requests_events": true,'
        '"tag_push_events": true,"note_events": true,"job_events": true,'
        '"pipeline_events": true,"wiki_page_events": true,"enable_ssl_verification": true,'
        '"created_at": "2012-10-12T17:04:47Z"}'
    )
    content = content.encode("utf-8")
    return response(201, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path="/api/v4/projects/1/hooks/1", method="delete")
def resp_delete_project_hook(url, request):
    headers = {"content-type": "application/json"}
    content = "{}"
    content = content.encode("utf-8")
    return response(204, content, headers, None, 5, request)


"""
RUNNER API
"""


@urlmatch(scheme="http", netloc="localhost", path=r"/api/v4/runners/all$", method="get")
def resp_find_runners_all(url, request):
    headers = {
        "content-type": "application/json",
        "X-Page": 1,
        "X-Next-Page": 2,
        "X-Per-Page": 1,
        "X-Total-Pages": 1,
        "X-Total": 2,
    }
    content = (
        '[{"active": true,"description": "test-1-20150125","id": 1,'
        '"is_shared": false,"ip_address": "127.0.0.1","name": null,'
        '"online": true,"status": "online"},{"active": true,'
        '"description": "test-2-20150125","id": 2,"ip_address": "127.0.0.1",'
        '"is_shared": false,"name": null,"online": false,"status": "offline"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path=r"/api/v4/runners$", method="get")
def resp_find_runners_list(url, request):
    headers = {
        "content-type": "application/json",
        "X-Page": 1,
        "X-Next-Page": 2,
        "X-Per-Page": 1,
        "X-Total-Pages": 1,
        "X-Total": 2,
    }
    content = (
        '[{"active": true,"description": "test-1-20201214","id": 1,'
        '"is_shared": false,"ip_address": "127.0.0.1","name": null,'
        '"online": true,"status": "online"},{"active": true,'
        '"description": "test-2-20201214","id": 2,"ip_address": "127.0.0.1",'
        '"is_shared": false,"name": null,"online": false,"status": "offline"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path=r"/api/v4/projects/1/runners$", method="get")
def resp_find_project_runners(url, request):
    headers = {
        "content-type": "application/json",
        "X-Page": 1,
        "X-Next-Page": 2,
        "X-Per-Page": 1,
        "X-Total-Pages": 1,
        "X-Total": 2,
    }
    content = (
        '[{"active": true,"description": "test-1-20220210","id": 1,'
        '"is_shared": false,"ip_address": "127.0.0.1","name": null,'
        '"online": true,"status": "online"},{"active": true,'
        '"description": "test-2-20220210","id": 2,"ip_address": "127.0.0.1",'
        '"is_shared": false,"name": null,"online": false,"status": "offline"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path=r"/api/v4/groups/1/runners$", method="get")
def resp_find_group_runners(url, request):
    headers = {
        "content-type": "application/json",
        "X-Page": 1,
        "X-Next-Page": 2,
        "X-Per-Page": 1,
        "X-Total-Pages": 1,
        "X-Total": 2,
    }
    content = (
        '[{"active": true,"description": "test-3-20220210","id": 1,'
        '"is_shared": false,"ip_address": "127.0.0.1","name": null,'
        '"online": true,"status": "online"},{"active": true,'
        '"description": "test-4-20220210","id": 2,"ip_address": "127.0.0.1",'
        '"is_shared": false,"name": null,"online": false,"status": "offline"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path=r"/api/v4/runners/1$", method="put")
def resp_update_runner(url, request):
    headers = {
        "content-type": "application/json",
        "X-Page": 1,
        "X-Next-Page": 2,
        "X-Per-Page": 1,
        "X-Total-Pages": 1,
        "X-Total": 2,
    }
    content = (
        '[{"active": true,"description": "test-1-20201214","id": 1,'
        '"is_shared": false,"ip_address": "127.0.0.1","name": null,'
        '"online": true,"status": "online"},{"active": true,'
        '"description": "test-2-20201214","id": 2,"ip_address": "127.0.0.1",'
        '"is_shared": false,"name": null,"online": false,"status": "offline"}]'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path=r"/api/v4/runners/1$", method="get")
def resp_get_runner(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"active": true,"description": "test-1-20150125","id": 1,'
        '"is_shared": false,"ip_address": "127.0.0.1","name": null,'
        '"online": true,"status": "online"}'
    )
    content = content.encode("utf-8")
    return response(200, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path=r"/api/v4/runners$", method="post")
def resp_create_runner(url, request):
    headers = {"content-type": "application/json"}
    content = (
        '{"active": true,"description": "test-1-20150125","id": 1,'
        '"is_shared": false,"ip_address": "127.0.0.1","name": null,'
        '"online": true,"status": "online"}'
    )
    content = content.encode("utf-8")
    return response(201, content, headers, None, 5, request)


@urlmatch(scheme="http", netloc="localhost", path=r"/api/v4/runners/1$", method="delete")
def resp_delete_runner(url, request):
    headers = {"content-type": "application/json"}
    content = "{}"
    content = content.encode("utf-8")
    return response(204, content, headers, None, 5, request)
