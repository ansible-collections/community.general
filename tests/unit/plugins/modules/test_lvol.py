# Copyright (c) 2026, Contributors to the Ansible project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import lvol

RAID1 = """\
[bar_rimage_0];28;iwi-aor---
[bar_rimage_1];28;iwi-aor---
[bar_rmeta_0];4;ewi-aor---
[bar_rmeta_1];4;ewi-aor---
bar;28;rwi-a-r---
"""


@pytest.fixture
def run_lvol(mocker, capfd):
    mocker.patch.object(lvol.AnsibleModule, "get_bin_path", side_effect=lambda name, **kwargs: name)
    command = mocker.patch.object(lvol.AnsibleModule, "run_command")

    def run(vgs="foo;64;0;4", lvs=RAID1, size="100%VG", **params):
        command.side_effect = [(0, "LVM version: 2.03.16", ""), (0, vgs, ""), (0, lvs, ""), (0, "", "")]
        with set_module_args(dict(vg="foo", lv="bar", size=size, opts="-m1", **params)), pytest.raises(SystemExit):
            lvol.main()
        calls = [call.args[0] for call in command.call_args_list]
        assert [cmd[0] for cmd in calls[:3]] == ["lvm", "vgs", "lvs"]
        return json.loads(capfd.readouterr().out), calls[3:]

    return run


@pytest.mark.parametrize("check", [False, True])
@pytest.mark.parametrize("active", [False, True])
def test_full_raid1(run_lvol, check, active):
    result, commands = run_lvol(active=active, _ansible_check_mode=check)
    assert not result.get("failed"), result.get("msg")
    assert result["size"] == 28
    assert result["changed"] is (not active)
    assert commands == ([] if active or check else [["lvchange", "-an", "foo/bar"]])


@pytest.mark.parametrize(
    "vgs, lvs",
    [
        ("foo;68;0;4", RAID1 + "other;4;-wi-a-----"),
        ("foo;68;4;4", RAID1),
        ("foo;64;0;4", RAID1.replace("[bar_rmeta_1]", "[other_rmeta_1]")),
        ("foo;64;0;4", RAID1.replace("[bar_rimage_1]", "[bar_rimage_0]")),
        ("foo;64;0;4", RAID1.replace("rwi-a-r", "-wi-a--")),
        ("foo;64;0;4", RAID1.replace("rwi-a-r---", "rwi-a-r-p-")),
        ("foo;64;0;4", RAID1.replace("[bar_rmeta_0];4;ewi-aor---\n", "")),
    ],
)
def test_insufficient_space(run_lvol, vgs, lvs):
    result, commands = run_lvol(vgs=vgs, lvs=lvs)
    assert result["failed"]
    assert "Not enough free space left" in result["msg"]
    assert not commands


@pytest.mark.parametrize("size", ["28m", "+100%FREE"])
def test_raid1_usable_size(run_lvol, size):
    result, commands = run_lvol(size=size)
    assert result["size"] == 28
    assert not result["changed"]
    assert not commands
