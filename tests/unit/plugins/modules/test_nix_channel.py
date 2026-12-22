# Copyright (c) 2026, Travis Beale (@travisbeale)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest

from ansible_collections.community.general.plugins.modules import nix_channel

from .uthelper import RunCommandMock, UTHelper

UTHelper.from_module(nix_channel, __name__, mocks=[RunCommandMock])


@pytest.mark.parametrize("character", [" ", "\t", "\n", "\x00", "\x7f", "\u00a0"])
def test_channel_url_rejects_raw_separators(character):
    assert nix_channel.parse_channel_url(f"https://example.org/a{character}b") is None


def test_channel_url_preserves_encoded_path_and_query():
    parsed = nix_channel.parse_channel_url("https://example.org/a%20b/?channel=unstable")
    assert parsed.path == "/a%20b/"
    assert parsed.query == "channel=unstable"
