#!/usr/bin/python
# Copyright (c) 2026, Alexei Znamensky <russoz@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: rpm_ostree_info
short_description: Retrieve information about the state of an rpm-ostree system
version_added: 14.2.0
description:
  - Retrieve information about the state of a system managed by C(rpm-ostree).
  - Use this module to determine whether the system has a pending deployment, that is, one that only takes effect after a reboot.
extends_documentation_fragment:
  - community.general._attributes
  - community.general._attributes.info_module
seealso:
  - module: community.general.rpm_ostree_pkg
  - module: ansible.builtin.reboot
author:
  - Alexei Znamensky (@russoz)
"""

EXAMPLES = r"""
- name: Install overlay package
  community.general.rpm_ostree_pkg:
    name: nfs-utils
    state: present

- name: Check for a pending deployment
  community.general.rpm_ostree_info:
  register: ostree_info

- name: Reboot to apply the pending deployment
  ansible.builtin.reboot:
  when: ostree_info.needs_reboot
"""

RETURN = r"""
needs_reboot:
  description:
    - Whether the system has a pending deployment, which requires a reboot to take effect.
    - It does not matter what created the pending deployment. It can be, for example, a package installation,
      a system upgrade, or a rollback, performed by Ansible or otherwise.
  returned: success
  type: bool
  sample: true
"""

from ansible_collections.community.general.plugins.module_utils._cmd_runner import CmdRunner
from ansible_collections.community.general.plugins.module_utils._module_helper import ModuleHelper

RC_PENDING = 77


class RpmOstreeInfo(ModuleHelper):
    module = dict(
        argument_spec=dict(),
        supports_check_mode=True,
    )

    def __init_module__(self):
        self.runner = CmdRunner(self.module, command=["rpm-ostree", "status", "--pending-exit-77"])

    def process_status(self, rc: int, out: str, err: str) -> bool:
        if rc not in (0, RC_PENDING):
            self.do_raise(f"rpm-ostree status failed with error (rc={rc}): {err.strip()}")
        return rc == RC_PENDING

    def __run__(self):
        with self.runner(output_process=self.process_status) as ctx:
            self.vars.needs_reboot = ctx.run()


def main():
    RpmOstreeInfo.execute()


if __name__ == "__main__":
    main()
