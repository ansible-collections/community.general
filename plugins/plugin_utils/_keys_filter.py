# Copyright (c) 2024 Vladimir Botka <vbotka@gmail.com>
# Copyright (c) 2024 Felix Fontein <felix@fontein.de>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

# Note that this plugin util is **PRIVATE** to the collection. It can have breaking changes at any time.
# Do not use this from other collections or standalone plugins/modules!

from __future__ import annotations

import re
import typing as t
from collections.abc import Mapping, Sequence

from ansible.errors import AnsibleFilterError

MatchingParameter = t.Literal["equal", "starts_with", "ends_with", "regex"]


def _keys_filter_target_str(
    target: Sequence[str] | str, matching_parameter: MatchingParameter
) -> tuple[str, ...] | re.Pattern:
    """
    Test:
    * target is a non-empty string or list.
    * If target is list all items are strings.
    * target is a string or list with single string if matching_parameter=regex.
    Convert target and return:
    * tuple of unique target items, or
    * tuple with single item, or
    * compiled regex if matching_parameter=regex.
    """

    if len(target) == 0:
        msg = "The target can't be empty."
        raise AnsibleFilterError(msg)

    if matching_parameter == "regex":
        if isinstance(target, str):
            r = target
        else:
            if len(target) > 1:
                msg = "Single item is required in the target list if matching_parameter=regex."
                raise AnsibleFilterError(msg)
            else:
                r = target[0]
        try:
            return re.compile(r)
        except re.error as e:
            msg = f"The target must be a valid regex if matching_parameter=regex. target is {r}"
            raise AnsibleFilterError(msg) from e
    elif isinstance(target, str):
        return (target,)
    else:
        return tuple(set(target))


def _keys_filter_target_dict(
    target: Sequence[Mapping[t.Literal["before", "after"], str]], matching_parameter: MatchingParameter
) -> list[tuple[str, str]] | list[tuple[re.Pattern, str]]:
    """
    Test:
    * target is a list of dictionaries with attributes 'after' and 'before'.
    * Attributes 'before' must be valid regex if matching_parameter=regex.
    * Otherwise, the attributes 'before' must be strings.
    Convert target and return:
    * iterator that aggregates attributes 'before' and 'after', or
    * iterator that aggregates compiled regex of attributes 'before' and 'after' if matching_parameter=regex.
    """

    if len(target) == 0:
        msg = "The target can't be empty."
        raise AnsibleFilterError(msg)

    for elem in target:
        if not all(k in elem for k in ("before", "after")):
            msg = "All dictionaries in target must include attributes: after, before."
            raise AnsibleFilterError(msg)

    before: list[str] = [d["before"] for d in target]
    after: list[str] = [d["after"] for d in target]

    if matching_parameter == "regex":
        try:
            tr = map(re.compile, before)
            return list(zip(tr, after))
        except re.error as e:
            raise AnsibleFilterError(
                f"The attributes before must be valid regex if matching_parameter=regex. Not all items are valid regex in: {before}"
            ) from e
    else:
        return list(zip(before, after))
