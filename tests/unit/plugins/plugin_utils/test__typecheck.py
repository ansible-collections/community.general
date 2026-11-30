# Copyright (c) 2026, Felix Fontein <felix@fontein.de>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import types
import typing as t
from collections.abc import Iterable, Mapping, Sequence, Set

import pytest

from ansible_collections.community.general.plugins.plugin_utils._typecheck import (
    _add_type_checking,
    _get_type_checker,
)


class TDTest(t.TypedDict):
    a: str
    b: int
    c: t.NotRequired[bool]
    doo: t.NotRequired[list[str | int]]


class TDTestRecursive(t.TypedDict):
    a: str
    recursive: t.NotRequired[TDTestRecursive]


TEST__GET_TYPE_CHECKER: list[
    tuple[
        t.Any, str | list[str], str | list[str], str | list[str], list[tuple[t.Any, str | None | Sequence[str | None]]]
    ]
] = [
    (
        TDTest,
        "a TDTest",
        "TDTest",
        "TDTests",
        [
            (
                "foo",
                "<class 'str'>",
            ),
            (
                {},
                ["missing required key 'b'", "missing required key 'a'"],
            ),
            (
                {"a": "foo", "b": 23},
                None,
            ),
            (
                {"a": "foo", "b": 23, "doo": True},
                "<class 'bool'> for key 'doo'",
            ),
            (
                {"a": "foo", "b": 23, "doo": [17, "meh"]},
                None,
            ),
            (
                {"a": "foo", "b": 23, "doo": [17, "meh"], "extra": "foobar"},
                "not allowed extra key 'extra'",
            ),
        ],
    ),
    (
        t.Any,
        "anything",
        "anything",
        "anything",
        [
            (
                None,
                None,
            ),
            (
                23,
                None,
            ),
            (
                "foobar",
                None,
            ),
        ],
    ),
    (
        "None",
        "none",
        "none",
        "nones",
        [
            (
                None,
                None,
            ),
            (
                0,
                "<class 'int'>",
            ),
        ],
    ),
    (
        types.NoneType,
        "none",
        "none",
        "nones",
        [
            (
                None,
                None,
            ),
            (
                0,
                "<class 'int'>",
            ),
        ],
    ),
    (
        int,
        "an integer",
        "integer",
        "integers",
        [
            (
                1,
                None,
            ),
            (
                True,
                "<class 'bool'>",
            ),
            (
                None,
                "<class 'NoneType'>",
            ),
            (
                "",
                "<class 'str'>",
            ),
        ],
    ),
    (
        str,
        "a string",
        "string",
        "strings",
        [
            (
                "foo",
                None,
            ),
            (
                "",
                None,
            ),
            (
                b"",
                "<class 'bytes'>",
            ),
            (
                True,
                "<class 'bool'>",
            ),
            (
                None,
                "<class 'NoneType'>",
            ),
        ],
    ),
    (
        bytes,
        "a byte string",
        "byte string",
        "byte strings",
        [
            (
                b"foo",
                None,
            ),
            (
                b"",
                None,
            ),
            (
                bytearray(),
                "<class 'bytearray'>",
            ),
            (
                "",
                "<class 'str'>",
            ),
            (
                None,
                "<class 'NoneType'>",
            ),
        ],
    ),
    (
        bytearray,
        "a byte array",
        "byte array",
        "byte arrays",
        [
            (
                b"foo",
                "<class 'bytes'>",
            ),
            (
                bytearray(),
                None,
            ),
            (
                bytearray([1, 2, 3, 4]),
                None,
            ),
            (
                "",
                "<class 'str'>",
            ),
            (
                None,
                "<class 'NoneType'>",
            ),
        ],
    ),
    (
        bool,
        "a boolean",
        "boolean",
        "booleans",
        [
            (
                True,
                None,
            ),
            (
                False,
                None,
            ),
            (
                1,
                "<class 'int'>",
            ),
            (
                None,
                "<class 'NoneType'>",
            ),
        ],
    ),
    (
        Sequence,
        "a sequence",
        "sequence",
        "sequences",
        [
            (
                (),
                None,
            ),
            (
                (1,),
                None,
            ),
            (
                [],
                None,
            ),
            (
                {}.items(),
                "<class 'dict_items'>",
            ),
            (
                "",
                "<class 'str'>",
            ),
        ],
    ),
    (
        tuple,
        "a tuple",
        "tuple",
        "tuples",
        [
            (
                (),
                None,
            ),
            (
                (1,),
                None,
            ),
            (
                [],
                "<class 'list'>",
            ),
        ],
    ),
    (
        list,
        "a list",
        "list",
        "lists",
        [
            (
                [],
                None,
            ),
            (
                [1],
                None,
            ),
            (
                (),
                "<class 'tuple'>",
            ),
        ],
    ),
    (
        Iterable,
        "an iterable",
        "iterable",
        "iterables",
        [
            (
                [],
                None,
            ),
            (
                [1],
                None,
            ),
            (
                {}.items(),
                None,
            ),
            (
                (),
                None,
            ),
            (
                "foo",
                "<class 'str'>",
            ),
            (
                23,
                "<class 'int'>",
            ),
        ],
    ),
    (
        Set,
        "a set",
        "set",
        "sets",
        [
            (
                set(),
                None,
            ),
            (
                {1},
                None,
            ),
            (
                {"a", "b"},
                None,
            ),
            (
                {},
                "<class 'dict'>",
            ),
        ],
    ),
    (
        set,
        "a set",
        "set",
        "sets",
        [
            (
                set(),
                None,
            ),
            (
                {1},
                None,
            ),
            (
                {"a", "b"},
                None,
            ),
            (
                {},
                "<class 'dict'>",
            ),
        ],
    ),
    (
        Mapping,
        "a mapping",
        "mapping",
        "mappings",
        [
            (
                {},
                None,
            ),
            (
                {1: 2},
                None,
            ),
            (
                (),
                "<class 'tuple'>",
            ),
        ],
    ),
    (
        dict,
        "a dictionary",
        "dictionary",
        "dictionaries",
        [
            (
                {},
                None,
            ),
            (
                {1: 2},
                None,
            ),
            (
                (),
                "<class 'tuple'>",
            ),
        ],
    ),
    (
        str | None,
        "an optional string",
        "optional string",
        "optional strings",
        [
            (
                None,
                None,
            ),
            (
                "",
                None,
            ),
            (
                23,
                "<class 'int'>",
            ),
        ],
    ),
    (
        str | int,
        "a string or an integer",
        "string or integer",
        "strings or integers",
        [
            (
                0,
                None,
            ),
            (
                "",
                None,
            ),
            (
                True,
                "<class 'bool'>",
            ),
        ],
    ),
    (
        str | int | None,
        "an optional string or integer",
        "optional string or integer",
        "optional strings or integers",
        [
            (
                0,
                None,
            ),
            (
                "",
                None,
            ),
            (
                None,
                None,
            ),
            (
                True,
                "<class 'bool'>",
            ),
        ],
    ),
    (
        Sequence[str],
        "a sequence of strings",
        "sequence of strings",
        "sequences of strings",
        [
            (
                [],
                None,
            ),
            (
                ["a"],
                None,
            ),
            (
                ("a",),
                None,
            ),
            (
                "a",
                "<class 'str'>",
            ),
            (
                23,
                "<class 'int'>",
            ),
            (
                [23],
                "<class 'int'> at index 0",
            ),
        ],
    ),
    (
        list[str],
        "a list of strings",
        "list of strings",
        "lists of strings",
        [
            (
                [],
                None,
            ),
            (
                ["a"],
                None,
            ),
            (
                ("a",),
                "<class 'tuple'>",
            ),
            (
                "a",
                "<class 'str'>",
            ),
            (
                23,
                "<class 'int'>",
            ),
        ],
    ),
    (
        list[str | int],
        "a list of strings or integers",
        "list of strings or integers",
        "lists of strings or integers",
        [
            (
                [],
                None,
            ),
            (
                ["a"],
                None,
            ),
            ([1], None),
            (
                ["a", 1],
                None,
            ),
            (
                [True],
                "<class 'bool'> at index 0",
            ),
            (
                ["a", None, "b"],
                "<class 'NoneType'> at index 1",
            ),
        ],
    ),
    (
        Iterable[str],
        "an iterable of strings",
        "iterable of strings",
        "iterables of strings",
        [
            (
                [],
                None,
            ),
            (
                ["a"],
                None,
            ),
            (
                ("a",),
                None,
            ),
            (
                "a",
                "<class 'str'>",
            ),
            (
                23,
                "<class 'int'>",
            ),
            (
                {"a": 1}.keys(),
                None,
            ),
            (
                {1: 2}.keys(),
                "<class 'int'> at index 0",
            ),
            (
                [23],
                "<class 'int'> at index 0",
            ),
            (
                23,
                "<class 'int'>",
            ),
        ],
    ),
    (
        Mapping[str, int],
        "a mapping of strings to integers",
        "mapping of strings to integers",
        "mappings of strings to integers",
        [
            (
                {},
                None,
            ),
            (
                {"a": 1},
                None,
            ),
            ({"a": 1, "b": 0}, None),
            (
                {"a": "x"},
                "<class 'str'> for value at key 'a'",
            ),
            (
                {1: "x"},
                "<class 'int'> as a key (value: 1)",
            ),
            (
                ["a", 1],
                "<class 'list'>",
            ),
        ],
    ),
    (
        dict[str, int],
        "a dictionary mapping strings to integers",
        "dictionary mapping strings to integers",
        "dictionaries mapping strings to integers",
        [
            (
                {},
                None,
            ),
            (
                {"a": 1},
                None,
            ),
            ({"a": 1, "b": 0}, None),
            (
                {"a": "x"},
                "<class 'str'> for value at key 'a'",
            ),
            (
                {1: "x"},
                "<class 'int'> as a key (value: 1)",
            ),
            (
                ["a", 1],
                "<class 'list'>",
            ),
        ],
    ),
    (
        dict[t.Any, t.Any],
        "a dictionary mapping anything to anything",
        "dictionary mapping anything to anything",
        "dictionaries mapping anything to anything",
        [
            (
                {},
                None,
            ),
            (
                {"a": 1},
                None,
            ),
            ({"a": 1, "b": 0}, None),
            (
                {"a": "x"},
                None,
            ),
            (
                {1: {"x"}},
                None,
            ),
            (
                ["a", 1],
                "<class 'list'>",
            ),
        ],
    ),
    (
        Set[str],
        "a set of strings",
        "set of strings",
        "sets of strings",
        [
            (
                set(),
                None,
            ),
            (
                {"a"},
                None,
            ),
            (
                "a",
                "<class 'str'>",
            ),
            (
                {23},
                "an element <class 'int'>",
            ),
        ],
    ),
    (
        set[int],
        "a set of integers",
        "set of integers",
        "sets of integers",
        [
            (
                set(),
                None,
            ),
            (
                {1},
                None,
            ),
            (
                23,
                "<class 'int'>",
            ),
            (
                {"x"},
                "an element <class 'str'>",
            ),
        ],
    ),
    (
        t.Literal["foo", "bar", 23],
        "one of 'foo', 'bar', 23",
        "one of 'foo', 'bar', 23",
        "several of 'foo', 'bar', 23",
        [
            (
                "foo",
                None,
            ),
            (
                "bar",
                None,
            ),
            (
                "baz",
                "'baz' of type <class 'str'>",
            ),
            (
                23,
                None,
            ),
            (
                ["foo"],
                "['foo'] of type <class 'list'>",
            ),
        ],
    ),
]


