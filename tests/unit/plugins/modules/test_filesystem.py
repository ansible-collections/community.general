# Copyright (c) 2026 Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from unittest.mock import Mock

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    exit_json,
    fail_json,
    set_module_args,
)

from ansible_collections.community.general.plugins.modules import filesystem


class ModuleExit(Exception):
    pass


@pytest.mark.parametrize("fs_class", [filesystem.Ext2, filesystem.Ext3, filesystem.Ext4])
@pytest.mark.parametrize("block_size", [1024, 2048, 4096])
@pytest.mark.parametrize("extra_blocks", [0, 1])
@pytest.mark.parametrize("check_mode", [False, True])
@pytest.mark.parametrize("compare_disk_blocks", [False, True])
def test_ext_growth_change_detection(fs_class, block_size, extra_blocks, check_mode, compare_disk_blocks):
    module = Mock()
    module.check_mode = check_mode
    module.params = dict(
        state="present",
        fstype=fs_class.__name__.lower(),
        dev="/dev/test",
        opts=None,
        force=False,
        resizefs=True,
        resize_compare_disk_blocks=compare_disk_blocks,
        uuid=None,
        label=None,
    )
    module.exit_json.side_effect = ModuleExit
    module.get_bin_path.side_effect = lambda name, **kwargs: name
    info_calls = 0

    def run_command(args, **kwargs):
        nonlocal info_calls
        if args[0] == "tune2fs":
            info_calls += 1
            block_count = 100 + (extra_blocks if info_calls > 1 else 0)
            return 0, f"Block count: {block_count}\nBlock size: {block_size}\n", ""
        return 0, "resize output", ""

    module.run_command.side_effect = run_command
    device = Mock()
    device.size.return_value = (100 + extra_blocks) * block_size + block_size - 1
    fs = fs_class(module)

    if check_mode or (compare_disk_blocks and not extra_blocks):
        with pytest.raises(ModuleExit):
            fs.grow(device)
        assert module.exit_json.call_args.kwargs["changed"] is (bool(extra_blocks) or not compare_disk_blocks)
        assert module.run_command.call_count == (1 if check_mode else 3)
    else:
        assert fs.grow(device) == "resize output"
        assert module.run_command.call_count == (3 if compare_disk_blocks else 2)
        assert module.run_command.call_args_list[1].args[0] == ["resize2fs", str(device)]


@pytest.mark.parametrize(
    "options, changed",
    [({}, True), ({"resize_compare_disk_blocks": False}, True), ({"resize_compare_disk_blocks": True}, False)],
)
def test_main_ext_resize_option(options, changed, tmp_path, monkeypatch, patch_ansible_module_uthelper):
    image = tmp_path / "ext.img"
    with image.open("wb") as stream:
        stream.truncate(409599)

    def run_command(self, args, **kwargs):
        if args[0] == "blkid":
            return 0, "ext4\n", ""
        if args[0] == "tune2fs":
            return 0, "Block count: 99\nBlock size: 4096\n", ""
        pytest.fail(f"Unexpected command in check mode: {args}")

    monkeypatch.setattr(filesystem.AnsibleModule, "get_bin_path", lambda self, name, **kwargs: name)
    monkeypatch.setattr(filesystem.AnsibleModule, "run_command", run_command)
    monkeypatch.setattr(filesystem.AnsibleModule, "exit_json", exit_json)
    with patch_ansible_module_uthelper(
        dict(dev=str(image), fstype="ext4", resizefs=True, _ansible_check_mode=True, **options)
    ):
        with pytest.raises(AnsibleExitJson) as result:
            filesystem.main()
    assert result.value.args[0]["changed"] is changed


@pytest.fixture
def image(tmp_path):
    path = tmp_path / "fs.img"
    path.touch()
    return str(path)


@pytest.fixture
def blkid_type():
    # Override in a test with @pytest.mark.parametrize("blkid_type", [...])
    return None


@pytest.fixture
def module_mocks(mocker, blkid_type):
    def run_command(args, **kwargs):
        if args[0] == "blkid":
            return (0, f"{blkid_type}\n", "") if blkid_type else (2, "", "")
        return 0, "", ""

    mocks = dict(
        exit_json=exit_json,
        fail_json=fail_json,
        get_bin_path=mocker.MagicMock(side_effect=lambda name, **kwargs: name),
        run_command=mocker.MagicMock(side_effect=run_command),
    )
    mocker.patch.multiple(filesystem.AnsibleModule, **mocks)
    return mocks


@pytest.fixture
def run_module(module_mocks):
    def _run(**params):
        with set_module_args(params):
            with pytest.raises((AnsibleExitJson, AnsibleFailJson)) as result:
                filesystem.main()
        commands = [call.args[0] for call in module_mocks["run_command"].call_args_list]
        return result.value.args[0], commands

    return _run


