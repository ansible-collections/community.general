# Copyright (c) 2026, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import lxc_container


def run_module(capsys, *, expect_failure=False, **options):
    with set_module_args({"name": "runner", "container_config": ["lxc.net.0.link = br1"], **options}):
        with pytest.raises(SystemExit) as exc:
            lxc_container.main()
    result = json.loads(capsys.readouterr().out)
    assert exc.value.code == (1 if expect_failure else 0), result
    return result


@pytest.mark.parametrize("existing", [False, True], ids=["new", "stopped"])
@pytest.mark.parametrize(
    "options, default_bridge_available",
    [
        pytest.param({}, True, id="default"),
        pytest.param({}, False, id="missing-default-bridge"),
        pytest.param({"config_before_start": True}, False, id="before-start"),
    ],
)
def test_start_config(mocker, tmp_path, capsys, existing, options, default_bridge_available):
    config = tmp_path / "config"
    initial = "lxc.net.0.type = veth\nlxc.net.0.link = lxcbr0\n"
    configured = initial + "lxc.net.0.link = br1\n"
    if existing:
        config.write_text(initial)

    def create(command):
        config.write_text(initial)
        return 0, "", ""

    starts = []

    def start():
        starts.append(config.read_text())
        links = [line for line in starts[-1].splitlines() if line.startswith("lxc.net.0.link = ")]
        if not default_bridge_available and links[-1] != "lxc.net.0.link = br1":
            return False
        container.state = "RUNNING"
        return True

    def stop():
        container.state = "STOPPED"

    mocker.patch.object(lxc_container, "HAS_LXC", True)
    lxc = mocker.patch.object(lxc_container, "lxc", create=True)
    lxc.list_containers.side_effect = lambda config_path: ["runner"] if config.exists() else []
    container = lxc.Container.return_value
    container.config_file_name = str(config)
    container.state = "STOPPED"
    container.init_pid = 123
    container.get_interfaces.return_value = []
    container.get_ips.return_value = []
    container.start.side_effect = start
    container.stop.side_effect = stop
    mocker.patch.object(lxc_container.time, "sleep")
    mocker.patch.object(lxc_container.AnsibleModule, "get_bin_path", return_value="/usr/bin/lxc-create")
    run_command = mocker.patch.object(lxc_container.AnsibleModule, "run_command", side_effect=create)

    if not default_bridge_available and not options:
        result = run_module(capsys, expect_failure=True)
        assert "failed to start" in result["msg"]
        assert starts and all(snapshot == initial for snapshot in starts)
        assert config.read_text() == initial
        return

    assert run_module(capsys, **options)["changed"] is True
    assert starts == ([configured] if options else [initial, configured])
    assert config.read_text() == configured

    assert run_module(capsys, **options)["changed"] is False
    assert config.read_text() == configured
    assert container.start.call_count == (1 if options else 2)
    assert container.stop.call_count == (0 if options else 1)
    assert run_command.call_count == (0 if existing else 1)
