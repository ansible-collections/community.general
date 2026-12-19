#!/usr/bin/python
# Copyright (c) 2017, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: ipa_sysaccount
author: Christer Warén (@cwchristerw)
short_description: Manage FreeIPA system accounts
description:
  - Add, modify and delete system account within IPA server.
attributes:
  check_mode:
    support: partial
    details: Module is not idempotent when using O(update_password=always), which is the default behavior.
  diff_mode:
    support: none
options:
  description:
    description: A description for the sysaccount
    type: str
  enable_on_present:
    description:
      - When O(state=present), enable the sysaccount if it is disabled.
      - If V(false), O(state=present) does not change whether an existing sysaccount is enabled or disabled.
    type: bool
    default: true
  password:
    description:
      - Password for a sysaccount.
      - It is not set for an existing sysaccount unless O(update_password=always), which is the default.
      - Required when creating new sysaccount
    type: str
  privileged:
    description: Allow password updates without reset.
    type: bool
    default: false
  state:
    description: State to ensure.
    default: "present"
    choices:
      absent: The sysaccount does not exist.
      disabled: The sysaccount exists and is disabled.
      enabled: The sysaccount exists and is enabled.
      present:
        - The sysaccount exists.
        - Whether an existing disabled sysaccount is enabled depends on O(enable_on_present).
    type: str
  uid:
    description: UID of the sysaccount.
    required: true
    aliases: ["name"]
    type: str
  update_password:
    description:
      - Set password for a sysaccount.
      - Module is not idempotent when using O(update_password=always), which is the default behavior.
    type: str
    default: 'always'
    choices: [always, on_create]
extends_documentation_fragment:
  - community.general._ipa.documentation
  - community.general._ipa.connection_notes
  - community.general._attributes
"""

EXAMPLES = r"""
- name: Ensure keycloak is present
  community.general.ipa_sysaccount:
    name: keycloak
    state: present
    description: Keycloak
    ipa_host: ipa.example.com
    ipa_user: admin
    ipa_pass: topsecret

- name: Ensure keycloak is absent
  community.general.ipa_sysaccount:
    name: keycloak
    state: absent
    ipa_host: ipa.example.com
    ipa_user: admin
    ipa_pass: topsecret

- name: Ensure keycloak is present but don't reset password if already exists
  community.general.ipa_sysaccount:
    name: keycloak
    state: present
    password: zounds
    update_password: on_create
    ipa_host: ipa.example.com
    ipa_user: admin
    ipa_pass: topsecret
"""

RETURN = r"""
sysaccount:
  description: Sysaccount as returned by IPA API.
  returned: always
  type: dict
"""

import traceback

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.community.general.plugins.module_utils._ipa import IPAClient, ipa_argument_spec


class SysAccountIPAClient(IPAClient):
    def sysaccount_find(self, name):
        return self._post_json(method="sysaccount_find", name=None, item={"all": True, "uid": name})

    def sysaccount_add(self, name, item):
        return self._post_json(method="sysaccount_add", name=name, item=item)

    def sysaccount_mod(self, name, item):
        return self._post_json(method="sysaccount_mod", name=name, item=item)

    def sysaccount_del(self, name):
        return self._post_json(method="sysaccount_del", name=name)

    def sysaccount_disable(self, name):
        return self._post_json(method="sysaccount_disable", name=name)

    def sysaccount_enable(self, name):
        return self._post_json(method="sysaccount_enable", name=name)


def get_user_dict(
    description=None,
    userpassword=None,
    nsaccountlock=None,
    privileged=None,
):
    user = {}
    if description is not None:
        user["description"] = description
    if nsaccountlock is not None:
        user["nsaccountlock"] = nsaccountlock
    if privileged is not None:
        user["privileged"] = privileged
    if userpassword is not None:
        user["userpassword"] = userpassword

    return user


def get_user_diff(client, ipa_sysaccount, module_sysaccount):
    """
        Return the keys of each dict whereas values are different. Unfortunately the IPA
        API returns everything as a list even if only a single value is possible.
        Therefore some more complexity is needed.
        The method will check if the value type of module_sysaccount.attr is not a list and
        create a list with that element if the same attribute in ipa_sysaccount is list. In this way I hope that the method
        must not be changed if the returned API dict is changed.
    :param ipa_sysaccount:
    :param module_sysaccount:
    :return:
    """
    result = client.get_diff(ipa_data=ipa_sysaccount, module_data=module_sysaccount)
    return result


def ensure(module, client):
    state = module.params["state"]
    name = module.params["uid"]
    nsaccountlock = None
    if state in ["enabled", "disabled"] or module.params["enable_on_present"]:
        nsaccountlock = state == "disabled"

    module_sysaccount = get_user_dict(
        description=module.params["description"],
        nsaccountlock=nsaccountlock,
        privileged=module.params["privileged"],
        userpassword=module.params["password"],
    )

    update_password = module.params["update_password"]
    ipa_sysaccount = client.sysaccount_find(name=name)

    changed = False
    if state in ["present", "enabled", "disabled"]:
        if not ipa_sysaccount:
            changed = True
            if not module.check_mode:
                item = module_sysaccount
                ipa_sysaccount = client.sysaccount_add(name=name, item=item)
        else:
            if update_password == "on_create":
                module_sysaccount.pop("userpassword", None)
            diff = get_user_diff(client, ipa_sysaccount, module_sysaccount)
            if len(diff) > 0:
                changed = True
                if not module.check_mode:
                    data = {}
                    for key in diff:
                        data[key] = module_sysaccount[key]
                    ipa_sysaccount = client.sysaccount_mod(name=name, item=data)
    else:
        if ipa_sysaccount:
            changed = True
            if not module.check_mode:
                client.sysaccount_del(name)

    return changed, ipa_sysaccount


def main():
    argument_spec = ipa_argument_spec()
    argument_spec.update(
        enable_on_present=dict(type="bool", default=True),
        description=dict(type="str"),
        password=dict(type="str", no_log=True),
        uid=dict(type="str", required=True, aliases=["name"]),
        privileged=dict(type="bool", default=False),
        state=dict(type="str", default="present", choices=["present", "absent", "enabled", "disabled"]),
        update_password=dict(type="str", default="always", choices=["always", "on_create"], no_log=False),
    )

    module = AnsibleModule(argument_spec=argument_spec, supports_check_mode=True)

    client = SysAccountIPAClient(
        module=module,
        host=module.params["ipa_host"],
        port=module.params["ipa_port"],
        protocol=module.params["ipa_prot"],
    )

    try:
        client.login(username=module.params["ipa_user"], password=module.params["ipa_pass"])
        changed, sysaccount = ensure(module, client)
        module.exit_json(changed=changed, sysaccount=sysaccount)
    except Exception as e:
        module.fail_json(msg=f"{e}", exception=traceback.format_exc())


if __name__ == "__main__":
    main()
