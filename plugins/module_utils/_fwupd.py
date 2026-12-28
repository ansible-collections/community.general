# Copyright (c) 2026, Alexei Znamensky <russoz@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

# Note that this module util is **PRIVATE** to the collection. It can have breaking changes at any time.
# Do not use this from other collections or standalone plugins/modules!

from __future__ import annotations

import json
import typing as t

from ansible_collections.community.general.plugins.module_utils._cmd_runner import CmdRunner, cmd_runner_fmt

if t.TYPE_CHECKING:
    from ansible.module_utils.basic import AnsibleModule

RC_NOTHING_TO_DO = 2

_state_map = {
    "latest": "update",
    "present": "install",
    "refreshed": "refresh",
    "reinstalled": "reinstall",
    "get_devices": "get-devices",
    "get_history": "get-history",
    "get_releases": "get-releases",
    "get_updates": "get-updates",
}


def fwupd_runner(module: AnsibleModule) -> CmdRunner:
    return CmdRunner(
        module,
        command="fwupdmgr",
        arg_formats=dict(
            state=cmd_runner_fmt.as_map(_state_map),
            json=cmd_runner_fmt.as_fixed("--json"),
            allow_older=cmd_runner_fmt.as_bool("--allow-older"),
            devices=cmd_runner_fmt.as_list(),
            version=cmd_runner_fmt.as_list(),
        ),
        # fwupdmgr replaces non-ASCII characters in device names when using the plain C locale
        force_lang="C.UTF-8",
    )


def error_message(out: str, err: str) -> str:
    """With --json, fwupdmgr reports errors as a JSON document in stdout."""
    try:
        return json.loads(out)["Error"]["Message"]
    except (ValueError, KeyError, TypeError):
        return err.strip() or out.strip()


def parse_list(
    command: str, key: str, fail: t.Callable[[str], t.NoReturn]
) -> t.Callable[[int, str, str], list[dict[str, t.Any]]]:
    def process(rc: int, out: str, err: str) -> list[dict[str, t.Any]]:
        if rc == RC_NOTHING_TO_DO:
            return []
        if rc != 0:
            fail(f"fwupdmgr {command} failed (rc={rc}): {error_message(out, err)}")
        try:
            return json.loads(out)[key]
        except (ValueError, KeyError, TypeError) as e:
            fail(f"Cannot parse the output of fwupdmgr {command}: {e}")

    return process


def query_devices(runner: CmdRunner, fail: t.Callable[[str], t.NoReturn]) -> list[dict[str, t.Any]]:
    with runner("state json", output_process=parse_list("get-devices", "Devices", fail)) as ctx:
        return ctx.run(state="get_devices")


def query_history(runner: CmdRunner, fail: t.Callable[[str], t.NoReturn]) -> list[dict[str, t.Any]]:
    with runner("state json", output_process=parse_list("get-history", "Devices", fail)) as ctx:
        return ctx.run(state="get_history")


def query_releases(runner: CmdRunner, fail: t.Callable[[str], t.NoReturn], device_id: str) -> list[dict[str, t.Any]]:
    with runner("state json devices", output_process=parse_list("get-releases", "Releases", fail)) as ctx:
        return ctx.run(state="get_releases", devices=[device_id])


def select_devices(
    all_devices: list[dict[str, t.Any]], wanted: list[str], fail: t.Callable[[str], t.NoReturn]
) -> list[dict[str, t.Any]]:
    """Select devices by device ID or GUID. The same GUID can be shared by multiple devices."""
    selected: dict[str, dict[str, t.Any]] = {}
    for item in wanted:
        matches = [d for d in all_devices if item == d["DeviceId"] or item in d.get("Guid", [])]
        if not matches:
            fail(f"Device not found: {item}")
        selected.update((d["DeviceId"], d) for d in matches)
    return list(selected.values())


def query_updates(
    runner: CmdRunner, fail: t.Callable[[str], t.NoReturn], devices: list[str] | None = None
) -> list[dict[str, t.Any]]:
    # without any device in the command line, fwupdmgr selects all of them
    if devices is not None and not devices:
        return []
    with runner("state json devices", output_process=parse_list("get-updates", "Devices", fail)) as ctx:
        return [device for device in ctx.run(state="get_updates", devices=devices) if device.get("Releases")]
