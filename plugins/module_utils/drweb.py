# Copyright (c) 2026 Aleksandr Gabidullin <qualittv@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import re

from ansible.module_utils.basic import AnsibleModule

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


def iter_config_values(stdout: str):
    """Yield parsed key/value pairs from drweb-ctl output."""
    for line in stdout.splitlines():
        match = KV_RE.match(line)
        if match:
            yield match.group(1).strip(), match.group(2).strip()
