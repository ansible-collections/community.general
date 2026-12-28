# Copyright (c) 2026, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json

import pytest
from ansible.module_utils.basic import AnsibleModule
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import locale_gen

SUPPORTED = """\
de_DE.UTF-8 UTF-8
fr_FR.UTF-8 UTF-8
pt_BR.UTF-8 UTF-8
"""


@pytest.fixture
def run_locale_gen(mocker, tmp_path, capfd):
    """Run the module against a scratch locale.gen, with only the given locales already generated."""

    def run(content, names, generated=(), state="present"):
        locale_gen_file = tmp_path / "locale.gen"
        locale_gen_file.write_text(content)
        supported_file = tmp_path / "SUPPORTED"
        supported_file.write_text(SUPPORTED)
        locales = set(generated)

        def run_command(self, args, **kwargs):
            if args[0].endswith("locale-gen"):
                locales.clear()
                for line in locale_gen_file.read_text().splitlines():
                    if line and not line.startswith("#"):
                        locales.add(line.split()[0])
                return 0, "", ""
            return 0, "".join(f"{locale}\n" for locale in sorted(locales)), ""

        mocker.patch.object(locale_gen, "ETC_LOCALE_GEN", str(locale_gen_file))
        mocker.patch.object(locale_gen, "SUPPORTED_LOCALES", [str(supported_file)])
        mocker.patch.object(AnsibleModule, "get_bin_path", lambda self, name, *args, **kwargs: f"/testbin/{name}")
        mocker.patch.object(AnsibleModule, "run_command", run_command)

        with set_module_args({"name": names, "state": state}):
            with pytest.raises(SystemExit):
                locale_gen.main()

        return json.loads(capfd.readouterr().out), locale_gen_file.read_text()

    return run


@pytest.mark.parametrize(
    "content, names, generated, expected",
    [
        pytest.param(
            "de_DE.UTF-8 UTF-8\n",
            ["de_DE.UTF-8"],
            [],
            "de_DE.UTF-8 UTF-8\n",
            id="enabled-not-generated",
        ),
        pytest.param(
            "de_DE.UTF-8 UTF-8\n# fr_FR.UTF-8 UTF-8\n",
            ["de_DE.UTF-8", "fr_FR.UTF-8"],
            ["de_DE.UTF-8"],
            "de_DE.UTF-8 UTF-8\nfr_FR.UTF-8 UTF-8\n",
            id="add-locale-to-generated-one",
        ),
        pytest.param(
            "# de_DE.UTF-8 UTF-8\n",
            ["de_DE.UTF-8"],
            [],
            "de_DE.UTF-8 UTF-8\n",
            id="commented-out",
        ),
        pytest.param(
            "de_DE.UTF-8 UTF-8\n",
            ["pt_BR.UTF-8"],
            ["de_DE.UTF-8"],
            "de_DE.UTF-8 UTF-8\npt_BR.UTF-8 UTF-8\n",
            id="not-listed",
        ),
    ],
)
def test_present(run_locale_gen, content, names, generated, expected):
    result, new_content = run_locale_gen(content, names, generated)

    assert result["changed"] is True
    assert new_content == expected


def test_present_already_generated(run_locale_gen):
    content = "de_DE.UTF-8 UTF-8\n"

    result, new_content = run_locale_gen(content, ["de_DE.UTF-8"], ["de_DE.UTF-8"])

    assert result["changed"] is False
    assert new_content == content


def test_absent(run_locale_gen):
    result, new_content = run_locale_gen("de_DE.UTF-8 UTF-8\n", ["de_DE.UTF-8"], ["de_DE.UTF-8"], state="absent")

    assert result["changed"] is True
    assert new_content == "# de_DE.UTF-8 UTF-8\n"
