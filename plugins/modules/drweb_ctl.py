#!/usr/bin/python
# Copyright (c) 2026 Aleksandr Gabidullin <qualittv@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: drweb_ctl
version_added: "14.0.0"
short_description: Manage Dr.Web antivirus through drweb-ctl
description:
  - Perform state-changing operations in Dr.Web for Unix through the
    C(drweb-ctl) command-line utility.
  - Supports virus database updates, on-demand scanning, configuration
    reload and setting configuration keys.
author:
  - "Aleksandr Gabidullin (@a-gabidullin)"
seealso:
  - module: community.general.drweb_ctl_info
requirements:
  - drweb-ctl >= 11.0
extends_documentation_fragment:
  - community.general._attributes
attributes:
  check_mode:
    details:
      - C(update) and C(reload) report C(changed=true) in check mode without
        executing the command.
      - C(cfset) checks the current configuration value and reports whether
        a change would be required.
    support: full
  diff_mode:
    support: none
options:
  command:
    description:
      - Dr.Web operation to perform.
    type: str
    required: true
    choices:
      update:
        - Update Dr.Web virus databases.
      scan:
        - Scan a file or directory.
        - Requires O(path).
      reload:
        - Reload the Dr.Web configuration.
      cfset:
        - Set a configuration key to a value.
        - Requires O(parameter) and O(value).
  path:
    description:
      - Path to scan.
      - Required when O(command=scan).
    type: path
  parameter:
    description:
      - Configuration key to set.
      - Required when O(command=cfset).
    type: str
  value:
    description:
      - Value to assign to O(parameter).
      - Required when O(command=cfset).
    type: str
"""

EXAMPLES = r"""
- name: Update Dr.Web virus databases
  community.general.drweb_ctl:
    command: update

- name: Scan a mounted directory
  community.general.drweb_ctl:
    command: scan
    path: /opt/drweb_work/admin
  register: scan_result

- name: Set Update.LogLevel to debug
  community.general.drweb_ctl:
    command: cfset
    parameter: Update.LogLevel
    value: debug

- name: Reload Dr.Web configuration
  community.general.drweb_ctl:
    command: reload
"""

RETURN = r"""
drweb_version:
  description:
    - Installed Dr.Web version, obtained from C(drweb-ctl --version).
    - V(unknown) if the version cannot be determined.
  returned: on success outside check mode
  type: str
  sample: "13.0.0"
cmd:
  description:
    - Command that was executed or would be executed.
  returned: always
  type: list
  elements: str
  sample:
    - /opt/drweb.com/bin/drweb-ctl
    - scan
    - /opt/drweb_work/admin
scan_result:
  description:
    - Best-effort parsed scan summary.
  returned: when O(command=scan) and check mode is disabled
  type: dict
current_value:
  description:
    - Current value of the configuration key before change.
  returned: when O(command=cfset) and no change was applied
  type: str
  sample: "info"
desired_value:
  description:
    - Desired value of the configuration key.
  returned: when O(command=cfset) would change the value in check mode
  type: str
  sample: "debug"
