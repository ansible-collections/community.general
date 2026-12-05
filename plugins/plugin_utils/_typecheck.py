# Copyright (c) 2026, Felix Fontein <felix@fontein.de>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

# Note that this plugin util is **PRIVATE** to the collection. It can have breaking changes at any time.
# Do not use this from other collections or standalone plugins/modules!

from __future__ import annotations

import functools
import types
import typing as t
from collections.abc import Callable, Iterable, Mapping, Sequence, Set
from inspect import Parameter, signature

from ansible.errors import AnsibleError
from ansible.module_utils.common.collections import is_sequence

_P = t.ParamSpec("_P")
_R = t.TypeVar("_R")

_Checker = Callable[[t.Any], str | None]


def _get_iterable_checker(check_type: Callable[[t.Any], bool], check_element: _Checker) -> _Checker:
    def checker(value: t.Any) -> str | None:
        if not check_type(value):
            return str(type(value))
        assert isinstance(value, Iterable)
        for index, elt in enumerate(value):
            error = check_element(elt)
            if error is not None:
                return f"{error} at index {index}"
        return None

    return checker


def _get_set_checker(check_type: Callable[[t.Any], bool], check_element: _Checker) -> _Checker:
    def checker(value: t.Any) -> str | None:
        if not check_type(value):
            return str(type(value))
        assert isinstance(value, Set)
        for elt in value:
            error = check_element(elt)
            if error is not None:
                return f"an element {error}"
        return None

    return checker


def _get_map_checker(
    check_type: Callable[[t.Any], bool],
    check_key: _Checker,
    check_value: _Checker,
) -> _Checker:
    def checker(value: t.Any) -> str | None:
        if not check_type(value):
            return str(type(value))
        assert isinstance(value, Mapping)
        for k, v in value.items():
            error = check_key(k)
            if error is not None:
                return f"{error} as a key (value: {k!r})"
            error = check_value(v)
            if error is not None:
                return f"{error} for value at key {k!r}"
        return None

    return checker


class _TypedDictChecker:
    def __init__(self, typed_dict: type[dict], *, strict: bool = False) -> None:
        assert t.is_typeddict(typed_dict)
        self.name = typed_dict.__name__
        self.strict = strict
        hints = t.get_type_hints(typed_dict, include_extras=True)

        self.extra_checker: _Checker | None = None
        self.extra_name = ""
        sentinel = getattr(t, "NoExtraItems", object())  # NoExtraItems is Python 3.15+
        extra_items = getattr(typed_dict, "__extra_items__", sentinel)  # __extra_items is Python 3.15+
        if extra_items is not sentinel:
            self.extra_name, _name_one, _name_many, self.extra_checker = _get_type_checker(extra_items)

        keys: dict[str, tuple[bool, str, _Checker]] = {}
        required_keys: list[str] = []
        is_total = getattr(typed_dict, "__total__", True)  # should always be there
        for key, annotation in hints.items():
            origin = t.get_origin(annotation)
            required = is_total
            if origin is t.NotRequired:  # t.NotRequired is Python 3.11+
                required = False
                annotation = t.get_args(annotation)[0]
            elif origin is t.Required:  # t.NotRequired is Python 3.11+
                required = True
                annotation = t.get_args(annotation)[0]
            name_a, _name_one, _name_many, checker = _get_type_checker(annotation)
            keys[key] = required, name_a, checker
            if required:
                required_keys.append(key)
        self.keys = keys
        self.required_keys = frozenset(required_keys)

    def get_names(self) -> tuple[str, str, str]:
        a_an = "an" if self.name.lower().startswith(("a", "e", "i", "o", "u")) else "a"
        return f"{a_an} {self.name}", f"{self.name}", f"{self.name}s"

    def eval_dict(self, value: Mapping) -> tuple[str, str | None, str, str] | None:
        for key in self.required_keys:
            if key not in value:
                return key, self.keys[key][1], "but it is missing", f"missing required key {key!r}"

        for key, v in value.items():
            key_tuple = self.keys.get(key)
            if key_tuple is None:
                if self.extra_checker is None:
                    return key, None, "Not allowed extra parameter", f"not allowed extra key {key!r}"
                error = self.extra_checker(v)
                if error is not None:
                    return key, self.extra_name, f"got {error}", f"{error} for key {key!r}"
                continue
            _required, name, checker = key_tuple
            error = checker(v)
            if error is not None:
                return key, name, f"got {error}", f"{error} for key {key!r}"

        return None

    def __call__(self, value: t.Any) -> str | None:
        if self.strict:
            if not isinstance(value, dict):
                return str(type(value))
        else:
            if not isinstance(value, Mapping):
                return str(type(value))

        result = self.eval_dict(value)
        if result is None:
            return None
        return result[3]


