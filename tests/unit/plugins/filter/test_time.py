# Copyright (c) 2022, Julien Riou <julien@riou.xyz>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import typing as t

from ansible_collections.community.general.plugins.filter.time import ShortUnit, Unit, parse_unit


def test_parse_unit() -> None:
    allowed_results = t.get_args(ShortUnit)
    for unit in t.get_args(Unit):
        assert parse_unit(unit) in allowed_results, f"Cannot parse {unit!r}"
