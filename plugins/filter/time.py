# Copyright (c) 2020, René Moser <mail@renemoser.net>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import re
import typing as t

from ansible.errors import AnsibleFilterError

from ansible_collections.community.general.plugins.plugin_utils._typecheck import filter_type_checking

ShortUnit = t.Literal[
    "ms",
    "s",
    "m",
    "h",
    "d",
    "w",
    "mo",
    "y",
]

Unit = t.Literal[
    # Short forms
    "ms",
    "s",
    "m",
    "h",
    "d",
    "w",
    "mo",
    "y",
    # Long forms
    "millisecond",
    "milliseconds",
    "msec",
    "msecs",
    "msecond",
    "mseconds",
    "sec",
    "secs",
    "second",
    "seconds",
    "hour",
    "hours",
    "min",
    "mins",
    "minute",
    "minutes",
    "day",
    "days",
    "week",
    "weeks",
    "month",
    "months",
    "year",
    "years",
]

UNIT_FACTORS: dict[ShortUnit, list[float]] = {
    "ms": [],
    "s": [1000],
    "m": [1000, 60],
    "h": [1000, 60, 60],
    "d": [1000, 60, 60, 24],
    "w": [1000, 60, 60, 24, 7],
    "mo": [1000, 60, 60, 24, 30],
    "y": [1000, 60, 60, 24, 365],
}


UNIT_TO_SHORT_FORM: dict[str, ShortUnit] = {
    "millisecond": "ms",
    "msec": "ms",
    "msecond": "ms",
    "sec": "s",
    "second": "s",
    "hour": "h",
    "min": "m",
    "minute": "m",
    "day": "d",
    "week": "w",
    "month": "mo",
    "year": "y",
}


def multiply(factors: list[float]) -> float:
    result: int | float = 1
    for factor in factors:
        result = result * factor
    return result


class KWArgs(t.TypedDict):
    year: t.NotRequired[float]
    month: t.NotRequired[float]


@filter_type_checking()
def to_time_unit(human_time: str, unit: Unit = "ms", *, year: float | None = None, month: float | None = None) -> float:
    """Return a time unit from a human readable string"""

    # No need to handle 0
    if human_time == "0":
        return 0

    unit_to_short_form = UNIT_TO_SHORT_FORM
    unit_factors = UNIT_FACTORS.copy()

    unit = unit_to_short_form.get(unit.rstrip("s"), unit)
    if unit not in unit_factors:
        # TODO: This should not happen; add tests to make sure this really doesn't happen,
        #       and remove this check / replace it with an assert or something like that
        raise AnsibleFilterError(
            f"to_time_unit() can not convert to the following unit: {unit}. Available units (singular or plural):"
            f"{', '.join(unit_to_short_form.keys())}. Available short units: {', '.join(unit_factors.keys())}"
        )

    if year is not None:
        unit_factors["y"] = unit_factors["y"][:-1] + [year]
    if month is not None:
        unit_factors["mo"] = unit_factors["mo"][:-1] + [month]

    result: float | int = 0
    time_re = re.compile(r"(-?\d+)(\w+)")
    for h_time_string in human_time.split():
        res = time_re.match(h_time_string)
        if not res:
            raise AnsibleFilterError(f"to_time_unit() can not interpret following string: {human_time}")

        h_time_int = int(res.group(1))
        h_time_unit = res.group(2)

        h_time_unit = unit_to_short_form.get(h_time_unit.rstrip("s"), h_time_unit)
        if h_time_unit not in unit_factors:
            raise AnsibleFilterError(f"to_time_unit() can not interpret following string: {human_time}")

        time_in_milliseconds = h_time_int * multiply(unit_factors[h_time_unit])
        result += time_in_milliseconds
    return round(result / multiply(unit_factors[unit]), 12)


@filter_type_checking()
def to_milliseconds(human_time: str, **kwargs: t.Unpack[KWArgs]) -> float:
    """Return milli seconds from a human readable string"""
    return to_time_unit(human_time, "ms", **kwargs)


@filter_type_checking()
def to_seconds(human_time: str, **kwargs: t.Unpack[KWArgs]) -> float:
    """Return seconds from a human readable string"""
    return to_time_unit(human_time, "s", **kwargs)


@filter_type_checking()
def to_minutes(human_time: str, **kwargs: t.Unpack[KWArgs]) -> float:
    """Return minutes from a human readable string"""
    return to_time_unit(human_time, "m", **kwargs)


@filter_type_checking()
def to_hours(human_time: str, **kwargs: t.Unpack[KWArgs]) -> float:
    """Return hours from a human readable string"""
    return to_time_unit(human_time, "h", **kwargs)


@filter_type_checking()
def to_days(human_time: str, **kwargs: t.Unpack[KWArgs]) -> float:
    """Return days from a human readable string"""
    return to_time_unit(human_time, "d", **kwargs)


@filter_type_checking()
def to_weeks(human_time: str, **kwargs: t.Unpack[KWArgs]) -> float:
    """Return weeks from a human readable string"""
    return to_time_unit(human_time, "w", **kwargs)


@filter_type_checking()
def to_months(human_time: str, **kwargs: t.Unpack[KWArgs]) -> float:
    """Return months from a human readable string"""
    return to_time_unit(human_time, "mo", **kwargs)


@filter_type_checking()
def to_years(human_time: str, **kwargs: t.Unpack[KWArgs]) -> float:
    """Return years from a human readable string"""
    return to_time_unit(human_time, "y", **kwargs)


class FilterModule:
    """Ansible time jinja2 filters"""

    def filters(self):
        return {
            "to_time_unit": to_time_unit,
            "to_milliseconds": to_milliseconds,
            "to_seconds": to_seconds,
            "to_minutes": to_minutes,
            "to_hours": to_hours,
            "to_days": to_days,
            "to_weeks": to_weeks,
            "to_months": to_months,
            "to_years": to_years,
        }
