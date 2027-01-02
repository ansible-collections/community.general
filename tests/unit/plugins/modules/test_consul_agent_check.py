# Copyright (c) Ansible project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    ModuleTestCase,
    set_module_args,
)

from ansible_collections.community.general.plugins.module_utils import _consul
from ansible_collections.community.general.plugins.modules import consul_agent_check

MODULE_ARGS = {
    "name": "web",
    "interval": "10s",
    "http": "http://localhost:8080/health",
}


def response(body):
    rsp = MagicMock()
    rsp.read.return_value = json.dumps(body).encode()
    rsp.status = 200
    return rsp


class TestConsulAgentCheckHeaders(ModuleTestCase):
    def register(self, args):
        """Run the module for a check that does not exist yet, return the registered definition."""
        with set_module_args(args):
            with patch.object(_consul, "open_url") as open_url:
                open_url.side_effect = [response({}), response(None), response({"web": {"CheckID": "web"}})]
                with self.assertRaises(AnsibleExitJson):
                    consul_agent_check.main()
        method, data = open_url.call_args_list[1].kwargs["method"], open_url.call_args_list[1].kwargs["data"]
        assert method == "PUT"
        assert open_url.call_args_list[1].args[0].endswith("/v1/agent/check/register")
        return json.loads(data)

    def test_headers_are_sent_as_lists(self):
        check = self.register(
            {**MODULE_ARGS, "headers": {"Authorization": "Basic dXNlcjpwYXNz", "Accept": ["text/plain", "*/*"]}}
        )
        assert check["Header"] == {"Authorization": ["Basic dXNlcjpwYXNz"], "Accept": ["text/plain", "*/*"]}
        assert "Headers" not in check

    def test_no_header_field_without_headers(self):
        assert "Header" not in self.register(MODULE_ARGS)

    def test_headers_require_http(self):
        with set_module_args({"name": "web", "interval": "10s", "tcp": "localhost:80", "headers": {"A": "b"}}):
            with self.assertRaises(AnsibleFailJson) as ctx:
                consul_agent_check.main()
        assert "required by 'headers': http" in ctx.exception.args[0]["msg"]

    def test_headers_reject_non_string_scalar_values(self):
        for bad_value in (True, 384, 1.1, None, {"nested": "dict"}):
            with set_module_args({**MODULE_ARGS, "headers": {"X-Test": bad_value}}):
                with self.assertRaises(AnsibleFailJson) as ctx:
                    consul_agent_check.main()
            assert "Header 'X-Test' must be a string or a list of strings" in ctx.exception.args[0]["msg"]

    def test_headers_reject_non_string_list_elements(self):
        for bad_list in (["text/plain", 42], ["ok", True], ["ok", None]):
            with set_module_args({**MODULE_ARGS, "headers": {"Accept": bad_list}}):
                with self.assertRaises(AnsibleFailJson) as ctx:
                    consul_agent_check.main()
            assert "Header 'Accept' values must be strings" in ctx.exception.args[0]["msg"]

    def test_headers_reject_non_string_header_name(self):
        with self.assertRaisesRegex(ValueError, "Header name must be a string"):
            consul_agent_check._normalize_headers({123: "value"})
