# Copyright (c) 2026, Alexei Znamensky <russoz@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

# Note that this doc fragment is **PRIVATE** to the collection. It can have breaking changes at any time.
# Do not use this from other collections or standalone plugins/modules!

from __future__ import annotations


class ModuleDocFragment:
    # Common parameters for verifying the LXD server certificate
    DOCUMENTATION = r"""
options:
  ca_path:
    description:
      - Path to a file with the CA certificates used to verify the LXD server certificate when O(url) is an HTTPS URL.
      - LXD generates a self-signed server certificate by default. In that case, use the server certificate itself.
      - If not specified, the server certificate is verified against the system's trusted CA certificates.
    type: path
  server_check_hostname:
    description:
      - If V(true), the server's hostname is checked as part of the HTTPS connection verification.
      - Disabling it can be useful if, for example, the server certificate does not cover a name matching the one used to
        communicate with the server. Such mismatch is common as LXD generates self-signed server certificates by default.
    type: bool
    default: true
"""
