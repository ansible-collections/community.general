# Copyright (c) 2027, Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest
from ansible.module_utils import basic
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    exit_json,
    fail_json,
    set_module_args,
)

from ansible_collections.community.general.plugins.modules import nomad_job

CONTENT = 'job "demo" {}'
VARIABLES = "count = 3"
JOB = {"ID": "demo", "Name": "demo"}


@pytest.fixture
def client(mocker):
    mocker.patch.multiple(basic.AnsibleModule, exit_json=exit_json, fail_json=fail_json)
    client = mocker.patch.object(nomad_job, "setup_nomad_client").return_value
    client.jobs.request.return_value.json.return_value = JOB
    client.jobs.parse.return_value = JOB
    client.job.plan_job.return_value = {"Diff": {"Type": "Added"}}
    client.job.get_job.return_value = {"Status": "running"}
    return client


@pytest.mark.parametrize("state", ["present", "absent"])
@pytest.mark.parametrize("check", [False, True])
@pytest.mark.parametrize("variables", [None, VARIABLES])
def test_hcl(client, state, check, variables):
    args = dict(host="localhost", state=state, content=CONTENT, _ansible_check_mode=check)
    if variables is not None:
        args["input_vars"] = variables
    with set_module_args(args), pytest.raises(AnsibleExitJson) as result:
        nomad_job.main()
    assert result.value.args[0]["changed"]
    if variables is None:
        client.jobs.parse.assert_called_once_with(CONTENT)
        client.jobs.request.assert_not_called()
    else:
        client.jobs.parse.assert_not_called()
        client.jobs.request.assert_called_once_with(
            "parse",
            json={"JobHCL": CONTENT, "Canonicalize": False, "Variables": VARIABLES},
            method="post",
            allow_redirects=True,
        )
    if state == "present":
        client.job.plan_job.assert_called_once_with("demo", {"job": JOB}, diff=True)
        if not check:
            client.jobs.register_job.assert_called_once_with({"job": JOB})
    else:
        client.job.get_job.assert_called_once_with("demo")
        if not check:
            client.job.deregister_job.assert_called_once_with("demo")
    if check:
        client.jobs.register_job.assert_not_called()
        client.job.deregister_job.assert_not_called()


@pytest.mark.parametrize("options", [dict(content="{}", content_format="json"), dict(name="demo")])
def test_requires_hcl(client, options):
    args = dict(host="localhost", state="absent", input_vars=VARIABLES, **options)
    with set_module_args(args), pytest.raises(AnsibleFailJson) as result:
        nomad_job.main()
    assert "input_vars" in result.value.args[0]["msg"]
    client.jobs.request.assert_not_called()
    client.job.get_job.assert_not_called()


@pytest.mark.parametrize("state", ["present", "absent"])
def test_parse_error(client, state):
    client.jobs.request.side_effect = ValueError("invalid private value")
    args = dict(host="localhost", state=state, content=CONTENT, input_vars='key = "private"')
    with set_module_args(args), pytest.raises(AnsibleFailJson) as result:
        nomad_job.main()
    assert "private" not in str(result.value.args)
    assert "parse" in result.value.args[0]["msg"]
    client.job.plan_job.assert_not_called()
    client.job.get_job.assert_not_called()


def test_unchanged_plan(client):
    client.job.plan_job.return_value = {"Diff": {"Type": "None"}}
    args = dict(host="localhost", state="present", content=CONTENT, input_vars=VARIABLES)
    with set_module_args(args), pytest.raises(AnsibleExitJson) as result:
        nomad_job.main()
    assert not result.value.args[0]["changed"]
    client.jobs.register_job.assert_not_called()


@pytest.mark.parametrize("state, force_start", [("present", False), ("present", True), ("absent", False)])
def test_job_error(client, state, force_start):
    if state == "present" and not force_start:
        client.job.plan_job.side_effect = ValueError("invalid private value")
    else:
        client.job.plan_job.return_value = {"Diff": {"Type": "None"}}
        client.job.get_job.side_effect = ValueError("invalid private value")
    args = dict(host="localhost", state=state, content=CONTENT, input_vars='key = "private"', force_start=force_start)
    with set_module_args(args), pytest.raises(AnsibleFailJson) as result:
        nomad_job.main()
    assert "private" not in str(result.value.args)
    assert result.value.args[0]["exception"] is None
    client.jobs.register_job.assert_not_called()
    client.job.deregister_job.assert_not_called()
