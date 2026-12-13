# Copyright (c) 2026 Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest

from ansible_collections.community.general.plugins.modules import portage

from .uthelper import RunCommandMock, UTHelper


@pytest.fixture(autouse=True)
def patch_has_portage(mocker):
    mocker.patch.object(portage, "HAS_PORTAGE", True)


UTHelper.from_module(portage, __name__, mocks=[RunCommandMock])
