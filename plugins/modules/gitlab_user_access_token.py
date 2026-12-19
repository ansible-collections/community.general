#!/usr/bin/python

# Copyright (c) 2026, Amirhosein Shaerpour (shaerpourr@gmail.com)
# Copyright (c) 2026, Helia Sahebghadam (helya.sah@gmail.com)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: gitlab_user_access_token
short_description: Manages GitLab user access tokens
version_added: 14.2.0
description:
  - Create, modifiy and revoke user access tokens.
author:
  - Amirhosein Shaerpour (@shaerpour)
  - Helia Sahebghadam (@heliasah)
requirements:
  - python-gitlab >= 8.3.0
extends_documentation_fragment:
  - community.general._auth_basic
  - community.general._gitlab
  - community.general._attributes
notes:
  - Access tokens can not be changed. If a parameter needs to be changed, an acceess token has to be recreated. Whether tokens
    are recreated or not is controlled by the O(recreate) option, which defaults to V(never).
  - Token string is contained in the result only when access token is created or recreated. It can not be fetched afterwards.
  - Token matching is done by comparing O(name) option.
attributes:
  check_mode:
    support: full
  diff_mode:
    support: none

options:
  name:
    description:
      - Access token's name.
    required: true
    type: str
  user:
    description:
      - Token owner's Username.
    required: true
    type: str
  scopes:
    description:
      - Scope of the access token.
    required: true
    type: list
    elements: str
    aliases: ["scope"]
    choices:
      - read_service_ping
      - read_user
      - read_repository
      - read_virtual_registry
      - read_registry
      - read_api
      - self_rotate
      - write_repository
      - write_virtual_registry
      - write_registry
      - api
      - ai_features
      - create_runner
      - manage_runner
      - k8s_proxy
      - admin_mode
      - sudo
  expires_at:
    description:
      - Expiration date of the access token in C(YYYY-MM-DD) format.
      - Make sure to quote this value in YAML to ensure it is kept as a string and not interpreted as a YAML date.
    type: str
    required: true
  recreate:
    description:
      - Whether the access token is recreated if it already exists.
      - When V(never) the token is never recreated.
      - When V(always) the token is always recreated.
      - When V(state_change) the token is recreated if there is a difference between desired state and actual state.
    type: str
    choices: ["never", "always", "state_change"]
    default: never
  state:
    description:
      - When V(present) the access token is created if it does not exist.
      - When V(absent) it will be removed if it exists.
    default: present
    type: str
    choices: ["present", "absent"]
"""

EXAMPLES = r"""
- name: "Creating a user access token"
  community.general.gitlab_user_access_token:
    api_url: https://gitlab.example.com/
    api_token: "somegitlabapitoken"
    name: "user_token"
    user: "testuser"
    expires_at: "2026-12-31"
    scopes:
      - api
      - read_api
      - read_repository
      - write_repository
    state: present

- name: "Revoking a user access token"
  community.general.gitlab_user_access_token:
    api_url: https://gitlab.example.com/
    api_token: "somegitlabapitoken"
    name: "user_token"
    user: "testuser"
    expires_at: "2026-12-31"
    scopes:
      - api
      - read_api
      - read_repository
      - write_repository
    state: absent

- name: "Change (recreate) existing token if its actual state is different than desired state"
  community.general.gitlab_user_access_token:
    api_url: https://gitlab.example.com/
    api_token: "somegitlabapitoken"
    name: "user_token"
    user: "testuser"
    expires_at: "2026-12-31"
    scopes:
      - api
      - read_api
      - read_repository
      - write_repository
    recreate: state_change
    state: present
"""

RETURN = r"""
access_token:
  description:
    - API object.
  returned: success and O(state=present)
  type: dict
