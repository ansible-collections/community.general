#!/usr/bin/python
# Copyright (c) 2026 Aleksandr Gabidullin <qualittv@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: drweb_ctl_info
version_added: "14.2.0"
short_description: Query Dr.Web antivirus through drweb-ctl
description:
  - Retrieve information from Dr.Web for Unix through the C(drweb-ctl)
    command-line utility.
  - Supports license, application, virus database, threat, quarantine,
    configuration and log information, as well as on-demand scans.
author:
  - "Aleksandr Gabidullin (@a-gabidullin)"
seealso:
  - module: community.general.drweb_ctl
requirements:
  - drweb-ctl >= 11.0
extends_documentation_fragment:
  - community.general._attributes
  - community.general._attributes.info_module
options:
  command:
    description:
      - Dr.Web information query to perform.
    type: str
    required: true
    choices:
      license:
        - Show the current license information.
      appinfo:
        - Show information about the installed Dr.Web application.
      baseinfo:
        - Show information about the virus databases and scan engine.
      threats:
        - List detected threats.
      quarantine:
        - List quarantined objects.
      cfshow:
        - Show one configuration key when O(parameter) is set,
          or all configuration values otherwise.
      log:
        - Show the last O(lines) lines of the Dr.Web log.
      scan:
        - Scan a file or directory and report detected threats without requesting remediation.
        - Also runs in check mode.
        - Requires O(path).
  path:
    description:
      - Path to scan.
      - Required when O(command=scan).
    type: path
  parameter:
    description:
      - Configuration key to show.
      - Optional for O(command=cfshow).
    type: str
  lines:
    description:
      - Number of last log lines to return for O(command=log).
    type: int
    default: 20
"""

EXAMPLES = r"""
- name: Scan a mounted directory
  community.general.drweb_ctl_info:
    command: scan
    path: /opt/drweb_work/admin
  register: scan_result

- name: Get Dr.Web license information
  community.general.drweb_ctl_info:
    command: license
  register: drweb_license

- name: Show installed Dr.Web application information
  community.general.drweb_ctl_info:
    command: appinfo

- name: Show virus database information
  community.general.drweb_ctl_info:
    command: baseinfo
  register: baseinfo

- name: Show detected threats
  community.general.drweb_ctl_info:
    command: threats
  register: threats

- name: Show quarantine
  community.general.drweb_ctl_info:
    command: quarantine

- name: Show one configuration value
  community.general.drweb_ctl_info:
    command: cfshow
    parameter: Update.LogLevel
  register: cf

- name: Show the last 50 log lines
  community.general.drweb_ctl_info:
    command: log
    lines: 50
  register: drweb_log
"""

RETURN = r"""
cmd:
  description:
    - Command used to run the scan.
  returned: when O(command=scan)
  type: list
  elements: str
  sample:
    - /opt/drweb.com/bin/drweb-ctl
    - scan
    - /opt/drweb_work/admin
scan_result:
  description:
    - Parsed scan counters and the first matching summary line.
    - If no summary line matches the expected format, counters are zero and the summary line is empty.
  returned: when O(command=scan)
  type: dict
drweb_version:
  description:
    - Installed Dr.Web version, obtained from C(drweb-ctl --version).
    - V(unknown) if the version cannot be determined.
  returned: on success
  type: str
  sample: "13.0.0"
license:
  description:
    - Parsed license information.
  returned: when O(command=license)
  type: dict
appinfo:
  description:
    - Parsed application information.
  returned: when O(command=appinfo)
  type: dict
baseinfo:
  description:
    - Parsed virus database information.
  returned: when O(command=baseinfo)
  type: dict
threats:
  description:
    - List of detected threats.
  returned: when O(command=threats)
  type: list
  elements: str
quarantine:
  description:
    - List of quarantined objects.
  returned: when O(command=quarantine)
  type: list
  elements: str
cfvalue:
  description:
    - Value of O(parameter), or V(null) if the key does not appear in the command output.
    - Raw C(cfshow) output with leading and trailing whitespace removed when O(parameter) is omitted.
  returned: when O(command=cfshow)
  type: str
log_lines:
  description:
    - Last N lines of the Dr.Web log.
  returned: when O(command=log)
  type: list
  elements: str
