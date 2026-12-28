#!/usr/bin/python

# Copyright (c) 2026, Alexei Znamensky <russoz@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: fwupd_info
short_description: List devices and available firmware upgrades using C(fwupdmgr)
version_added: 14.2.0
description:
  - Lists the devices known to fwupd, as reported by C(fwupdmgr get-devices), and the ones with available
    firmware upgrades, as reported by C(fwupdmgr get-updates).
author:
  - Alexei Znamensky (@russoz)
extends_documentation_fragment:
  - community.general._attributes
  - community.general._attributes.info_module
options:
  devices:
    description:
      - Device IDs or GUIDs of the devices to query. A GUID selects all the devices having it.
      - If not specified, all devices are queried. If it is an empty list, no device is queried.
    type: list
    elements: str
requirements:
  - fwupd 2.0.0 or newer
notes:
  - This module does not download firmware metadata. It uses the metadata already present in the system,
    which must be kept current by other means, such as the C(fwupd-refresh) systemd timer.
  - Devices waiting for a reboot to complete a previous upgrade are not listed in RV(updates).
seealso:
  - module: community.general.fwupd
  - name: fwupd
    description: Home page of the fwupd project.
    link: https://fwupd.org/
"""

EXAMPLES = r"""
- name: List all devices and available firmware upgrades
  community.general.fwupd_info:
  register: firmware

- name: Show devices with available upgrades
  ansible.builtin.debug:
    msg: "{{ item.Name }}: {{ item.Version }} -> {{ item.Releases[0].Version }}"
  loop: "{{ firmware.updates }}"

- name: Show the installed version of all devices with updatable firmware
  ansible.builtin.debug:
    msg: "{{ item.Name }}: {{ item.Version | default('unknown') }}"
  loop: "{{ firmware.devices | selectattr('Flags', 'defined') | selectattr('Flags', 'contains', 'updatable') }}"
"""

RETURN = r"""
devices:
  description:
    - Devices known to fwupd, including those whose firmware cannot be updated.
    - The items have the format used by C(fwupdmgr), with only the most relevant keys documented here.
      The keys present depend on the device and on the version of fwupd.
  returned: success
  type: list
  elements: dict
  contains:
    DeviceId:
      description: ID of the device.
      type: str
      sample: 08d460be0f1f9f128413f816022a6439e0078018
    Guid:
      description: GUIDs of the device.
      type: list
      elements: str
      sample: ["b585990a-003e-5270-89d5-3705a17f9a43"]
    Name:
      description: Name of the device.
      type: str
      sample: Integrated Webcam
    Version:
      description: Firmware version currently installed.
      type: str
      sample: 1.2.2
    Flags:
      description: Characteristics of the device. The firmware can be updated when it contains V(updatable).
      type: list
      elements: str
      sample: ["internal", "updatable", "needs-reboot"]
    Problems:
      description: Conditions currently preventing the device from being upgraded.
      type: list
      elements: str
      sample: ["require-ac-power"]
updates:
  description:
    - Devices with available firmware upgrades.
    - The items have the same format as RV(devices), plus the available releases.
  returned: success
  type: list
  elements: dict
  contains:
    Releases:
      description: Firmware releases the device can be upgraded to, newest first.
      type: list
      elements: dict
      sample:
        - Version: 1.2.4
          Urgency: high
"""

from ansible_collections.community.general.plugins.module_utils._fwupd import (
    fwupd_runner,
    query_devices,
    query_updates,
    select_devices,
)
from ansible_collections.community.general.plugins.module_utils._module_helper import ModuleHelper


class FwupdInfo(ModuleHelper):
    module = dict(
        argument_spec=dict(
            devices=dict(type="list", elements="str"),
        ),
        supports_check_mode=True,
    )

    def __run__(self) -> None:
        runner = fwupd_runner(self.module)  # type: ignore[arg-type]
        devices = query_devices(runner, self.do_raise)
        device_ids = None
        if self.vars.devices is not None:
            devices = select_devices(devices, self.vars.devices, self.do_raise)
            device_ids = [device["DeviceId"] for device in devices]

        self.vars.updates = query_updates(runner, self.do_raise, device_ids)
        # the return value has the same name as the option, which is not part of the output by default
        self.vars.set("devices", devices, output=True)


def main() -> None:
    FwupdInfo.execute()


if __name__ == "__main__":
    main()
