# Copyright (c) 2026, Matthew Charles Busel (@Mattbusel)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
name: tensorust_watch
author: Matthew Charles Busel (@Mattbusel)
version_added: "14.2.0"
short_description: Read observed changes from a public Tensorust watch
description:
  - Queries a published LinkedIn job search or Instagram profile watch from the controller.
  - Returns a checkpoint even when no changes match the filters. The lookup does not create a watch or store any state.
options:
  _terms:
    description:
      - One public watch ID, such as V(us-software-jobs), V(nasa-posts), or a custom ID from U(https://tools.tensorust.com/research-watches).
    type: list
    elements: str
    required: true
  after:
    description:
      - Return events after this watch's last processed cursor.
      - A cursor outside the retained history or ahead of the current watch can cause a truncated response.
    type: int
  kind:
    description:
      - Which changes to include.
    type: str
    default: all
    choices:
      all: Include the initial baseline and subsequent changes.
      new: Include first sightings after the baseline.
      updated: Include changes to previously observed items.
  min_interactions:
    description:
      - Minimum increase in the sum of likes and comments for Instagram updates.
      - Positive thresholds only apply to Instagram watches and exclude first sightings.
    type: int
    default: 0
  timeout:
    description:
      - HTTP timeout in seconds.
    type: int
    default: 15
notes:
  - Run once on the controller per scheduled playbook. Keep a separate cursor for each watch and set of filters.
  - Free history is limited to 24 hours and 500 events. Missing listings or posts do not establish removal.
  - The request sends the public watch ID, cursor and filters to Tensorust. No credentials are required for personal or internal use.
  - Commercial redistribution to others requires a separate license and audience reporting. See U(https://tools.tensorust.com/commercial).
"""

EXAMPLES = r"""
# Schedule this play on localhost with persistent fact caching enabled.
- name: Poll for new job listings since the previous successful run
  ansible.builtin.set_fact:
    jobs_watch: >-
      {{ query('community.general.tensorust_watch', 'us-software-jobs',
               kind='new', after=jobs_cursor | default(0)) | first }}

- name: Stop before advancing the checkpoint if coverage is incomplete
  ansible.builtin.assert:
    that:
      - not jobs_watch.stale
      - not jobs_watch.truncated

- name: Report newly observed listings
  ansible.builtin.debug:
    msg: "{{ item.item.title }} - {{ item.item.url }}"
  loop: "{{ jobs_watch.events }}"
  loop_control:
    label: "{{ item.id }}"

- name: Remember the cursor even when no listings matched
  ansible.builtin.set_fact:
    jobs_cursor: "{{ jobs_watch.cursor }}"
    cacheable: true

- name: Get Instagram updates with at least 100 more interactions
  ansible.builtin.set_fact:
    activity: >-
      {{ query('community.general.tensorust_watch', 'nasa-posts',
               kind='updated', min_interactions=100) | first }}
"""

RETURN = r"""
_raw:
  description:
    - One record for the requested watch. Each event includes its sequence number, observed item and changes.
    - Check C(stale) and C(truncated) before advancing C(cursor). The cursor covers all observations, including filtered events.
  type: list
  elements: dict
  returned: success
"""

import json
import re
from collections.abc import Mapping
from contextlib import closing
from http.client import HTTPException
from urllib.parse import urlencode

from ansible.errors import AnsibleLookupError
from ansible.module_utils.urls import open_url
from ansible.plugins.lookup import LookupBase

from ansible_collections.community.general.plugins.plugin_utils._lookup import check_for_wrong_terms

WATCH_ID = re.compile(r"us-software-jobs|nasa-posts|w-[a-f0-9]{32}")
MAX_RESPONSE = 4 * 1024 * 1024


def is_integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def read_watch(watch_id, options, timeout):
    url = f"https://tools.tensorust.com/watches/{watch_id}?{urlencode(options)}"
    try:
        with closing(
            open_url(
                url,
                headers={"Accept": "application/json"},
                validate_certs=True,
                follow_redirects="none",
                use_netrc=False,
                timeout=timeout,
            )
        ) as response:
            raw = response.read(MAX_RESPONSE + 1)
    except (HTTPException, OSError) as exc:
        raise AnsibleLookupError(f"Unable to read public watch {watch_id}: {exc}") from exc
    if len(raw) > MAX_RESPONSE:
        raise AnsibleLookupError("Watch response exceeded the size limit")
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise AnsibleLookupError("Invalid watch JSON") from exc
    if (
        not isinstance(data, Mapping)
        or data.get("id") != watch_id
        or data.get("product") not in ("linkedin-jobs", "instagram-posts")
        or not is_integer(data.get("cursor"))
        or data["cursor"] < 0
        or not isinstance(data.get("stale"), bool)
        or not isinstance(data.get("truncated"), bool)
        or not isinstance(data.get("events"), list)
        or any(
            not isinstance(event, Mapping)
            or not is_integer(event.get("seq"))
            or not 0 < event["seq"] <= data["cursor"]
            or not isinstance(event.get("item"), Mapping)
            for event in data["events"]
        )
    ):
        raise AnsibleLookupError("Invalid watch response or checkpoint")
    return data


class LookupModule(LookupBase):
    def run(self, terms, variables=None, **kwargs):
        self.set_options(var_options=variables, direct=kwargs)
        check_for_wrong_terms(self, direct=kwargs)
        if len(terms) != 1 or not isinstance(terms[0], str) or not WATCH_ID.fullmatch(terms[0]):
            raise AnsibleLookupError("Specify one public Tensorust watch ID")
        watch_id = terms[0]
        after = self.get_option("after")
        kind = self.get_option("kind")
        minimum = self.get_option("min_interactions")
        timeout = self.get_option("timeout")
        if timeout <= 0:
            raise AnsibleLookupError("Timeout must be positive")
        if not 0 <= minimum <= 1_000_000_000:
            raise AnsibleLookupError("min_interactions must be between 0 and 1000000000")
        if minimum and (kind == "new" or watch_id == "us-software-jobs"):
            raise AnsibleLookupError("min_interactions only applies to Instagram updates")
        params = {"format": "json", "kind": kind}
        if after is not None:
            if not 0 <= after <= 9_007_199_254_740_991:
                raise AnsibleLookupError("after must be a non-negative safe integer")
            params["after"] = after
        if minimum:
            params["min_interactions"] = minimum
        return [read_watch(watch_id, params, timeout)]
