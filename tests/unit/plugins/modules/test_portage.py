# Copyright (c) 2026 Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    exit_json,
)

from ansible_collections.community.general.plugins.modules import portage


@pytest.mark.parametrize(
    "options, expected",
    [
        ({}, []),
        ({"with_test_deps": True}, ["--with-test-deps", "y"]),
        ({"with_test_deps": False}, ["--with-test-deps", "n"]),
        ({"withbdeps": True, "with_test_deps": True}, ["--with-bdeps", "y", "--with-test-deps", "y"]),
    ],
)
def test_emerge_dependency_options(options, expected, monkeypatch, patch_ansible_module_uthelper):
    commands = []

    def run_command(self, args, **kwargs):
        commands.append(args)
        return 0, "", ""

    monkeypatch.setattr(portage, "HAS_PORTAGE", True)
    monkeypatch.setattr(portage.AnsibleModule, "get_bin_path", lambda self, name, **kwargs: name)
    monkeypatch.setattr(portage.AnsibleModule, "run_command", run_command)
    monkeypatch.setattr(portage.AnsibleModule, "exit_json", exit_json)
    with patch_ansible_module_uthelper(dict(package="@world", **options)):
        with pytest.raises(AnsibleExitJson):
            portage.main()

    assert commands == [["emerge", "--noreplace", *expected, "--ask=n", "@world"]]
