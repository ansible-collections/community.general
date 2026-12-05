# Copyright (c) 2026, Alexei Znamensky <russoz@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
import os

import pytest
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.general.plugins.modules import jenkins_job


@pytest.mark.parametrize(
    "validate_certs, expected_env",
    [
        (True, None),
        (False, "0"),
    ],
)
def test_validate_certs_env_set_before_connection(mocker, monkeypatch, capfd, validate_certs, expected_env):
    monkeypatch.delenv("PYTHONHTTPSVERIFY", raising=False)
    env_at_connection = []

    def make_server(*args, **kwargs):
        env_at_connection.append(os.environ.get("PYTHONHTTPSVERIFY"))
        server = mocker.MagicMock()
        server.job_exists.return_value = False
        return server

    jenkins_cls = mocker.patch.object(jenkins_job.jenkins, "Jenkins", side_effect=make_server)

    with set_module_args(
        {
            "name": "test-job",
            "state": "absent",
            "url": "https://jenkins.example.com",
            "validate_certs": validate_certs,
        }
    ):
        with pytest.raises(SystemExit):
            jenkins_job.main()

    out, err = capfd.readouterr()
    result = json.loads(out)
    assert not result.get("failed"), result
    assert result["changed"] is False
    jenkins_cls.assert_called_once_with("https://jenkins.example.com")
    assert env_at_connection == [expected_env]
