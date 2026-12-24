# Copyright (c) Ansible project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from unittest.mock import call, patch

import pytest
from ansible.module_utils.basic import AnsibleModule
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    ModuleTestCase,
    exit_json,
    fail_json,
    set_module_args,
)

from ansible_collections.community.general.plugins.module_utils._bitbucket import BitbucketHelper
from ansible_collections.community.general.plugins.modules import bitbucket_pipeline_known_host
from ansible_collections.community.general.plugins.modules.bitbucket_pipeline_known_host import HAS_PARAMIKO


class TestBucketPipelineKnownHostModule(ModuleTestCase):
    def setUp(self):
        super().setUp()
        self.module = bitbucket_pipeline_known_host

    @pytest.mark.skipif(not HAS_PARAMIKO, reason="paramiko must be installed to test key creation")
    @patch.object(BitbucketHelper, "fetch_access_token", return_value="token")
    @patch.object(bitbucket_pipeline_known_host, "get_existing_known_host", return_value=None)
    def test_create_known_host(self, *args):
        with patch.object(self.module, "create_known_host") as create_known_host_mock:
            with self.assertRaises(AnsibleExitJson) as exec_info:
                with set_module_args(
                    {
                        "client_id": "ABC",
                        "client_secret": "XXX",
                        "workspace": "name",
                        "repository": "repo",
                        "name": "bitbucket.org",
                        "state": "present",
                    }
                ):
                    self.module.main()

            self.assertEqual(create_known_host_mock.call_count, 1)
            self.assertEqual(exec_info.exception.args[0]["changed"], True)

    @patch.object(BitbucketHelper, "request", return_value=(dict(status=201), dict()))
    @patch.object(bitbucket_pipeline_known_host, "get_existing_known_host", return_value=None)
    def test_create_known_host_with_key(self, *args):
        with patch.object(self.module, "get_host_key") as get_host_key_mock:
            with self.assertRaises(AnsibleExitJson) as exec_info:
                with set_module_args(
                    {
                        "user": "ABC",
                        "password": "XXX",
                        "workspace": "name",
                        "repository": "repo",
                        "name": "bitbucket.org",
                        "key": "ssh-rsa public",
                        "state": "present",
                    }
                ):
                    self.module.main()

            self.assertEqual(get_host_key_mock.call_count, 0)
            self.assertEqual(exec_info.exception.args[0]["changed"], True)

    @pytest.mark.skipif(not HAS_PARAMIKO, reason="paramiko must be installed to test key creation")
    @patch.object(BitbucketHelper, "fetch_access_token", return_value="token")
    @patch.object(
        bitbucket_pipeline_known_host,
        "get_existing_known_host",
        return_value={
            "type": "pipeline_known_host",
            "uuid": "{21cc0590-bebe-4fae-8baf-03722704119a7}",
            "hostname": "bitbucket.org",
            "public_key": {
                "type": "pipeline_ssh_public_key",
                "md5_fingerprint": "md5:97:8c:1b:f2:6f:14:6b:4b:3b:ec:aa:46:46:74:7c:40",
                "sha256_fingerprint": "SHA256:zzXQOXSFBEiUtuE8AikoYKwbHaxvSc0ojez9YXaGp1A",
                "key_type": "ssh-rsa",
                "key": "AAAAB3NzaC1yc2EAAAABIwAAAQEAubiN81eDcafrgMeLzaFPsw2kN...seeFVBoGqzHM9yXw==",
            },
        },
    )
    def test_dont_create_same_value(self, *args):
        with patch.object(self.module, "create_known_host") as create_known_host_mock:
            with self.assertRaises(AnsibleExitJson) as exec_info:
                with set_module_args(
                    {
                        "client_id": "ABC",
                        "client_secret": "XXX",
                        "workspace": "name",
                        "repository": "repo",
                        "name": "bitbucket.org",
                        "state": "present",
                    }
                ):
                    self.module.main()

            self.assertEqual(create_known_host_mock.call_count, 0)
            self.assertEqual(exec_info.exception.args[0]["changed"], False)

    @pytest.mark.skipif(not HAS_PARAMIKO, reason="paramiko must be installed to test key creation")
    @patch.object(BitbucketHelper, "fetch_access_token", return_value="token")
    @patch.object(bitbucket_pipeline_known_host, "get_existing_known_host", return_value=None)
    def test_create_known_host_check_mode(self, *args):
        with patch.object(self.module, "create_known_host") as create_known_host_mock:
            with self.assertRaises(AnsibleExitJson) as exec_info:
                with set_module_args(
                    {
                        "client_id": "ABC",
                        "client_secret": "XXX",
                        "workspace": "name",
                        "repository": "repo",
                        "name": "bitbucket.org",
                        "state": "present",
                        "_ansible_check_mode": True,
                    }
                ):
                    self.module.main()

            self.assertEqual(create_known_host_mock.call_count, 0)
            self.assertEqual(exec_info.exception.args[0]["changed"], True)

    @pytest.mark.skipif(not HAS_PARAMIKO, reason="paramiko must be installed to test key creation")
    @patch.object(BitbucketHelper, "fetch_access_token", return_value="token")
    @patch.object(
        bitbucket_pipeline_known_host,
        "get_existing_known_host",
        return_value={
            "type": "pipeline_known_host",
            "uuid": "{21cc0590-bebe-4fae-8baf-03722704119a7}",
            "hostname": "bitbucket.org",
            "public_key": {
                "type": "pipeline_ssh_public_key",
                "md5_fingerprint": "md5:97:8c:1b:f2:6f:14:6b:4b:3b:ec:aa:46:46:74:7c:40",
                "sha256_fingerprint": "SHA256:zzXQOXSFBEiUtuE8AikoYKwbHaxvSc0ojez9YXaGp1A",
                "key_type": "ssh-rsa",
                "key": "AAAAB3NzaC1yc2EAAAABIwAAAQEAubiN81eDcafrgMeLzaFPsw2kN...seeFVBoGqzHM9yXw==",
            },
        },
    )
    def test_delete_known_host(self, *args):
        with patch.object(self.module, "delete_known_host") as delete_known_host_mock:
            with self.assertRaises(AnsibleExitJson) as exec_info:
                with set_module_args(
                    {
                        "client_id": "ABC",
                        "client_secret": "XXX",
                        "workspace": "name",
                        "repository": "repo",
                        "name": "bitbucket.org",
                        "state": "absent",
                    }
                ):
                    self.module.main()

            self.assertEqual(delete_known_host_mock.call_count, 1)
            self.assertEqual(exec_info.exception.args[0]["changed"], True)

    @pytest.mark.skipif(not HAS_PARAMIKO, reason="paramiko must be installed to test key creation")
    @patch.object(BitbucketHelper, "fetch_access_token", return_value="token")
    @patch.object(bitbucket_pipeline_known_host, "get_existing_known_host", return_value=None)
    def test_delete_absent_known_host(self, *args):
        with patch.object(self.module, "delete_known_host") as delete_known_host_mock:
            with self.assertRaises(AnsibleExitJson) as exec_info:
                with set_module_args(
                    {
                        "client_id": "ABC",
                        "client_secret": "XXX",
                        "workspace": "name",
                        "repository": "repo",
                        "name": "bitbucket.org",
                        "state": "absent",
                    }
                ):
                    self.module.main()

            self.assertEqual(delete_known_host_mock.call_count, 0)
            self.assertEqual(exec_info.exception.args[0]["changed"], False)

    @pytest.mark.skipif(not HAS_PARAMIKO, reason="paramiko must be installed to test key creation")
    @patch.object(BitbucketHelper, "fetch_access_token", return_value="token")
    @patch.object(
        bitbucket_pipeline_known_host,
        "get_existing_known_host",
        return_value={
            "type": "pipeline_known_host",
            "uuid": "{21cc0590-bebe-4fae-8baf-03722704119a7}",
            "hostname": "bitbucket.org",
            "public_key": {
                "type": "pipeline_ssh_public_key",
                "md5_fingerprint": "md5:97:8c:1b:f2:6f:14:6b:4b:3b:ec:aa:46:46:74:7c:40",
                "sha256_fingerprint": "SHA256:zzXQOXSFBEiUtuE8AikoYKwbHaxvSc0ojez9YXaGp1A",
                "key_type": "ssh-rsa",
                "key": "AAAAB3NzaC1yc2EAAAABIwAAAQEAubiN81eDcafrgMeLzaFPsw2kN...seeFVBoGqzHM9yXw==",
            },
        },
    )
    def test_delete_known_host_check_mode(self, *args):
        with patch.object(self.module, "delete_known_host") as delete_known_host_mock:
            with self.assertRaises(AnsibleExitJson) as exec_info:
                with set_module_args(
                    {
                        "client_id": "ABC",
                        "client_secret": "XXX",
                        "workspace": "name",
                        "repository": "repo",
                        "name": "bitbucket.org",
                        "state": "absent",
                        "_ansible_check_mode": True,
                    }
                ):
                    self.module.main()

            self.assertEqual(delete_known_host_mock.call_count, 0)
            self.assertEqual(exec_info.exception.args[0]["changed"], True)


