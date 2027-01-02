# Copyright (c) 2027, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import launchd


@pytest.fixture
def launchctl(mocker):
    path = "/Library/LaunchAgents/My Worker.plist"
    mocker.patch.object(launchd.Plist, "_Plist__find_service_plist", return_value=path)
    mocker.patch.object(launchd.Plist, "_Plist__read_plist_file", return_value={})
    mocker.patch.object(launchd, "sleep")
    mocker.patch.object(launchd.AnsibleModule, "get_bin_path", return_value="/bin/launchctl")
    return mocker.patch.object(launchd.AnsibleModule, "run_command", return_value=(0, "42\t0\tworker\n", ""))


@pytest.mark.parametrize(
    ("options", "flags"),
    [({}, []), ({"session": "Background"}, ["-S", "Background"]), ({"session": "a -w"}, ["-S", "a -w"])],
)
def test_restart_session(mocker, launchctl, capsys, options, flags):
    path = "/Library/LaunchAgents/My Worker.plist"
    with set_module_args({"name": "worker", "state": "restarted", **options}), pytest.raises(SystemExit):
        launchd.main()

    assert json.loads(capsys.readouterr().out)["changed"]
    listing = mocker.call(["/bin/launchctl", "list"])
    assert launchctl.call_args_list == [
        listing,
        listing,
        listing,
        mocker.call(["/bin/launchctl", "unload", *flags, path]),
        mocker.call(["/bin/launchctl", "load", *flags, path]),
        mocker.call(["/bin/launchctl", "start", "worker"]),
        listing,
    ]


def test_stop_ignores_session(launchctl, capsys):
    pid = "42"

    def run_command(command):
        nonlocal pid
        if command[1] == "stop":
            pid = "-"
            return 0, "", ""
        return 0, f"{pid}\t0\tworker\n", ""

    launchctl.side_effect = run_command
    with set_module_args({"name": "worker", "state": "stopped", "session": "Background"}), pytest.raises(SystemExit):
        launchd.main()

    assert json.loads(capsys.readouterr().out)["changed"]
    launchctl.assert_any_call(["/bin/launchctl", "stop", "worker"])
    assert all("-S" not in call.args[0] for call in launchctl.call_args_list)
