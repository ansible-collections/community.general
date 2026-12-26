# Copyright (c) 2026, tadsache
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import base64

import pytest

from ansible_collections.community.general.plugins.callback import osc_7501_program_status


@pytest.mark.parametrize(
    "message, expected",
    [
        ("a\nb\tc\x1b]0;x\x07\x85d", "a b c ]0;x d"),
        ("Grüße 🚀", "Grüße 🚀"),
        # The limit is 2048 bytes. A rocket has 4 bytes, the ellipsis has 3.
        ("🚀" * 512, "🚀" * 512),
        ("a" + "🚀" * 512, "a" + "🚀" * 511 + "…"),
        ("🚀" * 513, "🚀" * 511 + "…"),
        ("\ud800", "?"),
    ],
    ids=["control", "unicode", "limit", "long", "long-split-character", "surrogate"],
)
def test_encode_message(message, expected):
    assert base64.b64decode(osc_7501_program_status.encode_message(message)).decode() == expected


def test_secrets_are_masked_before_encoding(mocker):
    mocker.patch.object(
        osc_7501_program_status, "mask_secrets", side_effect=lambda value: value.replace("hunter2", "***")
    )
    assert base64.b64decode(osc_7501_program_status.encode_message("use hunter2")) == b"use ***"