KNOWN_HOSTS_URL = "https://api.bitbucket.org/2.0/repositories/name/repo/pipelines_config/ssh/known_hosts/"
INTERNAL_NEXT_URL = (
    "http://bitbucket-pipelines.prod.public.atl-paas.net/rest/1.0/accounts/acc/repositories/repo/ssh/known_hosts"
    "?page=2&pagelen=10"
)


def known_host(hostname):
    return {
        "type": "pipeline_known_host",
        "uuid": f"{{{hostname}-uuid}}",
        "hostname": hostname,
        "public_key": {"type": "pipeline_ssh_public_key", "key_type": "ssh-rsa", "key": "AAAA"},
    }


@pytest.fixture
def module_args():
    return {
        "user": "ABC",
        "password": "XXX",
        "workspace": "name",
        "repository": "repo",
        "name": "example.com",
        "key": "ssh-rsa public",
        "state": "present",
    }


@pytest.fixture
def request_mock(mocker):
    mocker.patch.multiple(AnsibleModule, exit_json=exit_json, fail_json=fail_json)
    return mocker.patch.object(BitbucketHelper, "request")


def test_find_known_host_on_second_page(request_mock, module_args):
    request_mock.side_effect = [
        (dict(status=200), {"values": [known_host("other.com")], "page": 1, "next": INTERNAL_NEXT_URL}),
        (dict(status=200), {"values": [known_host("example.com")], "page": 2}),
    ]

    with set_module_args(module_args):
        with pytest.raises(AnsibleExitJson) as exc:
            bitbucket_pipeline_known_host.main()

    assert exc.value.args[0]["changed"] is False
    assert request_mock.call_args_list == [
        call(api_url=KNOWN_HOSTS_URL, method="GET"),
        call(api_url=f"{KNOWN_HOSTS_URL}?page=2", method="GET"),
    ]


