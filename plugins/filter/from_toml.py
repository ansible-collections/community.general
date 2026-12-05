# Copyright (c) Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import tomllib
from collections.abc import Mapping

from ansible_collections.community.general.plugins.plugin_utils._typecheck import filter_type_checking


@filter_type_checking()
def from_toml(value: str) -> Mapping:
    return tomllib.loads(value)


class FilterModule:
    def filters(self):
        return {
            "from_toml": from_toml,
        }
