# Copyright (c) Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import typing as t
from collections.abc import Sequence

from ansible.module_utils.common.collections import is_sequence

from ansible_collections.community.general.plugins.plugin_utils._typecheck import filter_type_checking


def remove_duplicates(lst: Sequence[t.Any]) -> list[t.Any]:
    seen_set: set[t.Any] = set()
    seen: set[t.Any] | list[t.Any] = seen_set
    seen_add: t.Callable[[t.Any], None] = seen_set.add
    result = []
    for item in lst:
        try:
            if item not in seen:
                seen_add(item)
                result.append(item)
        except TypeError:
            # This happens for unhashable values `item`. If this happens,
            # convert `seen` to a list and continue.
            seen_list = list(seen)
            seen = seen_list
            seen_add = seen_list.append
            if item not in seen:
                seen_add(item)
                result.append(item)
    return result


def flatten_list(lst: Sequence[Sequence[t.Any]]) -> list[Sequence[t.Any]]:
    result = []
    for sublist in lst:
        if len(sublist) > 0:
            if all(is_sequence(sub) for sub in sublist):
                for item in sublist:
                    result.append(item)
            else:
                result.append(sublist)
    return result


@filter_type_checking()
def lists_union(*args: Sequence, flatten: bool = False):
    lists: Sequence[Sequence] = args

    if flatten:
        lists = flatten_list(args)

    if not lists:
        return []

    if len(lists) == 1:
        return lists[0]

    a = lists[0]
    for b in lists[1:]:
        a = do_union(a, b)
    return remove_duplicates(a)


def do_union(a: Sequence[t.Any], b: Sequence[t.Any]) -> list[t.Any]:
    if isinstance(a, list) and isinstance(b, list):
        return a + b
    result = list(a)
    result.extend(b)
    return result


@filter_type_checking()
def lists_intersect(*args: Sequence, flatten: bool = False):
    lists: Sequence[Sequence] = args

    if flatten:
        lists = flatten_list(args)

    if not lists:
        return []

    if len(lists) == 1:
        return lists[0]

    a = remove_duplicates(lists[0])
    for b in lists[1:]:
        a = do_intersect(a, b)
    return a


def do_intersect(a: Sequence[t.Any], b: Sequence[t.Any]) -> list[t.Any]:
    isect = []
    try:
        other: set[t.Any] | list[t.Any] = set(b)
        isect = [item for item in a if item in other]
    except TypeError:
        # This happens for unhashable values,
        # use a list instead and redo.
        other = list(b)
        isect = [item for item in a if item in other]
    return isect


@filter_type_checking()
def lists_difference(*args: Sequence, flatten: bool = False):
    lists: Sequence[Sequence] = args

    if flatten:
        lists = flatten_list(args)

    if not lists:
        return []

    if len(lists) == 1:
        return lists[0]

    a = remove_duplicates(lists[0])
    for b in lists[1:]:
        a = do_difference(a, b)
    return a


def do_difference(a: Sequence[t.Any], b: Sequence[t.Any]) -> list[t.Any]:
    diff = []
    try:
        other: set[t.Any] | list[t.Any] = set(b)
        diff = [item for item in a if item not in other]
    except TypeError:
        # This happens for unhashable values,
        # use a list instead and redo.
        other = list(b)
        diff = [item for item in a if item not in other]
    return diff


@filter_type_checking()
def lists_symmetric_difference(*args: Sequence, flatten: bool = False):
    lists: Sequence[Sequence] = args

    if flatten:
        lists = flatten_list(args)

    if not lists:
        return []

    if len(lists) == 1:
        return lists[0]

    a = lists[0]
    for b in lists[1:]:
        a = do_symmetric_difference(a, b)
    return a


def do_symmetric_difference(a: Sequence[t.Any], b: Sequence[t.Any]) -> list[t.Any]:
    sym_diff = []
    union = lists_union(a, b)
    try:
        isect = set(a) & set(b)
        sym_diff = [item for item in union if item not in isect]
    except TypeError:
        # This happens for unhashable values,
        # build the intersection of `a` and `b` backed
        # by a list instead of a set and redo.
        isect = lists_intersect(a, b)
        sym_diff = [item for item in union if item not in isect]
    return sym_diff


class FilterModule:
    """Ansible lists jinja2 filters"""

    def filters(self):
        return {
            "lists_union": lists_union,
            "lists_intersect": lists_intersect,
            "lists_difference": lists_difference,
            "lists_symmetric_difference": lists_symmetric_difference,
        }
