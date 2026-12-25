#!/usr/bin/python

# Copyright (c) 2026, Amin Dhouib (@AminDhouib)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: notifly
short_description: Trigger a Notifly workflow to notify by email, SMS, push, chat or in-app
version_added: 14.2.0
description:
  - Trigger a workflow on U(https://notifly.io) with its REST API.
  - The workflow decides how the notification is delivered, for example by email, SMS, push, chat or in-app,
    so one task can reach several channels.
  - Every run triggers the workflow and sends the notifications again, so the module always reports a change.
    No request is sent in check mode.
  - Notifly answers with HTTP 201 even when the workflow did not run, for example because it is inactive, has no
    steps or has no valid recipient. The module fails in that case.
author: "Amin Dhouib (@AminDhouib)"
extends_documentation_fragment:
  - community.general._attributes
attributes:
  check_mode:
    support: full
    details:
      - No request is sent, and the module reports a change as a real run does.
  diff_mode:
    support: none
options:
  api_key:
    description:
      - Notifly API key, sent in the C(Authorization) header as C(ApiKey).
    type: str
    required: true
  workflow:
    description:
      - The trigger identifier of the workflow to run, shown on the workflow page in the Notifly dashboard.
    type: str
    required: true
  to:
    description:
      - Who receives the notification.
      - Either the identifier of an existing subscriber as a string, or a dictionary as described for the
        C(to) field of the trigger event in the Notifly API, for example with C(subscriberId) and C(email).
      - A list of these reaches several recipients with one trigger.
    type: raw
    required: true
  payload:
    description:
      - Data the workflow can use in its templates, for example as C(payload.host).
    type: dict
    default: {}
  transaction_id:
    description:
      - An identifier that prevents duplicate triggers. Notifly ignores a trigger that uses an identifier it has
        already seen, and answers as it did for the first one.
      - Notifly generates an identifier when it is not set.
    type: str
  timeout:
    description:
      - HTTP connection timeout in seconds.
    type: int
    default: 30
  http_agent:
    description:
      - HTTP user agent to send.
    type: str
    default: ansible-community.general.notifly
seealso:
  - name: Notifly API reference
    description: The REST API this module uses.
    link: https://notifly.io/docs/api
"""

EXAMPLES = r"""
- name: Tell the on-call subscriber that a host failed
  community.general.notifly:
    api_key: "{{ notifly_api_key }}"
    workflow: ansible-run
    to: john-test
    payload:
      host: "{{ inventory_hostname }}"
      status: failed
  delegate_to: localhost

- name: Trigger once per deployment, even if the play is run again
  community.general.notifly:
    api_key: "{{ notifly_api_key }}"
    workflow: deploy-finished
    to:
      subscriberId: john-test
      email: john@example.com
    payload:
      version: "{{ app_version }}"
    transaction_id: "deploy-{{ app_version }}"
  delegate_to: localhost
"""

RETURN = r"""
status:
  description: Status that Notifly gives to the trigger.
  type: str
  returned: success
  sample: processed
transaction_id:
  description: Identifier of the trigger in Notifly, which is also the identifier of the run in the dashboard.
  type: str
  returned: success, except in check mode
  sample: txn_wyufXnXYxHgHKMv4n3G9N
"""

import typing as t
from collections.abc import Mapping

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.urls import fetch_url

if t.TYPE_CHECKING:  # pragma: no cover
    from ansible_collections.community.general.plugins.module_utils._typing import (
        ArgumentSpecT,
        ModuleReturnChangedReq,
    )

    class ResultDict(ModuleReturnChangedReq):
        status: str
        transaction_id: str | None


USER_AGENT = "ansible-community.general.notifly"
URL = "https://api.notifly.io/v1/events/trigger"


def get_argument_spec() -> ArgumentSpecT:
    return dict(
        api_key=dict(type="str", required=True, no_log=True),
        workflow=dict(type="str", required=True),
        to=dict(type="raw", required=True),
        payload=dict(type="dict", default={}),
        transaction_id=dict(type="str"),
        timeout=dict(type="int", default=30),
        http_agent=dict(type="str", default=USER_AGENT),
    )


def error_text(answer: t.Any, default: str) -> str:
    """Return the message of an error answer, which Notifly gives as a string or a list of strings."""
    if not isinstance(answer, Mapping):
        return default
    message = answer.get("message") or answer.get("error") or default
    if isinstance(message, list):
        message = "; ".join(str(item) for item in message)
    return str(message)


def trigger(module: AnsibleModule) -> ResultDict:
    params = module.params
    body: dict[str, t.Any] = {"name": params["workflow"], "to": params["to"], "payload": params["payload"]}
    if params["transaction_id"]:
        body["transactionId"] = params["transaction_id"]

    response, info = fetch_url(
        module,
        URL,
        data=module.jsonify(body),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"ApiKey {params['api_key']}",
        },
        method="POST",
        timeout=params["timeout"],
    )
    status = info["status"]
    if status == -1:
        module.fail_json(msg=f"Could not reach {URL}: {info['msg']}")

    raw = info.get("body") if status >= 400 else response.read()
    try:
        answer = module.from_json(raw) if raw else {}
    except ValueError:
        answer = None
    if status >= 400:
        module.fail_json(msg=f"Notifly API error: HTTP {status}: {error_text(answer, info['msg'])}")
    if not isinstance(answer, Mapping):
        module.fail_json(msg=f"Notifly answered HTTP {status} with something that is not a JSON object")

    data = answer.get("data")
    if not isinstance(data, Mapping) or data.get("acknowledged") is not True or data.get("status") != "processed":
        state = data.get("status") if isinstance(data, Mapping) else None
        module.fail_json(
            msg=f"Notifly did not run workflow {params['workflow']!r} (status: {state}): {error_text(data, 'no details')}"
        )
    return {"changed": True, "status": data["status"], "transaction_id": data.get("transactionId")}


def main() -> None:
    module = AnsibleModule(
        argument_spec=get_argument_spec(),
        supports_check_mode=True,
    )

    if module.check_mode:
        module.exit_json(changed=True)

    module.exit_json(**trigger(module))


if __name__ == "__main__":
    main()
