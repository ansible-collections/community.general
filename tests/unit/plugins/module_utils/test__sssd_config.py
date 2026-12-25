# Copyright (c) Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from unittest.mock import call

import pytest

from ansible_collections.community.general.plugins.module_utils import _sssd_config


@pytest.mark.parametrize(
    "already_respawned, interpreter",
    [(True, "/usr/bin/python3"), (False, "/usr/bin/python3"), (False, None)],
    ids=["prevent-loop", "compatible-interpreter", "no-compatible-interpreter"],
)
def test_respawn(mocker, already_respawned, interpreter):
    respawn = mocker.patch.object(_sssd_config, "respawn")
    respawn.has_respawned.return_value = already_respawned
    respawn.probe_interpreters_for_module.return_value = interpreter

    _sssd_config.respawn_sssdconfig()

    if already_respawned:
        respawn.probe_interpreters_for_module.assert_not_called()
    else:
        assert respawn.probe_interpreters_for_module.call_args.args[1] == "SSSDConfig"
    if interpreter and not already_respawned:
        respawn.respawn_module.assert_called_once_with(interpreter)
    else:
        respawn.respawn_module.assert_not_called()


def test_explicit_options_use_the_librarys_filtered_records(mocker):
    config = mocker.Mock()
    config.has_section.return_value = True
    config.options.return_value = [
        {"type": "comment", "value": "A comment"},
        {"type": "option", "name": "services", "value": "nss"},
    ]
    config.strip_comments_empty.return_value = [config.options.return_value[1]]

    assert _sssd_config.get_explicit_options(config, "sssd") == {"services": "nss"}
    config.strip_comments_empty.assert_called_once_with(config.options.return_value)


def test_missing_section_has_no_explicit_options(mocker):
    config = mocker.Mock()
    config.has_section.return_value = False

    assert _sssd_config.get_explicit_options(config, "sssd") == {}
    config.options.assert_not_called()


@pytest.mark.parametrize(
    "current, requested, explicit, changed",
    [
        (["nss"], {"services": ["nss", "pam"]}, {"services": "nss"}, True),
        (["nss"], {"services": ["nss"]}, {"services": "nss"}, False),
        (["nss", "pam"], {"services": ["nss", "pam"]}, {}, True),
        (["nss"], {}, {"services": "nss"}, False),
    ],
    ids=["update", "unchanged", "implicit-default", "empty-request"],
)
def test_set_sssd_options(mocker, current, requested, explicit, changed):
    values = {"services": current}
    config = mocker.Mock(spec_set=["get_service", "save_service"])
    section = config.get_service.return_value
    section.get_all_options.side_effect = lambda: dict(values)
    section.set_option.side_effect = values.__setitem__

    assert _sssd_config.set_sssd_options(config, requested, explicit) is changed

    config.get_service.assert_called_once_with("sssd")
    assert section.set_option.call_args_list == [call(name, value) for name, value in requested.items()]
    if changed:
        config.save_service.assert_called_once_with(section)
    else:
        config.save_service.assert_not_called()


def test_equivalent_library_normalized_value_does_not_trigger_a_save(mocker):
    config = mocker.Mock(spec_set=["get_service", "save_service"])
    section = config.get_service.return_value
    section.get_all_options.return_value = {"debug_level": 32}

    assert _sssd_config.set_sssd_options(config, {"debug_level": "0x20"}, {"debug_level": "32"}) is False

    section.set_option.assert_called_once_with("debug_level", "0x20")
    config.save_service.assert_not_called()


@pytest.mark.parametrize("option_names", [(), ("services", "debug_level")], ids=["empty", "remove-many"])
def test_remove_sssd_options(mocker, option_names):
    config = mocker.Mock(spec_set=["get_service", "save_service"])
    section = config.get_service.return_value

    assert _sssd_config.remove_sssd_options(config, option_names) is bool(option_names)

    if option_names:
        config.get_service.assert_called_once_with("sssd")
        assert section.remove_option.call_args_list == [call(name) for name in option_names]
        config.save_service.assert_called_once_with(section)
    else:
        config.get_service.assert_not_called()
        config.save_service.assert_not_called()
