# Copyright (c) 2026 Aleksandr Gabidullin <qualittv@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import TYPE_CHECKING

from ansible.module_utils.basic import AnsibleModule

if TYPE_CHECKING:
    from typing import NotRequired

    from ansible_collections.community.general.plugins.module_utils._typing import ModuleReturnChangedReq

    class ResultDict(ModuleReturnChangedReq):
        drweb_version: NotRequired[str]


VERSION_RE = re.compile(r"(\d+\.\d+(?:\.\d+){0,2})")
KV_RE = re.compile(r"^\s*([^:=]+?)\s*[:=]\s*(.*?)\s*$")


def get_drweb_version(module: AnsibleModule, drweb_bin: str) -> str:
    """Return the installed Dr.Web version, or 'unknown' if unavailable."""
    rc, stdout, dummy = module.run_command([drweb_bin, "--version"], check_rc=False)
    if rc == 0 and stdout:
        match = VERSION_RE.search(stdout)
        if match:
            return match.group(1)
    return "unknown"


def iter_config_values(stdout: str) -> Iterator[tuple[str, str]]:
    """Yield parsed key/value pairs from drweb-ctl output."""
    for line in stdout.splitlines():
        match = KV_RE.match(line)
        if match:
            yield match.group(1).strip(), match.group(2).strip()


def validate_config_parameter(module: AnsibleModule, parameter: str, *, option: str = "command") -> str:
    """Normalize a supplied configuration key and reject blank keys."""
    parameter = parameter.strip()
    if not parameter:
        module.fail_json(msg=f"'parameter' must not be empty when {option}={module.params[option]}")
    return parameter


def read_output(module: AnsibleModule, cmd: list[str]) -> str:
    """Return stdout, failing the task if drweb-ctl exits nonzero."""
    rc, stdout, stderr = module.run_command(cmd, check_rc=False)
    if rc != 0:
        message = stderr.strip() or f"drweb-ctl {cmd[1]} failed"
        module.fail_json(msg=message, cmd=cmd, rc=rc, stdout=stdout, stderr=stderr)
    return stdout


def get_config_value(module: AnsibleModule, drweb_bin: str, parameter: str) -> str | None:
    """Read a single configuration key, returning None if it is absent from stdout."""
    stdout = read_output(module, [drweb_bin, "cfshow", parameter])
    for key, value in iter_config_values(stdout):
        if key == parameter:
            return value
    return None


class DrWebModule:
    """Common setup for the two drweb-ctl modules."""

    def __init__(self, module: AnsibleModule, command: str) -> None:
        self.module = module
        self.command = command
        self.drweb_bin = module.get_bin_path("drweb-ctl", required=True)

    def build_command(self) -> list[str]:
        return [self.drweb_bin, self.command]

    def apply(self) -> ResultDict:
        raise NotImplementedError

    def run(self) -> None:
        result = self.apply()
        result["drweb_version"] = get_drweb_version(self.module, self.drweb_bin)
        self.module.exit_json(**result)
