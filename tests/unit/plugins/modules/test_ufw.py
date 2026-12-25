# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import unittest
from unittest.mock import patch

import pytest
from ansible.module_utils import basic
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    exit_json,
    fail_json,
    set_module_args,
)

import ansible_collections.community.general.plugins.modules.ufw as module

# mock ufw messages

ufw_version_35 = """ufw 0.35\nCopyright 2008-2015 Canonical Ltd.\n"""

ufw_verbose_header = """Status: active
Logging: on (low)
Default: deny (incoming), allow (outgoing), deny (routed)
New profiles: skip

To                         Action      From
--                         ------      ----"""


ufw_status_verbose_with_port_7000 = (
    f"{ufw_verbose_header}\n7000/tcp                   ALLOW IN    Anywhere\n"
    "7000/tcp (v6)              ALLOW IN    Anywhere (v6)\n"
)

ufw_status_numbered_with_port_7000 = """Status: active

     To                         Action      From
     --                         ------      ----
[ 1] 7000/tcp                   ALLOW IN    Anywhere
[ 2] 7000/tcp (v6)              ALLOW IN    Anywhere (v6)

"""

user_rules_with_port_7000 = """### tuple ### allow tcp 7000 0.0.0.0/0 any 0.0.0.0/0 in
### tuple ### allow tcp 7000 ::/0 any ::/0 in
"""

user_rules_with_ipv6 = """### tuple ### allow udp 5353 0.0.0.0/0 any 224.0.0.251 in
### tuple ### allow udp 5353 ::/0 any ff02::fb in
"""

ufw_status_verbose_with_ipv6 = (
    f"{ufw_verbose_header}\n5353/udp                   ALLOW IN    224.0.0.251\n"
    "5353/udp                   ALLOW IN    ff02::fb\n"
)

ufw_status_verbose_nothing = ufw_verbose_header

ufw_status_verbose_default_allow_incoming = """Status: active
Logging: on (low)
Default: allow (incoming), allow (outgoing), deny (routed)
New profiles: skip

To                         Action      From
--                         ------      ----"""

skippg_adding_existing_rules = "Skipping adding existing rule\nSkipping adding existing rule (v6)\n"

grep_config_cli = (
    "grep -h '^### tuple' /lib/ufw/user.rules /lib/ufw/user6.rules /etc/ufw/user.rules /etc/ufw/user6.rules "
)
grep_config_cli += "/var/lib/ufw/user.rules /var/lib/ufw/user6.rules"

dry_mode_cmd_with_port_700 = {
    "ufw status verbose": ufw_status_verbose_with_port_7000,
    "ufw status numbered": ufw_status_numbered_with_port_7000,
    "ufw --version": ufw_version_35,
    "ufw --dry-run allow from any to any port 7000 proto tcp": skippg_adding_existing_rules,
    "ufw --dry-run insert 1 allow from any to any port 7000 proto tcp": skippg_adding_existing_rules,
    "ufw --dry-run delete allow from any to any port 7000 proto tcp": "",
    "ufw --dry-run delete allow from any to any port 7001 proto tcp": user_rules_with_port_7000,
    "ufw --dry-run route allow in on foo out on bar from 1.1.1.1 port 7000 to 8.8.8.8 port 7001 proto tcp": "",
    "ufw --dry-run allow in on foo from any to any port 7003 proto tcp": "",
    "ufw --dry-run allow in on foo from 1.1.1.1 port 7002 to 8.8.8.8 port 7003 proto tcp": "",
    "ufw --dry-run allow out on foo from any to any port 7004 proto tcp": "",
    "ufw --dry-run allow out on foo from 1.1.1.1 port 7003 to 8.8.8.8 port 7004 proto tcp": "",
    grep_config_cli: user_rules_with_port_7000,
}

