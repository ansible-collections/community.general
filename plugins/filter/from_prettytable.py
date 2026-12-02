# Copyright (c) 2026, Christian Prentice <christian.prentice@proton.me>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
name: from_prettytable
short_description: Convert PrettyTable ASCII table output into a list of dictionaries
version_added: 14.2.0
author:
  - Christian Prentice (@christianprentice)
description:
  - Parses an ASCII table formatted in C(PrettyTable) style (such as C(mysql) or C(openstack) CLI output) into a list of dictionaries.
  - Empty strings or tables containing no data rows return an empty list.
  - Only single-line cells are supported. Tables with cells that span multiple lines, or cells containing a C(|) character, cannot be parsed.
  - The table must have a top border, a border below the header row, and a bottom border.
options:
  _input:
    description:
      - The ASCII table string to parse.
    type: string
    required: true
  header_names:
    description:
      - Custom list of column names to use as dictionary keys instead of the values in the table header row.
      - The number of elements must match the number of columns in the table.
    type: list
    elements: string
"""

EXAMPLES = r"""
- name: Parse CLI ASCII table output into a list of dictionaries
  ansible.builtin.set_fact:
    parsed_users: "{{ cli_output | community.general.from_prettytable }}"
  vars:
    cli_output: |
      +-------+-----+-------+
      | name  | age | role  |
      +-------+-----+-------+
      | Alice |  25 | admin |
      | Bob   |  30 | user  |
      +-------+-----+-------+
  # parsed_users becomes:
  #   - name: "Alice"
  #     age: "25"
  #     role: "admin"
  #   - name: "Bob"
  #     age: "30"
  #     role: "user"

- name: Override header names when parsing a table
  ansible.builtin.debug:
    msg: "{{ cli_output | community.general.from_prettytable(header_names=['user_name', 'years']) }}"
  vars:
    cli_output: |
      +-------+-----+
      | name  | age |
      +-------+-----+
      | Alice |  25 |
      +-------+-----+
"""

RETURN = r"""
_value:
  description:
    - A list of dictionaries where each dictionary represents one row from the table.
    - All cell values are returned as stripped strings.
  type: list
  elements: dictionary
"""

import re
import typing as t

from ansible.errors import AnsibleFilterError
from ansible.module_utils.common.collections import is_sequence

BORDER_LINE_RE = re.compile(r"^\+(?:-+\+)+$")


def parse_row(line: str, expected_cols: int) -> list[str]:
    if not (line.startswith("|") and line.endswith("|")):
        raise AnsibleFilterError(f"Invalid PrettyTable row format: {line!r}")
    cells = [cell.strip() for cell in line[1:-1].split("|")]
    if len(cells) != expected_cols:
        raise AnsibleFilterError(
            f"Column count mismatch in row {line!r}: expected {expected_cols}, got {len(cells)}"
        )
    return cells


def from_prettytable(data: t.Any, header_names: t.Any = None) -> list[dict[str, str]]:
    if not isinstance(data, str):
        raise AnsibleFilterError(
            f"Input for from_prettytable must be a string, got {type(data).__name__}"
        )

    custom_headers: list[str] | None = None
    if header_names is not None:
        if not is_sequence(header_names) or not all(isinstance(h, str) for h in header_names):
            raise AnsibleFilterError("header_names must be a list of strings")
        custom_headers = list(header_names)

    lines = [line.strip() for line in data.splitlines() if line.strip()]
    if not lines:
        return []

    if len(lines) < 3:
        raise AnsibleFilterError(
            "Invalid PrettyTable format: expected at least top border, header row, and bottom border"
        )

    if not BORDER_LINE_RE.match(lines[0]) or not BORDER_LINE_RE.match(lines[2]) or not BORDER_LINE_RE.match(lines[-1]):
        raise AnsibleFilterError(
            "Invalid PrettyTable format: missing or malformed border lines"
        )

    num_cols = lines[0].count("+") - 1
    if lines[2].count("+") - 1 != num_cols or lines[-1].count("+") - 1 != num_cols:
        raise AnsibleFilterError("Invalid PrettyTable format: inconsistent column count in borders")

    raw_headers = parse_row(lines[1], num_cols)
    if custom_headers is not None:
        if len(custom_headers) != num_cols:
            raise AnsibleFilterError(
                f"header_names length ({len(custom_headers)}) does not match table column count ({num_cols})"
            )
        headers = custom_headers
    else:
        headers = raw_headers

    if len(set(headers)) != len(headers):
        raise AnsibleFilterError(
            "Duplicate column names found in table header; provide unique header_names"
        )

    results: list[dict[str, str]] = []
    for line in lines[3:-1]:
        if BORDER_LINE_RE.match(line):
            if line.count("+") - 1 != num_cols:
                raise AnsibleFilterError("Invalid PrettyTable format: inconsistent column count in row border")
            continue
        row_values = parse_row(line, num_cols)
        results.append(dict(zip(headers, row_values)))

    return results


class FilterModule:
    def filters(self) -> dict[str, t.Callable[..., t.Any]]:
        return {
            "from_prettytable": from_prettytable,
        }
