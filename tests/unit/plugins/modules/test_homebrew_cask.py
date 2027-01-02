# Copyright (c) Ansible project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    exit_json,
    set_module_args,
)

from ansible_collections.community.general.plugins.module_utils._homebrew import (
    HomebrewValidate,
)
from ansible_collections.community.general.plugins.modules import homebrew_cask
from ansible_collections.community.general.plugins.modules.homebrew_cask import (
    HomebrewCask,
)


def test_valid_cask_names():
    brew_cask_names = ["visual-studio-code", "firefox"]
    for name in brew_cask_names:
        assert HomebrewCask.valid_cask(name)


def test_homebrew_version(mocker):
    # NB: HomebrewCask._get_brew_version() caches its result on the instance, so
    # brew_version is reset before each case below -- otherwise every iteration after
    # the first would just return the first case's cached value without actually
    # exercising the regex (as the previous version of this test did: it only ever
    # verified the first case below).
    brew_versions = {
        "Homebrew 4.1.0": "4.1.0",
        # A placeholder version (e.g. a shallow git clone) is deliberately treated as
        # "newer than anything we'd otherwise compare against" -- see _get_brew_version.
        "Homebrew >=4.1.0 (shallow or no git repository)": "99.0.0",
        "Homebrew 4.1.0-dirty": "4.1.0",
        # Some Homebrew builds report more than three dot-separated version segments.
        "Homebrew 4.6.13.1-custom-18-gabcdef0": "4.6.13.1",
    }
    module = mocker.Mock()

    mocker.patch.object(HomebrewCask, "valid_module", return_value=True)
    mocker.patch.object(HomebrewValidate, "valid_path", return_value=True)
    mocker.patch.object(HomebrewValidate, "valid_brew_path", return_value=True)

    homebrewcask = HomebrewCask(module=module)
    for version, expected in brew_versions.items():
        homebrewcask.brew_version = None
        module.run_command.return_value = (0, version, "")
        assert homebrewcask._get_brew_version() == expected


@pytest.fixture
def run_casks(mocker):
    mocker.patch.object(HomebrewValidate, "valid_path", return_value=True)
    mocker.patch.object(HomebrewValidate, "valid_brew_path", return_value=True)
    mocker.patch.object(homebrew_cask.AnsibleModule, "get_bin_path", return_value="/bin/brew")
    mocker.patch.object(homebrew_cask.AnsibleModule, "exit_json", exit_json)

    def run(run_command, **params):
        mocker.patch.object(homebrew_cask.AnsibleModule, "run_command", side_effect=run_command)
        with set_module_args(params), pytest.raises(AnsibleExitJson) as result:
            homebrew_cask.main()
        return result.value.args[0]

    return run


@pytest.mark.parametrize("check_mode", [False, True])
@pytest.mark.parametrize(
    "state, action",
    [("present", "install"), ("absent", "uninstall"), ("latest", "upgrade")],
)
def test_mixed_casks(run_casks, state, action, check_mode):
    installed = {"iterm2"} if state == "present" else {"firefox", "slack"}
    if state == "latest":
        installed.add("iterm2")
    mutations = []

    def run_command(cmd, **kwargs):
        if cmd[1] == "--version":
            return 0, "Homebrew 4.1.0", ""
        name = cmd[-1]
        if cmd[1] == "list":
            return int(name not in installed), "", ""
        if cmd[1] == "outdated":
            return 0, name if name != "iterm2" else "", ""
        assert not check_mode
        assert cmd[1:] == [action, "--cask", name]
        mutations.append(name)
        if state == "absent":
            installed.remove(name)
        else:
            installed.add(name)
        return 0, "", ""

    result = run_casks(run_command, name=["firefox", "iterm2", "slack"], state=state, _ansible_check_mode=check_mode)
    assert result["changed"] is True
    assert result["changed_pkgs"] == ["firefox", "slack"]
    assert result["unchanged_pkgs"] == ["iterm2"]
    assert result["msg"] == "Changed: 2, Unchanged: 1"
    assert mutations == ([] if check_mode else ["firefox", "slack"])


@pytest.mark.parametrize(
    "check_mode, output, expected",
    [
        (True, "", []),
        (False, "", []),
        (False, "==> no casks to upgrade", []),
        (
            False,
            "==> Upgrading 2 outdated packages:\n==> Upgrading firefox\n==> Upgrading Cask slack",
            ["firefox", "slack"],
        ),
    ],
)
def test_upgrade_all_casks(run_casks, check_mode, output, expected):
    def run_command(cmd, **kwargs):
        assert not check_mode
        if cmd[1] == "--version":
            return 0, "Homebrew 4.1.0", ""
        assert cmd[1:] == ["upgrade", "--cask"]
        return 0, output, ""

    result = run_casks(run_command, upgrade_all=True, _ansible_check_mode=check_mode)
    assert result["changed"] is (check_mode or bool(expected))
    assert result["changed_pkgs"] == expected
    assert result["unchanged_pkgs"] == []


@pytest.mark.parametrize("installed", [False, True])
def test_single_cask_check_mode(run_casks, installed):
    def run_command(cmd, **kwargs):
        if cmd[1] == "--version":
            return 0, "Homebrew 4.1.0", ""
        assert cmd[1:] == ["list", "--cask", "firefox"]
        return int(not installed), "", ""

    result = run_casks(run_command, name=["firefox"], _ansible_check_mode=True)
    assert result["changed"] is not installed
    assert result["msg"] == ("Cask already installed: firefox" if installed else "Cask would be installed: firefox")
    assert result["changed_pkgs"] == ([] if installed else ["firefox"])
    assert result["unchanged_pkgs"] == (["firefox"] if installed else [])


@pytest.mark.parametrize("check_mode", [False, True])
def test_duplicate_legacy_cask(run_casks, check_mode):
    installed = []

    def run_command(cmd, **kwargs):
        if cmd[1] == "--version":
            return 0, "Homebrew 2.5.0", ""
        if cmd[1:3] == ["cask", "list"]:
            return int(cmd[-1] not in installed), "", ""
        assert not check_mode
        assert cmd[1:] == ["cask", "install", "firefox"]
        installed.append(cmd[-1])
        return 0, "", ""

    result = run_casks(run_command, name=["firefox", "firefox"], _ansible_check_mode=check_mode)
    assert result["changed"] is True
    assert result["changed_pkgs"] == ["firefox"]
    assert result["unchanged_pkgs"] == []
    assert installed == ([] if check_mode else ["firefox"])