# setup configuration :
# ufw reset
# ufw enable
# ufw allow proto udp to any port 5353 from 224.0.0.251
# ufw allow proto udp to any port 5353 from ff02::fb
dry_mode_cmd_with_ipv6 = {
    "ufw status verbose": ufw_status_verbose_with_ipv6,
    "ufw --version": ufw_version_35,
    # CONTENT of the command sudo ufw --dry-run delete allow in from ff02::fb port 5353 proto udp | grep -E "^### tupple"
    "ufw --dry-run delete allow from ff02::fb to any port 5353 proto udp": "### tuple ### allow udp any ::/0 5353 ff02::fb in",
    grep_config_cli: user_rules_with_ipv6,
    "ufw --dry-run allow from ff02::fb to any port 5353 proto udp": skippg_adding_existing_rules,
    "ufw --dry-run allow from 224.0.0.252 to any port 5353 proto udp": """### tuple ### allow udp 5353 0.0.0.0/0 any 224.0.0.251 in
### tuple ### allow udp 5353 0.0.0.0/0 any 224.0.0.252 in
""",
    "ufw --dry-run allow from 10.0.0.0/24 to any port 1577 proto udp": "### tuple ### allow udp 1577 0.0.0.0/0 any 10.0.0.0/24 in",
}

dry_mode_cmd_nothing = {
    "ufw status verbose": ufw_status_verbose_nothing,
    "ufw status numbered": "Status: inactive\n",
    "ufw --version": ufw_version_35,
    grep_config_cli: "",
    "ufw --dry-run allow from any to :: port 23": "### tuple ### allow any 23 :: any ::/0 in",
    "ufw --dry-run allow from any to any port 22 proto tcp": "### tuple ### allow tcp 22 0.0.0.0/0 any 0.0.0.0/0 in\n"
    "### tuple ### allow tcp 22 ::/0 any ::/0 in\n",
}


def cmd_key(cmd):
    # "ufw status numbered" is run as a list, the other commands as strings
    return " ".join(cmd) if isinstance(cmd, list) else cmd


def do_nothing_func_nothing(*args, **kwarg):
    return 0, dry_mode_cmd_nothing[cmd_key(args[0])], ""


def do_nothing_func_ipv6(*args, **kwarg):
    return 0, dry_mode_cmd_with_ipv6[cmd_key(args[0])], ""


def do_nothing_func_port_7000(*args, **kwarg):
    return 0, dry_mode_cmd_with_port_700[cmd_key(args[0])], ""


def do_nothing_func_port_7000_rules_files_not_found(*args, **kwarg):
    if args[0] == grep_config_cli:
        return 2, "", "grep: /etc/ufw/user.rules: No such file or directory\n"
    return do_nothing_func_port_7000(*args, **kwarg)


def get_bin_path(self, arg, required=False):
    """Mock AnsibleModule.get_bin_path"""
    return arg


def default_command_run_command(post_status_verbose):
    """Build a run_command side_effect for real-mode "default" command tests.

    The first "ufw status verbose" call reports the pre-change state (deny incoming,
    allow outgoing); later calls report post_status_verbose, simulating the effect
    (or lack thereof) of running "ufw default ...".
    """
    calls = {"status_verbose": 0}

    def _run_command(*args, **kwarg):
        cmd = args[0]
        if cmd == "ufw status verbose":
            calls["status_verbose"] += 1
            if calls["status_verbose"] == 1:
                return 0, ufw_verbose_header, ""
            return 0, post_status_verbose, ""
        if cmd == grep_config_cli:
            return 0, "", ""
        if cmd.startswith("ufw default "):
            return 0, "Default incoming policy changed to 'allow'\n", ""
        raise AssertionError(f"unexpected command: {cmd}")

    return _run_command


