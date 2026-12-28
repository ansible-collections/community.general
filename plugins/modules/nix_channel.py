#!/usr/bin/python
# Copyright (c) 2026, Travis Beale (@travisbeale)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: nix_channel
short_description: Manage Nix channel subscriptions
version_added: "14.2.0"
description:
  - Manage Nix channel subscriptions using C(nix-channel) as the effective user.
author:
  - Travis Beale (@travisbeale)
requirements:
  - C(nix-channel)
extends_documentation_fragment:
  - community.general._attributes
attributes:
  check_mode:
    support: partial
    details:
      - In check mode, a requested refresh of a subscribed channel predicts a change because its remote contents are unknown.
  diff_mode:
    support: none
options:
  name:
    description:
      - Channel names. When adding a URL, specify at most one name. By default the last URL component is used,
        with a trailing C(-stable) or C(-unstable) removed. Repeated names select one channel.
      - Omit to update all subscribed channels with O(update=true).
    type: list
    elements: str
  url:
    description:
      - Channel URL to subscribe to. Supports HTTP, HTTPS, and absolute file URLs.
    type: str
  state:
    description:
      - Desired subscription state.
    choices:
      present: Manage a subscription or update subscribed channels.
      absent: Remove the named subscriptions.
    type: str
    default: present
  update:
    description:
      - Set to V(true) to refresh the selected channels after managing subscriptions. By default no refresh is performed.
      - Before refreshing by name, fetch all subscribed channels once with O(update=true) and omit O(name) and O(url).
    type: bool
"""

EXAMPLES = r"""
- name: Subscribe to the unstable channel
  community.general.nix_channel:
    name: nixpkgs-unstable
    url: https://nixos.org/channels/nixpkgs-unstable
    update: true

- name: Fetch all subscribed channels before refreshing individual channels by name
  community.general.nix_channel:
    update: true
"""

RETURN = r"""
"""

import re
import typing as t
from urllib.parse import SplitResult, urlsplit

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.community.general.plugins.module_utils._nix import run_nix

if t.TYPE_CHECKING:  # pragma: no cover
    from ansible_collections.community.general.plugins.module_utils._typing import ArgumentSpecT


def get_argument_spec() -> ArgumentSpecT:
    return dict(
        name=dict(type="list", elements="str"),
        url=dict(type="str"),
        state=dict(type="str", choices=["present", "absent"], default="present"),
        update=dict(type="bool"),
    )


def parse_channel_url(url: str) -> SplitResult | None:
    if not url.startswith(("http://", "https://", "file://")) or not url.isprintable() or " " in url:
        return None
    try:
        parsed = urlsplit(url)
        if parsed.scheme == "file":
            return parsed if parsed.path.startswith("/") else None
        return parsed if parsed.hostname and parsed.port != 0 else None
    except ValueError:
        return None


def main() -> None:
    module = AnsibleModule(
        argument_spec=get_argument_spec(),
        supports_check_mode=True,
        required_if=[("state", "absent", ["name"]), ("state", "present", ["url", "update"], True)],
    )
    names = module.params["name"]
    url = module.params["url"]
    update = module.params["update"]
    absent = module.params["state"] == "absent"

    if names == []:
        module.fail_json(msg="Channel names must be nonempty when supplied.")
    # Remove or refresh each channel once, in the order supplied.
    names = list(dict.fromkeys(names or []))
    if absent and (url is not None or update):
        module.fail_json(msg="Removing subscriptions requires names only.")
    if not absent and url is None and update is False:
        module.fail_json(msg="Supply a URL to subscribe, or request an update.")
    if url is not None:
        if len(names) > 1:
            module.fail_json(msg="Supply at most one name when subscribing to a URL.")
        parsed = parse_channel_url(url)
        if parsed is None:
            module.fail_json(msg="Expected an HTTP or HTTPS channel URL with a host, or an absolute file URL.")
        names = names or [re.sub(r"-(un)?stable$", "", parsed.path.rstrip("/").rsplit("/", 1)[-1])]
        url = url.rstrip("/") if not (parsed.query or parsed.fragment) else url
    if any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", name) for name in names):
        module.fail_json(msg="Invalid channel name.")

    binary = module.get_bin_path("nix-channel", required=True)
    channels = dict(line.split(None, 1) for line in run_nix(module, binary, ["--list"]).splitlines())
    changed = False
    for name in names:
        if absent and name in channels:
            if not module.check_mode:
                run_nix(module, binary, ["--remove", name], changed=changed)
            changed = True
        elif url and channels.get(name) != url:
            changed = True
            if not module.check_mode:
                run_nix(module, binary, ["--add", url, name])
        elif update and name not in channels:
            module.fail_json(msg=f"Unknown channel: {name}")
    if update and (channels or url):
        if module.check_mode:
            changed = True
        else:
            before = run_nix(module, binary, ["--list-generations"], changed=changed)
            run_nix(module, binary, ["--update"] + names, changed=changed)
            changed = run_nix(module, binary, ["--list-generations"], changed=changed) != before or changed

    module.exit_json(changed=changed)


if __name__ == "__main__":
    main()
