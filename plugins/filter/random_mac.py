# Copyright (c) 2020 Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
name: random_mac
short_description: Generate a random MAC address
description:
  - Generates random networking interfaces MAC addresses for a given prefix.
options:
  _input:
    description: A string prefix to use as a basis for the random MAC generated.
    type: string
    required: true
  seed:
    description:
      - A randomization seed to initialize the process, used to get repeatable results.
      - If no seed is provided, a system random source such as C(/dev/urandom) is used.
    required: false
    type: string
"""

EXAMPLES = r"""
- name: Random MAC given a prefix
  ansible.builtin.debug:
    msg: "{{ '52:54:00' | community.general.random_mac }}"
    # => '52:54:00:ef:1c:03'

- name: With a seed
  ansible.builtin.debug:
    msg: "{{ '52:54:00' | community.general.random_mac(seed=inventory_hostname) }}"
"""

RETURN = r"""
_value:
  description: The generated MAC.
  type: string
"""

import re
from random import Random, SystemRandom

from ansible.errors import AnsibleFilterError

from ansible_collections.community.general.plugins.plugin_utils._typecheck import filter_type_checking


@filter_type_checking()
def random_mac(value: str, seed: str | None = None) -> str:
    """takes string prefix, and return it completed with random bytes
    to get a complete 6 bytes MAC address"""

    value = value.lower()
    mac_items = value.split(":")

    if len(mac_items) > 5:
        raise AnsibleFilterError(f"Invalid value ({value}) for random_mac: 5 colon(:) separated items max")

    err = ""
    hexa_byte_re = re.compile("[a-f0-9]{2}")
    for mac in mac_items:
        if not mac:
            err += ",empty item"
            continue
        if not hexa_byte_re.match(mac):
            err += f",{mac} not hexa byte"
    err = err.strip(",")

    if err:
        raise AnsibleFilterError(f"Invalid value ({value}) for random_mac: {err}")

    r: SystemRandom | Random
    if seed is None:
        r = SystemRandom()
    else:
        r = Random(seed)
    # Generate random int between x1000000000 and xFFFFFFFFFF
    v = r.randint(68719476736, 1099511627775)
    # Select first n chars to complement input prefix
    remain = 2 * (6 - len(mac_items))
    rnd = f"{v:x}"[:remain]
    return value + re.sub(r"(..)", r":\1", rnd)


class FilterModule:
    """Ansible jinja2 filters"""

    def filters(self):
        return {
            "random_mac": random_mac,
        }
