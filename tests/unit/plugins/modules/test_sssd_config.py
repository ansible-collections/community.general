# Copyright (c) Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible.module_utils.basic import AnsibleModule
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import sssd_config


@pytest.fixture
def config(mocker):
    config = mocker.Mock(spec_set=["import_config", "has_section", "write"])
    config.has_section.return_value = True
    mocker.patch.object(sssd_config, "create_sssd_config", return_value=config)
    mocker.patch.object(sssd_config.deps, "failed", return_value=False)
    mocker.patch.object(sssd_config.deps, "validate")
    return config


@pytest.fixture
def explicit_options(mocker):
    return mocker.patch.object(sssd_config, "get_explicit_options", return_value={"services": "nss"})


@pytest.fixture
def atomic_move(mocker):
    return mocker.patch.object(AnsibleModule, "atomic_move")


@pytest.fixture
def configuration(tmp_path):
    path = tmp_path / "sssd.conf"
    path.write_text("[sssd]\nservices = nss\n")
    return path


@pytest.fixture
def run_module(capsys, config, explicit_options, atomic_move, configuration):
    def run(failed=False, **params):
        arguments = {"path": str(configuration), "_ansible_remote_tmp": str(configuration.parent), **params}
        with set_module_args(arguments):
            with pytest.raises(SystemExit) as exc:
                sssd_config.main()
        assert exc.value.code == int(failed)
        result = json.loads(capsys.readouterr().out)
        assert result.get("failed", False) is failed
        return result

    return run


@pytest.mark.parametrize("changed", [False, True], ids=["unchanged", "changed"])
@pytest.mark.parametrize("check_mode", [False, True], ids=["apply", "check"])
def test_present_saves_only_when_needed(mocker, config, run_module, atomic_move, configuration, changed, check_mode):
    requested = {"services": ["nss", "pam"]}
    update = mocker.patch.object(sssd_config, "set_sssd_options", return_value=changed)

    result = run_module(options=requested, must_exist=True, _ansible_check_mode=check_mode)

    assert result["changed"] is changed
    update.assert_called_once_with(config, requested, {"services": "nss"})
    if changed and not check_mode:
        config.write.assert_called_once()
        temporary_path = config.write.call_args.args[0]
        assert temporary_path != str(configuration)
        atomic_move.assert_called_once_with(temporary_path, str(configuration.resolve()))
    else:
        config.write.assert_not_called()
        atomic_move.assert_not_called()


@pytest.mark.parametrize("state", ["present", "absent"])
def test_empty_options_do_not_write(mocker, config, run_module, atomic_move, state):
    helper = "set_sssd_options" if state == "present" else "remove_sssd_options"
    operation = mocker.patch.object(sssd_config, helper, return_value=False)

    result = run_module(state=state, options={})

    assert result["changed"] is False
    if state == "present":
        operation.assert_called_once_with(config, {}, {"services": "nss"})
    else:
        operation.assert_called_once_with(config, ())
    config.write.assert_not_called()
    atomic_move.assert_not_called()


def test_must_exist_rejects_an_implicit_default(mocker, config, explicit_options, run_module):
    explicit_options.return_value = {}
    update = mocker.patch.object(sssd_config, "set_sssd_options")

    result = run_module(failed=True, options={"services": ["nss", "pam"]}, must_exist=True)

    assert "must already exist" in result["msg"]
    assert "services" in result["msg"]
    update.assert_not_called()
    config.write.assert_not_called()


def test_absent_removes_only_requested_existing_options(mocker, config, explicit_options, run_module):
    explicit_options.return_value = {"services": "nss", "debug_level": "0"}
    remove = mocker.patch.object(sssd_config, "remove_sssd_options", return_value=True)

    result = run_module(state="absent", options={"debug_level": "ignored", "domains": None})

    assert result["changed"] is True
    remove.assert_called_once_with(config, ("debug_level",))


def test_absent_is_idempotent_and_ignores_must_exist(mocker, config, run_module):
    remove = mocker.patch.object(sssd_config, "remove_sssd_options", return_value=False)

    result = run_module(state="absent", options={"domains": None}, must_exist=True)

    assert result["changed"] is False
    remove.assert_called_once_with(config, ())
    config.write.assert_not_called()


def test_diff_uses_section_options_before_and_after_the_update(mocker, config, explicit_options, run_module):
    before = {"services": "nss"}
    after = {"services": "nss, pam"}

    def apply_update(config, requested, explicit):
        explicit_options.return_value = after
        return True

    update = mocker.patch.object(sssd_config, "set_sssd_options", side_effect=apply_update)
    requested = {"services": ["nss", "pam"]}

    result = run_module(options=requested, _ansible_diff=True, _ansible_check_mode=True)

    update.assert_called_once_with(config, requested, before)
    assert result["diff"] == {"before": {"sssd": before}, "after": {"sssd": after}}


def test_missing_section_fails_without_updating(mocker, config, run_module):
    config.has_section.return_value = False
    update = mocker.patch.object(sssd_config, "set_sssd_options")

    result = run_module(failed=True, options={"services": ["nss"]})

    assert "sssd section does not exist" in result["msg"]
    update.assert_not_called()
    config.write.assert_not_called()


def test_write_failure_does_not_replace_the_configuration(mocker, config, run_module, atomic_move, configuration):
    mocker.patch.object(sssd_config, "set_sssd_options", return_value=True)
    config.write.side_effect = OSError("Cannot write configuration")
    original = configuration.read_bytes()

    run_module(failed=True, options={"services": ["nss", "pam"]})

    config.write.assert_called_once()
    assert config.write.call_args.args[0] != str(configuration)
    atomic_move.assert_not_called()
    assert configuration.read_bytes() == original
