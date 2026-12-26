#!/usr/bin/python

# Copyright (c) 2026, Alexei Znamensky <russoz@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: fwupd
short_description: Install, upgrade, downgrade, or reinstall device firmware using C(fwupdmgr)
version_added: 14.2.0
description:
  - 'B(DANGER: INSTALLING FIRMWARE CAN PERMANENTLY DESTROY HARDWARE.)
    A failed, interrupted, or faulty installation can leave a device, or the entire machine, B(unable to start and beyond repair).
    It may B(not be possible to undo) an upgrade: many devices refuse to return to an older version.'
  - 'B(NEVER) power off, reboot, suspend, or disconnect a machine or device while its firmware is being installed,
    and make sure that the power supply is reliable.
    Installing system firmware can also change firmware settings, and can B(lock you out of encrypted disks) that
    are unlocked using the TPM. Before using this module, B(have tested backups, the disk recovery keys, and
    physical or out-of-band access to the machine).'
  - 'B(DO NOT) run this module for the first time against all your hosts. Review the pending upgrades with
    M(community.general.fwupd_info) or check mode, try them on expendable hardware of the same model,
    and then proceed in small batches, for example using C(serial) in the play.'
  - This module uses C(fwupdmgr) to upgrade the firmware of devices to the latest version available,
    to install a specific version, or to reinstall the current one.
author:
  - Alexei Znamensky (@russoz)
extends_documentation_fragment:
  - community.general._attributes
attributes:
  check_mode:
    support: partial
    details:
      - The metadata is not refreshed in check mode, so when O(refresh=true) the module might not predict
        upgrades that are not yet known to the system.
  diff_mode:
    support: none
options:
  state:
    description:
      - The desired state of the firmware.
    type: str
    required: true
    choices:
      latest: The firmware is upgraded to the latest version available in the enabled remotes.
      present:
        - The firmware is upgraded or downgraded to the version specified in O(version).
        - It requires O(devices) and O(version), and it fails if that version is not available in the enabled remotes.
        - B(Downgrading is particularly dangerous). It can bring back security vulnerabilities, and fail or
          leave the device in an unsupported condition.
        - If an installation is waiting for a reboot, nothing is done when it is for the same version,
          otherwise the module fails.
      reinstalled:
        - The version of the firmware currently installed is installed again.
        - This is B(not idempotent), the firmware is written to the devices every time the task runs.
        - It requires O(devices), and it fails if the current version is not available in the enabled remotes.
  devices:
    description:
      - Device IDs or GUIDs of the devices to act on. A GUID selects all the devices having it.
      - If not specified and O(state=latest), B(all) devices with available upgrades are upgraded.
      - If it is an empty list, nothing is done.
      - Required if O(state=present) or O(state=reinstalled).
    type: list
    elements: str
  version:
    description:
      - Version of the firmware to install. It must be written exactly as C(fwupdmgr get-releases) shows it.
      - When there are multiple devices in O(devices), that same version is installed on all of them.
      - Required if O(state=present), and it cannot be used with other states.
    type: str
  refresh:
    description:
      - Download the firmware metadata from the enabled remotes before anything else, using C(fwupdmgr refresh).
      - Metadata that C(fwupdmgr) considers recent enough is not downloaded again.
      - Refreshing the metadata does not affect RV(ignore:changed).
    type: bool
    default: false
requirements:
  - fwupd 2.0.0 or newer
notes:
  - C(fwupdmgr) runs non-interactively, so the safety warnings it normally shows before installing firmware are B(not displayed),
    and no confirmation is requested.
  - This module never reboots the system. Firmware is often only written to the device during the next reboot, see RV(reboot_required).
    In that case, RV(ignore:changed=true) means that the installation was scheduled, not that it was completed.
  - Unless O(refresh=true), the module uses the firmware metadata already present in the system. If that is outdated,
    available upgrades can be missed.
  - When O(state=latest), devices with available upgrades that cannot be upgraded at the moment, for example because the machine
    is running on battery, are skipped with a warning.
seealso:
  - module: community.general.fwupd_info
  - name: fwupd
    description: Home page of the fwupd project.
    link: https://fwupd.org/
"""

EXAMPLES = r"""
- name: Upgrade the firmware of one specific device
  community.general.fwupd:
    state: latest
    devices:
      - 08d460be0f1f9f128413f816022a6439e0078018
  register: firmware

- name: Reboot to complete the upgrade
  ansible.builtin.reboot:
    reboot_timeout: 1800
  when: firmware.reboot_required

- name: Refresh the metadata and upgrade the firmware of all devices
  community.general.fwupd:
    state: latest
    refresh: true

- name: Install a specific version, upgrading or downgrading as needed
  community.general.fwupd:
    state: present
    version: 1.2.3
    devices:
      - 08d460be0f1f9f128413f816022a6439e0078018

- name: Reinstall the current firmware of one device
  community.general.fwupd:
    state: reinstalled
    devices:
      - 08d460be0f1f9f128413f816022a6439e0078018
