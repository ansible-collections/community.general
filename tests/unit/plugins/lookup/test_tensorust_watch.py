# Copyright (c) 2026, Matthew Charles Busel (@Mattbusel)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import io
import json
from urllib.parse import parse_qs, urlsplit

import pytest
from ansible.errors import AnsibleLookupError
from ansible.plugins.loader import lookup_loader


@pytest.fixture
def lookup():
    return lookup_loader.get("community.general.tensorust_watch")


@pytest.fixture
def request_watch(mocker):
    return mocker.patch("ansible_collections.community.general.plugins.lookup.tensorust_watch.open_url")


@pytest.fixture
def watch():
    return {
        "id": "nasa-posts",
        "product": "instagram-posts",
        "cursor": 24,
        "events": [],
        "stale": False,
        "truncated": False,
    }


def test_checkpoint_without_matching_events(lookup, request_watch, watch):
    request_watch.return_value = io.BytesIO(json.dumps(watch).encode())
    result = lookup.run(["nasa-posts"], after=0, kind="updated", min_interactions=12, timeout=10)
    assert result == [watch]
    request_watch.assert_called_once()
    args, kwargs = request_watch.call_args
    url = urlsplit(args[0])
    assert (url.scheme, url.netloc, url.path) == ("https", "tools.tensorust.com", "/watches/nasa-posts")
    assert parse_qs(url.query) == {"format": ["json"], "kind": ["updated"], "after": ["0"], "min_interactions": ["12"]}
    assert kwargs["follow_redirects"] == "none"
    assert kwargs["use_netrc"] is False
    assert kwargs["timeout"] == 10


def test_preserves_gap_and_first_sighting(lookup, request_watch, watch):
    watch.update(id="w-" + "a" * 32, product="linkedin-jobs", truncated=True, stale=True)
    watch["events"] = [{"seq": 21, "kind": "new", "item": {"title": "Engineer"}}]
    request_watch.return_value = io.BytesIO(json.dumps(watch).encode())
    assert lookup.run([watch["id"]], kind="new") == [watch]
    assert "after" not in parse_qs(urlsplit(request_watch.call_args.args[0]).query)


@pytest.mark.parametrize(
    ("terms", "options"),
    [
        ([], {}),
        (["nasa-posts", "us-software-jobs"], {}),
        (["https://example.org"], {}),
        (["nasa-posts?days=30"], {}),
        (["nasa-posts"], {"after": -1}),
        (["us-software-jobs"], {"min_interactions": 100}),
        (["nasa-posts"], {"kind": "new", "min_interactions": 1}),
    ],
)
def test_rejects_invalid_input_before_polling(lookup, request_watch, terms, options):
    with pytest.raises(AnsibleLookupError):
        lookup.run(terms, **options)
    request_watch.assert_not_called()


@pytest.mark.parametrize("replacement", [{"id": "us-software-jobs"}, {"cursor": True}, {"events": [{"seq": 25}]}])
def test_rejects_mismatched_response(lookup, request_watch, watch, replacement):
    request_watch.return_value = io.BytesIO(json.dumps({**watch, **replacement}).encode())
    with pytest.raises(AnsibleLookupError, match="checkpoint"):
        lookup.run(["nasa-posts"])


def test_request_failure_is_not_an_empty_batch(lookup, request_watch):
    request_watch.side_effect = TimeoutError()
    with pytest.raises(AnsibleLookupError, match="Unable to read public watch"):
        lookup.run(["nasa-posts"])