class TestUFW(unittest.TestCase):
    def setUp(self):
        self.mock_module_helper = patch.multiple(
            basic.AnsibleModule, exit_json=exit_json, fail_json=fail_json, get_bin_path=get_bin_path
        )
        self.mock_module_helper.start()
        self.addCleanup(self.mock_module_helper.stop)

    def test_filter_line_that_contains_ipv4(self):
        reg = module.compile_ipv4_regexp()

        self.assertTrue(reg.search("### tuple ### allow udp 5353 ::/0 any ff02::fb in") is None)
        self.assertTrue(reg.search("### tuple ### allow udp 5353 0.0.0.0/0 any 224.0.0.251 in") is not None)

        self.assertTrue(reg.match("ff02::fb") is None)
        self.assertTrue(reg.match("224.0.0.251") is not None)
        self.assertTrue(reg.match("10.0.0.0/8") is not None)
        self.assertTrue(reg.match("somethingElse") is None)
        self.assertTrue(reg.match("::") is None)
        self.assertTrue(reg.match("any") is None)

    def test_filter_line_that_contains_ipv6(self):
        reg = module.compile_ipv6_regexp()
        self.assertTrue(reg.search("### tuple ### allow udp 5353 ::/0 any ff02::fb in") is not None)
        self.assertTrue(reg.search("### tuple ### allow udp 5353 0.0.0.0/0 any 224.0.0.251 in") is None)
        self.assertTrue(reg.search("### tuple ### allow any 23 :: any ::/0 in") is not None)
        self.assertTrue(reg.match("ff02::fb") is not None)
        self.assertTrue(reg.match("224.0.0.251") is None)
        self.assertTrue(reg.match("::") is not None)

    def test_check_mode_add_rules(self):
        with set_module_args({"rule": "allow", "proto": "tcp", "port": "7000", "_ansible_check_mode": True}):
            result = self.__getResult(do_nothing_func_port_7000)
        self.assertFalse(result.exception.args[0]["changed"])

    def test_check_mode_add_insert_rules(self):
        with set_module_args(
            {"insert": "1", "rule": "allow", "proto": "tcp", "port": "7000", "_ansible_check_mode": True}
        ):
            result = self.__getResult(do_nothing_func_port_7000)
        self.assertFalse(result.exception.args[0]["changed"])
        self.assertIn(
            "ufw --dry-run insert 1 allow from any to any port 7000 proto tcp", result.exception.args[0]["commands"]
        )

    def test_check_mode_insert_after_last_rule(self):
        # two rules exist, ufw would reject "insert 3"
        with set_module_args(
            {"insert": "3", "rule": "allow", "proto": "tcp", "port": "7000", "_ansible_check_mode": True}
        ):
            result = self.__getResult(do_nothing_func_port_7000)
        self.assertFalse(result.exception.args[0]["changed"])
        self.assertIn("ufw --dry-run allow from any to any port 7000 proto tcp", result.exception.args[0]["commands"])

    def test_check_mode_insert_rules_files_not_found(self):
        # "ufw status numbered" still shows the two rules
        with set_module_args(
            {"insert": "1", "rule": "allow", "proto": "tcp", "port": "7000", "_ansible_check_mode": True}
        ):
            result = self.__getResult(do_nothing_func_port_7000_rules_files_not_found)
        self.assertIn(
            "ufw --dry-run insert 1 allow from any to any port 7000 proto tcp", result.exception.args[0]["commands"]
        )

    def test_check_mode_insert_into_empty_ruleset(self):
        # https://github.com/ansible-collections/community.general/issues/9283
        with set_module_args(
            {"insert": "1", "rule": "allow", "proto": "tcp", "port": "22", "_ansible_check_mode": True}
        ):
            result = self.__getResult(do_nothing_func_nothing)
        self.assertTrue(result.exception.args[0]["changed"])
        self.assertIn("ufw --dry-run allow from any to any port 22 proto tcp", result.exception.args[0]["commands"])

    def test_check_mode_add_detailed_route(self):
        with set_module_args(
            {
                "rule": "allow",
                "route": "yes",
                "interface_in": "foo",
                "interface_out": "bar",
                "proto": "tcp",
                "from_ip": "1.1.1.1",
                "to_ip": "8.8.8.8",
                "from_port": "7000",
                "to_port": "7001",
                "_ansible_check_mode": True,
            }
        ):
            result = self.__getResult(do_nothing_func_port_7000)
        self.assertTrue(result.exception.args[0]["changed"])

    def test_check_mode_add_ambiguous_route(self):
        with set_module_args(
            {
                "rule": "allow",
                "route": "yes",
                "interface_in": "foo",
                "interface_out": "bar",
                "direction": "in",
                "interface": "baz",
                "_ansible_check_mode": True,
            }
        ):
            with self.assertRaises(AnsibleFailJson) as result:
                self.__getResult(do_nothing_func_port_7000)

        exc = result.exception.args[0]
        self.assertTrue(exc["failed"])
        self.assertIn("mutually exclusive", exc["msg"])

    def test_check_mode_add_interface_in(self):
        with set_module_args(
            {"rule": "allow", "proto": "tcp", "port": "7003", "interface_in": "foo", "_ansible_check_mode": True}
        ):
            result = self.__getResult(do_nothing_func_port_7000)
        self.assertTrue(result.exception.args[0]["changed"])

    def test_check_mode_add_interface_out(self):
        with set_module_args(
            {"rule": "allow", "proto": "tcp", "port": "7004", "interface_out": "foo", "_ansible_check_mode": True}
        ):
            result = self.__getResult(do_nothing_func_port_7000)
        self.assertTrue(result.exception.args[0]["changed"])

    def test_check_mode_add_non_route_interface_both(self):
        with set_module_args(
            {
                "rule": "allow",
                "proto": "tcp",
                "port": "7004",
                "interface_in": "foo",
                "interface_out": "bar",
                "_ansible_check_mode": True,
            }
        ):
            with self.assertRaises(AnsibleFailJson) as result:
                self.__getResult(do_nothing_func_port_7000)

        exc = result.exception.args[0]
        self.assertTrue(exc["failed"])
        self.assertIn("combine", exc["msg"])

    def test_check_mode_add_direction_in(self):
        with set_module_args(
            {
                "rule": "allow",
                "proto": "tcp",
                "port": "7003",
                "direction": "in",
                "interface": "foo",
                "_ansible_check_mode": True,
            }
        ):
            result = self.__getResult(do_nothing_func_port_7000)
        self.assertTrue(result.exception.args[0]["changed"])

    def test_check_mode_add_direction_in_with_ip(self):
        with set_module_args(
            {
                "rule": "allow",
                "proto": "tcp",
                "from_ip": "1.1.1.1",
                "from_port": "7002",
                "to_ip": "8.8.8.8",
                "to_port": "7003",
                "direction": "in",
                "interface": "foo",
                "_ansible_check_mode": True,
            }
        ):
            result = self.__getResult(do_nothing_func_port_7000)
        self.assertTrue(result.exception.args[0]["changed"])

    def test_check_mode_add_direction_out(self):
        with set_module_args(
            {
                "rule": "allow",
                "proto": "tcp",
                "port": "7004",
                "direction": "out",
                "interface": "foo",
                "_ansible_check_mode": True,
            }
        ):
            result = self.__getResult(do_nothing_func_port_7000)
        self.assertTrue(result.exception.args[0]["changed"])

    def test_check_mode_add_direction_out_with_ip(self):
        with set_module_args(
            {
                "rule": "allow",
                "proto": "tcp",
                "from_ip": "1.1.1.1",
                "from_port": "7003",
                "to_ip": "8.8.8.8",
                "to_port": "7004",
                "direction": "out",
                "interface": "foo",
                "_ansible_check_mode": True,
            }
        ):
            result = self.__getResult(do_nothing_func_port_7000)
        self.assertTrue(result.exception.args[0]["changed"])

    def test_check_mode_delete_existing_rules(self):
        with set_module_args(
            {
                "rule": "allow",
                "proto": "tcp",
                "port": "7000",
                "delete": "yes",
                "_ansible_check_mode": True,
            }
        ):
            self.assertTrue(self.__getResult(do_nothing_func_port_7000).exception.args[0]["changed"])

    def test_check_mode_delete_existing_insert_rules(self):
        with set_module_args(
            {
                "insert": "1",
                "rule": "allow",
                "proto": "tcp",
                "port": "7000",
                "delete": "yes",
                "_ansible_check_mode": True,
            }
        ):
            self.assertTrue(self.__getResult(do_nothing_func_port_7000).exception.args[0]["changed"])

    def test_check_mode_delete_not_existing_rules(self):
        with set_module_args(
            {
                "rule": "allow",
                "proto": "tcp",
                "port": "7001",
                "delete": "yes",
                "_ansible_check_mode": True,
            }
        ):
            self.assertFalse(self.__getResult(do_nothing_func_port_7000).exception.args[0]["changed"])

    def test_check_mode_delete_not_existing_insert_rules(self):
        with set_module_args(
            {
                "insert": "1",
                "rule": "allow",
                "proto": "tcp",
                "port": "7001",
                "delete": "yes",
                "_ansible_check_mode": True,
            }
        ):
            self.assertFalse(self.__getResult(do_nothing_func_port_7000).exception.args[0]["changed"])

    def test_enable_mode(self):
        with set_module_args({"state": "enabled", "_ansible_check_mode": True}):
            self.assertFalse(self.__getResult(do_nothing_func_port_7000).exception.args[0]["changed"])

    def test_disable_mode(self):
        with set_module_args({"state": "disabled", "_ansible_check_mode": True}):
            self.assertTrue(self.__getResult(do_nothing_func_port_7000).exception.args[0]["changed"])

    def test_logging_off(self):
        with set_module_args({"logging": "off", "_ansible_check_mode": True}):
            self.assertTrue(self.__getResult(do_nothing_func_port_7000).exception.args[0]["changed"])

    def test_logging_on(self):
        with set_module_args({"logging": "on", "_ansible_check_mode": True}):
            self.assertFalse(self.__getResult(do_nothing_func_port_7000).exception.args[0]["changed"])

    def test_default_changed(self):
        with set_module_args({"default": "allow", "direction": "incoming", "_ansible_check_mode": True}):
            self.assertTrue(self.__getResult(do_nothing_func_port_7000).exception.args[0]["changed"])

    def test_default_not_changed(self):
        with set_module_args({"default": "deny", "direction": "incoming", "_ansible_check_mode": True}):
            self.assertFalse(self.__getResult(do_nothing_func_port_7000).exception.args[0]["changed"])

    def test_ipv6_remove(self):
        with set_module_args(
            {
                "rule": "allow",
                "proto": "udp",
                "port": "5353",
                "from": "ff02::fb",
                "delete": "yes",
                "_ansible_check_mode": True,
            }
        ):
            self.assertTrue(self.__getResult(do_nothing_func_ipv6).exception.args[0]["changed"])

    def test_ipv6_add_existing(self):
        with set_module_args(
            {
                "rule": "allow",
                "proto": "udp",
                "port": "5353",
                "from": "ff02::fb",
                "_ansible_check_mode": True,
            }
        ):
            self.assertFalse(self.__getResult(do_nothing_func_ipv6).exception.args[0]["changed"])

    def test_add_not_existing_ipv4_submask(self):
        with set_module_args(
            {
                "rule": "allow",
                "proto": "udp",
                "port": "1577",
                "from": "10.0.0.0/24",
                "_ansible_check_mode": True,
            }
        ):
            self.assertTrue(self.__getResult(do_nothing_func_ipv6).exception.args[0]["changed"])

    def test_ipv4_add_with_existing_ipv6(self):
        with set_module_args(
            {
                "rule": "allow",
                "proto": "udp",
                "port": "5353",
                "from": "224.0.0.252",
                "_ansible_check_mode": True,
            }
        ):
            self.assertTrue(self.__getResult(do_nothing_func_ipv6).exception.args[0]["changed"])

    def test_ipv6_add_from_nothing(self):
        with set_module_args(
            {
                "rule": "allow",
                "port": "23",
                "to": "::",
                "_ansible_check_mode": True,
            }
        ):
            result = self.__getResult(do_nothing_func_nothing).exception.args[0]
        print(result)
        self.assertTrue(result["changed"])

    def __getResult(self, cmd_fun):
        with patch.object(basic.AnsibleModule, "run_command") as mock_run_command:
            mock_run_command.side_effect = cmd_fun
            with self.assertRaises(AnsibleExitJson) as result:
                module.main()
        return result