"""

from datetime import datetime

from ansible.module_utils.api import basic_auth_argument_spec
from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.common.parameters import remove_values

from ansible_collections.community.general.plugins.module_utils._gitlab import (
    auth_argument_spec,
    gitlab,
    gitlab_authentication,
)


class GitLabUserAccessToken:
    def __init__(self, module, gitlab_instance):
        self._module = module
        self._gitlab = gitlab_instance
        self.access_token_object = None

    def create_access_token(self, user, arguments):
        changed = False
        if self._module.check_mode:
            return True
        try:
            u = self._gitlab.users.list(search=user)[0]
            self.access_token_object = u.personal_access_tokens.create(arguments)
            changed = True
        except gitlab.exceptions.GitlabCreateError as e:
            self._module.fail_json(msg=f"Failed to create access token: {e}")

        return changed

    def _get_user_by_name(self, user):
        result = self._gitlab.users.list(search=user)
        if not result:
            self._module.fail_json(msg=f"User [{user}] does not exist")
        return result[0].id

    def find_access_token(self, gitlab, user, name):
        user_id = self._get_user_by_name(user)
        access_tokens = [
            token
            for token in self._gitlab.personal_access_tokens.list(user_id=user_id, get_all=True)
            if not getattr(token, "revoked", False)
        ]
        for access_token in access_tokens:
            if access_token.name == name:
                self.access_token_object = access_token
                return True
        return False

    def access_tokens_equal(self):
        if self.access_token_object.name != self._module.params["name"]:
            return False
        if self.access_token_object.scopes != self._module.params["scopes"]:
            return False
        return self.access_token_object.expires_at == self._module.params["expires_at"]


def main():
    argument_spec = basic_auth_argument_spec()
    argument_spec.update(auth_argument_spec())
    argument_spec.update(
        dict(
            state=dict(type="str", default="present", choices=["absent", "present"]),
            name=dict(type="str", required=True),
            user=dict(type="str", required=True),
            scopes=dict(
                type="list",
                required=True,
                aliases=["scope"],
                elements="str",
                choices=[
                    "read_service_ping",
                    "read_user",
                    "read_repository",
                    "read_virtual_registry",
                    "read_registry",
                    "read_api",
                    "self_rotate",
                    "write_repository",
                    "write_virtual_registry",
                    "write_registry",
                    "api",
                    "ai_features",
                    "create_runner",
                    "manage_runner",
                    "k8s_proxy",
                    "admin_mode",
                    "sudo",
                ],
            ),
            expires_at=dict(type="str", required=True),
            recreate=dict(type="str", default="never", choices=["never", "always", "state_change"]),
        )
    )

    module = AnsibleModule(
        argument_spec=argument_spec,
        mutually_exclusive=[
            ["api_username", "api_token"],
            ["api_username", "api_oauth_token"],
            ["api_username", "api_job_token"],
            ["api_token", "api_oauth_token"],
            ["api_token", "api_job_token"],
        ],
        required_together=[["api_username", "api_password"]],
        required_one_of=[["api_username", "api_token", "api_oauth_token", "api_job_token"]],
        supports_check_mode=True,
    )

    state = module.params["state"]
    name = module.params["name"]
    user = module.params["user"]
    scopes = module.params["scopes"]
    expires_at = module.params["expires_at"]
    recreate = module.params["recreate"]

    try:
        datetime.strptime(expires_at, "%Y-%m-%d")
    except ValueError:
        module.fail_json(msg="Argument expires_at is not in required format YYYY-MM-DD")

    gitlab_instance = gitlab_authentication(module)

    gitlab_access_token = GitLabUserAccessToken(module, gitlab_instance)

    gitlab_access_token_exists = False
    gitlab_access_token.find_access_token(gitlab_instance, user, name)
    if gitlab_access_token.access_token_object is not None:
        gitlab_access_token_exists = True

    if state == "absent":
        if gitlab_access_token_exists:
            gitlab_access_token.access_token_object.delete()
            module.exit_json(changed=True, msg=f"Successfully deleted access token {name}")
        else:
            module.exit_json(changed=False, msg="Access token does not exists")
    if state == "present":
        if module.check_mode:
            module.exit_json(changed=True, msg="Successfully created access token", access_token={})
        if gitlab_access_token_exists:
            if (recreate == "always") or (not gitlab_access_token.access_tokens_equal() and recreate == "state_change"):
                gitlab_access_token.access_token_object.delete()
            else:
                module.exit_json(
                    changed=False,
                    msg="Access token already exists",
                    access_token=gitlab_access_token.access_token_object._attrs,
                )
        gitlab_access_token.create_access_token(user, {"name": name, "scopes": scopes, "expires_at": expires_at})
        result = gitlab_access_token.access_token_object._attrs
        if module.no_log:
            result = remove_values(
                gitlab_access_token.access_token_object._attrs, {gitlab_access_token.access_token_object.token}
            )
        module.exit_json(changed=True, msg="Successfully created access token", access_token=result)


if __name__ == "__main__":
    main()
