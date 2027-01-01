# Copyright (c) 2022, Julien Riou <julien@riou.xyz>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import typing as t

import pytest

from ansible_collections.community.general.plugins.filter.time import ShortUnit, Unit, parse_unit, to_time_unit


def test_parse_unit() -> None:
    allowed_results = t.get_args(ShortUnit)
    for unit in t.get_args(Unit):
        assert parse_unit(unit) in allowed_results, f"Cannot parse {unit!r}"


@pytest.mark.parametrize(
    ("alias", "seconds"), [("hs", 3600), ("ds", 86400), ("ws", 604800), ("mos", 2592000), ("ys", 31536000)]
)
def test_plural_short_input_unit(alias: Unit, seconds: int) -> None:
    assert to_time_unit(f"2{alias}", "s") == 2 * seconds


@pytest.mark.parametrize(
    ("alias", "seconds"), [("hs", 3600), ("ds", 86400), ("ws", 604800), ("mos", 2592000), ("ys", 31536000)]
)
def test_plural_short_output_unit(alias: Unit, seconds: int) -> None:
    assert to_time_unit(f"{seconds}s", alias) == 1


def test_milliseconds_are_not_minutes() -> None:
    assert to_time_unit("2ms", "s") == 0.002
    assert to_time_unit("2m", "ms") == 120000


@pytest.mark.parametrize("unit", ["ss", "mss", "hss"])
def test_unknown_short_units(unit: str) -> None:
    assert parse_unit(unit) == unit