@pytest.fixture
def patch_ansible_module():
    with patch.multiple(basic.AnsibleModule, exit_json=exit_json, fail_json=fail_json, get_bin_path=get_bin_path):
        yield


def test_default_real_mode_not_changed(patch_ansible_module):
    # policy already matches the desired value: "ufw default ..." must not run
    with set_module_args({"default": "deny", "direction": "incoming"}):
        with patch.object(basic.AnsibleModule, "run_command") as mock_run_command:
            mock_run_command.side_effect = default_command_run_command(ufw_verbose_header)
            with pytest.raises(AnsibleExitJson) as exc:
                module.main()

    payload = exc.value.args[0]
    assert payload["changed"] is False
    assert "ufw default deny incoming" not in payload["commands"]


def test_default_real_mode_changed(patch_ansible_module):
    # policy differs from the desired value: "ufw default ..." must run
    with set_module_args({"default": "allow", "direction": "incoming"}):
        with patch.object(basic.AnsibleModule, "run_command") as mock_run_command:
            mock_run_command.side_effect = default_command_run_command(ufw_status_verbose_default_allow_incoming)
            with pytest.raises(AnsibleExitJson) as exc:
                module.main()

    payload = exc.value.args[0]
    assert payload["changed"] is True
    assert "ufw default allow incoming" in payload["commands"]


