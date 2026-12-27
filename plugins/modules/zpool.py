#!/usr/bin/python

# Copyright (c) 2025, Tom Hesse <contact@tomhesse.xyz>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: zpool
short_description: Manage ZFS zpools
version_added: 11.0.0
description:
  - Create, destroy, and modify ZFS zpools and their vdev layouts, pool properties, and filesystem properties.
extends_documentation_fragment:
  - community.general._attributes
attributes:
  check_mode:
    support: partial
    details:
      - In check mode, any C(zpool) subcommand that supports the dry-run flag (C(-n)) is run with C(-n) and its simulated
        output is included in the module's diff results.
  diff_mode:
    support: full
author:
  - Tom Hesse (@tomhesse)
options:
  name:
    description:
      - Name of the zpool to manage.
    required: true
    type: str
  state:
    description:
      - Whether the pool should exist.
    choices: [present, absent]
    default: present
    type: str
  disable_new_features:
    description:
      - If V(true), disable new ZFS feature flags when creating.
    type: bool
    default: false
  force:
    description:
      - If V(true), force operations (for example overwrite existing devices).
    type: bool
    default: false
  pool_properties:
    description:
      - Dictionary of ZFS pool properties to set (for example V(autoexpand), V(cachefile)).
    type: dict
    default: {}
  filesystem_properties:
    description:
      - Dictionary of ZFS filesystem properties to set on the root dataset (for example V(compression), V(dedup)).
    type: dict
    default: {}
  mountpoint:
    description:
      - Filesystem mountpoint for the root dataset.
    type: str
  altroot:
    description:
      - Alternate root for mounting filesystems.
    type: str
  temp_name:
    description:
      - Temporary name used during pool creation.
    type: str
  vdevs:
    description:
      - List of vdev definitions for the pool.
      - Required when O(state=present) and the pool does not exist.
      - When the pool already exists and O(vdevs) is omitted, its vdev layout is left unchanged.
    type: list
    elements: dict
    suboptions:
      role:
        description:
          - Special vdev role (for example V(log), V(cache), V(spare)).
        type: str
        choices: [log, cache, spare, dedup, special]
      type:
        description:
          - Vdev topology (for example V(stripe), V(mirror), V(raidz)).
          - The values V(draid), V(draid1), V(draid2), and V(draid3) were added in community.general 14.2.0.
          - V(draid) is equivalent to V(draid1). New dRAID groups use the default geometry chosen by C(zpool).
            Existing groups are matched by parity, role, and disks. Custom geometry and removal of dRAID groups are unsupported.
          - In layouts with dRAID, list data stripes before any groups when creating or adding vdevs together.
          - Adding vdevs that share existing pool disks with dRAID through separate partitions is unsupported
            because C(zpool status) can show a partition for a whole disk.
        type: str
        choices: [stripe, mirror, raidz, raidz1, raidz2, raidz3, draid, draid1, draid2, draid3]
        default: stripe
      disks:
        description:
          - List of device paths to include in this vdev.
        required: true
        type: list
        elements: path
"""

EXAMPLES = r"""
- name: Create pool "tank" on /dev/sda
  community.general.zpool:
    name: tank
    vdevs:
      - disks:
          - /dev/sda

- name: Create mirrored pool "tank"
  community.general.zpool:
    name: tank
    vdevs:
      - type: mirror
        disks:
          - /dev/sda
          - /dev/sdb

- name: Add a cache device to tank
  community.general.zpool:
    name: tank
    vdevs:
      - disks:
          - /dev/sda
      - role: cache
        disks:
          - /dev/nvme0n1

- name: Set pool and filesystem properties
  community.general.zpool:
    name: tank
    pool_properties:
      ashift: 12
    filesystem_properties:
      compression: lz4
    vdevs:
      - disks:
          - /dev/sda

- name: Set a pool property on the existing pool "tank" without changing its vdevs
  community.general.zpool:
    name: tank
    pool_properties:
      autotrim: true

- name: Destroy pool "tank"
  community.general.zpool:
    name: tank
    state: absent
