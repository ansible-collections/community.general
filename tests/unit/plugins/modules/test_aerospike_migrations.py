# Copyright (c) 2026, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from ansible_collections.community.general.plugins.modules import aerospike_migrations

from .uthelper import TestCaseMock as BaseMock
from .uthelper import UTHelper


class ServerError(Exception):
    @property
    def msg(self):
        return self.args[0]


class AerospikeMock(BaseMock):
    name = "aerospike"

    def setup(self, mocker):
        mocker.patch.object(aerospike_migrations, "LIB_FOUND", True)
        library = mocker.patch.object(aerospike_migrations, "aerospike", create=True)
        library.exception.ServerError = ServerError
        self.sleep = mocker.patch.object(aerospike_migrations, "sleep")
        self.connect = library.client.return_value.connect
        self.client = self.connect.return_value
        self.nodes = self.mock_specs.get("nodes", ["node"])
        self.client.get_nodes.return_value = self.nodes
        stable_command = self.mock_specs.get("stable_command", "cluster-stable:")
        responses = self.mock_specs.get("responses", [])
        self.expected_probes = [(stable_command, node) for node, value in responses]
        replies = iter(responses)

        def info_node(command, node):
            if command.startswith("cluster-stable:"):
                _response_node, value = next(replies)
                if value in ("unstable-cluster", "command failed"):
                    raise ServerError(value)
                return value
            if command == "namespace/test":
                remaining = self.mock_specs["partitions_remaining"][node]
                tx = remaining["tx"]
                rx = remaining["rx"]
                return f"migrate_tx_partitions_remaining={tx};migrate_rx_partitions_remaining={rx}"
            allowed = "false" if node == self.mock_specs.get("blocked_node") else "true"
            return {
                "statistics": f"cluster_key=abc;cluster_size={len(self.nodes)};migrate_allowed={allowed}",
                "namespaces": "test",
                "build": self.mock_specs.get("build", "5.0.0"),
            }[command]

        self.client.info_node.side_effect = info_node
        if "error" in self.mock_specs:
            self.connect.side_effect = RuntimeError(self.mock_specs["error"])

    def check(self, test_case, results):
        self.connect.assert_called_once_with()
        calls = [call.args for call in self.client.info_node.call_args_list]
        assert [pair for pair in calls if pair[0].startswith("cluster-stable:")] == self.expected_probes
        if test_case.flags.get("check"):
            self.sleep.assert_not_called()
            if "error" not in self.mock_specs:
                self.client.get_nodes.assert_called_once_with()
                if "build" not in self.mock_specs:
                    assert not any(command.startswith("namespace") for command, node in calls)
                for node in self.nodes:
                    assert calls.count(("statistics", node)) == 1
                    if "build" in self.mock_specs:
                        assert calls.count(("namespaces", node)) == 1
                        checked = not test_case.input["local_only"] or node == self.nodes[0]
                        assert calls.count(("namespace/test", node)) == int(checked)
        elif "expected_namespace_calls" in self.mock_specs:
            namespace_calls = [list(pair) for pair in calls if pair[0].startswith("namespace/")]
            assert namespace_calls == self.mock_specs["expected_namespace_calls"]
        assert "skip_reasons" not in results
        assert results.get("skip_reason") == test_case.output.get("skip_reason")
        assert results.get("failed", False) == test_case.output.get("failed", False)


UTHelper.from_module(aerospike_migrations, __name__, mocks=[AerospikeMock])