ufw_status_verbose_inactive = "Status: inactive\n"

ufw_defaults_file = """# /etc/default/ufw
IPV6=yes
DEFAULT_INPUT_POLICY="DROP"
DEFAULT_OUTPUT_POLICY="ACCEPT"
DEFAULT_FORWARD_POLICY="DROP"
DEFAULT_APPLICATION_POLICY="SKIP"
"""


def inactive_run_command(*args, **kwarg):
    cmd = args[0]
    if cmd == "ufw status verbose":
        return 0, ufw_status_verbose_inactive, ""
    if cmd == grep_config_cli:
        return 0, "", ""
    if cmd.startswith("ufw default "):
        return 0, "Default outgoing policy changed to 'reject'\n", ""
    raise AssertionError(f"unexpected command: {cmd}")


@pytest.fixture
def ufw_defaults(tmp_path):
    defaults = tmp_path / "ufw"
    defaults.write_text(ufw_defaults_file)
    with patch.object(module, "UFW_DEFAULTS_FILE", str(defaults)):
        yield


def run_inactive(args):
    with set_module_args(args):
        with patch.object(basic.AnsibleModule, "run_command") as mock_run_command:
            mock_run_command.side_effect = inactive_run_command
            with pytest.raises(AnsibleExitJson) as exc:
                module.main()
    return exc.value.args[0]


