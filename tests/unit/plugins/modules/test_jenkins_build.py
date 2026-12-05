# Copyright (c) Ansible project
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

from ansible_collections.community.general.plugins.modules import jenkins_build


class jenkins:
    class JenkinsException(Exception):
        pass

    class NotFoundException(JenkinsException):
        pass


class JenkinsBuildMock:
    def get_build_status(self):
        try:
            instance = JenkinsMock()
            response = JenkinsMock.get_build_info(instance, "host-delete", 1234)
            return response
        except jenkins.JenkinsException:
            response = {}
            response["result"] = "ABSENT"
            return response
        except Exception as e:
            fail_json(msg=f"Unable to fetch build information, {e}")


class JenkinsMock:
    def get_job_info(self, name):
        return {"nextBuildNumber": 1234}

    def get_build_info(self, name, build_number):
        if name == "host-delete":
            raise jenkins.JenkinsException(f"job {name} number {build_number} does not exist")
        elif name == "create-detached":
            return {"building": True, "result": None}
        return {"building": True, "result": "SUCCESS"}

    def build_job(self, *args):
        return None

    def delete_build(self, name, build_number):
        return None

    def stop_build(self, name, build_number):
        return None


class JenkinsMockIdempotent:
    def get_job_info(self, name):
        return {"nextBuildNumber": 1235}

    def get_build_info(self, name, build_number):
        return {"building": False, "result": "ABORTED"}

    def build_job(self, *args):
        return None

    def delete_build(self, name, build_number):
        raise jenkins.NotFoundException(f"job {name} number {build_number} does not exist")

    def stop_build(self, name, build_number):
        return None


class TestJenkinsBuild(unittest.TestCase):
    def setUp(self):
        self.mock_module_helper = patch.multiple(basic.AnsibleModule, exit_json=exit_json, fail_json=fail_json)
        self.mock_module_helper.start()
        self.addCleanup(self.mock_module_helper.stop)

    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.test_dependencies")
    def test_module_fail_when_required_args_missing(self, test_deps):
        test_deps.return_value = None
        with self.assertRaises(AnsibleFailJson):
            with set_module_args({}):
                jenkins_build.main()

    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.test_dependencies")
    def test_module_fail_when_missing_build_number(self, test_deps):
        test_deps.return_value = None
        with self.assertRaises(AnsibleFailJson):
            with set_module_args({"name": "required-if", "state": "stopped"}):
                jenkins_build.main()

    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.test_dependencies")
    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.JenkinsBuild.get_jenkins_connection")
    def test_module_create_build(self, jenkins_connection, test_deps):
        test_deps.return_value = None
        jenkins_connection.return_value = JenkinsMock()

        with self.assertRaises(AnsibleExitJson):
            with set_module_args({"name": "host-check", "user": "abc", "token": "xyz"}):
                jenkins_build.main()

    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.test_dependencies")
    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.JenkinsBuild.get_jenkins_connection")
    def test_module_stop_build(self, jenkins_connection, test_deps):
        test_deps.return_value = None
        jenkins_connection.return_value = JenkinsMock()

        with self.assertRaises(AnsibleExitJson) as return_json:
            with set_module_args(
                {"name": "host-check", "build_number": "1234", "state": "stopped", "user": "abc", "token": "xyz"}
            ):
                jenkins_build.main()

        self.assertTrue(return_json.exception.args[0]["changed"])

    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.test_dependencies")
    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.JenkinsBuild.get_jenkins_connection")
    def test_module_stop_build_again(self, jenkins_connection, test_deps):
        test_deps.return_value = None
        jenkins_connection.return_value = JenkinsMockIdempotent()

        with self.assertRaises(AnsibleExitJson) as return_json:
            with set_module_args(
                {"name": "host-check", "build_number": "1234", "state": "stopped", "user": "abc", "password": "xyz"}
            ):
                jenkins_build.main()

        self.assertFalse(return_json.exception.args[0]["changed"])

    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.test_dependencies")
    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.JenkinsBuild.get_jenkins_connection")
    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.JenkinsBuild.get_build_status")
    def test_module_delete_build(self, build_status, jenkins_connection, test_deps):
        test_deps.return_value = None
        jenkins_connection.return_value = JenkinsMock()
        build_status.return_value = JenkinsBuildMock().get_build_status()

        with self.assertRaises(AnsibleExitJson):
            with set_module_args(
                {"name": "host-delete", "build_number": "1234", "state": "absent", "user": "abc", "token": "xyz"}
            ):
                jenkins_build.main()

    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.test_dependencies")
    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.JenkinsBuild.get_jenkins_connection")
    def test_module_delete_build_again(self, jenkins_connection, test_deps):
        test_deps.return_value = None
        jenkins_connection.return_value = JenkinsMockIdempotent()

        with self.assertRaises(AnsibleFailJson):
            with set_module_args(
                {"name": "host-delete", "build_number": "1234", "state": "absent", "user": "abc", "token": "xyz"}
            ):
                jenkins_build.main()

    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.test_dependencies")
    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.JenkinsBuild.get_jenkins_connection")
    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.JenkinsBuild.get_build_status")
    def test_module_create_build_without_detach(self, build_status, jenkins_connection, test_deps):
        test_deps.return_value = None
        jenkins_connection.return_value = JenkinsMock()
        build_status.return_value = JenkinsBuildMock().get_build_status()

        with self.assertRaises(AnsibleExitJson) as return_json:
            with set_module_args({"name": "create-detached", "user": "abc", "token": "xyz"}):
                jenkins_build.main()

        self.assertFalse(return_json.exception.args[0]["changed"])

    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.test_dependencies")
    @patch("ansible_collections.community.general.plugins.modules.jenkins_build.JenkinsBuild.get_jenkins_connection")
    def test_module_create_build_detached(self, jenkins_connection, test_deps):
        test_deps.return_value = None
        jenkins_connection.return_value = JenkinsMock()

        with self.assertRaises(AnsibleExitJson) as return_json:
            with set_module_args({"name": "create-detached", "user": "abc", "token": "xyz", "detach": True}):
                jenkins_build.main()

        self.assertTrue(return_json.exception.args[0]["changed"])


