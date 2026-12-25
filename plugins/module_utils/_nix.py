# Copyright (c) 2026, Travis Beale (@travisbeale)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from ansible.module_utils.basic import AnsibleModule


def run_nix(module: AnsibleModule, binary: str, args: list[str], changed: bool = False) -> str:
    # Once a subscription has changed, include that fact in subsequent command failures.
    rc, stdout, stderr = module.run_command([binary] + args, check_rc=not changed, expand_user_and_vars=False)
    if rc:
        module.fail_json(changed=True, rc=rc, stdout=stdout, stderr=stderr, cmd=[binary] + args, msg=stderr.strip())
    for line in stderr.splitlines():
        if line.startswith("warning: "):
            module.warn(line.replace("warning: ", "", 1))
    return stdout
