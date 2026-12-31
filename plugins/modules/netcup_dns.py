#!/usr/bin/python

# Copyright (c) 2018 Nicolai Buchwitz <nb@tipi-net.de>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: netcup_dns
notes: []
short_description: Manage Netcup DNS records
description:
  - Manages DNS records using the Netcup API, see the docs U(https://www.netcup.com/en/helpcenter/documentation/domain/netcup-api).
  - The API only manages CloudDNS domains. For all others, specify O(customer_id) and O(api_password) to use the deprecated
    legacy API, see the docs U(https://ccp.netcup.net/run/webservice/servers/endpoint.php).
  - Do not use the legacy API for CloudDNS domains. It may report success without changing the zone.
extends_documentation_fragment:
  - community.general._attributes
attributes:
  check_mode:
    support: full
  diff_mode:
    support: full
    version_added: 12.3.0
options:
  api_key:
    description:
      - API key for authentication, must be obtained using the netcup CCP (U(https://ccp.netcup.net)).
      - The legacy API needs its own key.
    required: true
    type: str
  api_password:
    description:
      - API password for the legacy API, must be obtained using the netcup CCP (U(https://ccp.netcup.net)).
      - Required together with O(customer_id). Always required before community.general 14.2.0.
    type: str
  customer_id:
    description:
      - Netcup customer ID for the legacy API.
      - Required together with O(api_password). Always required before community.general 14.2.0.
    type: int
  domain:
    description:
      - Domainname the records should be added / removed.
    required: true
    type: str
  record:
    description:
      - Record to add or delete, supports wildcard (V(*)). Default is V(@) (that is, the zone name).
    default: "@"
    aliases: [name]
    type: str
  type:
    description:
      - Record type.
      - Support for V(OPENPGPKEY), V(SMIMEA) and V(SSHFP) was added in community.general 8.1.0.
      - Record types V(OPENPGPKEY) and V(SMIMEA) require nc-dnsapi >= 0.1.5.
      - Record type V(SSHFP) requires nc-dnsapi >= 0.1.6.
    choices: ['A', 'AAAA', 'MX', 'CNAME', 'CAA', 'SRV', 'TXT', 'TLSA', 'NS', 'DS', 'OPENPGPKEY', 'SMIMEA', 'SSHFP']
    required: true
    type: str
  value:
    description:
      - Record value.
    required: true
    type: str
  solo:
    type: bool
    default: false
    description:
      - Whether the record should be the only one for that record type and record name. Only use with O(state=present).
      - This deletes all other records with the same record name and type.
  priority:
    description:
      - Record priority. Required for O(type=MX).
    type: int
  ttl:
    description:
      - TTL of the record in seconds. Only supported for CloudDNS domains, and ignored for O(state=absent).
      - If not specified, new records get a TTL of 3600 and existing records keep theirs.
    type: int
    version_added: 14.2.0
  state:
    description:
      - Whether the record should exist or not.
    default: present
    choices: ['present', 'absent']
    type: str
  timeout:
    description:
      - HTTP(S) connection timeout in seconds.
    default: 5
    type: int
    version_added: 5.7.0
requirements:
  - "nc-dnsapi >= 0.1.3"
  - "nc-dnsapi >= 1.0.0 for CloudDNS domains"
author: "Nicolai Buchwitz (@nbuchwitz)"
"""

EXAMPLES = r"""
- name: Create a record of type A for a CloudDNS domain
  community.general.netcup_dns:
    api_key: "..."
    domain: "example.com"
    name: "mail"
    type: "A"
    value: "127.0.0.1"
    ttl: 300

- name: Create a record of type A with the legacy API
  community.general.netcup_dns:
    api_key: "..."
    api_password: "..."
    customer_id: "..."
    domain: "example.com"
    name: "mail"
    type: "A"
    value: "127.0.0.1"

- name: Delete that record
  community.general.netcup_dns:
    api_key: "..."
    api_password: "..."
    customer_id: "..."
    domain: "example.com"
    name: "mail"
    type: "A"
    value: "127.0.0.1"
    state: absent

- name: Create a wildcard record
  community.general.netcup_dns:
    api_key: "..."
    api_password: "..."
    customer_id: "..."
    domain: "example.com"
    name: "*"
    type: "A"
    value: "127.0.1.1"

- name: Set the MX record for example.com
  community.general.netcup_dns:
    api_key: "..."
    api_password: "..."
    customer_id: "..."
    domain: "example.com"
    type: "MX"
    value: "mail.example.com"

- name: Set a record and ensure that this is the only one
  community.general.netcup_dns:
    api_key: "..."
    api_password: "..."
    customer_id: "..."
    name: "demo"
    domain: "example.com"
    type: "AAAA"
    value: "::1"
    solo: true

- name: Increase the connection timeout to avoid problems with an unstable connection
  community.general.netcup_dns:
    api_key: "..."
    api_password: "..."
    customer_id: "..."
    domain: "example.com"
    name: "mail"
    type: "A"
    value: "127.0.0.1"
    timeout: 30
"""

RETURN = r"""
records:
  description: List containing all records.
  returned: success
  type: list
  elements: dict
  contains:
    name:
      description: The record name.
      returned: success
      type: str
      sample: fancy-hostname
    type:
      description: The record type.
      returned: success
      type: str
      sample: A
    value:
      description: The record destination.
      returned: success
      type: str
      sample: 127.0.0.1
    priority:
      description: The record priority (only relevant if RV(records[].type=MX)).
      returned: success
      type: int
      sample: 0
    id:
      description: Internal ID of the record, a UUID for CloudDNS domains.
      returned: success
      type: str
      sample: "12345"
    ttl:
      description: The TTL of the record in seconds, V(null) with the legacy API.
      returned: success
      type: int
      sample: 3600
      version_added: 14.2.0
"""

import traceback

from ansible.module_utils.basic import AnsibleModule, missing_required_lib

NCDNSAPI_IMP_ERR = None
try:
    import nc_dnsapi
    from nc_dnsapi import DNSRecord

    HAS_NCDNSAPI = True
except ImportError:
    NCDNSAPI_IMP_ERR = traceback.format_exc()
    HAS_NCDNSAPI = False


def main():
    module = AnsibleModule(
        argument_spec=dict(
            api_key=dict(required=True, no_log=True),
            api_password=dict(no_log=True),
            customer_id=dict(type="int"),
            domain=dict(required=True),
            record=dict(default="@", aliases=["name"]),
            type=dict(
                required=True,
                choices=[
                    "A",
                    "AAAA",
                    "MX",
                    "CNAME",
                    "CAA",
                    "SRV",
                    "TXT",
                    "TLSA",
                    "NS",
                    "DS",
                    "OPENPGPKEY",
                    "SMIMEA",
                    "SSHFP",
                ],
            ),
            value=dict(required=True),
            priority=dict(type="int"),
            ttl=dict(type="int"),
            solo=dict(type="bool", default=False),
            state=dict(choices=["present", "absent"], default="present"),
            timeout=dict(type="int", default=5),
        ),
        required_together=[("customer_id", "api_password")],
        supports_check_mode=True,
    )

    if not HAS_NCDNSAPI:
        module.fail_json(msg=missing_required_lib("nc-dnsapi"), exception=NCDNSAPI_IMP_ERR)

    use_legacy_api = module.params["customer_id"] is not None
    if not use_legacy_api and not hasattr(nc_dnsapi, "CloudDNSClient"):
        module.fail_json(msg=missing_required_lib("nc-dnsapi >= 1.0.0", reason="for CloudDNS domains"))

    api_key = module.params["api_key"]
    api_password = module.params["api_password"]
    customer_id = module.params["customer_id"]
    domain = module.params["domain"]
    record_type = module.params["type"]
    record = module.params["record"]
    value = module.params["value"]
    priority = module.params["priority"]
    ttl = module.params["ttl"]
    solo = module.params["solo"]
    state = module.params["state"]
    timeout = module.params["timeout"]

    if record_type == "MX" and not priority:
        module.fail_json(msg="record type MX required the 'priority' argument")
    if ttl is not None and use_legacy_api:
        module.fail_json(msg="ttl is only supported for CloudDNS domains")
    if ttl is not None and ttl < 1:
        module.fail_json(msg="ttl must be at least 1")

    has_changed = False

    diff_mode = module._diff
    diff = None

    all_records = []
    try:
        if use_legacy_api:
            client = nc_dnsapi.Client(customer_id, api_key, api_password, timeout)
        else:
            client = nc_dnsapi.CloudDNSClient(api_key, timeout)

        with client as api:
            all_records = api.dns_records(domain)
            record = DNSRecord(record, record_type, value, priority=priority)
            if not use_legacy_api:
                # Ignore a trailing dot in the value. IDs may differ between requests.
                record = api.dns_record(domain, record) or record
                record.id = None

            if diff_mode:
                diff_before = into_diffable(all_records, domain)
                diff_after = all_records.copy()
            # try to get existing record
            record_exists = False
            for r in all_records:
                if r == record:
                    record_exists = True
                    record = r

                    break

            if state == "present":
                obsolete_records = []
                if solo:
                    obsolete_records = [
                        r
                        for r in all_records
                        if r.hostname == record.hostname
                        and r.type == record.type
                        and r.destination != record.destination
                    ]

                new_record = None
                if not record_exists:
                    new_record = record
                    if ttl is not None:
                        new_record.ttl = ttl
                elif ttl is not None and record.ttl != ttl:
                    new_record = DNSRecord(
                        record.hostname,
                        record.type,
                        record.destination,
                        priority=record.priority,
                        id=record.id,
                        ttl=ttl,
                    )

                if diff_mode:
                    diff_after = [r for r in diff_after if r not in obsolete_records]
                    if record_exists and new_record:
                        diff_after = [new_record if r is record else r for r in diff_after]
                    elif new_record:
                        diff_after.append(new_record)

                has_changed = bool(obsolete_records or new_record)
                if has_changed and not module.check_mode:
                    if use_legacy_api:
                        if obsolete_records:
                            all_records = api.delete_dns_records(domain, obsolete_records)
                        if new_record:
                            all_records = api.add_dns_record(domain, new_record)
                    else:
                        # A single commit, so that the old records are kept if it fails
                        for r in obsolete_records:
                            r.deleterecord = True
                        all_records = api.update_dns_records(
                            domain, obsolete_records + ([new_record] if new_record else [])
                        )
            elif state == "absent" and record_exists:
                if not module.check_mode:
                    all_records = api.delete_dns_record(domain, record)

                if diff_mode:
                    diff_after.remove(record)
                has_changed = True
        if diff_mode:
            diff = dict(before=diff_before, after=into_diffable(diff_after, domain))

    except Exception as ex:
        module.fail_json(msg=str(ex))

    module.exit_json(changed=has_changed, diff=diff, result={"records": [record_data(r) for r in all_records]})


def record_data(r):
    return {
        "name": r.hostname,
        "type": r.type,
        "value": r.destination,
        "priority": r.priority,
        "id": r.id,
        # Not available before nc-dnsapi 1.0.0
        "ttl": getattr(r, "ttl", None),
    }


def into_diffable(records, domain):
    return {domain: [record_data(r) for r in records]}


if __name__ == "__main__":
    main()