"""

import re
from pathlib import Path

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.community.general.plugins.module_utils._cmd_runner import CmdRunner, cmd_runner_fmt

# dRAID status names include geometry before the vdev index, for example draid1:2d:4c:1s-0.
VDEV_GROUP_RE = re.compile(r"(mirror|raidz\d?|draid[123]?(?::[1-9]\d*d:[1-9]\d*c:\d+s)?)-\d+")
DRAID_SPARE_RE = re.compile(r"draid[123]-\d+-\d+")

# Directories searched by zpool for short device names, in the same order
DEVICE_SEARCH_PATHS = (
    "/dev/disk/by-vdev",
    "/dev/mapper",
    "/dev/disk/by-partlabel",
    "/dev/disk/by-partuuid",
    "/dev/disk/by-label",
    "/dev/disk/by-uuid",
    "/dev/disk/by-id",
    "/dev/disk/by-path",
    "/dev",
)

# Partition suffixes stripped by zpool from the devices of whole-disk vdevs
PARTITION_PATTERNS = tuple(
    re.compile(pattern)
    for pattern in (
        r"^(.+?)-part\d+$",
        r"^(.+\d)p\d+$",
        r"^([hsv]d[a-zA-Z]+)\d+$",
        r"^(xvd[a-zA-Z]+)\d+$",
    )
)


def vdev_group_type(device: str) -> str | None:
    match = VDEV_GROUP_RE.fullmatch(device)
    return match.group(1).partition(":")[0] if match else None


def group_key(vdev):
    return vdev["type"], vdev.get("role"), tuple(vdev["disks"])


class Zpool:
    def __init__(
        self,
        module,
        name,
        disable_new_features,
        force,
        pool_properties,
        filesystem_properties,
        mountpoint,
        altroot,
        temp_name,
        vdevs,
    ):
        self.module = module
        self.name = name
        self.disable_new_features = disable_new_features
        self.force = force
        self.pool_properties = pool_properties
        self.filesystem_properties = filesystem_properties
        self.mountpoint = mountpoint
        self.altroot = altroot
        self.temp_name = temp_name
        self.vdevs = vdevs
        self.desired_devices = {self.resolve_device(disk) for vdev in vdevs or [] for disk in vdev["disks"]}
        self.zpool_cmd = module.get_bin_path("zpool", required=True)
        self.zfs_cmd = module.get_bin_path("zfs", required=True)
        self.changed = False

        self.zpool_runner = CmdRunner(
            module,
            command=self.zpool_cmd,
            arg_formats=dict(
                subcommand=cmd_runner_fmt.as_list(),
                disable_new_features=cmd_runner_fmt.as_bool("-d"),
                force=cmd_runner_fmt.as_bool("-f"),
                dry_run=cmd_runner_fmt.as_bool("-n"),
                pool_properties=cmd_runner_fmt.as_func(
                    lambda props: sum([["-o", f"{prop}={value}"] for prop, value in (props or {}).items()], [])
                ),
                filesystem_properties=cmd_runner_fmt.as_func(
                    lambda props: sum([["-O", f"{prop}={value}"] for prop, value in (props or {}).items()], [])
                ),
                mountpoint=cmd_runner_fmt.as_opt_val("-m"),
                altroot=cmd_runner_fmt.as_opt_val("-R"),
                temp_name=cmd_runner_fmt.as_opt_val("-t"),
                name=cmd_runner_fmt.as_list(),
                vdevs=cmd_runner_fmt.as_func(
                    lambda vdevs: sum(
                        [
                            ([vdev["role"]] if vdev.get("role") else [])
                            + ([] if vdev.get("type", "stripe") == "stripe" else [vdev["type"]])
                            + vdev.get("disks", [])
                            for vdev in (vdevs or [])
                        ],
                        [],
                    )
                ),
                vdev_name=cmd_runner_fmt.as_list(),
                scripted=cmd_runner_fmt.as_bool("-H"),
                parsable=cmd_runner_fmt.as_bool("-p"),
                columns=cmd_runner_fmt.as_opt_val("-o"),
                properties=cmd_runner_fmt.as_list(),
                assignment=cmd_runner_fmt.as_list(),
                full_paths=cmd_runner_fmt.as_bool("-P"),
                real_paths=cmd_runner_fmt.as_bool("-L"),
            ),
        )

        self.zfs_runner = CmdRunner(
            module,
            command=self.zfs_cmd,
            arg_formats=dict(
                subcommand=cmd_runner_fmt.as_list(),
                scripted=cmd_runner_fmt.as_bool("-H"),
                columns=cmd_runner_fmt.as_opt_val("-o"),
                properties=cmd_runner_fmt.as_list(),
                assignment=cmd_runner_fmt.as_list(),
                name=cmd_runner_fmt.as_list(),
            ),
        )

    def exists(self):
        with self.zpool_runner("subcommand name") as ctx:
            rc, stdout, stderr = ctx.run(subcommand="list", name=self.name)
        return rc == 0

    def validate_vdev_order(self, vdevs):
        if not any(vdev["type"].startswith("draid") for vdev in self.vdevs):
            return
        # A data stripe has no keyword to terminate a preceding group or role.
        saw_keyword = False
        saw_role = False
        for vdev in vdevs:
            if vdev["role"]:
                saw_role = True
            elif saw_role:
                self.module.fail_json(msg="List data vdevs before role vdevs when creating or adding dRAID groups")
            if vdev["type"] != "stripe" or vdev["role"]:
                saw_keyword = True
            elif saw_keyword:
                self.module.fail_json(msg="List data stripes before groups and roles when creating or adding vdevs")

    def create(self):
        self.validate_vdev_order(self.vdevs)
        if any(vdev["type"].startswith("draid") for vdev in self.vdevs):
            self.validate_draid([], self.normalize_vdevs(self.vdevs, resolve=True))
        with self.zpool_runner(
            "subcommand disable_new_features force dry_run pool_properties filesystem_properties mountpoint altroot temp_name name vdevs",
            check_rc=True,
        ) as ctx:
            rc, stdout, stderr = ctx.run(subcommand="create", dry_run=self.module.check_mode)
        self.changed = True
        if self.module.check_mode:
            return {"prepared": stdout}

    def destroy(self):
        if self.module.check_mode:
            self.changed = True
            return
        with self.zpool_runner("subcommand name", check_rc=True) as ctx:
            rc, stdout, stderr = ctx.run(subcommand="destroy")
        self.changed = True

    def list_pool_properties(self):
        with self.zpool_runner("subcommand scripted columns properties name", check_rc=True) as ctx:
            rc, stdout, stderr = ctx.run(
                subcommand="get",
                scripted=True,
                columns="property,value",
                properties="all",
            )

        props = {}
        for line in stdout.splitlines():
            prop, value = line.split("\t", 1)
            props[prop] = value
        return props

    def set_pool_properties_if_changed(self):
        current = self.list_pool_properties()
        before = {}
        after = {}
        for prop, value in self.pool_properties.items():
            if current.get(prop) != str(value):
                before[prop] = current.get(prop)
                if not self.module.check_mode:
                    with self.zpool_runner("subcommand assignment name", check_rc=True) as ctx:
                        rc, stdout, stderr = ctx.run(subcommand="set", assignment=f"{prop}={value}")
                after[prop] = str(value)
                self.changed = True
        return {"before": {"pool_properties": before}, "after": {"pool_properties": after}}

    def list_filesystem_properties(self):
        with self.zfs_runner("subcommand scripted columns properties name", check_rc=True) as ctx:
            rc, stdout, stderr = ctx.run(
                subcommand="get",
                scripted=True,
                columns="property,value",
                properties="all",
            )

        props = {}
        for line in stdout.splitlines():
            prop, value = line.split("\t", 1)
            props[prop] = value
        return props

    def set_filesystem_properties_if_changed(self):
        current = self.list_filesystem_properties()
        before = {}
        after = {}
        for prop, value in self.filesystem_properties.items():
            if current.get(prop) != str(value):
                before[prop] = current.get(prop)
                if not self.module.check_mode:
                    with self.zfs_runner("subcommand assignment name", check_rc=True) as ctx:
                        rc, stdout, stderr = ctx.run(subcommand="set", assignment=f"{prop}={value}")
                after[prop] = str(value)
                self.changed = True
        return {"before": {"filesystem_properties": before}, "after": {"filesystem_properties": after}}

    def resolve_device(self, device: str) -> str:
        path = Path(device)
        if not path.is_absolute():
            candidates = (Path(search_path, device) for search_path in DEVICE_SEARCH_PATHS)
            found = next((candidate for candidate in candidates if candidate.exists()), None)
            if found is None:
                return device
            path = found
        return str(path.resolve())

    def strip_partition(self, device: str) -> str:
        path = Path(device)
        for pattern in PARTITION_PATTERNS:
            match = pattern.match(path.name)
            if match:
                return str(path.with_name(match.group(1)))
        return device

    def base_device(self, device: str) -> str:
        if not device.startswith("/dev/") or device in self.desired_devices:
            return device
        return self.strip_partition(device)

    def status_devices(self):
        with self.zpool_runner("subcommand full_paths real_paths name", check_rc=True) as ctx:
            rc, stdout, stderr = ctx.run(subcommand="status", full_paths=True, real_paths=True)

        in_config = False
        saw_pool = False
        group_indent = None
        for line in stdout.splitlines():
            if not in_config:
                in_config = line.strip().startswith("config:")
                continue
            fields = line.split()
            if not fields:
                continue
            device = fields[0]
            if device == "errors:":
                break
            if not saw_pool:
                saw_pool = device == self.name
                continue
            indent = len(line) - len(line.lstrip())
            if group_indent is not None and indent <= group_indent:
                group_indent = None
            group_type = vdev_group_type(device)
            if group_type:
                group_indent = indent
            elif device.startswith("draid") and not DRAID_SPARE_RE.fullmatch(device):
                self.module.fail_json(msg=f"Unrecognized dRAID vdev in zpool status: {device}")
            yield device, group_type, group_indent is not None

    def get_current_layout(self):
        vdevs = []
        current = None
        role = None

        def flush_current(current):
            if current:
                vdevs.append(current)
            return None

        for device, group_type, grouped in self.status_devices():
            if device in ("logs", "cache", "spares", "special", "dedup"):
                current = flush_current(current)
                role = "spare" if device == "spares" else device.rstrip("s")
                continue

            if group_type:
                current = flush_current(current)
                current = {"type": group_type, "disks": []}
                if role:
                    current["role"] = role
                continue

            if device.startswith("/"):
                base_device = self.base_device(device)
                if current and not grouped:
                    current = flush_current(current)
                if current:
                    current["disks"].append(base_device)
                else:
                    entry = {"type": "stripe", "disks": [base_device]}
                    if role:
                        entry["role"] = role
                    vdevs.append(entry)
                continue

        flush_current(current)

        return vdevs

    def split_stripes(self, vdevs):
        split = []
        for vdev in vdevs:
            if vdev.get("type", "stripe") == "stripe":
                split.extend(dict(vdev, disks=[disk]) for disk in vdev["disks"])
            else:
                split.append(vdev)
        return split

    def normalize_vdev(self, vdev, resolve=False):
        alias = {"raidz": "raidz1", "draid": "draid1"}
        vdev_type = vdev.get("type", "stripe")
        disks = [self.resolve_device(disk) for disk in vdev["disks"]] if resolve else vdev["disks"]
        entry = {
            "type": alias.get(vdev_type, vdev_type),
            "disks": sorted(disks),
        }
        role = vdev.get("role")
        if role is not None:
            entry["role"] = role
        return entry

    def normalize_vdevs(self, vdevs, resolve=False):
        normalized = [self.normalize_vdev(vdev, resolve) for vdev in self.split_stripes(vdevs)]
        return sorted(normalized, key=lambda x: (x.get("role", ""), x["type"], x["disks"]))

    def validate_draid(self, current, desired):
        existing = {group_key(v) for v in current if v["type"].startswith("draid")}
        requested = {group_key(v) for v in desired if v["type"].startswith("draid")}
        if not existing and not requested:
            return
        if not existing <= requested:
            self.module.fail_json(msg="Changing or removing an existing dRAID group is unsupported")

        # A whole disk and its partitions cannot safely belong to separate groups.
        def disk_key(disk):
            return self.strip_partition(disk) if disk.startswith("/dev/") else disk

        current_groups = {group_key(v) for v in current}
        current_disks = {disk_key(disk) for vdev in current for disk in vdev["disks"]}
        existing_draid_disks = {
            disk_key(disk) for vdev in current if vdev["type"].startswith("draid") for disk in vdev["disks"]
        }
        seen = set()
        for vdev in desired:
            if vdev["type"].startswith("draid"):
                continue
            if group_key(vdev) not in current_groups and any(
                disk_key(disk) in existing_draid_disks for disk in vdev["disks"]
            ):
                self.module.fail_json(msg="Cannot reuse disks from an existing dRAID group")
            seen.update(vdev["disks"])
        seen_devices = {disk_key(disk) for disk in seen}
        for vdev in desired:
            if not vdev["type"].startswith("draid"):
                continue
            if group_key(vdev) not in existing and any(disk_key(disk) in current_disks for disk in vdev["disks"]):
                self.module.fail_json(msg="Cannot reuse existing pool disks for a new dRAID group")
            for disk in vdev["disks"]:
                if disk in seen or disk_key(disk) in seen or disk in seen_devices:
                    self.module.fail_json(msg="Cannot use a dRAID disk more than once")
                seen.add(disk)
                seen_devices.add(disk_key(disk))

    def diff_layout(self):
        current = self.normalize_vdevs(self.get_current_layout())
        desired = self.normalize_vdevs(self.vdevs, resolve=True)

        self.validate_draid(current, desired)

        before = {"vdevs": current}
        after = {"vdevs": desired}

        if current != desired:
            self.changed = True

        return {"before": before, "after": after}

    def add_vdevs(self, diff):
        invalid_properties = [k for k in self.pool_properties if k != "ashift"]
        if invalid_properties:
            self.module.warn(f"zpool add only supports 'ashift', ignoring: {invalid_properties}")

        current = self.normalize_vdevs(self.get_current_layout())
        if current != diff["before"]["vdevs"]:
            self.validate_draid(current, diff["after"]["vdevs"])
            if any(v["type"].startswith("draid") for v in diff["after"]["vdevs"]):
                self.module.fail_json(msg="Pool layout changed during dRAID reconciliation")
        current_groups = {group_key(v) for v in current}

        to_add = [
            vdev
            for vdev in self.split_stripes(self.vdevs)
            if group_key(self.normalize_vdev(vdev, resolve=True)) not in current_groups
        ]
        if not to_add:
            return {}

        self.validate_vdev_order(to_add)
        with self.zpool_runner("subcommand force dry_run pool_properties name vdevs", check_rc=True) as ctx:
            rc, stdout, stderr = ctx.run(
                subcommand="add",
                dry_run=self.module.check_mode,
                pool_properties={"ashift": self.pool_properties["ashift"]} if "ashift" in self.pool_properties else {},
                vdevs=to_add,
            )

        self.changed = True
        if self.module.check_mode:
            return {"prepared": stdout}

    def list_vdevs_with_names(self):
        vdevs = []
        current = None
        for device, group_type, grouped in self.status_devices():
            if current and current["type"] != "stripe" and not grouped:
                vdevs.append(current)
                current = None
            if group_type or device in ("cache", "logs", "spares"):
                if current:
                    vdevs.append(current)
                vdev_type = group_type or "stripe"
                if vdev_type.startswith("raidz"):
                    vdev_type = "raidz"
                current = {"name": device, "type": vdev_type, "disks": []}
                continue
            if device.startswith("/") and current:
                current["disks"].append(self.base_device(device))
                continue
            if device.startswith("/"):
                base_device = self.base_device(device)
                vdevs.append({"name": base_device, "type": "stripe", "disks": [base_device]})
        if current:
            vdevs.append(current)
        return vdevs

    def remove_vdevs(self, diff):
        current = self.list_vdevs_with_names()
        current_disks = {disk for vdev in current for disk in vdev["disks"]}
        desired_disks = self.desired_devices
        gone = current_disks - desired_disks
        if gone and any(v["type"].startswith("draid") for v in diff["after"]["vdevs"]):
            original_disks = {disk for v in diff["before"]["vdevs"] for disk in v["disks"]}
            if not gone <= original_disks:
                self.module.fail_json(msg="Pool layout changed during dRAID reconciliation")
        to_remove = [vdev["name"] for vdev in current if any(disk in gone for disk in vdev["disks"])]
        if any(vdev["type"].startswith("draid") and gone.intersection(vdev["disks"]) for vdev in current):
            self.module.fail_json(msg="Removing an existing dRAID group is unsupported")
        if not to_remove:
            return {}
        with self.zpool_runner("subcommand dry_run name vdev_name", check_rc=True) as ctx:
            rc, stdout, stderr = ctx.run(subcommand="remove", dry_run=self.module.check_mode, vdev_name=to_remove)
        self.changed = True
        if self.module.check_mode:
            return {"prepared": stdout}
        before = [vdev["name"] for vdev in current]
        after = [name for name in before if name not in to_remove]
        return {"before": {"vdevs": before}, "after": {"vdevs": after}}


def main():
    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type="str", required=True),
            state=dict(type="str", choices=["present", "absent"], default="present"),
            disable_new_features=dict(type="bool", default=False),
            force=dict(type="bool", default=False),
            pool_properties=dict(type="dict", default={}),
            filesystem_properties=dict(type="dict", default={}),
            mountpoint=dict(type="str"),
            altroot=dict(type="str"),
            temp_name=dict(type="str"),
            vdevs=dict(
                type="list",
                elements="dict",
                options=dict(
                    role=dict(
                        type="str",
                        choices=["log", "cache", "spare", "dedup", "special"],
                    ),
                    type=dict(
                        type="str",
                        choices=[
                            "stripe",
                            "mirror",
                            "raidz",
                            "raidz1",
                            "raidz2",
                            "raidz3",
                            "draid",
                            "draid1",
                            "draid2",
                            "draid3",
                        ],
                        default="stripe",
                    ),
                    disks=dict(
                        type="list",
                        elements="path",
                        required=True,
                    ),
                ),
            ),
        ),
        supports_check_mode=True,
    )

    name = module.params["name"]
    state = module.params["state"]
    disable_new_features = module.params["disable_new_features"]
    force = module.params["force"]
    pool_properties = module.params["pool_properties"]
    filesystem_properties = module.params["filesystem_properties"]
    mountpoint = module.params["mountpoint"]
    altroot = module.params["altroot"]
    temp_name = module.params["temp_name"]
    vdevs = module.params["vdevs"]

    for property_key in ("pool_properties", "filesystem_properties"):
        for key, value in list(module.params[property_key].items()):
            if isinstance(value, bool):
                module.params[property_key][key] = "on" if value else "off"

    if state != "absent" and vdevs is not None:
        for idx, vdev in enumerate(vdevs, start=1):
            disks = vdev.get("disks")
            if not isinstance(disks, list) or len(disks) == 0:
                module.fail_json(msg=f"vdev #{idx}: at least one disk is required (got: {disks!r})")

    result = dict(
        name=name,
        state=state,
    )

    zpool = Zpool(
        module,
        name,
        disable_new_features,
        force,
        pool_properties,
        filesystem_properties,
        mountpoint,
        altroot,
        temp_name,
        vdevs,
    )

    if state == "present":
        if zpool.exists():
            if vdevs is None:
                vdev_layout_diff = add_vdev_diff = remove_vdev_diff = {}
            else:
                vdev_layout_diff = zpool.diff_layout()
                add_vdev_diff = zpool.add_vdevs(vdev_layout_diff) or {}
                remove_vdev_diff = zpool.remove_vdevs(vdev_layout_diff) or {}
            pool_properties_diff = zpool.set_pool_properties_if_changed()
            filesystem_properties_diff = zpool.set_filesystem_properties_if_changed()

            before = {}
            after = {}
            for diff in (vdev_layout_diff, pool_properties_diff, filesystem_properties_diff):
                before.update(diff.get("before", {}))
                after.update(diff.get("after", {}))

            result["diff"] = {"before": before, "after": after}

            if module.check_mode:
                prepared = ""
                for diff in (add_vdev_diff, remove_vdev_diff):
                    if "prepared" in diff:
                        prepared += diff["prepared"] if not prepared else f"\n{diff['prepared']}"
                result["diff"]["prepared"] = prepared
        else:
            if vdevs is None:
                module.fail_json(msg=f"vdevs is required to create the pool {name}")
            if module.check_mode:
                result["diff"] = zpool.create()
            else:
                before_vdevs = []
                desired_vdevs = zpool.normalize_vdevs(zpool.vdevs)
                zpool.create()
                result["diff"] = {
                    "before": {"state": "absent", "vdevs": before_vdevs},
                    "after": {"state": state, "vdevs": desired_vdevs},
                }

    elif state == "absent":
        if zpool.exists():
            before_vdevs = zpool.get_current_layout()
            zpool.destroy()
            result["diff"] = {
                "before": {"state": "present", "vdevs": before_vdevs},
                "after": {"state": state, "vdevs": []},
            }
        else:
            result["diff"] = {}

    result["diff"]["before_header"] = name
    result["diff"]["after_header"] = name

    result["changed"] = zpool.changed
    module.exit_json(**result)


if __name__ == "__main__":
    main()