def _get_type_checker(annotation: t.Any) -> tuple[str, str, str, _Checker]:
    origin = t.get_origin(annotation)
    if annotation is t.Any:
        return "anything", "anything", "anything", lambda v: None
    if annotation in ("None", types.NoneType):
        return "none", "none", "nones", lambda v: None if v is None else str(type(v))
    if annotation in ("int", int):
        return (
            "an integer",
            "integer",
            "integers",
            lambda v: None if (isinstance(v, int) and not isinstance(v, bool)) else str(type(v)),
        )
    if annotation in ("float", float):
        return (
            "a float",
            "float",
            "floats",
            lambda v: (
                None if (isinstance(v, float) or (isinstance(v, int) and not isinstance(v, bool))) else str(type(v))
            ),
        )
    if annotation in ("str", str):
        return "a string", "string", "strings", lambda v: None if isinstance(v, str) else str(type(v))
    if annotation in ("bytes", bytes):
        return "a byte string", "byte string", "byte strings", lambda v: None if isinstance(v, bytes) else str(type(v))
    if annotation in ("bytearray", bytearray):
        return "a byte array", "byte array", "byte arrays", lambda v: None if isinstance(v, bytearray) else str(type(v))
    if annotation in ("bool", bool):
        return "a boolean", "boolean", "booleans", lambda v: None if isinstance(v, bool) else str(type(v))
    if annotation is Sequence:
        # We do not allow strings and byte strings. If you want to allow them, use Sequence | str | bytes
        return "a sequence", "sequence", "sequences", lambda v: None if is_sequence(v) else str(type(v))
    if annotation is tuple:
        return "a tuple", "tuple", "tuples", lambda v: None if isinstance(v, tuple) else str(type(v))
    if annotation is list:
        return "a list", "list", "lists", lambda v: None if isinstance(v, list) else str(type(v))
    if annotation is Iterable:
        # We do not allow strings and byte strings. If you want to allow them, use Iterable | str | bytes
        return (
            "an iterable",
            "iterable",
            "iterables",
            lambda v: None if (isinstance(v, Iterable) and not isinstance(v, (str, bytes))) else str(type(v)),
        )
    if annotation is Mapping:
        return "a mapping", "mapping", "mappings", lambda v: None if isinstance(v, Mapping) else str(type(v))
    if annotation is dict:
        return "a dictionary", "dictionary", "dictionaries", lambda v: None if isinstance(v, dict) else str(type(v))
    if annotation is Set:
        return "a set", "set", "sets", lambda v: None if isinstance(v, Set) else str(type(v))
    if annotation is set:
        return "a set", "set", "sets", lambda v: None if isinstance(v, set) else str(type(v))
    if origin is t.Literal:
        choices = t.get_args(annotation)
        return (
            f"one of {', '.join(repr(c) for c in choices)}",
            f"one of {', '.join(repr(c) for c in choices)}",
            f"several of {', '.join(repr(c) for c in choices)}",
            lambda v: None if v in choices else f"{v!r} of type {type(v)}",
        )
    if isinstance(annotation, types.UnionType) or origin is t.Union:  # alias for t.Union since Python 3.14
        args = t.get_args(annotation)
        can_be_none = any(a is types.NoneType for a in args)
        checkers = [_get_type_checker(a) for a in args if a is not types.NoneType]
        names_a = (
            [name_a for name_a, _name_one, _name_many, _checker in checkers] if len(checkers) != 1 else [checkers[0][1]]
        )
        names_one = (
            [name_one for _name_a, name_one, _name_many, _checker in checkers]
            if len(checkers) != 1
            else [checkers[0][1]]
        )
        names_many = (
            [name_many for _name_a, _name_one, name_many, _checker in checkers]
            if len(checkers) != 1
            else [checkers[0][2]]
        )
        if can_be_none:
            name_a = f"an optional {' or '.join(names_one)}"
            name_one = f"optional {' or '.join(names_one)}"
            name_many = f"optional {' or '.join(names_many)}"
        else:
            name_a = " or ".join(names_a)
            name_one = " or ".join(names_one)
            name_many = " or ".join(names_many)

        def checker(value: t.Any) -> str | None:
            error: str | None = None
            if can_be_none:
                if value is None:
                    return None
                error = str(type(value))
            for _name_a, _name_one, _name_many, c in checkers:
                err = c(value)
                if err is None:
                    return None
                error = err
            return error

        return name_a, name_one, name_many, checker
    if isinstance(annotation, types.GenericAlias):
        if annotation.__origin__ is list:
            _na, _no, nm, c = _get_type_checker(annotation.__args__[0])
            return (
                f"a list of {nm}",
                f"list of {nm}",
                f"lists of {nm}",
                _get_iterable_checker(lambda v: isinstance(v, list), c),
            )
        if annotation.__origin__ is Sequence:
            # We do not allow strings and byte strings. If you want to allow them, use Sequence[...] | str | bytes
            _na, _no, nm, c = _get_type_checker(annotation.__args__[0])
            return (
                f"a sequence of {nm}",
                f"sequence of {nm}",
                f"sequences of {nm}",
                _get_iterable_checker(is_sequence, c),
            )
        if annotation.__origin__ is Iterable:
            # We do not allow strings and byte strings. If you want to allow them, use Iterable[...] | str | bytes
            _na, _no, nm, c = _get_type_checker(annotation.__args__[0])
            return (
                f"an iterable of {nm}",
                f"iterable of {nm}",
                f"iterables of {nm}",
                _get_iterable_checker(lambda v: isinstance(v, Iterable) and not isinstance(v, (str, bytes)), c),
            )
        if annotation.__origin__ is set:
            _na, _no, nm, c = _get_type_checker(annotation.__args__[0])
            return (
                f"a set of {nm}",
                f"set of {nm}",
                f"sets of {nm}",
                _get_set_checker(lambda v: isinstance(v, set), c),
            )
        if annotation.__origin__ is Set:
            _na, _no, nm, c = _get_type_checker(annotation.__args__[0])
            return f"a set of {nm}", f"set of {nm}", f"sets of {nm}", _get_set_checker(lambda v: isinstance(v, Set), c)
        if annotation.__origin__ is dict:
            _kna, _kno, knm, kc = _get_type_checker(annotation.__args__[0])
            _vna, _vno, vnm, vc = _get_type_checker(annotation.__args__[1])
            return (
                f"a dictionary mapping {knm} to {vnm}",
                f"dictionary mapping {knm} to {vnm}",
                f"dictionaries mapping {knm} to {vnm}",
                _get_map_checker(lambda v: isinstance(v, dict), kc, vc),
            )
        if annotation.__origin__ is Mapping:
            _kna, _kno, knm, kc = _get_type_checker(annotation.__args__[0])
            _vna, _vno, vnm, vc = _get_type_checker(annotation.__args__[1])
            return (
                f"a mapping of {knm} to {vnm}",
                f"mapping of {knm} to {vnm}",
                f"mappings of {knm} to {vnm}",
                _get_map_checker(lambda v: isinstance(v, Mapping), kc, vc),
            )
    if t.is_typeddict(annotation):  # is_typeddict is Python 3.10+
        checker = _TypedDictChecker(annotation)
        return *checker.get_names(), checker

    # TODO: support more type annotations!

    raise TypeError(f"Unsupported type {annotation!r}")


