# Copyright (c) 2027, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest
from ansible.module_utils import basic
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    exit_json,
    fail_json,
    set_module_args,
)

from ansible_collections.community.general.plugins.modules import iptables_state

SAVED = "*filter\n:INPUT ACCEPT [0:0]\n:FORWARD ACCEPT [0:0]\n:OUTPUT ACCEPT [0:0]\nCOMMIT\n"
RESTORE_ERROR = "iptables-restore v1.8.10 (nf_tables): Chain 'WEBCHAIN' does not exist\n"
LOCK_MESSAGE = (
    "Another app is currently holding the xtables lock; still 9s 0us time ahead to have a chance to grab the lock...\n"
)


def run_module(mocker, tmp_path, restore_result, **extra):
    """Restore a file, with restore_result returned by every iptables-restore call without --test."""
    source = tmp_path / "iptables.rules"
    source.write_text(SAVED)
    restores = []

    def run_command(self, cmd, **kwargs):
        if cmd[0] == "iptables-restore" and "--test" not in cmd:
            restores.append(cmd[-1])
            return restore_result
        return 0, SAVED if cmd[0] == "iptables-save" else "", ""

    mocker.patch.multiple(
        basic.AnsibleModule,
        exit_json=exit_json,
        fail_json=fail_json,
        get_bin_path=lambda self, arg, *args, **kwargs: arg,
        run_command=run_command,
    )
    with set_module_args({"path": str(source), "state": "restored", **extra}):
        with pytest.raises((AnsibleExitJson, AnsibleFailJson)) as exc:
            iptables_state.main()
    return exc.value.args[0], restores


def test_restore_error(mocker, tmp_path):
    # iptables-nft-restore --test accepts rules that the real restore rejects
    result, restores = run_module(mocker, tmp_path, (2, "", RESTORE_ERROR))
    assert result["failed"] is True
    assert result["applied"] is False
    assert result["rc"] == 2
    assert result["msg"] == RESTORE_ERROR
    assert len(restores) == 1


def test_restore_error_rolls_back(mocker, tmp_path):
    backup = tmp_path / "backup"
    (tmp_path / "backup.starter").touch()
    result, restores = run_module(mocker, tmp_path, (2, "", RESTORE_ERROR), _back=str(backup), _timeout=1)
    assert result["failed"] is True
    assert result["msg"] == RESTORE_ERROR
    assert restores == [str(tmp_path / "iptables.rules"), str(backup)]


def test_restore_waited_for_lock(mocker, tmp_path):
    result, restores = run_module(mocker, tmp_path, (0, "", LOCK_MESSAGE), wait=10)
    assert result["applied"] is True
