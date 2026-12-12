#!/usr/bin/python

# Copyright (c) 2026, Amirhosein Shaerpour (shaerpourr@gmail.com)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: gitlab_instance_service_account
short_description: Create or update GitLab instance service accounts
version_added: 14.2.0
description:
  - Create, update and delete an instance service account on GitLab Self-Managed or GitLab Dedicated.
  - The module uses O(username) or O(email) to match an existing account and can update its O(name) and O(email).
  - If O(username) and O(email) match different accounts, the task fails before making any changes.
author:
  - Amirhosein Shaerpour (@shaerpour)
requirements:
  - python-gitlab >= 8.3.0
  - Administrator access to the GitLab instance.
  - GitLab 17.9 or later supports setting a custom email address at creation. Updating instance service accounts requires GitLab 18.2 or later.
extends_documentation_fragment:
  - community.general._auth_basic
  - community.general._gitlab
  - community.general._attributes

attributes:
  check_mode:
    support: full
  diff_mode:
    support: none

notes:
  - The GitLab creation API makes O(name), O(username), and O(email) optional.

options:
  name:
    description:
      - Display name of the service account.
    type: str
  username:
    description:
      - Username of the service account.
      - When creating an account with a custom username, use a username that is available on the instance.
    type: str
  email:
    description:
      - Email address of the service account. A custom email for a new account must be unused.
      - When omitted or empty, GitLab generates an address for a new account and the module keeps the address of an existing account.
      - GitLab can require confirmation of a custom email address. Until confirmation, a repeat update may still report C(changed=true).
    type: str
  state:
    description:
      - Create/update or delete service account.
    default: present
    type: str
    choices: ["present", "absent"]
"""

EXAMPLES = r"""
- name: "Create GitLab Service Account"
  community.general.gitlab_instance_service_account:
    api_url: https://gitlab.example.com/
    api_token: "{{ access_token }}"
    name: SA Name
    username: myserviceaccountname
    email: sa@example.com
    state: present

- name: "Update SA email"
  community.general.gitlab_instance_service_account:
    api_url: https://gitlab.example.com/
    api_token: "{{ access_token }}"
    name: SA Name
    username: myserviceaccountname
    email: sa-test@example.com
    state: present

- name: "Update SA name"
  community.general.gitlab_instance_service_account:
    api_url: https://gitlab.example.com/
    api_token: "{{ access_token }}"
    name: SA Name 2
    username: myserviceaccountname
    email: sa-test@example.com

- name: "Remove service account"
  community.general.gitlab_instance_service_account:
    api_url: https://gitlab.example.com/
    api_token: "{{ access_token }}"
    name: SA Name 2
    username: myserviceaccountname
    email: sa-test@example.com
    state: absent
"""

RETURN = r"""
result:
  description:
    - String representation of the GitLab response or a message describing the outcome.
  returned: success outside check mode
  type: str
"""


from ansible.module_utils.api import basic_auth_argument_spec
from ansible.module_utils.basic import AnsibleModule

from ansible_collections.community.general.plugins.module_utils._gitlab import (
    auth_argument_spec,
    gitlab,
    gitlab_authentication,
)


class GitLabServiceAccount:
    def __init__(self, module, gitlab_instance):
        self._module = module
        self._gitlab = gitlab_instance
        self.service_account_list = self._gitlab.service_accounts.list(iterator=True)

    def create_or_update_service_account(self, service_account):
        sa, exist = self.service_account_exists(service_account)
        email = service_account["email"]
        name_changed = exist and sa.name != service_account["name"]
        email_changed = exist and bool(email) and sa.email != email

        if self._module.check_mode:
            self._module.exit_json(changed=not exist or name_changed or email_changed)

        if not exist:
            data = dict(service_account)
            if not email:
                del data["email"]
            result = self._gitlab.service_accounts.create(data)
            self._module.exit_json(changed=True, result=f"{result.asdict()}")

        if not (name_changed or email_changed):
            self._module.exit_json(changed=False, result="Already up to date")

        if name_changed:
            sa.name = service_account["name"]
        if email_changed:
            sa.email = email
        result = sa.save()
        message = result
        if "unconfirmed_email" in result:
            message = f"{result['unconfirmed_email']} should be confirmed"
        self._module.exit_json(changed=True, result=f"{message}")

    def delete_service_account(self, service_account_username):
        service_account_id = self.get_service_account_id(service_account_username)
        if not self._module.check_mode:
            try:
                self._gitlab.users.delete(service_account_id)
                self._module.exit_json(changed=True, result=f"Successfully deleted username {service_account_username}")
            except gitlab.exceptoins.GitlabDeleteError:
                self._module.exit_json(
                    changed=False, result=f"Username {service_account_username} does not exist or already deleted"
                )

    def get_service_account_id(self, service_account_username):
        for sa in self.service_account_list:
            if sa.username == service_account_username:
                return sa.id

    def service_account_exists(self, service_account):
        username = service_account["username"]
        email = service_account["email"]
        if not (username or email):
            return None, False

        matched_account = None
        for sa in self.service_account_list:
            username_matches = bool(username) and sa.username == username
            email_matches = bool(email) and sa.email == email
            if not (username_matches or email_matches):
                continue
            if matched_account is not None and matched_account.id != sa.id:
                self._module.fail_json(msg="The provided username and email match different instance service accounts")
            if (username_matches and email_matches) or not (username and email):
                return sa, True
            matched_account = sa
        return matched_account, matched_account is not None


def main():
    argument_spec = basic_auth_argument_spec()
    argument_spec.update(auth_argument_spec())
    argument_spec.update(
        dict(
            name=dict(type="str"),
            username=dict(type="str"),
            email=dict(type="str"),
            state=dict(type="str", default="present", choices=["present", "absent"]),
        )
    )

    module = AnsibleModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
    )

    gitlab_instance = gitlab_authentication(module)

    instance_service_account_name = module.params["name"]
    instance_service_account_username = module.params["username"].lower()
    instance_service_account_email = module.params["email"]
    state = module.params["state"]

    gitlab_instance_service_account = GitLabServiceAccount(module, gitlab_instance)

    if state == "present":
        gitlab_instance_service_account.create_or_update_service_account(
            {
                "name": instance_service_account_name,
                "email": instance_service_account_email,
                "username": instance_service_account_username,
            }
        )
    if state == "absent":
        gitlab_instance_service_account.delete_service_account(instance_service_account_username)


if __name__ == "__main__":
    main()