JENKINS_BUILD = "ansible_collections.community.general.plugins.modules.jenkins_build"


@pytest.fixture
def jenkins_server(mocker):
    mocker.patch(f"{JENKINS_BUILD}.test_dependencies")
    mocker.patch(f"{JENKINS_BUILD}.sleep")
    mocker.patch.multiple(basic.AnsibleModule, exit_json=exit_json, fail_json=fail_json)
    server = mocker.MagicMock()
    server.get_job_info.return_value = {"nextBuildNumber": 1234}
    server.get_build_info.side_effect = lambda name, number: {"number": number, "building": False, "result": "SUCCESS"}
    mocker.patch(f"{JENKINS_BUILD}.JenkinsBuild.get_jenkins_connection", return_value=server)
    return server


def test_create_build_uses_queued_build_number(jenkins_server):
    jenkins_server.build_job.return_value = 42
    jenkins_server.get_queue_item.side_effect = [
        {"why": "In the quiet period"},
        {"executable": {"number": 1240}},
    ]

    with pytest.raises(AnsibleExitJson) as exit_info, set_module_args({"name": "host-check"}):
        jenkins_build.main()

    assert exit_info.value.args[0]["changed"] is True
    assert exit_info.value.args[0]["build_info"]["number"] == 1240
    assert jenkins_server.get_queue_item.call_count == 2
    jenkins_server.get_queue_item.assert_called_with(42)
    jenkins_server.get_build_info.assert_called_with("host-check", 1240)


def test_create_build_cancelled_in_queue(jenkins_server):
    jenkins_server.build_job.return_value = 42
    jenkins_server.get_queue_item.return_value = {"cancelled": True}

    with pytest.raises(AnsibleFailJson) as fail_info, set_module_args({"name": "host-check"}):
        jenkins_build.main()

    assert "cancelled" in fail_info.value.args[0]["msg"]
    jenkins_server.get_build_info.assert_not_called()


def test_create_build_without_queue_item_number(jenkins_server):
    jenkins_server.build_job.return_value = None

    with pytest.raises(AnsibleExitJson) as exit_info, set_module_args({"name": "host-check"}):
        jenkins_build.main()

    assert exit_info.value.args[0]["build_info"]["number"] == 1234
    jenkins_server.get_queue_item.assert_not_called()
