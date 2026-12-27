# Copyright (c) 2026, Alexei Znamensky (russoz@gmail.com)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from pathlib import PurePosixPath

import pytest

from ansible_collections.community.general.plugins.modules import zpool

from .uthelper import RunCommandMock, UTHelper

SYMLINKS = {
    "/dev/disk/by-id/ata-DISK_B": "/dev/sdb",
    "/dev/disk/by-id/ata-DISK_B-part1": "/dev/sdb1",
    "/dev/disk/by-id/ata-DISK_D": "/dev/sdd",
}

DEVICES = {"/dev/sdb", "/dev/sdb1", "/dev/sdc", "/dev/sdd"} | set(SYMLINKS)


class FakePath(PurePosixPath):
    def exists(self):
        return str(self) in DEVICES

    def resolve(self):
        return FakePath(SYMLINKS.get(str(self), str(self)))


@pytest.fixture(autouse=True)
def fake_devices(mocker):
    mocker.patch.object(zpool, "Path", FakePath)


UTHelper.from_module(zpool, __name__, mocks=[RunCommandMock])


@pytest.mark.parametrize(
    "name, layout_type, named_type",
    [
        ("draid1:2d:6c:1s-10", "draid1", "draid1"),
        ("draid2:2d:6c:1s-10", "draid2", "draid2"),
        ("draid3:2d:6c:1s-10", "draid3", "draid3"),
        ("mirror-0", "mirror", "mirror"),
        ("raidz2-0", "raidz2", "raidz"),
    ],
)
def test_group_followed_by_stripe(mocker, name, layout_type, named_type):
    disks = [f"/dev/sd{letter}" for letter in "bcdefg"]
    status = f"config:\n  tank ONLINE\n    {name} ONLINE\n"
    status += "".join(f"      {disk}1 ONLINE\n" for disk in disks)
    status += "    /dev/sdh1 ONLINE\n"

    runner = mocker.patch.object(zpool, "CmdRunner").return_value
    runner.return_value.__enter__.return_value.run.return_value = (0, status, "")
    pool = zpool.Zpool(mocker.Mock(), "tank", False, False, {}, {}, None, None, None, [])

    assert pool.get_current_layout() == [
        {"type": layout_type, "disks": disks},
        {"type": "stripe", "disks": ["/dev/sdh"]},
    ]
    assert pool.list_vdevs_with_names() == [
        {"name": name, "type": named_type, "disks": disks},
        {"name": "/dev/sdh", "type": "stripe", "disks": ["/dev/sdh"]},
    ]


@pytest.mark.parametrize("name", ["draid4-0", "draid1:2d:4c-0", "draid1:2d:4c:1s-0junk", "draid1-0-0", "/dev/draid1-0"])
def test_not_draid_group(name):
    assert zpool.vdev_group_type(name) is None