_no_type_hint = object()


def _create_checker(
    parameter: Parameter,
    type_hint: t.Any,
    *,
    fqcn: str,
    plugin_type: str,
    error_class: type[Exception],
    input_name: str | None,
) -> Callable[[t.Any], None] | None:
    if type_hint is _no_type_hint or type_hint is t.Any:
        return None

    if parameter.kind == Parameter.VAR_KEYWORD:
        origin = t.get_origin(type_hint)
        if origin is t.Unpack:
            packed = t.get_args(type_hint)[0]
            if t.is_typeddict(packed):
                td_checker = _TypedDictChecker(packed)
                _name_a, name_one, _name_many = td_checker.get_names()

                def td_kwargs_checker(value: Mapping[str, t.Any]) -> None:
                    error_tuple = td_checker.eval_dict(value)
                    if error_tuple is not None:
                        key, name_a, error, _error = error_tuple
                        if name_a is None:
                            raise error_class(f"{error} {key} for {plugin_type} {fqcn}")
                        raise error_class(f"Keyword parameter {key} of {plugin_type} {fqcn} must be {name_a}, {error}")

                return td_kwargs_checker

    name_a, _name_one, _name_many, checker = _get_type_checker(type_hint)
    if parameter.kind == Parameter.VAR_POSITIONAL:

        def args_checker(value: tuple[t.Any, ...]) -> None:
            for index, v in enumerate(value):
                error = checker(v)
                if error is not None:
                    raise error_class(
                        f"Variable parameter {parameter.name}[{index + 1}] of {plugin_type} {fqcn} must be {name_a}, got {error}"
                    )

        return args_checker

    if parameter.kind == Parameter.VAR_KEYWORD:

        def kwargs_checker(value: Mapping[str, t.Any]) -> None:
            for k, v in value.items():
                error = checker(v)
                if error is not None:
                    raise error_class(f"Keyword parameter {k} of {plugin_type} {fqcn} must be {name_a}, got {error}")

        return kwargs_checker

    if input_name is not None:

        def input_checker(value: t.Any) -> None:
            error = checker(value)
            if error is not None:
                raise error_class(f"{input_name} of {plugin_type} {fqcn} must be {name_a}, got {error}")

        return input_checker

    def t_checker(value: t.Any) -> None:
        error = checker(value)
        if error is not None:
            raise error_class(f"Parameter {parameter.name} of {plugin_type} {fqcn} must be {name_a}, got {error}")

    return t_checker


