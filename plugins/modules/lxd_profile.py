#!/usr/bin/python

# Copyright (c) 2016, Hiroaki Nakamura <hnakamur@gmail.com>
# Copyright (c) 2020, Frank Dornheim <dornheim@posteo.de>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: lxd_profile
short_description: Manage LXD profiles
description:
  - Management of LXD profiles.
author: "Hiroaki Nakamura (@hnakamur)"
extends_documentation_fragment:
  - community.general._lxd
  - community.general._attributes
attributes:
  check_mode:
    support: full
  diff_mode:
    support: full
options:
  name:
    description:
      - Name of a profile.
    required: true
    type: str
  project:
    description:
      - Project of a profile. See U(https://documentation.ubuntu.com/lxd/en/latest/projects/).
    type: str
    version_added: 4.8.0
  description:
    description:
      - Description of the profile.
    type: str
  config:
    description:
      - 'The config for the instance (for example V({"limits.memory": "4GB"})).'
      - See U(https://documentation.ubuntu.com/lxd/en/latest/api/#/profiles/profile_get).
      - If the profile already exists and its C(config) value in metadata obtained from GET /1.0/profiles/<name>
        U(https://documentation.ubuntu.com/lxd/en/latest/api/#/profiles/profile_get)
        are different, then this module tries to apply the configurations U(https://documentation.ubuntu.com/lxd/en/latest/api/#/profiles/profile_put).
      - Not all config values are supported to apply the existing profile. Maybe you need to delete and recreate a profile.
    type: dict
  devices:
    description:
      - 'The devices for the profile (for example V({"rootfs": {"path": "/dev/kvm", "type": "unix-char"})).'
      - See U(https://documentation.ubuntu.com/lxd/en/latest/api/#/profiles/profile_get).
    type: dict
  new_name:
    description:
      - A new name of a profile.
      - If this parameter is specified a profile is renamed to this name.
      - See U(https://documentation.ubuntu.com/lxd/en/latest/api/#/profiles/profile_post).
    type: str
  merge_profile:
    description:
      - When V(true), recursively merge O(config) and O(devices) with the existing profile and preserve omitted fields.
      - By default, if any supplied profile field differs, the module replaces the profile configuration.
        Omitted O(config), O(devices), and O(description) fields are cleared on replacement. Renaming alone preserves them.
    default: false
    type: bool
    version_added: 2.1.0
  state:
    choices:
      - present
      - absent
    description:
      - Define the state of a profile.
    default: present
    type: str
  url:
    description:
      - The unix domain socket path or the https URL for the LXD server.
    default: unix:/var/lib/lxd/unix.socket
    type: str
  snap_url:
    description:
      - The unix domain socket path when LXD is installed by snap package manager.
    default: unix:/var/snap/lxd/common/lxd/unix.socket
    type: str
  client_key:
    description:
      - The client certificate key file path.
      - If not specified, it defaults to C($HOME/.config/lxc/client.key).
    aliases: [key_file]
    type: path
  client_cert:
    description:
      - The client certificate file path.
      - If not specified, it defaults to C($HOME/.config/lxc/client.crt).
    aliases: [cert_file]
    type: path
  ca_path:
    version_added: 14.2.0
  server_check_hostname:
    version_added: 14.2.0
  trust_password:
    description:
      - The client trusted password.
      - 'You need to set this password on the LXD server before running this module using the following command: C(lxc config
        set core.trust_password <some random password>). See U(https://www.stgraber.org/2016/04/18/lxd-api-direct-interaction/).'
      - Outside check mode, the module registers the client certificate before other requests when O(trust_password) is set.
      - Check mode only reads the profile. For HTTPS, the server must already trust the client certificate.
    type: str
notes:
  - Diff mode shows the profile name, description, configuration, and devices before and after the planned actions.
    An absent profile is represented by an empty dictionary. Set C(diff=false) on the task if the profile contains sensitive values.
"""

EXAMPLES = r"""
# An example for creating a profile
- hosts: localhost
  connection: local
  tasks:
    - name: Create a profile
      community.general.lxd_profile:
        name: macvlan
        state: present
        config: {}
        description: my macvlan profile
        devices:
          eth0:
            nictype: macvlan
            parent: br0
            type: nic

# An example for creating a profile in project mytestproject
- hosts: localhost
  connection: local
  tasks:
    - name: Create a profile
      community.general.lxd_profile:
        name: testprofile
        project: mytestproject
        state: present
        config: {}
        description: test profile in project mytestproject
        devices: {}

# An example for creating a profile via http connection
- hosts: localhost
  connection: local
  tasks:
    - name: Create macvlan profile
      community.general.lxd_profile:
        url: https://127.0.0.1:8443
        # These client_cert and client_key values are equal to the default values.
        # client_cert: "{{ lookup('env', 'HOME') }}/.config/lxc/client.crt"
        # client_key: "{{ lookup('env', 'HOME') }}/.config/lxc/client.key"
        trust_password: mypassword
        name: macvlan
        state: present
        config: {}
        description: my macvlan profile
        devices:
          eth0:
            nictype: macvlan
            parent: br0
            type: nic

# An example for modify/merge a profile
- hosts: localhost
  connection: local
  tasks:
    - name: Merge a profile
      community.general.lxd_profile:
        merge_profile: true
        name: macvlan
        state: present
        config: {}
        description: my macvlan profile
        devices:
          eth0:
            nictype: macvlan
            parent: br0
            type: nic

# An example for deleting a profile
- hosts: localhost
  connection: local
  tasks:
    - name: Delete a profile
      community.general.lxd_profile:
        name: macvlan
        state: absent

# An example for renaming a profile
- hosts: localhost
  connection: local
  tasks:
    - name: Rename a profile
      community.general.lxd_profile:
        name: macvlan
        new_name: macvlan2
        state: present
"""

RETURN = r"""
old_state:
  description: The old state of the profile.
  returned: success
  type: str
  sample: "absent"
logs:
  description: The logs of requests and responses.
  returned: when ansible-playbook is invoked with -vvvv.
  type: list
  sample: "(too long to be placed here)"
actions:
  description: List of actions performed for the profile or planned in check mode.
  returned: success
  type: list
  sample: ["create"]
"""

import os
from urllib.parse import urlencode

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.common.dict_transformations import dict_merge

from ansible_collections.community.general.plugins.module_utils._lxd import LXDClient, LXDClientException

# ANSIBLE_LXD_DEFAULT_URL is a default value of the lxd endpoint
ANSIBLE_LXD_DEFAULT_URL = "unix:/var/lib/lxd/unix.socket"

# PROFILE_STATES is a list for states supported
PROFILES_STATES = ["present", "absent"]

# CONFIG_PARAMS is a list of config attribute names.
CONFIG_PARAMS = ["config", "description", "devices"]


class LXDProfileManagement:
    def __init__(self, module):
        """Management of LXC profiles via Ansible.

        :param module: Processed Ansible Module.
        :type module: ``object``
        """
        self.module = module
        self.name = self.module.params["name"]
        self.project = self.module.params["project"]
        self._build_config()
        self.state = self.module.params["state"]
        self.new_name = self.module.params["new_name"]

        self.key_file = self.module.params["client_key"]
        if self.key_file is None:
            self.key_file = f"{os.environ['HOME']}/.config/lxc/client.key"
        self.cert_file = self.module.params["client_cert"]
        if self.cert_file is None:
            self.cert_file = f"{os.environ['HOME']}/.config/lxc/client.crt"
        self.debug = self.module._verbosity >= 4

        try:
            if self.module.params["url"] != ANSIBLE_LXD_DEFAULT_URL:
                self.url = self.module.params["url"]
            elif os.path.exists(self.module.params["snap_url"].replace("unix:", "")):
                self.url = self.module.params["snap_url"]
            else:
                self.url = self.module.params["url"]
        except Exception as e:
            self.module.fail_json(msg=e.msg)

        try:
            self.client = LXDClient(
                self.url,
                key_file=self.key_file,
                cert_file=self.cert_file,
                debug=self.debug,
                server_cert_file=self.module.params["ca_path"],
                server_check_hostname=self.module.params["server_check_hostname"],
            )
        except LXDClientException as e:
            self.module.fail_json(msg=e.msg)
        self.trust_password = self.module.params["trust_password"]
        self.actions = []

    def _build_config(self):
        self.config = {}
        for attr in CONFIG_PARAMS:
            param_val = self.module.params[attr]
            if param_val is not None:
                self.config[attr] = param_val

    def profile_url(self, collection=False):
        url = "/1.0/profiles" if collection else f"/1.0/profiles/{self.name}"
        if self.project:
            url = f"{url}?{urlencode(dict(project=self.project))}"
        return url

    @staticmethod
    def profile_fields(profile):
        return {
            "config": profile.get("config") or {},
            "description": profile.get("description") or "",
            "devices": profile.get("devices") or {},
        }

    def _update_profile(self):
        if self.state == "present":
            if self.old_state == "absent":
                if self.new_name is None:
                    self._create_profile()
                else:
                    self.module.fail_json(
                        msg="new_name must not be set when the profile does not exist and the state is present",
                        changed=False,
                    )
            else:
                if self.new_name is not None and self.new_name != self.name:
                    self._rename_profile()
                self.apply_profile_configs()
        elif self.state == "absent":
            if self.old_state == "present":
                if self.new_name is None:
                    self._delete_profile()
                else:
                    self.module.fail_json(
                        msg="new_name must not be set when the profile exists and the specified state is absent",
                        changed=False,
                    )

    def _create_profile(self):
        if not self.module.check_mode:
            self.client.do("POST", self.profile_url(collection=True), dict(self.config, name=self.name))
        self.after = dict(self.profile_fields(self.config), name=self.name)
        self.actions.append("create")

    def _rename_profile(self):
        if not self.module.check_mode:
            self.client.do("POST", self.profile_url(), {"name": self.new_name})
        self.actions.append("rename")
        self.name = self.new_name
        self.after["name"] = self.name

    def apply_profile_configs(self):
        current = self.profile_fields(self.before)
        if self.module.params["merge_profile"]:
            desired = dict_merge(current, self.config)
            if desired == current:
                return
        else:
            if all(current[key] == value for key, value in self.config.items()):
                return
            desired = self.profile_fields(self.config)

        if not self.module.check_mode:
            self.client.do("PUT", self.profile_url(), desired)
        self.after.update(desired)
        self.actions.append("apply_profile_configs")

    def _delete_profile(self):
        if not self.module.check_mode:
            self.client.do("DELETE", self.profile_url())
        self.after = {}
        self.actions.append("delete")

    def run(self):
        """Run the main method."""

        try:
            if self.trust_password is not None and not self.module.check_mode:
                self.client.authenticate(self.trust_password)

            response = self.client.do("GET", self.profile_url(), ok_error_codes=[404])
            self.old_state = "absent" if response["type"] == "error" else "present"
            self.before = {}
            if self.old_state == "present":
                self.before = dict(self.profile_fields(response["metadata"]), name=self.name)
            self.after = self.before.copy()
            self._update_profile()

            state_changed = len(self.actions) > 0
            result_json = {"changed": state_changed, "old_state": self.old_state, "actions": self.actions}
            if self.module._diff:
                result_json["diff"] = {"before": self.before, "after": self.after}
            if self.client.debug:
                result_json["logs"] = self.client.logs
            self.module.exit_json(**result_json)
        except LXDClientException as e:
            state_changed = len(self.actions) > 0
            fail_params = {"msg": e.msg, "changed": state_changed, "actions": self.actions}
            if self.client.debug:
                fail_params["logs"] = e.kwargs.get("logs", self.client.logs)
            self.module.fail_json(**fail_params)


def main():
    """Ansible Main module."""

    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type="str", required=True),
            project=dict(
                type="str",
            ),
            new_name=dict(
                type="str",
            ),
            config=dict(
                type="dict",
            ),
            description=dict(
                type="str",
            ),
            devices=dict(
                type="dict",
            ),
            merge_profile=dict(type="bool", default=False),
            state=dict(choices=PROFILES_STATES, default="present"),
            url=dict(type="str", default=ANSIBLE_LXD_DEFAULT_URL),
            snap_url=dict(type="str", default="unix:/var/snap/lxd/common/lxd/unix.socket"),
            client_key=dict(type="path", aliases=["key_file"]),
            client_cert=dict(type="path", aliases=["cert_file"]),
            trust_password=dict(type="str", no_log=True),
            ca_path=dict(type="path"),
            server_check_hostname=dict(type="bool", default=True),
        ),
        supports_check_mode=True,
    )

    lxd_manage = LXDProfileManagement(module=module)
    lxd_manage.run()


if __name__ == "__main__":
    main()
