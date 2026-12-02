# Copyright (c) 2026, Christian Prentice <christian.prentice@proton.me>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest
from ansible.errors import AnsibleFilterError

from ansible_collections.community.general.plugins.filter.from_prettytable import from_prettytable

SAMPLE_TABLE = """
+----+-------+-------+
| id | name  | role  |
+----+-------+-------+
| 1  | Alice | admin |
| 2  | Bob   | user  |
+----+-------+-------+
"""

ALL_HRULES_TABLE = """
+----+-------+
| id | name  |
+----+-------+
| 1  | Alice |
+----+-------+
| 2  | Bob   |
+----+-------+
"""

EMPTY_ROWS_TABLE = """
+----+------+
| id | name |
+----+------+
+----+------+
"""


def test_from_prettytable_basic() -> None:
    expected = [
        {"id": "1", "name": "Alice", "role": "admin"},
        {"id": "2", "name": "Bob", "role": "user"},
    ]
    assert from_prettytable(SAMPLE_TABLE) == expected


def test_from_prettytable_all_hrules() -> None:
    expected = [
        {"id": "1", "name": "Alice"},
        {"id": "2", "name": "Bob"},
    ]
    assert from_prettytable(ALL_HRULES_TABLE) == expected


def test_from_prettytable_custom_headers() -> None:
    expected = [
        {"user_id": "1", "user_name": "Alice", "user_role": "admin"},
        {"user_id": "2", "user_name": "Bob", "user_role": "user"},
    ]
    assert from_prettytable(SAMPLE_TABLE, header_names=["user_id", "user_name", "user_role"]) == expected


def test_from_prettytable_empty() -> None:
    assert from_prettytable("") == []
    assert from_prettytable("   \n  ") == []
    assert from_prettytable(EMPTY_ROWS_TABLE) == []


@pytest.mark.parametrize(
    "invalid_input, match",
    [
        (123, "Input for from_prettytable must be a string"),
        ("| a | b |", "expected at least top border"),
        ("+---+\n| a |\n| 1 |\n+---+", "missing or malformed border lines"),
        ("+---+---+\n| a | b |\n+---+\n| 1 | 2 |\n+---+---+", "inconsistent column count in borders"),
        (
            "+---+---+\n| a | b |\n+---+---+\n+---+---+---+\n| 1 | 2 |\n+---+---+",
            "inconsistent column count in row border",
        ),
        ("+---+---+\n| a | b |\n+---+---+\nnot a row\n+---+---+", "Invalid PrettyTable row format"),
        ("+---+---+\n| a | b |\n+---+---+\n| 1 |\n+---+---+", "Column count mismatch"),
        ("+---+---+\n| a | a |\n+---+---+\n| 1 | 2 |\n+---+---+", "Duplicate column names"),
    ],
)
def test_from_prettytable_errors(invalid_input: object, match: str) -> None:
    with pytest.raises(AnsibleFilterError, match=match):
        from_prettytable(invalid_input)


def test_from_prettytable_invalid_header_names() -> None:
    with pytest.raises(AnsibleFilterError, match="header_names length"):
        from_prettytable(SAMPLE_TABLE, header_names=["only_one"])


@pytest.mark.parametrize("invalid_header_names", ["ab", [1, 2, 3]])
def test_from_prettytable_invalid_header_names_type(invalid_header_names: object) -> None:
    with pytest.raises(AnsibleFilterError, match="header_names must be a list of strings"):
        from_prettytable(SAMPLE_TABLE, header_names=invalid_header_names)