@pytest.mark.parametrize("check_mode", [False, True])
def test_main_exfat_create(check_mode, image, run_module):
    result, commands = run_module(dev=image, fstype="exfat", _ansible_check_mode=check_mode)

    assert result["changed"] is True
    assert (["mkfs.exfat", image] in commands) is not check_mode


@pytest.mark.parametrize("blkid_type", ["exfat"])
def test_main_exfat_existing_is_unchanged(image, run_module):
    result, commands = run_module(dev=image, fstype="exfat")

    assert result["changed"] is False
    assert not any(command[0] == "mkfs.exfat" for command in commands)


@pytest.mark.parametrize("blkid_type", ["ext4"])
def test_main_exfat_does_not_overwrite_other_filesystem(image, run_module):
    result, commands = run_module(dev=image, fstype="exfat")

    assert "already used as ext4" in result["msg"]
    assert not any(command[0] == "mkfs.exfat" for command in commands)


@pytest.mark.parametrize("blkid_type", ["exfat"])
def test_main_exfat_resize_is_not_supported(image, run_module):
    result, commands = run_module(dev=image, fstype="exfat", resizefs=True)

    assert "does not support resizing exfat" in result["msg"]
    assert not any(command[0] == "mkfs.exfat" for command in commands)


@pytest.mark.parametrize("blkid_type", ["exfat"])
def test_main_exfat_absent_wipes_nested_dos(image, run_module):
    result, commands = run_module(dev=image, state="absent")

    assert result["changed"] is True
    assert [command for command in commands if command[0] == "wipefs"] == [
        ["wipefs", "--all", image],
        ["wipefs", "--all", "--force", "--types", "dos", image],
    ]


@pytest.mark.parametrize("blkid_type", ["exfat"])
def test_main_exfat_absent_check_mode_wipes_nothing(image, run_module):
    result, commands = run_module(dev=image, state="absent", _ansible_check_mode=True)

    assert result["changed"] is True
    assert not any(command[0] == "wipefs" for command in commands)


@pytest.mark.parametrize("blkid_type", ["ext4", "crypto_LUKS"])
@pytest.mark.parametrize("params", [{}, {"fstype": "exfat"}])
def test_main_absent_other_filesystem_is_not_forced(params, image, run_module):
    result, commands = run_module(dev=image, state="absent", **params)

    assert result["changed"] is True
    assert [command for command in commands if command[0] == "wipefs"] == [["wipefs", "--all", image]]


@pytest.mark.parametrize("blkid_type, tool", [("btrfs", "mkfs.btrfs"), ("f2fs", "mkfs.f2fs"), ("LVM2_member", "pvs")])
def test_main_absent_needs_only_wipefs(tool, image, run_module, module_mocks):
    result, commands = run_module(dev=image, state="absent")

    assert result["changed"] is True
    assert tool not in [call.args[0] for call in module_mocks["get_bin_path"].call_args_list]
    assert [command for command in commands if command[0] == "wipefs"] == [["wipefs", "--all", image]]


@pytest.mark.parametrize("fstype", ["fat", "vfat"])
@pytest.mark.parametrize("available", [{"mkfs.fat"}, {"mkfs.vfat"}, {"mkfs.fat", "mkfs.vfat"}])
def test_fat_create(fstype, available, image, run_module, module_mocks, mocker):
    mocker.patch.object(filesystem.platform, "system", return_value="Linux")

    def get_bin_path(name, **kwargs):
        return name if name in available or name == "blkid" else None

    module_mocks["get_bin_path"].side_effect = get_bin_path
    result, commands = run_module(dev=image, fstype=fstype, opts="-F 32")

    assert result["changed"] is True
    expected = f"mkfs.{fstype}" if len(available) == 2 else next(iter(available))
    assert commands[1:] == [[expected, "-F", "32", image]]


def test_fat_freebsd(image, run_module, mocker):
    mocker.patch.object(filesystem.platform, "system", return_value="FreeBSD")
    result, commands = run_module(dev=image, fstype="fat")

    assert result["changed"] is True
    assert commands[-1] == ["newfs_msdos", image]


@pytest.mark.parametrize("state, resize", [("present", False), ("present", True), ("absent", False)])
def test_fat_existing_vfat(state, resize, image, run_module, module_mocks):
    module_mocks["run_command"].side_effect = [(0, "vfat\n", ""), (0, "FAT\nSize: 4096\n", "")]
    result, commands = run_module(dev=image, fstype="fat", state=state, resizefs=resize)

    assert result["changed"] is (state == "absent")
    assert not any(call.args[0].startswith("mkfs") for call in module_mocks["get_bin_path"].call_args_list)
    if resize:
        assert commands[1:] == [["fatresize", "--info", image]]
    elif state == "absent":
        assert commands[1:] == [["wipefs", "--all", image]]
    else:
        assert not commands[1:]
