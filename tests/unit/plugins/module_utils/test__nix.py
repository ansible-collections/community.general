# Copyright (c) 2026, Travis Beale (@travisbeale)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from ansible_collections.community.general.plugins.module_utils._nix import run_nix


def test_run_nix(mocker):
    module = mocker.Mock()
    module.run_command.return_value = (0, "output", "building...\nwarning: inner warning: keep this")
    assert run_nix(module, "/bin/nix-channel", ["--add", "file:///tmp/$archive"]) == "output"
    module.run_command.assert_called_once_with(
        ["/bin/nix-channel", "--add", "file:///tmp/$archive"], check_rc=True, expand_user_and_vars=False
    )
    module.warn.assert_called_once_with("inner warning: keep this")
