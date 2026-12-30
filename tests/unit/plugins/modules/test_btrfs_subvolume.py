# Copyright (c) 2026, Alexei Znamensky <russoz@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import btrfs_subvolume

UUID = "b5e0a030-80f4-4731-bd1c-c6d0bd3dbc5e"


@pytest.fixture
def devices(tmp_path):
    """The same block device, by its kernel name and by a symlink such as those in /dev/mapper"""
    kernel = tmp_path / "dm-0"
    kernel.touch()
    symlink = tmp_path / "luks-data"
    symlink.symlink_to(kernel)
    return {"kernel": str(kernel), "symlink": str(symlink)}


@pytest.fixture
def run_module(mocker, capfd, tmp_path):
    mountpoint = str(tmp_path / "mnt")

    def _run(btrfs_device, findmnt_device, **params):
        state = {"mounted": False, "subvolumes": []}

        def run_command(self, command, **kwargs):
            command = [c.decode() if isinstance(c, bytes) else c for c in command]
            out = ""
            if command[0] == "mount":
                state["mounted"] = True
            elif command[0] == "umount":
                state["mounted"] = False
            elif command[0] == "findmnt":
                if not state["mounted"]:
                    return 1, "", ""
                out = (
                    f'TARGET="{mountpoint}" SOURCE="{findmnt_device}" FSTYPE="btrfs" OPTIONS="rw,subvolid=5,subvol=/"\n'
                )
            elif command[:3] == ["btrfs", "filesystem", "show"]:
                out = (
                    f"Label: 'data'  uuid: {UUID}\n"
                    "\tTotal devices 1 FS bytes used 144.00KiB\n"
                    f"\tdevid    1 size 1.00GiB used 126.38MiB path {btrfs_device}\n"
                )
            elif command[:3] == ["btrfs", "subvolume", "list"]:
                out = "ID\tgen\tparent\ttop level\tuuid\tpath\n--\t---\t------\t---------\t----\t----\n"
                for number, name in enumerate(state["subvolumes"], start=256):
                    out += f"{number}\t10\t5\t5\t-\t{name}\n"
            elif command[:3] == ["btrfs", "subvolume", "get-default"]:
                out = "ID 5 (FS_TREE)\n"
            elif command[:3] == ["btrfs", "subvolume", "create"]:
                state["subvolumes"].append(command[3][len(mountpoint) + 1 :])
            elif command[0] != "rmdir":
                raise AssertionError(f"unexpected command: {command}")
            return 0, out, ""

        mocker.patch("ansible.module_utils.basic.AnsibleModule.get_bin_path", lambda self, name, *args, **kwargs: name)
        mocker.patch("ansible.module_utils.basic.AnsibleModule.run_command", run_command)
        mocker.patch.object(btrfs_subvolume.tempfile, "mkdtemp", return_value=mountpoint)

        with set_module_args({"name": "/@nextcloud", "automount": True, **params}):
            with pytest.raises(SystemExit):
                btrfs_subvolume.main()
        return json.loads(capfd.readouterr().out)

    return _run


@pytest.mark.parametrize("findmnt_name", ["kernel", "symlink"])
@pytest.mark.parametrize("btrfs_name", ["kernel", "symlink"])
@pytest.mark.parametrize("criteria", ["uuid", "device_kernel", "device_symlink"])
def test_create_subvolume_device_names(run_module, devices, criteria, btrfs_name, findmnt_name):
    if criteria == "uuid":
        params = {"filesystem_uuid": UUID}
    else:
        params = {"filesystem_device": devices[criteria[len("device_") :]]}

    result = run_module(devices[btrfs_name], devices[findmnt_name], **params)

    assert not result.get("failed"), result
    assert result["changed"] is True
    assert result["target_subvolume_id"] == 256
    assert result["filesystem"]["devices"] == [devices[btrfs_name]]


def test_unrelated_device_does_not_match(run_module, devices, tmp_path):
    result = run_module(devices["symlink"], devices["kernel"], filesystem_device=str(tmp_path / "other"))

    assert result["failed"] is True
    assert "Found 0 filesystems matching criteria" in result["msg"]