def test_follow_public_next_link(request_mock, module_args):
    public_next_url = f"{KNOWN_HOSTS_URL}?page=2&pagelen=10"
    request_mock.side_effect = [
        (dict(status=200), {"values": [known_host("other.com")], "page": 1, "next": public_next_url}),
        (dict(status=200), {"values": [known_host("example.com")], "page": 2}),
    ]

    with set_module_args(module_args):
        with pytest.raises(AnsibleExitJson) as exc:
            bitbucket_pipeline_known_host.main()

    assert exc.value.args[0]["changed"] is False
    assert request_mock.call_args_list == [
        call(api_url=KNOWN_HOSTS_URL, method="GET"),
        call(api_url=public_next_url, method="GET"),
    ]


def test_create_known_host_absent_from_all_pages(request_mock, module_args):
    request_mock.side_effect = [
        (dict(status=200), {"values": [known_host("other.com")], "page": 1, "next": INTERNAL_NEXT_URL}),
        (dict(status=200), {"values": [known_host("another.com")], "page": 2}),
        (dict(status=201), {}),
    ]

    with set_module_args(module_args):
        with pytest.raises(AnsibleExitJson) as exc:
            bitbucket_pipeline_known_host.main()

    assert exc.value.args[0]["changed"] is True
    assert request_mock.call_args_list == [
        call(api_url=KNOWN_HOSTS_URL, method="GET"),
        call(api_url=f"{KNOWN_HOSTS_URL}?page=2", method="GET"),
        call(
            api_url=KNOWN_HOSTS_URL,
            method="POST",
            data={"hostname": "example.com", "public_key": {"key_type": "ssh-rsa", "key": "public"}},
        ),
    ]
