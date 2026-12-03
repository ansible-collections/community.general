#!/usr/bin/python
#
# Scaleway SSH keys management module
#
# Copyright (C) 2018 Online SAS.
# https://www.scaleway.com
#
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: scaleway_sshkey
short_description: Scaleway SSH keys management module
author: Remy Leone (@remyleone)
description:
  - This module manages SSH keys on Scaleway account (U(https://developer.scaleway.com)).
  - The SSH keys are managed per project, through the Scaleway IAM API.
    Earlier versions of this module used a legacy Scaleway API that is no longer available.
extends_documentation_fragment:
  - community.general._scaleway
  - community.general._attributes
  - community.general._scaleway.actiongroup_scaleway

attributes:
  check_mode:
    support: full
  diff_mode:
    support: none
  action_group:
    version_added: 11.3.0

options:
  state:
    type: str
    description:
      - Indicate desired state of the SSH key.
    default: present
    choices:
      - present
      - absent
  ssh_pub_key:
    type: str
    description:
      - The public SSH key as a string to add.
      - Keys are compared by their type and their base64-encoded data, the comment of the key is not compared.
      - When the key is created, its comment is used as the name of the key in Scaleway.
        If the key has no comment, the name V(ansible) is used.
    required: true
  project_id:
    type: str
    description:
      - ID of the Scaleway project the SSH key belongs to.
      - If not set, the value of the E(SCW_DEFAULT_PROJECT_ID) environment variable is used.
      - Required when O(state=present).
      - When O(state=absent) and no project is set, the key is removed from all the projects that the API token can access.
    version_added: 14.2.0
  api_url:
    type: str
    description:
      - Scaleway API URL.
    default: 'https://api.scaleway.com'
    aliases: ['base_url']
"""

EXAMPLES = r"""
- name: "Add SSH key"
  community.general.scaleway_sshkey:
    ssh_pub_key: "ssh-rsa AAAA..."
    project_id: "951df375-e094-4d26-97c1-ba548eeb9c42"
    state: "present"

- name: "Delete SSH key"
  community.general.scaleway_sshkey:
    ssh_pub_key: "ssh-rsa AAAA..."
    state: "absent"

- name: "Add SSH key with explicit token"
  community.general.scaleway_sshkey:
    ssh_pub_key: "ssh-rsa AAAA..."
    project_id: "951df375-e094-4d26-97c1-ba548eeb9c42"
    state: "present"
    oauth_token: "6ecd2c9b-6f4f-44d4-a187-61a92078d08c"
"""

RETURN = r"""
data:
  description: This is only present when O(state=present).
  returned: when O(state=present)
  type: dict
  sample:
    {
      "ssh_public_keys": [
        {
          "key": "ssh-rsa AAAA...."
        }
      ]
    }
"""

from ansible.module_utils.basic import AnsibleModule, env_fallback

from ansible_collections.community.general.plugins.module_utils._scaleway import Scaleway, scaleway_argument_spec

API_PATH = "iam/v1alpha1/ssh-keys"


def key_identity(public_key):
    return public_key.split()[:2]


def key_name(public_key):
    fields = public_key.split(maxsplit=2)
    return fields[2] if len(fields) > 2 else "ansible"


def sshkeys_data(ssh_keys):
    return {"ssh_public_keys": [{"key": ssh_key["public_key"]} for ssh_key in ssh_keys]}


def core(module):
    ssh_pub_key = module.params["ssh_pub_key"]
    state = module.params["state"]
    project_id = module.params["project_id"]
    account_api = Scaleway(module)
    account_api.api_path = API_PATH

    filters = {"project_id": project_id} if project_id else {}
    present_sshkeys = account_api.fetch_all_resources("ssh_keys", **filters)
    matching_sshkeys = [
        ssh_key for ssh_key in present_sshkeys if key_identity(ssh_key["public_key"]) == key_identity(ssh_pub_key)
    ]

    if state in ("present",):
        if matching_sshkeys:
            module.exit_json(changed=False)

        # If key not found create it!
        if module.check_mode:
            module.exit_json(changed=True)

        payload = {"public_key": ssh_pub_key, "name": key_name(ssh_pub_key), "project_id": project_id}

        response = account_api.post(API_PATH, data=payload)

        if response.ok:
            module.exit_json(changed=True, data=sshkeys_data(present_sshkeys + [response.json]))

        module.fail_json(msg=f"Error creating ssh key [{response.status_code}: {response.json}]")

    elif state in ("absent",):
        if not matching_sshkeys:
            module.exit_json(changed=False)

        if module.check_mode:
            module.exit_json(changed=True)

        for ssh_key in matching_sshkeys:
            response = account_api.delete(f"{API_PATH}/{ssh_key['id']}")

            if not response.ok:
                module.fail_json(msg=f"Error deleting ssh key [{response.status_code}: {response.json}]")

        remaining_sshkeys = [ssh_key for ssh_key in present_sshkeys if ssh_key not in matching_sshkeys]
        module.exit_json(changed=True, data=sshkeys_data(remaining_sshkeys))


def main():
    argument_spec = scaleway_argument_spec()
    argument_spec.update(
        dict(
            state=dict(default="present", choices=["absent", "present"]),
            ssh_pub_key=dict(required=True),
            project_id=dict(type="str", fallback=(env_fallback, ["SCW_DEFAULT_PROJECT_ID"])),
            api_url=dict(
                fallback=(env_fallback, ["SCW_API_URL"]), default="https://api.scaleway.com", aliases=["base_url"]
            ),
        )
    )
    module = AnsibleModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
        required_if=[("state", "present", ["project_id"])],
    )

    core(module)


if __name__ == "__main__":
    main()