def _add_type_checking(
    *,
    collection_name: str,
    plugin_type: str,
    name: str | None = None,
    error_class: type[Exception] = AnsibleError,
    first_parameter_input_name: str | None = None,
) -> Callable[[Callable[_P, _R]], Callable[_P, _R]]:
    def create_checked_f(f: Callable[_P, _R]) -> Callable[_P, _R]:
        sig = signature(f)
        hints = t.get_type_hints(f, include_extras=True)
        fqcn = f"{collection_name}.{name or f.__name__}"
        checkers: dict[str, Callable[[t.Any], None]] = {}
        for index, (pname, param) in enumerate(sig.parameters.items()):
            type_hint = hints.get(pname, _no_type_hint)
            try:
                checker = _create_checker(
                    param,
                    type_hint,
                    fqcn=fqcn,
                    plugin_type=plugin_type,
                    error_class=error_class,
                    input_name=first_parameter_input_name
                    if index == 0 and param.kind in (Parameter.POSITIONAL_ONLY, Parameter.POSITIONAL_OR_KEYWORD)
                    else None,
                )
            except (TypeError, RecursionError) as exc:
                raise TypeError(
                    f"Unsupported type annotation {param.annotation!r} ({type_hint!r})"
                    f" for parameter {pname} of {plugin_type} {fqcn}: {exc}"
                ) from exc
            if checker is not None:
                checkers[pname] = checker

        def checked_f(*args: _P.args, **kwargs: _P.kwargs) -> _R:
            try:
                bound = sig.bind(*args, **kwargs)
            except TypeError as exc:
                raise error_class(f"Cannot invoke {plugin_type} {fqcn} with these parameters: {exc}") from None
            bound.apply_defaults()
            for pname, value in bound.arguments.items():
                checker = checkers.get(pname)
                if checker is not None:
                    checker(value)
            return f(*args, **kwargs)

        return checked_f

    return create_checked_f


filter_type_checking = functools.partial(
    _add_type_checking,
    collection_name="community.general",
    plugin_type="filter",
    error_class=AnsibleError,
    first_parameter_input_name="The filter input",
)
test_type_checking = functools.partial(
    _add_type_checking,
    collection_name="community.general",
    plugin_type="test",
    error_class=AnsibleError,
    first_parameter_input_name="The value to test",
)


__all__ = ("filter_type_checking", "test_type_checking")