"""

import os
import re
from typing import TYPE_CHECKING

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.community.general.plugins.module_utils._drweb import (
    DrWebModule,
    get_config_value,
    get_drweb_version,
    iter_config_values,
    read_output,
    validate_config_parameter,
)

if TYPE_CHECKING:
    from typing import NotRequired, TypedDict

    from ansible_collections.community.general.plugins.module_utils._drweb import ResultDict as DrWebResultDict
    from ansible_collections.community.general.plugins.module_utils._typing import (
        ModuleReturnRc,
        ModuleReturnStderr,
        ModuleReturnStdout,
    )

    class ScanSummary(TypedDict):
        scanned: int
        infected: int
        suspicious: int
        raw_summary: str

    class ResultDict(DrWebResultDict, ModuleReturnRc, ModuleReturnStderr, ModuleReturnStdout):
        cmd: NotRequired[list[str]]
        scan_result: NotRequired[ScanSummary]
        license: NotRequired[dict[str, str]]
        appinfo: NotRequired[dict[str, str]]
        baseinfo: NotRequired[dict[str, str | bool]]
        threats: NotRequired[list[str]]
        quarantine: NotRequired[list[str]]
        cfvalue: NotRequired[str | None]
        log_lines: NotRequired[list[str]]


SCAN_SUMMARY_RE = re.compile(
    r"(?:scanned|total):\s+(?P<scanned>\d+)\s+"
    r"infected:\s+(?P<infected>\d+)\s+"
    r"suspicious:\s+(?P<suspicious>\d+)",
    re.IGNORECASE,
)


class DrWebCtlInfoModule(DrWebModule):
    """Dr.Web information module using drweb-ctl (read-only commands)."""

    def __init__(self, module: AnsibleModule) -> None:
        super().__init__(module)
        self.parameter = module.params["parameter"]
        self.lines = module.params["lines"]
        self.path = module.params["path"]

    def validate_parameters(self) -> None:
        if self.command == "scan" and not os.path.exists(self.path):
            self.module.fail_json(msg=f"Scan path does not exist: {self.path}")

        if self.command == "cfshow" and self.parameter is not None:
            self.parameter = validate_config_parameter(self.module, self.parameter)

        if self.command == "log" and self.lines < 1:
            self.module.fail_json(msg="'lines' must be greater than zero when command=log")

    def build_command(self) -> list[str]:
        cmd = super().build_command()
        if self.command == "scan":
            cmd.append(self.path)
        elif self.command == "log":
            cmd.extend(["-s", str(self.lines)])
        return cmd

    @staticmethod
    def parse_baseinfo(stdout: str) -> dict[str, str | bool]:
        result: dict[str, str | bool] = {}
        result.update(iter_config_values(stdout))
        result["loaded"] = "Virus databases are not loaded" not in stdout
        return result

    @staticmethod
    def parse_threats(stdout: str) -> list[str]:
        result = []
        for line in stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            lowered = line.lower()
            if lowered.startswith(("threat", "no threat", "total", "threats:")):
                continue
            result.append(line)
        return result

    @staticmethod
    def parse_quarantine(stdout: str) -> list[str]:
        result = []
        for line in stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            lowered = line.lower()
            if lowered.startswith(("quarantine", "no ", "total", "quarantined")):
                continue
            result.append(line)
        return result

    @staticmethod
    def parse_scan(stdout: str) -> ScanSummary:
        for line in stdout.splitlines():
            stripped = line.strip()
            match = SCAN_SUMMARY_RE.fullmatch(stripped)
            if match:
                return {
                    "scanned": int(match.group("scanned")),
                    "infected": int(match.group("infected")),
                    "suspicious": int(match.group("suspicious")),
                    "raw_summary": stripped,
                }
        return {"scanned": 0, "infected": 0, "suspicious": 0, "raw_summary": ""}

    def execute_scan(self) -> ResultDict:
        cmd = self.build_command()
        rc, stdout, stderr = self.module.run_command(cmd, check_rc=True)
        return {
            "changed": False,
            "cmd": cmd,
            "rc": rc,
            "stdout": stdout,
            "stderr": stderr,
            "scan_result": self.parse_scan(stdout),
            "drweb_version": get_drweb_version(self.module, self.drweb_bin),
        }

    def execute(self) -> ResultDict:
        if self.command == "scan":
            return self.execute_scan()

        if self.command == "cfshow" and self.parameter is not None:
            value = get_config_value(self.module, self.drweb_bin, self.parameter)
            return {
                "changed": False,
                "drweb_version": get_drweb_version(self.module, self.drweb_bin),
                "cfvalue": value,
            }

        stdout = read_output(self.module, self.build_command())
        result: ResultDict = {
            "changed": False,
            "drweb_version": get_drweb_version(self.module, self.drweb_bin),
        }

        if self.command == "license":
            result["license"] = dict(iter_config_values(stdout))
        elif self.command == "appinfo":
            result["appinfo"] = dict(iter_config_values(stdout))
        elif self.command == "baseinfo":
            result["baseinfo"] = self.parse_baseinfo(stdout)
        elif self.command == "threats":
            result["threats"] = self.parse_threats(stdout)
        elif self.command == "quarantine":
            result["quarantine"] = self.parse_quarantine(stdout)
        elif self.command == "cfshow":
            result["cfvalue"] = stdout.strip()
        elif self.command == "log":
            result["log_lines"] = stdout.splitlines()

        return result

    def apply(self) -> ResultDict:
        self.validate_parameters()
        return self.execute()


def main() -> None:
    module = AnsibleModule(
        argument_spec=dict(
            command=dict(
                type="str",
                required=True,
                choices=[
                    "license",
                    "appinfo",
                    "baseinfo",
                    "threats",
                    "quarantine",
                    "cfshow",
                    "log",
                    "scan",
                ],
            ),
            parameter=dict(type="str"),
            lines=dict(type="int", default=20),
            path=dict(type="path"),
        ),
        required_if=[("command", "scan", ["path"])],
        supports_check_mode=True,
    )

    DrWebCtlInfoModule(module).run()


if __name__ == "__main__":
    main()
