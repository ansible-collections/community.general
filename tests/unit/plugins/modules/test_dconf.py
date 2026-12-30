# Copyright (c) 2023 Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or
# https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest

from ansible_collections.community.general.plugins.modules import dconf

try:
    from gi.repository.GLib import Variant
except ImportError:
    Variant = None

DconfPreference = dconf.DconfPreference


@pytest.mark.parametrize(
    "v1,v2,expected,fallback_expected",
    (
        ("'foo'", "'foo'", True, True),
        ('"foo"', "'foo'", True, False),
        ("'foo'", '"foo"', True, False),
        ("'foo'", '"bar"', False, False),
        ("[1, 2, 3]", "[1, 2, 3]", True, True),
        ("[1, 2, 3]", "[3, 2, 1]", False, False),
        ("1234", "1234", True, True),
        ("1234", "1235", False, False),
        ("1.0", "1.0", True, True),
        ("1.000", "1.0", True, False),
        ("2.0", "4.0", False, False),
        # GVariants with different types aren't equal!
        ("1", "1.0", False, False),
        # Explicit types
        ("@as []", "[]", True, False),
    ),
)
def test_gvariant_equality(mocker, v1, v2, expected, fallback_expected):
    assert DconfPreference.variants_are_equal(v1, v2) is (expected if Variant else fallback_expected)
    mocker.patch.object(dconf, "Variant", None)
    mocker.patch.object(dconf, "GError", AttributeError)
    assert DconfPreference.variants_are_equal(v1, v2) is fallback_expected


FIND_INTERPRETER_CASES: tuple[tuple[dict[str, set[str]], str | None], ...] = (
    ({"/usr/bin/python3": {"gi.repository.GLib", "psutil"}}, "/usr/bin/python3"),
    (
        {"/usr/bin/python3": {"gi.repository.GLib"}, "/usr/bin/python": {"gi.repository.GLib", "psutil"}},
        "/usr/bin/python",
    ),
    ({"/usr/bin/python3": {"gi.repository.GLib"}, "/usr/bin/python": {"psutil"}}, None),
    ({}, None),
)


def find_first(available, interpreters, names):
    return next((i for i in interpreters if set(names) <= available.get(i, set())), None)


@pytest.mark.parametrize("available,expected", FIND_INTERPRETER_CASES)
def test_find_interpreter_module_names(mocker, available, expected):
    # ansible-core 2.21+
    def probe(interpreters, module_name=None, *, module_names=None):
        return find_first(available, interpreters, module_names)

    mock_probe = mocker.patch.object(dconf, "probe_interpreters_for_module", side_effect=probe)
    result = dconf.find_interpreter(
        ["/usr/bin/python3", "/usr/bin/python"], module_names=["gi.repository.GLib", "psutil"]
    )
    assert result == expected
    assert mock_probe.call_count == 1


@pytest.mark.parametrize("available,expected", FIND_INTERPRETER_CASES)
def test_find_interpreter_single_module_name(mocker, available, expected):
    # ansible-core before 2.21
    def probe(interpreters, module_name):
        return find_first(available, interpreters, [module_name])

    mocker.patch.object(dconf, "probe_interpreters_for_module", side_effect=probe)
    result = dconf.find_interpreter(
        ["/usr/bin/python3", "/usr/bin/python"], module_names=["gi.repository.GLib", "psutil"]
    )
    assert result == expected