@pytest.mark.parametrize(
    "annotation, expected_name_a, expected_name_one, expected_name_many, testcases", TEST__GET_TYPE_CHECKER
)
def test__get_type_checker(
    annotation: t.Any,
    expected_name_a: str | list[str],
    expected_name_one: str | list[str],
    expected_name_many: str | list[str],
    testcases: list[tuple[t.Any, str | None | Sequence[str | None]]],
) -> None:
    name_a, name_one, name_many, checker = _get_type_checker(annotation)
    if isinstance(expected_name_a, str):
        expected_name_a = [expected_name_a]
    assert name_a in expected_name_a
    if isinstance(expected_name_one, str):
        expected_name_one = [expected_name_one]
    assert name_one in expected_name_one
    if isinstance(expected_name_many, str):
        expected_name_many = [expected_name_many]
    assert name_many in expected_name_many
    for value, expected_error in testcases:
        if expected_error is None or isinstance(expected_error, str):
            expected_error = [expected_error]
        error = checker(value)
        assert error in expected_error


class Foo:
    pass


TEST__GET_TYPE_CHECKER_FAIL: list[tuple[t.Any, str]] = [
    (
        object,
        "^Unsupported type <class 'object'>$",
    ),
    (
        Foo,
        r"^Unsupported type <class 'ansible_collections\.community\.general\.tests\.unit\.plugins\.plugin_utils\.test__typecheck\.Foo'>$",
    ),
]


