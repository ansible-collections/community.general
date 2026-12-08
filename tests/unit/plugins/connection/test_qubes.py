# Copyright (c) 2026, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from io import StringIO

from ansible.playbook.play_context import PlayContext
from ansible.plugins.loader import connection_loader


def _make_conn():
    play_context = PlayContext()
    play_context.shell = "sh"
    play_context.remote_addr = "test-vm"
    return connection_loader.get("community.general.qubes", play_context, StringIO())


def test_qubes_command_passes_no_gui(mocker):
    popen = mocker.patch("ansible_collections.community.general.plugins.connection.qubes.subprocess.Popen")
    proc = popen.return_value
    proc.returncode = 0
    proc.communicate.return_value = (b"", b"")

    conn = _make_conn()
    conn._qubes("echo hi")

    assert b"--no-gui" in popen.call_args.args[0]


def test_fetch_file_command_passes_no_gui(mocker):
    popen = mocker.patch("ansible_collections.community.general.plugins.connection.qubes.subprocess.Popen")
    proc = popen.return_value
    proc.returncode = 0
    proc.communicate.return_value = (b"", b"")
    mocker.patch("builtins.open", mocker.mock_open())

    conn = _make_conn()
    conn.fetch_file("/src", "/dst")

    assert "--no-gui" in popen.call_args.args[0]