"""

import os
import re

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.community.general.plugins.module_utils.drweb import get_drweb_version, iter_config_values


class DrWebCtlModule:
    """Dr.Web controller using drweb-ctl (state-changing commands only)."""

    SIDE_EFFECT_COMMANDS = {"update", "reload"}

    def __init__(self, module: AnsibleModule, drweb_bin: str) -> None:
        self.module = module
        self.params = module.params
        self.drweb_bin = drweb_bin
        self.command = self.params["command"]
        self.path = self.params["path"]
        self.parameter = self.params["parameter"]
        self.value = self.params["value"]

    def validate_parameters(self) -> None:
        if self.command == "scan" and not os.path.exists(self.path):
            self.module.fail_json(msg=f"Scan path does not exist: {self.path}")

        if self.command == "cfset" and not self.parameter.strip():
            self.module.fail_json(msg="'parameter' must not be empty when command=cfset")

    def build_command(self) -> list[str]:
        cmd = [self.drweb_bin, self.command]
        if self.command == "scan":
            cmd.append(self.path)
        elif self.command == "cfset":
            cmd.extend([self.parameter, self.value])
        return cmd

    @staticmethod
    def parse_scan(stdout: str) -> dict[str, object]:
        result: dict[str, object] = {
            "scanned": 0,
            "infected": 0,
            "suspicious": 0,
            "raw_summary": "",
        }

        for line in stdout.splitlines():
            stripped = line.strip()

            match = re.search(r"(?:scanned|total)[^\d]*(\d+)", stripped, re.IGNORECASE)
            if match:
                result["scanned"] = int(match.group(1))

            match = re.search(r"infected[^\d]*(\d+)", stripped, re.IGNORECASE)
            if match:
                result["infected"] = int(match.group(1))

            match = re.search(r"suspicious[^\d]*(\d+)", stripped, re.IGNORECASE)
            if match:
                result["suspicious"] = int(match.group(1))

            lowered = stripped.lower()
            if "infected" in lowered or "suspicious" in lowered:
                result["raw_summary"] = stripped

        return result

    @staticmethod
    def parse_cfvalue(stdout: str, parameter: str) -> str | None:
        expected = parameter.strip()
        for key, value in iter_config_values(stdout):
            if key == expected:
                return value
        return None

    def get_current_cfvalue(self) -> str | None:
        dummy, stdout, dummy = self.module.run_command(
            [self.drweb_bin, "cfshow", self.parameter],
            check_rc=True,
        )
        return self.parse_cfvalue(stdout, self.parameter)

    def execute_command(self) -> dict[str, object]:
        cmd = self.build_command()
        rc, stdout, stderr = self.module.run_command(cmd, check_rc=True)

        result: dict[str, object] = {
            "changed": self.command in self.SIDE_EFFECT_COMMANDS,
            "rc": rc,
            "stdout": stdout,
            "stderr": stderr,
            "cmd": cmd,
            "drweb_version": get_drweb_version(self.module, self.drweb_bin),
        }

        if self.command == "scan":
            result["scan_result"] = self.parse_scan(stdout)

        return result

    def execute_cfset(self) -> dict[str, object]:
        current_value = self.get_current_cfvalue()
        desired_value = self.value
        cmd = self.build_command()

        if current_value == desired_value:
            result: dict[str, object] = {
                "changed": False,
                "cmd": cmd,
                "current_value": current_value,
            }
            if not self.module.check_mode:
                result["drweb_version"] = get_drweb_version(self.module, self.drweb_bin)
            return result

        if self.module.check_mode:
            return {
                "changed": True,
                "cmd": cmd,
                "current_value": current_value,
                "desired_value": desired_value,
            }

        rc, stdout, stderr = self.module.run_command(cmd, check_rc=True)
        return {
            "changed": True,
            "rc": rc,
            "stdout": stdout,
            "stderr": stderr,
            "cmd": cmd,
            "drweb_version": get_drweb_version(self.module, self.drweb_bin),
        }

    def apply(self) -> dict[str, object]:
        self.validate_parameters()

        if self.command == "cfset":
            return self.execute_cfset()

        cmd = self.build_command()

        if self.module.check_mode:
            if self.command == "scan":
                return {
                    "changed": False,
                    "cmd": cmd,
                    "msg": "Check mode: scan was not executed because scanning is an inspection operation.",
                }
            if self.command in self.SIDE_EFFECT_COMMANDS:
                return {
                    "changed": True,
                    "cmd": cmd,
                    "msg": f"Check mode: would run '{self.command}'.",
                }

        return self.execute_command()


def main() -> None:
    module = AnsibleModule(
        argument_spec=dict(
            command=dict(
                type="str",
                required=True,
                choices=["update", "scan", "reload", "cfset"],
            ),
            path=dict(type="path"),
            parameter=dict(type="str"),
            value=dict(type="str"),
        ),
        required_if=[
            ("command", "scan", ["path"]),
            ("command", "cfset", ["parameter", "value"]),
        ],
        supports_check_mode=True,
    )

    drweb_bin = module.get_bin_path("drweb-ctl", required=True)
    drweb_module = DrWebCtlModule(module, drweb_bin)
    result = drweb_module.apply()
    module.exit_json(**result)


if __name__ == "__main__":
    main()
