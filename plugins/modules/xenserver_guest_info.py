#!/usr/bin/python
#
# Copyright (c) 2018, Bojan Vitnik <bvitnik@yahoo.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: xenserver_guest_info
short_description: Retrieves information about virtual machines running on a XenServer/XCP-ng host or in a pool
description:
  - Retrieves information about virtual machines from XAPI-compatible hosts and pools, including XenServer and XCP-ng.
author:
  - Bojan Vitnik (@bvitnik) <bvitnik@yahoo.com>
notes:
  - The minimum supported version of XenServer is 5.6.
  - The module was tested with XenServer versions ranging from 6.5 to 8.4 and XCP-ng versions ranging from 7.6 to 8.3.
  - 'Install the XenAPI Python library on the Ansible Control Node by running C(pip install XenAPI). Alternatively, copy the
    C(XenAPI.py) file from the XenServer SDK into the Python site-packages directory on the Control Node. The latest
    version is also available from GitHub:
    U(https://raw.githubusercontent.com/xapi-project/xen-api/refs/heads/master/python3/examples/XenAPI/XenAPI.py).'
  - If no scheme is specified in C(hostname), the module defaults to C(http://) because C(https://) is problematic in most setups.
    Make sure you are accessing a XenServer/XCP-ng host in a trusted environment or use the C(https://) scheme explicitly.
  - To use the C(https://) scheme for C(hostname), import the host certificate into your OS certificate store or set
    O(validate_certs=false). Setting this option requires the XenAPI library from the XenServer 7.2 SDK or newer.
requirements:
  - XenAPI
options:
  name:
    description:
      - Name of the VM to retrieve information about.
      - VMs running on XenServer/XCP-ng do not necessarily have unique names. The module fails if multiple VMs with the same
        name are found. Use O(uuid) to identify the VM in that case.
      - This parameter is case sensitive.
    type: str
    aliases: [name_label]
  uuid:
    description:
      - UUID of the VM to retrieve information about. Use this to identify a VM when its name is not unique, or specify it
        instead of the name.
      - This is the unique identifier assigned by XenServer/XCP-ng.
    type: str
extends_documentation_fragment:
  - community.general._xenserver.documentation
  - community.general._attributes
  - community.general._attributes.info_module
"""

EXAMPLES = r"""
- name: Retrieve VM information
  community.general.xenserver_guest_info:
    hostname: "{{ xenserver_hostname }}"
    username: "{{ xenserver_username }}"
    password: "{{ xenserver_password }}"
    name: testvm_11
  delegate_to: localhost
  register: vm_info
"""

RETURN = r"""
instance:
  description: Metadata about the VM.
  returned: always
  type: dict
  sample:
    {
      "cdrom": {
        "type": "none"
      },
      "customization_agent": "native",
      "disks": [
        {
          "name": "testvm_11-0",
          "name_desc": "",
          "os_device": "xvda",
          "size": 42949672960,
          "sr": "Local storage",
          "sr_uuid": "0af1245e-bdb0-ba33-1446-57a962ec4075",
          "uuid": "3f98b388-b2c0-4355-9a01-15c0e61b5a76",
          "vbd_userdevice": "0",
          "vdi_type": "vhd"
        },
        {
          "name": "testvm_11-1",
          "name_desc": "",
          "os_device": "xvdb",
          "size": 42949672960,
          "sr": "Local storage",
          "sr_uuid": "0af1245e-bdb0-ba33-1446-57a962ec4075",
          "uuid": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
          "vbd_userdevice": "1",
          "vdi_type": "vhd"
        }
      ],
      "domid": "56",
      "folder": "",
      "hardware": {
        "memory_mb": 8192,
        "num_cpu_cores_per_socket": 2,
        "num_cpus": 4
      },
      "home_server": "",
      "is_template": false,
      "name": "testvm_11",
      "name_desc": "",
      "networks": [
        {
          "gateway": "192.168.0.254",
          "gateway6": "fc00::fffe",
          "ip": "192.168.0.200",
          "ip6": [
            "fe80:0000:0000:0000:e9cb:625a:32c5:c291",
            "fc00:0000:0000:0000:0000:0000:0000:0001"
          ],
          "mac": "ba:91:3a:48:20:76",
          "mtu": "1500",
          "name": "Pool-wide network associated with eth1",
          "netmask": "255.255.255.128",
          "prefix": "25",
          "prefix6": "64",
          "vif_device": "0"
        }
      ],
      "other_config": {
        "base_template_name": "Windows Server 2016 (64-bit)",
        "import_task": "OpaqueRef:e43eb71c-45d6-5351-09ff-96e4fb7d0fa5",
        "install-methods": "cdrom",
        "instant": "true",
        "mac_seed": "f83e8d8a-cfdc-b105-b054-ef5cb416b77e"
      },
      "platform": {
        "acpi": "1",
        "apic": "true",
        "cores-per-socket": "2",
        "device_id": "0002",
        "hpet": "true",
        "nx": "true",
        "pae": "true",
        "timeoffset": "-25200",
        "vga": "std",
        "videoram": "8",
        "viridian": "true",
        "viridian_reference_tsc": "true",
        "viridian_time_ref_count": "true"
      },
      "state": "poweredon",
      "uuid": "e3c0b2d5-5f05-424e-479c-d3df8b3e7cda",
      "xenstore_data": {
        "vm-data": ""
      }
    }
"""


import typing as t

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.community.general.plugins.module_utils._xenserver import (
    XenServerObject,
    gather_vm_facts,
    gather_vm_params,
    get_object_ref,
    xenserver_common_argument_spec,
)

if t.TYPE_CHECKING:  # pragma: no cover
    from ansible_collections.community.general.plugins.module_utils._typing import (
        ArgumentSpecT,
        ModuleReturnChangedReq,
    )

    class ResultDict(ModuleReturnChangedReq):
        failed: bool
        instance: t.NotRequired[dict[str, t.Any]]


class XenServerVM(XenServerObject):
    """Class for retrieving information about a XenServer/XCP-ng VM.

    Attributes:
        vm_ref (str): XAPI reference to the VM.
        vm_params (dict[str, Any]): A dictionary of VM parameters returned by
            the gather_vm_params() function.
    """

    vm_ref: str | None
    vm_params: dict[str, t.Any]

    def __init__(self, module: AnsibleModule) -> None:
        """Initializes the XenServerVM instance using module parameters.

        Args:
            module: Reference to an AnsibleModule object.
        """
        super().__init__(module)

        self.vm_ref = get_object_ref(
            self.module,
            self.module.params["name"],
            self.module.params["uuid"],
            obj_type="VM",
            fail=True,
            msg_prefix="VM search: ",
        )
        self.gather_params()

    def gather_params(self) -> None:
        """Retrieves the VM parameters from the XAPI database."""
        self.vm_params = gather_vm_params(self.module, self.vm_ref)

    def gather_facts(self) -> dict[str, t.Any]:
        """Retrieves and returns information about the VM."""
        return gather_vm_facts(self.module, self.vm_params)


def get_argument_spec() -> ArgumentSpecT:
    argument_spec = xenserver_common_argument_spec()
    argument_spec.update(
        name=dict(type="str", aliases=["name_label"]),
        uuid=dict(type="str"),
    )

    return argument_spec


def main() -> None:
    argument_spec = get_argument_spec()

    module = AnsibleModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
        required_one_of=[
            ["name", "uuid"],
        ],
    )

    result: ResultDict = {"failed": False, "changed": False}

    # The module exits with an error message if no VM is found.
    vm = XenServerVM(module)

    # Retrieve VM information.
    result["instance"] = vm.gather_facts()

    # There was no error so exit cleanly.
    module.exit_json(**result)


if __name__ == "__main__":
    main()
