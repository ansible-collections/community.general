# Copyright (c) Ansible project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

from ansible_collections.community.general.plugins.module_utils._lxd import LXDClient


class LXDClientTokenTestCase(unittest.TestCase):
    def _make_client(self, token=None):
        # Build an LXDClient that uses a unix socket so we don't need real certs.
        c = LXDClient.__new__(LXDClient)
        c.url = "unix:/var/lib/lxd/unix.socket"
        c.debug = False
        c.logs = []
        c.connection = MagicMock()
        c.token = token
        return c

    def _ok_response_body(self):
        return (
            b'{"type": "sync", "status": "Success", "status_code": 200, '
            b'"metadata": null, "operation": "", "error_code": 0, "error": ""}'
        )

    def test_no_token_no_auth_header(self):
        c = self._make_client(token=None)
        c.connection.getresponse.return_value.read.return_value = self._ok_response_body()
        c._send_request("GET", "/1.0/instances")
        kwargs = c.connection.request.call_args.kwargs
        headers = kwargs.get("headers") or {}
        self.assertNotIn("Authorization", headers)

    def test_token_sets_bearer_header(self):
        c = self._make_client(token="secret-token-value")
        c.connection.getresponse.return_value.read.return_value = self._ok_response_body()
        c._send_request("GET", "/1.0/instances")
        kwargs = c.connection.request.call_args.kwargs
        headers = kwargs.get("headers") or {}
        self.assertEqual(headers.get("Authorization"), "Bearer secret-token-value")

    def test_empty_token_does_not_set_header(self):
        c = self._make_client(token="")
        c.connection.getresponse.return_value.read.return_value = self._ok_response_body()
        c._send_request("GET", "/1.0/instances")
        kwargs = c.connection.request.call_args.kwargs
        headers = kwargs.get("headers") or {}
        self.assertNotIn("Authorization", headers)

    def test_token_kwarg_stored_in_init(self):
        # Test that the constructor accepts and stores the token parameter.
        # We bypass real connection setup by using __new__ and then calling __init__'s
        # state-setting manually — actually, the simpler path is to construct on a unix URL
        # so the real __init__ runs without touching TLS.
        c = LXDClient("unix:/var/lib/lxd/unix.socket", token="abc")
        self.assertEqual(c.token, "abc")


if __name__ == "__main__":
    unittest.main()