def test_read_default_policies(tmp_path):
    defaults = tmp_path / "ufw"
    defaults.write_text(ufw_defaults_file)
    assert module.read_default_policies(str(defaults)) == {
        "incoming": "deny",
        "outgoing": "allow",
        "routed": "deny",
    }
    assert module.read_default_policies(str(tmp_path / "missing")) == {}


def test_default_inactive_check_mode_not_changed(patch_ansible_module, ufw_defaults):
    payload = run_inactive({"default": "allow", "direction": "outgoing", "_ansible_check_mode": True})
    assert payload["changed"] is False


def test_default_inactive_check_mode_changed(patch_ansible_module, ufw_defaults):
    payload = run_inactive({"default": "reject", "direction": "outgoing", "_ansible_check_mode": True})
    assert payload["changed"] is True


def test_default_inactive_real_mode_not_changed(patch_ansible_module, ufw_defaults):
    payload = run_inactive({"default": "allow", "direction": "outgoing"})
    assert payload["changed"] is False
    assert "ufw default allow outgoing" not in payload["commands"]


def test_default_inactive_real_mode_changed(patch_ansible_module, ufw_defaults):
    payload = run_inactive({"default": "reject", "direction": "outgoing"})
    assert payload["changed"] is True
    assert "ufw default reject outgoing" in payload["commands"]