"""

RETURN = r"""
updates:
  description:
    - Devices whose firmware was installed by the module, or that would be in check mode, as they were before the installation.
    - The items have the same format as RV(community.general.fwupd_info#module:updates),
      except that C(Releases) contains only the installed release when O(state=present), and is absent when O(state=reinstalled).
  returned: success
  type: list
  elements: dict
  sample:
    - DeviceId: 08d460be0f1f9f128413f816022a6439e0078018
      Name: Integrated Webcam
      Version: 1.2.2
      Releases:
        - Version: 1.2.4
reboot_required:
  description:
    - Whether any device in the system, including those not in O(devices), is waiting for a reboot or shutdown to complete an installation.
    - In check mode, it does not take into account the firmware that would be installed.
  returned: success
  type: bool
  sample: true
"""

import typing as t

from ansible_collections.community.general.plugins.module_utils._fwupd import (
    RC_NOTHING_TO_DO,
    error_message,
    fwupd_runner,
    query_devices,
    query_history,
    query_releases,
    query_updates,
    select_devices,
)
from ansible_collections.community.general.plugins.module_utils._module_helper import StateModuleHelper

# Value of "UpdateState" in the output of fwupdmgr when a device is waiting for a reboot.
# The device flag "needs-reboot" cannot be used for this, as it is also set for devices without any pending installation.
UPDATE_STATE_NEEDS_REBOOT = 4


class Fwupd(StateModuleHelper):
    module = dict(
        argument_spec=dict(
            state=dict(type="str", required=True, choices=["latest", "present", "reinstalled"]),
            devices=dict(type="list", elements="str"),
            version=dict(type="str"),
            refresh=dict(type="bool", default=False),
        ),
        required_if=[
            ("state", "present", ["devices", "version"]),
            ("state", "reinstalled", ["devices"]),
        ],
        supports_check_mode=True,
    )

    def __init_module__(self) -> None:
        if self.vars.version is not None and self.vars.state != "present":
            self.do_raise("version can only be used when state=present")
        self.runner = fwupd_runner(self.module)  # type: ignore[arg-type]
        if self.vars.refresh:
            self.refresh_metadata()

    def __quit_module__(self) -> None:
        self.vars.reboot_required = any(
            device.get("UpdateState") == UPDATE_STATE_NEEDS_REBOOT
            for device in query_devices(self.runner, self.do_raise)
        )

    def refresh_metadata(self) -> None:
        with self.runner("state json", check_mode_skip=True, check_mode_return=(0, "", "")) as ctx:
            rc, out, err = ctx.run(state="refreshed")
        if rc not in (0, RC_NOTHING_TO_DO):
            self.do_raise(f"fwupdmgr refresh failed (rc={rc}): {error_message(out, err)}")

    def find_devices(self) -> list[dict[str, t.Any]]:
        return select_devices(query_devices(self.runner, self.do_raise), self.vars.devices, self.do_raise)

    def state_latest(self) -> None:
        device_ids = None
        if self.vars.devices is not None:
            device_ids = [device["DeviceId"] for device in self.find_devices()]

        updates = []
        for device in query_updates(self.runner, self.do_raise, device_ids):
            problems = device.get("Problems")
            if problems:
                name = device.get("Name", device["DeviceId"])
                self.warn(f"Firmware of {name} cannot be upgraded at the moment: {', '.join(problems)}")
            else:
                updates.append(device)

        if updates and not self.check_mode:
            with self.runner("state json devices") as ctx:
                rc, out, err = ctx.run(devices=device_ids)
            if rc == RC_NOTHING_TO_DO:
                updates = []
            elif rc != 0:
                self.do_raise(f"fwupdmgr update failed (rc={rc}): {error_message(out, err)}")

        self.vars.updates = updates
        self.changed = bool(updates)

    def pending_version(self, device: dict[str, t.Any]) -> str | None:
        """Version already installed on the device, but waiting for a reboot to become the current one."""
        if device.get("UpdateState") != UPDATE_STATE_NEEDS_REBOOT:
            return None
        for item in query_history(self.runner, self.do_raise):
            if item["DeviceId"] == device["DeviceId"] and item.get("UpdateState") == UPDATE_STATE_NEEDS_REBOOT:
                return item["Releases"][0]["Version"] if item.get("Releases") else "unknown"
        return "unknown"

    def find_release(self, device: dict[str, t.Any]) -> dict[str, t.Any] | None:
        """Release to be installed on the device, or None if it is already in the requested version."""
        name = device.get("Name", device["DeviceId"])
        version = self.vars.version

        pending = self.pending_version(device)
        if pending is not None:
            if pending != version:
                self.do_raise(f"{name} must be rebooted first, to complete the installation of version {pending}")
            return None
        if device.get("Version") == version:
            return None
        for release in query_releases(self.runner, self.do_raise, device["DeviceId"]):
            if release["Version"] == version:
                return release
        self.do_raise(f"Version {version} is not available for {name}")

    def install_firmware(self, device: dict[str, t.Any], args_order: str, **kwargs: t.Any) -> None:
        with self.runner(args_order, check_mode_skip=True, check_mode_return=(0, "", "")) as ctx:
            rc, out, err = ctx.run(devices=[device["DeviceId"]], **kwargs)
        if rc != 0:
            name = device.get("Name", device["DeviceId"])
            self.do_raise(f"fwupdmgr installation failed for {name} (rc={rc}): {error_message(out, err)}")
        self.vars.updates = self.vars.updates + [device]
        self.changed = True

    def state_present(self) -> None:
        self.vars.updates = []
        # check all the devices before writing to any of them
        plan = [(device, self.find_release(device)) for device in self.find_devices()]
        for device, release in plan:
            if release is not None:
                self.install_firmware(
                    dict(device, Releases=[release]),
                    "state json allow_older devices version",
                    allow_older="is-downgrade" in release.get("Flags", []),
                )

    def state_reinstalled(self) -> None:
        self.vars.updates = []
        # fwupdmgr reinstall takes only one device, and ignores any others
        for device in self.find_devices():
            self.install_firmware(device, "state json devices")


def main() -> None:
    Fwupd.execute()


if __name__ == "__main__":
    main()