@pytest.mark.parametrize("annotation, expected_match", TEST__GET_TYPE_CHECKER_FAIL)
def test__get_type_checker_fail(
    annotation: type | str,
    expected_match: str,
) -> None:
    with pytest.raises(TypeError, match=expected_match):
        _get_type_checker(annotation)


def test__get_type_checker_fail_2() -> None:
    # TODO: Handle this better.
    with pytest.raises(RecursionError, match="^maximum recursion depth exceeded$"):
        _get_type_checker(TDTestRecursive)


def test__add_type_checking() -> None:
    def f1() -> None:
        pass

    check_f1 = _add_type_checking(collection_name="foo.bar", plugin_type="baz", error_class=ValueError)(f1)

    with pytest.raises(
        ValueError, match=r"^Cannot invoke baz foo\.bar\.f1 with these parameters: too many positional arguments$"
    ):
        check_f1(1)  # type: ignore[call-arg]

    with pytest.raises(
        ValueError,
        match=r"^Cannot invoke baz foo\.bar\.f1 with these parameters: got an unexpected keyword argument 'x'$",
    ):
        check_f1(x="y")  # type: ignore[call-arg]

    def f2(x: str, y: t.Any, z: dict[str, int | bool]) -> bool:
        return True

    check_f2 = _add_type_checking(collection_name="foo.bar", plugin_type="baz", error_class=ValueError)(f2)

    with pytest.raises(
        ValueError, match=r"^Cannot invoke baz foo\.bar\.f2 with these parameters: missing a required argument: 'y'$"
    ):
        check_f2(1)  # type: ignore[call-arg,arg-type]

    with pytest.raises(ValueError, match=r"^Parameter x of baz foo\.bar\.f2 must be a string, got <class 'int'>$"):
        check_f2(1, 2, {})  # type: ignore[arg-type]

    assert check_f2("", 2, {}) is True

    with pytest.raises(
        ValueError,
        match=r"^Parameter z of baz foo\.bar\.f2 must be a dictionary mapping strings to integers or booleans, got <class 'NoneType'> for value at key 'x'$",
    ):
        check_f2("", z={"x": None}, y=2)  # type: ignore[dict-item]

    def f3(x: str, *args: int, y: t.Any, **kwargs: bool) -> bool:
        return True

    check_f3 = _add_type_checking(collection_name="foo.bar", plugin_type="baz", error_class=ValueError)(f3)

    with pytest.raises(
        ValueError, match=r"^Variable parameter args\[1\] of baz foo\.bar\.f3 must be an integer, got <class 'str'>$"
    ):
        check_f3("x", "y", 1, y=2)  # type: ignore[arg-type]

    with pytest.raises(
        ValueError, match=r"^Variable parameter args\[2\] of baz foo\.bar\.f3 must be an integer, got <class 'bool'>$"
    ):
        check_f3("x", 1, True, y=2)  # type: ignore[arg-type]

    with pytest.raises(
        ValueError, match=r"^Keyword parameter xyz of baz foo\.bar\.f3 must be a boolean, got <class 'int'>$"
    ):
        check_f3("x", 1, 2, y=3, xyz=4)  # type: ignore[arg-type]

    def f4(**kwargs: t.Unpack[TDTest]) -> bool:
        return True

    check_f4 = _add_type_checking(collection_name="foo.bar", plugin_type="baz", error_class=ValueError)(f4)

    with pytest.raises(
        ValueError,
        match=r"^Keyword parameter [ab] of baz foo\.bar\.f4 must be (an integer|a string), but it is missing$",
    ):
        check_f4()  # type: ignore[call-arg,arg-type]

    with pytest.raises(
        ValueError, match=r"^Keyword parameter b of baz foo\.bar\.f4 must be an integer, got <class 'str'>$"
    ):
        check_f4(a="foo", b="bar")  # type: ignore[arg-type]

    with pytest.raises(ValueError, match=r"^Not allowed extra parameter unexpected_extra for baz foo.bar.f4$"):
        check_f4(a="foo", b=23, unexpected_extra=123)  # type: ignore[arg-type,call-arg]
