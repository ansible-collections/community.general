#!/usr/bin/python

# Copyright (c) 2026, ArabyBot <support@arabybot.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: arabybot_message
short_description: Send a WhatsApp message through ArabyBot
version_added: 14.2.0
description:
  - Sends an approved WhatsApp template, or a text, from a WhatsApp Business number that is connected to
    L(ArabyBot, https://arabybot.com/?lang=en).
  - WhatsApp accepts a text only within 24 hours of the recipient's last message to the number. A template is accepted
    at any time, which makes it the one to use for alerts and reports.
author: "ArabyBot (@arabyhost)"
extends_documentation_fragment:
  - community.general._attributes
attributes:
  check_mode:
    support: full
    details:
      - Nothing is sent in check mode.
  diff_mode:
    support: none
options:
  api_key:
    description:
      - The send key of the ArabyBot account.
    type: str
    required: true
  to:
    description:
      - Telephone number of the recipient with its country code, for example V(201001234567).
    type: str
    required: true
  template:
    description:
      - Name of an approved template.
      - Exactly one of O(template) and O(text) is required.
    type: str
  language:
    description:
      - Language of the template, for example V(ar) or V(en).
      - Only used with O(template).
    type: str
  variables:
    description:
      - Values of the variables in the body of the template, in their order.
      - Only used with O(template).
    type: list
    elements: str
  header:
    description:
      - Value of the header of the template. This is the URL of the image, video, or document, or the text of the
        variable in the header.
      - Only used with O(template).
    type: str
  buttons:
    description:
      - Values of the variable buttons of the template, in their order.
      - Only used with O(template).
    type: list
    elements: str
  text:
    description:
      - Text of the message, up to 4096 characters.
      - Exactly one of O(template) and O(text) is required.
    type: str
  sender:
    description:
      - The number to send from, if more than one is connected to the account.
      - Without it the default number of the account is used.
    type: str
  reference:
    description:
      - A name for this message, up to 100 characters.
      - A message with the same reference is sent only once, so a play can be run again without repeating the message.
    type: str
  timeout:
    description:
      - Time to wait for an answer, in seconds.
    type: int
    default: 30
notes:
  - The module contacts the API from the host it runs on. Use C(delegate_to=localhost) to send from the control node.
seealso:
  - name: ArabyBot send API
    description: Reference of the API used by this module.
    link: https://arabybot.com/developers?lang=en
"""

EXAMPLES = r"""
- name: Tell the team that the deployment has finished
  community.general.arabybot_message:
    api_key: "{{ arabybot_api_key }}"
    to: "201001234567"
    template: deployment_finished
    language: en
    variables:
      - "{{ inventory_hostname }}"
      - "{{ app_version }}"
  delegate_to: localhost

- name: Send the message once for each version, however often the play runs
  community.general.arabybot_message:
    api_key: "{{ arabybot_api_key }}"
    to: "201001234567"
    template: deployment_finished
    language: en
    variables:
      - "{{ inventory_hostname }}"
      - "{{ app_version }}"
    reference: "deploy-{{ inventory_hostname }}-{{ app_version }}"
  delegate_to: localhost

- name: Answer someone who has written to the number in the last 24 hours
  community.general.arabybot_message:
    api_key: "{{ arabybot_api_key }}"
    to: "201001234567"
    text: The backup of {{ inventory_hostname }} is complete.
  delegate_to: localhost
"""

RETURN = r"""
message_id:
  description: The ID of the message, with which its delivery can be followed in the API.
  returned: success and not in check mode
  type: int
  sample: 48213
status:
  description:
    - State of the message when the API answered.
    - V(accepted) means that WhatsApp has taken the message, and V(queued) that it waits for its turn.
  returned: success and not in check mode
  type: str
  sample: accepted
duplicate:
  description: Whether a message with the same O(reference) had already been sent, so that nothing was sent now.
  returned: success and not in check mode
  type: bool
  sample: false
error_code:
  description: Code of the error in the answer of the API.
  returned: failure, when the API gave one
  type: str
  sample: TEMPLATE_NOT_FOUND
"""

import json
import typing as t

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.urls import fetch_url

BASE_URL = "https://app.arabybot.com/api/v1/messages"
TEMPLATE_OPTIONS = ("language", "variables", "header", "buttons")


def build_request(params: dict[str, t.Any]) -> tuple[str, dict[str, t.Any]]:
    """Return the URL and the body of the request for the options of the module."""
    body = {"to": params["to"], "from": params["sender"], "reference": params["reference"]}
    if params["template"] is not None:
        kind = "template"
        body["template"] = params["template"]
        body.update({name: params[name] for name in TEMPLATE_OPTIONS})
    else:
        kind = "text"
        body["text"] = params["text"]
    return f"{BASE_URL}/{kind}", {name: value for name, value in body.items() if value is not None}


def parse_answer(content: bytes | str | None) -> dict[str, t.Any]:
    """Return the JSON object in an answer, or an empty dictionary if there is none."""
    try:
        answer = json.loads(content or "")
    except ValueError:
        return {}
    return answer if isinstance(answer, dict) else {}


def send(module: AnsibleModule) -> dict[str, t.Any]:
    url, body = build_request(module.params)
    response, info = fetch_url(
        module,
        url,
        method="POST",
        data=json.dumps(body),
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {module.params['api_key']}",
            "Content-Type": "application/json",
        },
        timeout=module.params["timeout"],
    )
    # with an error status, fetch_url() has read the content already and left it in info["body"]
    content = info["body"] if "body" in info else response and response.read()
    answer = parse_answer(content)

    if not 200 <= info["status"] < 300 or not answer.get("success"):
        reason = answer.get("message_en") or answer.get("message") or info["msg"]
        result = {"error_code": answer["error_code"]} if "error_code" in answer else {}
        module.fail_json(msg=f"The message was not sent (HTTP status {info['status']}): {reason}", **result)

    return {
        "message_id": answer.get("id"),
        "status": answer.get("status"),
        "duplicate": bool(answer.get("duplicate")),
    }


def main() -> None:
    module = AnsibleModule(
        argument_spec=dict(
            api_key=dict(type="str", required=True, no_log=True),
            to=dict(type="str", required=True),
            template=dict(type="str"),
            language=dict(type="str"),
            variables=dict(type="list", elements="str"),
            header=dict(type="str"),
            buttons=dict(type="list", elements="str"),
            text=dict(type="str"),
            sender=dict(type="str"),
            reference=dict(type="str"),
            timeout=dict(type="int", default=30),
        ),
        mutually_exclusive=[("template", "text")],
        required_one_of=[("template", "text")],
        required_by={name: "template" for name in TEMPLATE_OPTIONS},
        supports_check_mode=True,
    )

    if module.check_mode:
        module.exit_json(changed=True)

    result = send(module)
    module.exit_json(changed=not result["duplicate"], **result)


if __name__ == "__main__":
    main()
