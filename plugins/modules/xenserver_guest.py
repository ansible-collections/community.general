#!/usr/bin/python
#
# Copyright (c) 2018, Bojan Vitnik <bvitnik@yahoo.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: xenserver_guest
short_description: Provisions and manages virtual machines running on a XenServer/XCP-ng host or in a pool
description:
  - This module can provision new virtual machines from templates or other VMs, modify VM components such as network
    interfaces and disks, rename VMs, or remove VMs with their associated components.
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
  - 'Official guest OS network configuration is supported only for Windows guests on XenServer 7.0 or newer through the
    XenServer Guest Agent. The module detects whether this support is available; otherwise, it uses a custom method based on
    xenstore (see below). The Guest Agent supports only None and Static network configuration. None means that the interface uses DHCP,
    so V(none) and V(dhcp) have the same effect for O(networks[].type) and O(networks[].type6). For more information, see:
    U(https://web.archive.org/web/20180218110151/https://xenserver.org/blog/entry/set-windows-guest-vm-static-ip-address-in-xenserver.html).'
  - 'On platforms without official guest network configuration support, the module writes network parameters to the xenstore
    key C(vm-data/networks/<vif_device>). On *nix guests, inspect these parameters with C(xenstore ls) and C(xenstore read);
    on Windows guests, use the WMI interface. The parameters are also available under C(instance.xenstore_data) in the VM
    information returned by the module. Users can apply them by implementing a boot-time script or custom agent that reads
    the parameters from xenstore and configures the network. Xenstore data becomes available inside a guest only after a VM
    restart, so changing a parameter requires a VM restart. This XenAPI and xenstore limitation makes this method most useful
    for bootstrapping newly provisioned VMs and less useful for reconfiguring existing ones. For more information, see:
    U(https://support.citrix.com/article/CTX226713).'
requirements:
  - XenAPI
attributes:
  check_mode:
    support: full
  diff_mode:
    support: none
options:
  state:
    description:
      - Specify the state that the VM should be in.
      - If O(state) is V(present) and the VM exists, the module ensures that the VM's configuration matches the supplied
        parameters.
      - If O(state) is V(present) and the VM does not exist, the module provisions a VM with the supplied parameters.
      - If O(state) is V(absent) and the VM exists, the module removes the VM and its associated components.
      - If O(state) is V(poweredon) and the VM does not exist, the module provisions and powers on a VM with the supplied
        parameters.
    type: str
    default: present
    choices: [present, absent, poweredon]
  name:
    description:
      - Name of the VM to provision or manage.
      - VMs running on XenServer/XCP-ng do not necessarily have unique names. The module fails if multiple VMs with the same
        name are found. Use O(uuid) to identify the VM in that case.
      - This parameter is case sensitive.
    type: str
    aliases: [name_label]
  name_desc:
    description:
      - Description of the VM.
    type: str
  uuid:
    description:
      - UUID of the VM to manage. Use this to identify a VM when its name is not unique, or specify it instead of the name.
      - A supplied UUID is ignored when provisioning a VM because XenServer/XCP-ng assigns the UUID.
    type: str
  template:
    description:
      - Name of a template, an existing VM (which must be shut down), or a snapshot to use when provisioning a VM.
      - Templates, VMs, and snapshots on XenServer/XCP-ng do not necessarily have unique names. The module fails if multiple
        source objects have the same name.
      - If multiple source objects have the same name, use O(template_uuid) to identify the source object.
      - If the VM already exists, this setting is ignored.
      - This parameter is case sensitive.
    type: str
    aliases: [template_src]
  template_uuid:
    description:
      - UUID of a template, an existing VM, or a snapshot to use when provisioning a VM.
      - This option is required if the source name is not unique.
    type: str
  is_template:
    description:
      - Whether to convert the VM to a template.
    type: bool
    default: false
  folder:
    description:
      - Destination folder for the VM.
      - This parameter is case sensitive.
      - 'Example: O(folder=/path/to/myfolder).'
    type: str
  hardware:
    description:
      - Manage the VM's hardware parameters. The VM must be shut down to reconfigure them.
    type: dict
    suboptions:
      num_cpus:
        description:
          - Number of virtual CPUs.
        type: int
      num_cpu_cores_per_socket:
        description:
          - Number of cores per socket. O(hardware.num_cpus) must be a multiple of O(hardware.num_cpu_cores_per_socket).
        type: int
      memory_mb:
        description:
          - Amount of memory in MB.
        type: int
  disks:
    description:
      - A list of disks to add to the VM.
      - All parameters are case sensitive.
      - Removing or detaching the VM's existing disks is not supported.
      - Each new disk must specify either O(disks[].size) or one of the O(ignore:disks[].size_[tb,gb,mb,kb,b]) parameters.
      - The VM must be shut down to reconfigure disk sizes.
    type: list
    elements: dict
    aliases: [disk]
    suboptions:
      size:
        description:
          - 'Disk size with a unit. Supported units are V(b), V(kb), V(mb), V(gb), and V(tb). The VM must be shut down to
            reconfigure this parameter.'
          - If no unit is specified, the size is assumed to be in bytes.
        type: str
      size_b:
        description:
          - Disk size in bytes.
        type: str
      size_kb:
        description:
          - Disk size in kilobytes.
        type: str
      size_mb:
        description:
          - Disk size in megabytes.
        type: str
      size_gb:
        description:
          - Disk size in gigabytes.
        type: str
      size_tb:
        description:
          - Disk size in terabytes.
        type: str
      name:
        description:
          - Disk name.
        type: str
        aliases: [name_label]
      name_desc:
        description:
          - Disk description.
        type: str
      sr:
        description:
          - Storage Repository on which to create the disk. If omitted, the default SR is used. This option cannot be used to
            move a disk to another SR.
        type: str
      sr_uuid:
        description:
          - UUID of an SR on which to create the disk. Use this option if the SR name is not unique.
        type: str
  cdrom:
    description:
      - A CD-ROM configuration for the VM.
      - All parameters are case sensitive.
    type: dict
    suboptions:
      type:
        description:
          - The CD-ROM type. When set to V(none), the CD-ROM device is present but empty.
        type: str
        choices: [none, iso]
      iso_name:
        description:
          - The file name of an ISO image from one of the XenServer/XCP-ng ISO libraries (implies O(cdrom.type=iso)).
          - Required if O(cdrom.type) is set to V(iso).
        type: str
  networks:
    description:
      - A list of networks (in the order of the NICs).
      - All parameters are case sensitive.
      - The name is required for new NICs. Other parameters are optional.
    type: list
    elements: dict
    aliases: [network]
    suboptions:
      name:
        description:
          - Name of the XenServer/XCP-ng network to attach the network interface to.
        type: str
        aliases: [name_label]
      mac:
        description:
          - MAC address to assign to the interface.
        type: str
      type:
        description:
          - Type of IPv4 assignment. V(none) uses the operating system's default.
          - Depending on the operating system, this may configure the interface to use DHCP (for example, on Windows) or leave
            it unconfigured (for example, on Linux).
        type: str
        choices: [none, dhcp, static]
      ip:
        description:
          - Static IPv4 address (implies O(networks[].type=static)). You can include a prefix in the format
            C(<IPv4 address>/<prefix>) instead of specifying O(networks[].netmask).
        type: str
      netmask:
        description:
          - Static IPv4 netmask required for O(networks[].ip) if a prefix is not specified.
        type: str
      gateway:
        description:
          - Static IPv4 gateway.
        type: str
      type6:
        description:
          - Type of IPv6 assignment. V(none) uses the operating system's default.
        type: str
        choices: [none, dhcp, static]
      ip6:
        description:
          - Static IPv6 address (implies O(networks[].type6=static)) with a prefix in the format C(<IPv6 address>/<prefix>).
        type: str
      gateway6:
        description:
          - Static IPv6 gateway.
        type: str
  home_server:
    description:
      - Name of a XenServer/XCP-ng host that is the VM's home server.
      - This parameter is case sensitive.
    type: str
  custom_params:
    description:
      - Define a list of custom VM params to set on the VM.
      - This option is useful for advanced users familiar with managing VM params through the C(xe) CLI.
      - Each custom value object has two fields, O(custom_params[].key) and O(custom_params[].value) (see the example below).
    type: list
    elements: dict
    suboptions:
      key:
        description:
          - VM param name.
        type: str
        required: true
      value:
        description:
          - VM param value.
        type: raw
        required: true
  wait_for_ip_address:
    description:
      - Wait until XenServer/XCP-ng detects an IP address for the VM. If O(state) is set to V(absent), this parameter is ignored.
      - This requires XenServer/XCP-ng Guest Tools to be preinstalled on the VM to work properly.
    type: bool
    default: false
  state_change_timeout:
    description:
      - By default, the module waits indefinitely for the VM to change state or, if O(wait_for_ip_address=true), acquire an IP
        address.
      - If this parameter is set to a positive value, the module waits that many seconds for the state change or IP address.
      - If the wait times out, the module returns an error.
    type: int
    default: 0
  linked_clone:
    description:
      - Whether to create a linked clone from the template, an existing VM, or a snapshot. If V(false), the module creates a
        full copy.
      - This is equivalent to the C(Use storage-level fast disk clone) option in XenCenter/XCP-ng Center.
    type: bool
    default: false
  force:
    description:
      - Whether to ignore warnings and complete the requested actions.
      - This parameter is useful for removing a running VM or reconfiguring VM parameters that require the VM to be shut down.
    type: bool
    default: false
extends_documentation_fragment:
  - community.general._xenserver.documentation
  - community.general._attributes
"""

EXAMPLES = r"""
- name: Provision a VM from a template
  community.general.xenserver_guest:
    hostname: "{{ xenserver_hostname }}"
    username: "{{ xenserver_username }}"
    password: "{{ xenserver_password }}"
    folder: /testvms
    name: testvm_2
    state: poweredon
    template: Debian Trixie 13
    disks:
      - size_gb: 10
        sr: my_sr
    hardware:
      num_cpus: 6
      num_cpu_cores_per_socket: 3
      memory_mb: 512
    cdrom:
      type: iso
      iso_name: guest-tools.iso
    networks:
      - name: VM Network
        mac: aa:bb:dd:aa:00:14
    wait_for_ip_address: true
  delegate_to: localhost
  register: vm_info

- name: Provision a VM and convert it to a template
  community.general.xenserver_guest:
    hostname: "{{ xenserver_hostname }}"
    username: "{{ xenserver_username }}"
    password: "{{ xenserver_password }}"
    folder: /testvms
    name: testvm_6
    is_template: true
    disk:
      - size_gb: 10
        sr: my_sr
    hardware:
      memory_mb: 512
      num_cpus: 1
  delegate_to: localhost
  register: vm_info

- name: Rename a VM (requires the VM's UUID)
  community.general.xenserver_guest:
    hostname: "{{ xenserver_hostname }}"
    username: "{{ xenserver_username }}"
    password: "{{ xenserver_password }}"
    uuid: 421e4592-c069-924d-ce20-7e7533fab926
    name: new_name
    state: present
  delegate_to: localhost

- name: Remove a VM by UUID
  community.general.xenserver_guest:
    hostname: "{{ xenserver_hostname }}"
    username: "{{ xenserver_username }}"
    password: "{{ xenserver_password }}"
    uuid: 421e4592-c069-924d-ce20-7e7533fab926
    state: absent
  delegate_to: localhost

- name: Modify custom params (boot order)
  community.general.xenserver_guest:
    hostname: "{{ xenserver_hostname }}"
    username: "{{ xenserver_username }}"
    password: "{{ xenserver_password }}"
    name: testvm_8
    state: present
    custom_params:
      - key: HVM_boot_params
        value: {"order": "ndc"}
  delegate_to: localhost

- name: Customize network parameters
  community.general.xenserver_guest:
    hostname: "{{ xenserver_hostname }}"
    username: "{{ xenserver_username }}"
    password: "{{ xenserver_password }}"
    name: testvm_10
    networks:
      - name: VM Network
        ip: 192.168.1.100/24
        gateway: 192.168.1.1
      - type: dhcp
  delegate_to: localhost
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
changes:
  description: Detected or made changes to VM.
  returned: always
  type: list
  sample:
    [
      {
        "hardware": [
          "num_cpus"
        ]
      },
      {
        "disks_changed": [
          [],
          [
            "size"
          ]
        ]
      },
      {
        "disks_new": [
          {
            "name": "new-disk",
            "name_desc": "",
            "position": 2,
            "size_gb": "4",
            "vbd_userdevice": "2"
          }
        ]
      },
      {
        "cdrom": [
          "type",
          "iso_name"
        ]
      },
      {
        "networks_changed": [
          [
            "mac"
          ]
        ]
      },
      {
        "networks_new": [
          {
            "name": "Pool-wide network associated with eth2",
            "position": 1,
            "vif_device": "1"
          }
        ]
      },
      "need_poweredoff"
    ]
"""

import re
import typing as t

HAS_XENAPI = False
try:
    import XenAPI

    HAS_XENAPI = True
except ImportError:
    pass

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.common.network import is_mac

from ansible_collections.community.general.plugins.module_utils._xenserver import (
    XenServerObject,
    gather_vm_facts,
    gather_vm_params,
    get_object_ref,
    ip_netmask_to_prefix,
    ip_prefix_to_netmask,
    is_valid_ip6_addr,
    is_valid_ip6_prefix,
    is_valid_ip_addr,
    is_valid_ip_netmask,
    is_valid_ip_prefix,
    set_vm_power_state,
    wait_for_vm_ip_address,
    xenserver_common_argument_spec,
)

if t.TYPE_CHECKING:  # pragma: no cover
    from ansible_collections.community.general.plugins.module_utils._typing import (
        ArgumentSpecT,
        ModuleReturnChangedReq,
    )

    class ResultDict(ModuleReturnChangedReq):
        failed: bool
        changes: t.NotRequired[list[str | dict[str, t.Any]]]
        instance: t.NotRequired[dict[str, t.Any]]


class XenServerVM(XenServerObject):
    """Class for managing a XenServer/XCP-ng VM.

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
            fail=False,
            msg_prefix="VM search: ",
        )
        self.gather_params()

    def exists(self) -> bool:
        """Returns True if the VM exists and False otherwise."""
        return True if self.vm_ref is not None else False

    def gather_params(self) -> None:
        """Retrieves the VM parameters from the XAPI database."""
        self.vm_params = gather_vm_params(self.module, self.vm_ref)

    def gather_facts(self) -> dict[str, t.Any]:
        """Retrieves and returns information about the VM."""
        return gather_vm_facts(self.module, self.vm_params)

    def set_power_state(self, power_state: str) -> bool:
        """Controls the VM power state."""
        state_changed, current_state = set_vm_power_state(
            self.module, self.vm_ref, power_state, self.module.params["state_change_timeout"]
        )

        # If the state has changed, update vm_params.
        if state_changed:
            self.vm_params["power_state"] = current_state.capitalize() if current_state else "Unknown"

        return state_changed

    def wait_for_ip_address(self) -> None:
        """Waits for the VM to acquire an IP address."""
        self.vm_params["guest_metrics"] = wait_for_vm_ip_address(
            self.module, self.vm_ref, self.module.params["state_change_timeout"]
        )

    def deploy(self) -> None:
        """Deploys a new VM from a template."""
        # Safety check.
        if self.exists():
            self.module.fail_json(msg="Called deploy on existing VM!")

        try:
            templ_ref = get_object_ref(
                self.module,
                self.module.params["template"],
                self.module.params["template_uuid"],
                obj_type="template",
                fail=True,
                msg_prefix="VM deploy: ",
            )

            # Is this an existing, running VM?
            if self.xapi_session.xenapi.VM.get_power_state(templ_ref).lower() != "halted":
                self.module.fail_json(msg="VM deploy: running VM cannot be used as a template!")

            # Find an SR we can use for VM.copy(). Use the SR of the first disk
            # if one is specified; otherwise, use the default SR.
            disk_params_list = self.module.params["disks"]

            sr_ref = None

            if disk_params_list:
                disk_params = disk_params_list[0]

                disk_sr_uuid = disk_params.get("sr_uuid")
                disk_sr = disk_params.get("sr")

                if disk_sr_uuid is not None or disk_sr is not None:
                    sr_ref = get_object_ref(
                        self.module, disk_sr, disk_sr_uuid, obj_type="SR", fail=True, msg_prefix="VM deploy disks[0]: "
                    )

            if not sr_ref:
                if self.default_sr_ref != "OpaqueRef:NULL":
                    sr_ref = self.default_sr_ref
                else:
                    self.module.fail_json(
                        msg="VM deploy disks[0]: no default SR found! You must specify SR explicitly."
                    )

            # The VM name must not be an empty string.
            if self.module.params["name"] is not None and not self.module.params["name"]:
                self.module.fail_json(msg="VM deploy: VM name must not be an empty string!")

            # Support for Ansible check mode.
            if self.module.check_mode:
                return

            # Now we can instantiate the VM. Use VM.clone for linked clone and
            # VM.copy for a non-linked clone.
            if self.module.params["linked_clone"]:
                self.vm_ref = self.xapi_session.xenapi.VM.clone(templ_ref, self.module.params["name"])
            else:
                self.vm_ref = self.xapi_session.xenapi.VM.copy(templ_ref, self.module.params["name"], sr_ref)

            # The description is copied from the template, so reset it.
            self.xapi_session.xenapi.VM.set_name_description(self.vm_ref, "")

            # If the template is one of the built-in XenServer/XCP-ng templates,
            # we have to do some additional steps.
            # Note: VM.get_is_default_template() is only supported from
            #       XenServer 7.2 onward so we use an alternative way.
            templ_other_config = self.xapi_session.xenapi.VM.get_other_config(templ_ref)

            if "default_template" in templ_other_config and templ_other_config["default_template"]:
                # The other_config of built-in XenServer/XCP-ng templates has
                # a 'disks' key with the following content:
                #
                #   disks: <provision><disk bootable="true" device="0" size="10737418240" sr="" type="system"/></provision>
                #
                # This value is copied to the cloned or copied VM. If no SR is
                # specified, provisioning fails with an XAPI error. To avoid
                # this, remove the 'disks' key and add the disks later.
                vm_other_config = self.xapi_session.xenapi.VM.get_other_config(self.vm_ref)

                if "disks" in vm_other_config:
                    del vm_other_config["disks"]

                self.xapi_session.xenapi.VM.set_other_config(self.vm_ref, vm_other_config)

            # At this point we have a template clone or copy that is ready
            # for provisioning. Provisioning is done for real templates and
            # snapshots and skipped for existing VMs used as templates.
            if self.xapi_session.xenapi.VM.get_is_a_template(templ_ref):
                self.xapi_session.xenapi.VM.provision(self.vm_ref)

            # After provisioning, prepare vm_params for reconfigure().
            self.gather_params()

            # The VM is almost ready. We just need to reconfigure it...
            self.reconfigure()

            # Power on the VM if needed.
            if self.module.params["state"] == "poweredon":
                self.set_power_state("poweredon")

        except XenAPI.Failure as f:
            self.module.fail_json(msg=f"XAPI ERROR: {f.details}")

    def reconfigure(self) -> list[str | dict[str, t.Any]]:
        """Reconfigures an existing VM.

        Returns:
            list: parameters that were reconfigured.
        """
        # Safety check.
        if not self.exists():
            self.module.fail_json(msg="Called reconfigure on non existing VM!")

        config_changes = self.get_changes()

        vm_power_state_save = self.vm_params["power_state"].lower()

        if "need_poweredoff" in config_changes and vm_power_state_save != "halted" and not self.module.params["force"]:
            self.module.fail_json(
                msg="VM reconfigure: VM has to be in powered off state to reconfigure but force was not specified!"
            )

        # Support for Ansible check mode.
        if self.module.check_mode:
            return config_changes

        if "need_poweredoff" in config_changes and vm_power_state_save != "halted" and self.module.params["force"]:
            self.set_power_state("shutdownguest")

        try:
            for change in config_changes:
                if isinstance(change, str):
                    if change == "name":
                        self.xapi_session.xenapi.VM.set_name_label(self.vm_ref, self.module.params["name"])
                    elif change == "name_desc":
                        self.xapi_session.xenapi.VM.set_name_description(self.vm_ref, self.module.params["name_desc"])
                    elif change == "folder":
                        self.xapi_session.xenapi.VM.remove_from_other_config(self.vm_ref, "folder")

                        if self.module.params["folder"]:
                            self.xapi_session.xenapi.VM.add_to_other_config(
                                self.vm_ref, "folder", self.module.params["folder"]
                            )
                    elif change == "home_server":
                        if self.module.params["home_server"]:
                            host_ref = self.xapi_session.xenapi.host.get_by_name_label(
                                self.module.params["home_server"]
                            )[0]
                        else:
                            host_ref = "OpaqueRef:NULL"

                        self.xapi_session.xenapi.VM.set_affinity(self.vm_ref, host_ref)
                elif isinstance(change, dict):
                    if change.get("hardware"):
                        for hardware_change in change["hardware"]:
                            if hardware_change == "num_cpus":
                                num_cpus = int(self.module.params["hardware"]["num_cpus"])

                                if num_cpus < int(self.vm_params["VCPUs_at_startup"]):
                                    self.xapi_session.xenapi.VM.set_VCPUs_at_startup(self.vm_ref, str(num_cpus))
                                    self.xapi_session.xenapi.VM.set_VCPUs_max(self.vm_ref, str(num_cpus))
                                else:
                                    self.xapi_session.xenapi.VM.set_VCPUs_max(self.vm_ref, str(num_cpus))
                                    self.xapi_session.xenapi.VM.set_VCPUs_at_startup(self.vm_ref, str(num_cpus))
                            elif hardware_change == "num_cpu_cores_per_socket":
                                self.xapi_session.xenapi.VM.remove_from_platform(self.vm_ref, "cores-per-socket")
                                num_cpu_cores_per_socket = int(
                                    self.module.params["hardware"]["num_cpu_cores_per_socket"]
                                )

                                if num_cpu_cores_per_socket > 1:
                                    self.xapi_session.xenapi.VM.add_to_platform(
                                        self.vm_ref, "cores-per-socket", str(num_cpu_cores_per_socket)
                                    )
                            elif hardware_change == "memory_mb":
                                memory_b = str(int(self.module.params["hardware"]["memory_mb"]) * 1048576)
                                vm_memory_static_min_b = str(
                                    min(int(memory_b), int(self.vm_params["memory_static_min"]))
                                )

                                self.xapi_session.xenapi.VM.set_memory_limits(
                                    self.vm_ref, vm_memory_static_min_b, memory_b, memory_b, memory_b
                                )

                    elif change.get("cdrom"):
                        vm_cdrom_params_list = [
                            cdrom_params for cdrom_params in self.vm_params["VBDs"] if cdrom_params["type"] == "CD"
                        ]

                        # If no CD is present, create one.
                        if not vm_cdrom_params_list:
                            # Try to place the CD-ROM at userdevice position 3
                            # (the default) if it is not occupied; otherwise,
                            # use the first available position.
                            cdrom_userdevices_allowed = self.xapi_session.xenapi.VM.get_allowed_VBD_devices(self.vm_ref)

                            if "3" in cdrom_userdevices_allowed:
                                cdrom_userdevice = "3"
                            else:
                                cdrom_userdevice = cdrom_userdevices_allowed[0]

                            cdrom_vbd: dict[str, t.Any] = {
                                "VM": self.vm_ref,
                                "VDI": "OpaqueRef:NULL",
                                "userdevice": cdrom_userdevice,
                                "bootable": False,
                                "mode": "RO",
                                "type": "CD",
                                "empty": True,
                                "other_config": {},
                                "qos_algorithm_type": "",
                                "qos_algorithm_params": {},
                            }

                            cdrom_vbd_ref = self.xapi_session.xenapi.VBD.create(cdrom_vbd)
                        else:
                            cdrom_vbd_ref = self.xapi_session.xenapi.VBD.get_by_uuid(vm_cdrom_params_list[0]["uuid"])

                        cdrom_is_empty = self.xapi_session.xenapi.VBD.get_empty(cdrom_vbd_ref)

                        for cdrom_change in change["cdrom"]:
                            if cdrom_change == "type":
                                cdrom_type = self.module.params["cdrom"]["type"]

                                if cdrom_type == "none" and not cdrom_is_empty:
                                    self.xapi_session.xenapi.VBD.eject(cdrom_vbd_ref)
                                elif cdrom_type == "host":
                                    # Unimplemented!
                                    pass

                            elif cdrom_change == "iso_name":
                                if not cdrom_is_empty:
                                    self.xapi_session.xenapi.VBD.eject(cdrom_vbd_ref)

                                cdrom_vdi_ref = self.xapi_session.xenapi.VDI.get_by_name_label(
                                    self.module.params["cdrom"]["iso_name"]
                                )[0]
                                self.xapi_session.xenapi.VBD.insert(cdrom_vbd_ref, cdrom_vdi_ref)

                    elif change.get("disks_changed"):
                        vm_disk_params_list = [
                            disk_params for disk_params in self.vm_params["VBDs"] if disk_params["type"] == "Disk"
                        ]

                        for position, disk_change_list in enumerate(change["disks_changed"]):
                            for disk_change in disk_change_list:
                                vdi_ref = self.xapi_session.xenapi.VDI.get_by_uuid(
                                    vm_disk_params_list[position]["VDI"]["uuid"]
                                )

                                if disk_change == "name":
                                    self.xapi_session.xenapi.VDI.set_name_label(
                                        vdi_ref, self.module.params["disks"][position]["name"]
                                    )
                                elif disk_change == "name_desc":
                                    self.xapi_session.xenapi.VDI.set_name_description(
                                        vdi_ref, self.module.params["disks"][position]["name_desc"]
                                    )
                                elif disk_change == "size":
                                    self.xapi_session.xenapi.VDI.resize(
                                        vdi_ref,
                                        str(
                                            self.get_normalized_disk_size(
                                                self.module.params["disks"][position],
                                                f"VM reconfigure disks[{position}]: ",
                                            )
                                        ),
                                    )

                    elif change.get("disks_new"):
                        for position, disk_userdevice in change["disks_new"]:
                            disk_params = self.module.params["disks"][position]

                            disk_name = (
                                disk_params["name"]
                                if disk_params.get("name")
                                else f"{self.vm_params['name_label']}-{position}"
                            )
                            disk_name_desc = disk_params["name_desc"] if disk_params.get("name_desc") else ""

                            if disk_params.get("sr_uuid"):
                                sr_ref = self.xapi_session.xenapi.SR.get_by_uuid(disk_params["sr_uuid"])
                            elif disk_params.get("sr"):
                                sr_ref = self.xapi_session.xenapi.SR.get_by_name_label(disk_params["sr"])[0]
                            else:
                                sr_ref = self.default_sr_ref

                            disk_size = str(
                                self.get_normalized_disk_size(
                                    self.module.params["disks"][position], f"VM reconfigure disks[{position}]: "
                                )
                            )

                            new_disk_vdi = {
                                "name_label": disk_name,
                                "name_description": disk_name_desc,
                                "SR": sr_ref,
                                "virtual_size": disk_size,
                                "type": "user",
                                "sharable": False,
                                "read_only": False,
                                "other_config": {},
                            }

                            new_disk_vbd = {
                                "VM": self.vm_ref,
                                "VDI": None,
                                "userdevice": disk_userdevice,
                                "bootable": False,
                                "mode": "RW",
                                "type": "Disk",
                                "empty": False,
                                "other_config": {},
                                "qos_algorithm_type": "",
                                "qos_algorithm_params": {},
                            }

                            new_disk_vbd["VDI"] = self.xapi_session.xenapi.VDI.create(new_disk_vdi)
                            vbd_ref_new = self.xapi_session.xenapi.VBD.create(new_disk_vbd)

                            if self.vm_params["power_state"].lower() == "running":
                                self.xapi_session.xenapi.VBD.plug(vbd_ref_new)

                    elif change.get("networks_changed"):
                        for position, network_change_list in enumerate(change["networks_changed"]):
                            if network_change_list:
                                vm_vif_params = self.vm_params["VIFs"][position]
                                network_params = self.module.params["networks"][position]

                                vif_ref = self.xapi_session.xenapi.VIF.get_by_uuid(vm_vif_params["uuid"])
                                network_ref = self.xapi_session.xenapi.network.get_by_uuid(
                                    vm_vif_params["network"]["uuid"]
                                )

                                vif_recreated = False

                                if "name" in network_change_list or "mac" in network_change_list:
                                    # To change the network or MAC address, we
                                    # destroy the existing VIF and create a new
                                    # one with the updated parameters. This is
                                    # how XenCenter/XCP-ng Center does it.

                                    # Copy all parameters from the old VIF to
                                    # the new VIF record.
                                    vif = {
                                        "device": vm_vif_params["device"],
                                        "network": network_ref,
                                        "VM": vm_vif_params["VM"],
                                        "MAC": vm_vif_params["MAC"],
                                        "MTU": vm_vif_params["MTU"],
                                        "other_config": vm_vif_params["other_config"],
                                        "qos_algorithm_type": vm_vif_params["qos_algorithm_type"],
                                        "qos_algorithm_params": vm_vif_params["qos_algorithm_params"],
                                        "locking_mode": vm_vif_params["locking_mode"],
                                        "ipv4_allowed": vm_vif_params["ipv4_allowed"],
                                        "ipv6_allowed": vm_vif_params["ipv6_allowed"],
                                    }

                                    if "name" in network_change_list:
                                        network_ref_new = self.xapi_session.xenapi.network.get_by_name_label(
                                            network_params["name"]
                                        )[0]
                                        vif["network"] = network_ref_new
                                        vif["MTU"] = self.xapi_session.xenapi.network.get_MTU(network_ref_new)

                                    if "mac" in network_change_list:
                                        vif["MAC"] = network_params["mac"].lower()

                                    if self.vm_params["power_state"].lower() == "running":
                                        self.xapi_session.xenapi.VIF.unplug(vif_ref)

                                    self.xapi_session.xenapi.VIF.destroy(vif_ref)
                                    vif_ref_new = self.xapi_session.xenapi.VIF.create(vif)

                                    if self.vm_params["power_state"].lower() == "running":
                                        self.xapi_session.xenapi.VIF.plug(vif_ref_new)

                                    vif_ref = vif_ref_new
                                    vif_recreated = True

                                if self.vm_params["customization_agent"] == "native":
                                    vif_reconfigure_needed = False

                                    if "type" in network_change_list:
                                        network_type = network_params["type"].capitalize()
                                        vif_reconfigure_needed = True
                                    else:
                                        network_type = vm_vif_params["ipv4_configuration_mode"]

                                    if "ip" in network_change_list:
                                        network_ip = network_params["ip"]
                                        vif_reconfigure_needed = True
                                    elif vm_vif_params["ipv4_addresses"]:
                                        network_ip = vm_vif_params["ipv4_addresses"][0].split("/")[0]
                                    else:
                                        network_ip = ""

                                    if "prefix" in network_change_list:
                                        network_prefix = f"/{network_params['prefix']}"
                                        vif_reconfigure_needed = True
                                    elif vm_vif_params["ipv4_addresses"] and vm_vif_params["ipv4_addresses"][0]:
                                        network_prefix = f"/{vm_vif_params['ipv4_addresses'][0].split('/')[1]}"
                                    else:
                                        network_prefix = ""

                                    if "gateway" in network_change_list:
                                        network_gateway = network_params["gateway"]
                                        vif_reconfigure_needed = True
                                    else:
                                        network_gateway = vm_vif_params["ipv4_gateway"]

                                    if vif_recreated or vif_reconfigure_needed:
                                        self.xapi_session.xenapi.VIF.configure_ipv4(
                                            vif_ref, network_type, f"{network_ip}{network_prefix}", network_gateway
                                        )

                                    vif_reconfigure_needed = False

                                    if "type6" in network_change_list:
                                        network_type6 = network_params["type6"].capitalize()
                                        vif_reconfigure_needed = True
                                    else:
                                        network_type6 = vm_vif_params["ipv6_configuration_mode"]

                                    if "ip6" in network_change_list:
                                        network_ip6 = network_params["ip6"]
                                        vif_reconfigure_needed = True
                                    elif vm_vif_params["ipv6_addresses"]:
                                        network_ip6 = vm_vif_params["ipv6_addresses"][0].split("/")[0]
                                    else:
                                        network_ip6 = ""

                                    if "prefix6" in network_change_list:
                                        network_prefix6 = f"/{network_params['prefix6']}"
                                        vif_reconfigure_needed = True
                                    elif vm_vif_params["ipv6_addresses"] and vm_vif_params["ipv6_addresses"][0]:
                                        network_prefix6 = f"/{vm_vif_params['ipv6_addresses'][0].split('/')[1]}"
                                    else:
                                        network_prefix6 = ""

                                    if "gateway6" in network_change_list:
                                        network_gateway6 = network_params["gateway6"]
                                        vif_reconfigure_needed = True
                                    else:
                                        network_gateway6 = vm_vif_params["ipv6_gateway"]

                                    if vif_recreated or vif_reconfigure_needed:
                                        self.xapi_session.xenapi.VIF.configure_ipv6(
                                            vif_ref, network_type6, f"{network_ip6}{network_prefix6}", network_gateway6
                                        )

                                elif self.vm_params["customization_agent"] == "custom":
                                    vif_device = vm_vif_params["device"]

                                    # A user could manually change the network
                                    # or MAC address in XenCenter/XCP-ng Center
                                    # and then make the same changes in the
                                    # playbook. In that case, the module will
                                    # not detect the changes, and the
                                    # information in xenstore_data will become
                                    # stale. For that reason, always update the
                                    # name and MAC address in xenstore_data.

                                    # Because the name and MAC address are
                                    # handled differently, remove them from
                                    # network_change_list.
                                    network_change_list_tmp = [
                                        net_chg for net_chg in network_change_list if net_chg not in ["name", "mac"]
                                    ]

                                    for network_change in network_change_list_tmp + ["name", "mac"]:
                                        self.xapi_session.xenapi.VM.remove_from_xenstore_data(
                                            self.vm_ref, f"vm-data/networks/{vif_device}/{network_change}"
                                        )

                                    if network_params.get("name"):
                                        network_name = network_params["name"]
                                    else:
                                        network_name = vm_vif_params["network"]["name_label"]

                                    self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                        self.vm_ref, f"vm-data/networks/{vif_device}/name", network_name
                                    )

                                    if network_params.get("mac"):
                                        network_mac = network_params["mac"].lower()
                                    else:
                                        network_mac = vm_vif_params["MAC"].lower()

                                    self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                        self.vm_ref, f"vm-data/networks/{vif_device}/mac", network_mac
                                    )

                                    for network_change in network_change_list_tmp:
                                        self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                            self.vm_ref,
                                            f"vm-data/networks/{vif_device}/{network_change}",
                                            network_params[network_change],
                                        )

                    elif change.get("networks_new"):
                        for position, vif_device in change["networks_new"]:
                            network_params = self.module.params["networks"][position]

                            network_ref = self.xapi_session.xenapi.network.get_by_name_label(network_params["name"])[0]

                            network_name = network_params["name"]
                            network_mac = network_params["mac"] if network_params.get("mac") else ""
                            network_type = network_params.get("type")
                            network_ip = network_params["ip"] if network_params.get("ip") else ""
                            network_prefix = network_params["prefix"] if network_params.get("prefix") else ""
                            network_netmask = network_params["netmask"] if network_params.get("netmask") else ""
                            network_gateway = network_params["gateway"] if network_params.get("gateway") else ""
                            network_type6 = network_params.get("type6")
                            network_ip6 = network_params["ip6"] if network_params.get("ip6") else ""
                            network_prefix6 = network_params["prefix6"] if network_params.get("prefix6") else ""
                            network_gateway6 = network_params["gateway6"] if network_params.get("gateway6") else ""

                            vif = {
                                "device": vif_device,
                                "network": network_ref,
                                "VM": self.vm_ref,
                                "MAC": network_mac,
                                "MTU": self.xapi_session.xenapi.network.get_MTU(network_ref),
                                "other_config": {},
                                "qos_algorithm_type": "",
                                "qos_algorithm_params": {},
                            }

                            vif_ref_new = self.xapi_session.xenapi.VIF.create(vif)

                            if self.vm_params["power_state"].lower() == "running":
                                self.xapi_session.xenapi.VIF.plug(vif_ref_new)

                            if self.vm_params["customization_agent"] == "native":
                                if network_type and network_type == "static":
                                    self.xapi_session.xenapi.VIF.configure_ipv4(
                                        vif_ref_new, "Static", f"{network_ip}/{network_prefix}", network_gateway
                                    )

                                if network_type6 and network_type6 == "static":
                                    self.xapi_session.xenapi.VIF.configure_ipv6(
                                        vif_ref_new, "Static", f"{network_ip6}/{network_prefix6}", network_gateway6
                                    )
                            elif self.vm_params["customization_agent"] == "custom":
                                # Remove any existing data from xenstore_data
                                # first. It could be leftover data from an
                                # interface that previously occupied the same
                                # device position.
                                for network_param in [
                                    "name",
                                    "mac",
                                    "type",
                                    "ip",
                                    "prefix",
                                    "netmask",
                                    "gateway",
                                    "type6",
                                    "ip6",
                                    "prefix6",
                                    "gateway6",
                                ]:
                                    self.xapi_session.xenapi.VM.remove_from_xenstore_data(
                                        self.vm_ref, f"vm-data/networks/{vif_device}/{network_param}"
                                    )

                                self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                    self.vm_ref, f"vm-data/networks/{vif_device}/name", network_name
                                )

                                # Get the MAC address from the VIF itself
                                # instead of from networks.mac because the
                                # latter could be autogenerated.
                                vm_vif_mac = self.xapi_session.xenapi.VIF.get_MAC(vif_ref_new)
                                self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                    self.vm_ref, f"vm-data/networks/{vif_device}/mac", vm_vif_mac
                                )

                                if network_type:
                                    self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                        self.vm_ref, f"vm-data/networks/{vif_device}/type", network_type
                                    )

                                    if network_type == "static":
                                        self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                            self.vm_ref, f"vm-data/networks/{vif_device}/ip", network_ip
                                        )
                                        self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                            self.vm_ref, f"vm-data/networks/{vif_device}/prefix", network_prefix
                                        )
                                        self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                            self.vm_ref, f"vm-data/networks/{vif_device}/netmask", network_netmask
                                        )
                                        self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                            self.vm_ref, f"vm-data/networks/{vif_device}/gateway", network_gateway
                                        )

                                if network_type6:
                                    self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                        self.vm_ref, f"vm-data/networks/{vif_device}/type6", network_type6
                                    )

                                    if network_type6 == "static":
                                        self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                            self.vm_ref, f"vm-data/networks/{vif_device}/ip6", network_ip6
                                        )
                                        self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                            self.vm_ref, f"vm-data/networks/{vif_device}/prefix6", network_prefix6
                                        )
                                        self.xapi_session.xenapi.VM.add_to_xenstore_data(
                                            self.vm_ref, f"vm-data/networks/{vif_device}/gateway6", network_gateway6
                                        )

                    elif change.get("custom_params"):
                        for position in change["custom_params"]:
                            custom_param_key = self.module.params["custom_params"][position]["key"]
                            custom_param_value = self.module.params["custom_params"][position]["value"]
                            self.xapi_session.xenapi_request(
                                f"VM.set_{custom_param_key}", (self.vm_ref, custom_param_value)
                            )

            if self.module.params["is_template"]:
                self.xapi_session.xenapi.VM.set_is_a_template(self.vm_ref, True)
            elif (
                "need_poweredoff" in config_changes and self.module.params["force"] and vm_power_state_save != "halted"
            ):
                self.set_power_state("poweredon")

            # Retrieve the updated parameters after reconfiguration.
            self.gather_params()

        except XenAPI.Failure as f:
            self.module.fail_json(msg=f"XAPI ERROR: {f.details}")

        return config_changes

    def destroy(self) -> None:
        """Removes an existing VM and its associated disks."""
        # Safety check.
        if not self.exists():
            self.module.fail_json(msg="Called destroy on non existing VM!")

        if self.vm_params["power_state"].lower() != "halted" and not self.module.params["force"]:
            self.module.fail_json(
                msg="VM destroy: VM has to be in powered off state to destroy but force was not specified!"
            )

        # Support for Ansible check mode.
        if self.module.check_mode:
            return

        # Make sure that the VM is powered off before destroying it.
        self.set_power_state("poweredoff")

        try:
            # Destroy the VM!
            self.xapi_session.xenapi.VM.destroy(self.vm_ref)

            vm_disk_params_list = [
                disk_params for disk_params in self.vm_params["VBDs"] if disk_params["type"] == "Disk"
            ]

            # Destroy all VDIs associated with the VM!
            for vm_disk_params in vm_disk_params_list:
                vdi_ref = self.xapi_session.xenapi.VDI.get_by_uuid(vm_disk_params["VDI"]["uuid"])

                self.xapi_session.xenapi.VDI.destroy(vdi_ref)

        except XenAPI.Failure as f:
            self.module.fail_json(msg=f"XAPI ERROR: {f.details}")

    def get_changes(self) -> list[str | dict[str, t.Any]]:
        """Finds VM parameters that differ from the specified configuration.

        This method builds a hierarchical list of VM parameters that differ
        from those specified in the module parameters.

        Returns:
            list: Changes needed to make the VM match the specified module
            parameters.
        """
        # Safety check.
        if not self.exists():
            self.module.fail_json(msg="Called get_changes on non existing VM!")

        need_poweredoff = False

        if self.module.params["is_template"]:
            need_poweredoff = True

        try:
            # If this VM is a template or snapshot, fail because it cannot be
            # reconfigured and attempting to do so could be dangerous.
            if self.vm_params["is_a_template"] and not self.vm_params["is_a_snapshot"]:
                self.module.fail_json(
                    msg="VM check: targeted VM is a template! Template reconfiguration is not supported."
                )

            if self.vm_params["is_a_snapshot"]:
                self.module.fail_json(
                    msg="VM check: targeted VM is a snapshot! Snapshot reconfiguration is not supported."
                )

            # Let's build a list of parameters that changed.
            config_changes: list[str | dict[str, t.Any]] = []

            # The name can differ only if the VM was found by UUID.
            if self.module.params["name"] is not None and self.module.params["name"] != self.vm_params["name_label"]:
                if self.module.params["name"]:
                    config_changes.append("name")
                else:
                    self.module.fail_json(msg="VM check name: VM name cannot be an empty string!")

            if (
                self.module.params["name_desc"] is not None
                and self.module.params["name_desc"] != self.vm_params["name_description"]
            ):
                config_changes.append("name_desc")

            # The folder parameter is stored in other_config.
            vm_other_config = self.vm_params["other_config"]
            vm_folder = vm_other_config.get("folder", "")

            if self.module.params["folder"] is not None and self.module.params["folder"] != vm_folder:
                config_changes.append("folder")

            if self.module.params["home_server"] is not None:
                if self.module.params["home_server"] and (
                    not self.vm_params["affinity"]
                    or self.module.params["home_server"] != self.vm_params["affinity"]["name_label"]
                ):
                    # Check existence only. Ignore return value.
                    get_object_ref(
                        self.module,
                        self.module.params["home_server"],
                        uuid=None,
                        obj_type="home server",
                        fail=True,
                        msg_prefix="VM check home_server: ",
                    )

                    config_changes.append("home_server")
                elif not self.module.params["home_server"] and self.vm_params["affinity"]:
                    config_changes.append("home_server")

            config_changes_hardware = []

            if self.module.params["hardware"]:
                num_cpus = self.module.params["hardware"].get("num_cpus")

                if num_cpus is not None:
                    # Kept for compatibility with older Ansible versions that
                    # do not support subargument specs.
                    try:
                        num_cpus = int(num_cpus)
                    except ValueError:
                        self.module.fail_json(msg="VM check hardware.num_cpus: parameter should be an integer value!")

                    if num_cpus < 1:
                        self.module.fail_json(msg="VM check hardware.num_cpus: parameter should be greater than zero!")

                    # We can use VCPUs_at_startup or VCPUs_max parameter. I'd
                    # say the former is the way to go but this needs
                    # confirmation and testing.
                    if num_cpus != int(self.vm_params["VCPUs_at_startup"]):
                        config_changes_hardware.append("num_cpus")
                        # For now, hot-plugging is not supported, so the VM
                        # must be powered off to reconfigure this setting.
                        need_poweredoff = True

                num_cpu_cores_per_socket = self.module.params["hardware"].get("num_cpu_cores_per_socket")

                if num_cpu_cores_per_socket is not None:
                    # Kept for compatibility with older Ansible versions that
                    # do not support subargument specs.
                    try:
                        num_cpu_cores_per_socket = int(num_cpu_cores_per_socket)
                    except ValueError:
                        self.module.fail_json(
                            msg="VM check hardware.num_cpu_cores_per_socket: parameter should be an integer value!"
                        )

                    if num_cpu_cores_per_socket < 1:
                        self.module.fail_json(
                            msg="VM check hardware.num_cpu_cores_per_socket: parameter should be greater than zero!"
                        )

                    if num_cpus and num_cpus % num_cpu_cores_per_socket != 0:
                        self.module.fail_json(
                            msg="VM check hardware.num_cpus: parameter should be a multiple of hardware.num_cpu_cores_per_socket!"
                        )

                    vm_platform = self.vm_params["platform"]
                    vm_cores_per_socket = int(vm_platform.get("cores-per-socket", 1))

                    if num_cpu_cores_per_socket != vm_cores_per_socket:
                        config_changes_hardware.append("num_cpu_cores_per_socket")
                        # For now, hot-plugging is not supported, so the VM
                        # must be powered off to reconfigure this setting.
                        need_poweredoff = True

                memory_mb = self.module.params["hardware"].get("memory_mb")

                if memory_mb is not None:
                    # Kept for compatibility with older Ansible versions that
                    # do not support subargument specs.
                    try:
                        memory_mb = int(memory_mb)
                    except ValueError:
                        self.module.fail_json(msg="VM check hardware.memory_mb: parameter should be an integer value!")

                    if memory_mb < 1:
                        self.module.fail_json(msg="VM check hardware.memory_mb: parameter should be greater than zero!")

                    # There are multiple memory parameters:
                    #     - memory_dynamic_max
                    #     - memory_dynamic_min
                    #     - memory_static_max
                    #     - memory_static_min
                    #     - memory_target
                    #
                    # memory_target seems like a good candidate but it returns 0 for
                    # halted VMs so we can't use it.
                    #
                    # I decided to use memory_dynamic_max and memory_static_max
                    # and use whichever is larger. This strategy needs validation
                    # and testing.
                    #
                    # XenServer/XCP-ng stores memory size in bytes, so divide
                    # it by 1024*1024 = 1048576.
                    if memory_mb != int(
                        max(int(self.vm_params["memory_dynamic_max"]), int(self.vm_params["memory_static_max"]))
                        / 1048576
                    ):
                        config_changes_hardware.append("memory_mb")
                        # For now, hot-plugging is not supported, so the VM
                        # must be powered off to reconfigure this setting.
                        need_poweredoff = True

            if config_changes_hardware:
                config_changes.append({"hardware": config_changes_hardware})

            # Find allowed userdevices.
            vbd_userdevices_allowed = self.xapi_session.xenapi.VM.get_allowed_VBD_devices(self.vm_ref)

            config_changes_cdrom = []

            if self.module.params["cdrom"]:
                # Get all CD-ROMs, filtering out regular disks. If none exist,
                # create one later; otherwise, use the first one found.
                vm_cdrom_params_list = [
                    cdrom_params for cdrom_params in self.vm_params["VBDs"] if cdrom_params["type"] == "CD"
                ]

                # If no existing CD-ROM is found, we will need to add one.
                if not vm_cdrom_params_list:
                    # Check whether any userdevice positions are available.
                    if not vbd_userdevices_allowed:
                        self.module.fail_json(msg="VM check cdrom: maximum number of devices reached!")

                    # If userdevice position 3 is available, we reserve it for
                    # CD-ROM to prevent a disk from taking the same position. If the
                    # position 3 is not available, we reserve the first available
                    # one to prevent any disk from taking it.
                    if "3" in vbd_userdevices_allowed:
                        vbd_userdevices_allowed.remove("3")
                    else:
                        vbd_userdevices_allowed.pop(0)

                cdrom_type = self.module.params["cdrom"].get("type")
                cdrom_iso_name = self.module.params["cdrom"].get("iso_name")

                # If cdrom.iso_name is specified but cdrom.type is not, set
                # cdrom.type to 'iso'. If cdrom.iso_name is an empty string,
                # set cdrom.type to 'none' instead.
                if not cdrom_type:
                    if cdrom_iso_name:
                        cdrom_type = "iso"
                    elif cdrom_iso_name is not None:
                        cdrom_type = "none"

                    self.module.params["cdrom"]["type"] = cdrom_type

                # If the CD-ROM type changed.
                if cdrom_type and (
                    not vm_cdrom_params_list or cdrom_type != self.get_cdrom_type(vm_cdrom_params_list[0])
                ):
                    config_changes_cdrom.append("type")

                if cdrom_type == "iso":
                    # Check if ISO exists.
                    # Check existence only. Ignore return value.
                    get_object_ref(
                        self.module,
                        cdrom_iso_name,
                        uuid=None,
                        obj_type="ISO image",
                        fail=True,
                        msg_prefix="VM check cdrom.iso_name: ",
                    )

                    # Has the ISO image changed?
                    if cdrom_iso_name and (
                        not vm_cdrom_params_list
                        or not vm_cdrom_params_list[0]["VDI"]
                        or cdrom_iso_name != vm_cdrom_params_list[0]["VDI"]["name_label"]
                    ):
                        config_changes_cdrom.append("iso_name")

            if config_changes_cdrom:
                config_changes.append({"cdrom": config_changes_cdrom})

            config_changes_disks = []
            config_new_disks = []

            if self.module.params["disks"]:
                # Get the list of all disks. Filter out any CDs.
                vm_disk_params_list = [
                    disk_params for disk_params in self.vm_params["VBDs"] if disk_params["type"] == "Disk"
                ]

                # The number of disks defined in module parameters must be at
                # least the number of disks already attached to the VM.
                # Disk removal or detachment is not supported.
                if len(self.module.params["disks"]) < len(vm_disk_params_list):
                    self.module.fail_json(
                        msg=f"VM check disks: provided disks configuration has less disks than the "
                        f"target VM ({len(self.module.params['disks'])} < {len(vm_disk_params_list)})!"
                    )

                # Find the highest-numbered userdevice occupied by a disk.
                if not vm_disk_params_list:
                    vm_disk_userdevice_highest = "-1"
                else:
                    vm_disk_userdevice_highest = vm_disk_params_list[-1]["userdevice"]

                for position in range(len(self.module.params["disks"])):
                    if position < len(vm_disk_params_list):
                        vm_disk_params = vm_disk_params_list[position]
                    else:
                        vm_disk_params = None

                    disk_params = self.module.params["disks"][position]

                    disk_size = self.get_normalized_disk_size(
                        self.module.params["disks"][position], f"VM check disks[{position}]: "
                    )

                    disk_name = disk_params.get("name")

                    if disk_name is not None and not disk_name:
                        self.module.fail_json(msg=f"VM check disks[{position}]: disk name cannot be an empty string!")

                    # If this is an existing disk.
                    if vm_disk_params and vm_disk_params["VDI"]:
                        disk_changes = []

                        if disk_name and disk_name != vm_disk_params["VDI"]["name_label"]:
                            disk_changes.append("name")

                        disk_name_desc = disk_params.get("name_desc")

                        if disk_name_desc is not None and disk_name_desc != vm_disk_params["VDI"]["name_description"]:
                            disk_changes.append("name_desc")

                        if disk_size:
                            if disk_size > int(vm_disk_params["VDI"]["virtual_size"]):
                                disk_changes.append("size")
                                need_poweredoff = True
                            elif disk_size < int(vm_disk_params["VDI"]["virtual_size"]):
                                self.module.fail_json(
                                    msg=f"VM check disks[{position}]: disk size is smaller than existing ({disk_size} bytes < "
                                    f"{vm_disk_params['VDI']['virtual_size']} bytes). Reducing disk size is not allowed!"
                                )

                        config_changes_disks.append(disk_changes)
                    # If this is a new disk.
                    else:
                        if not disk_size:
                            self.module.fail_json(
                                msg=f"VM check disks[{position}]: no valid disk size specification found!"
                            )

                        disk_sr_uuid = disk_params.get("sr_uuid")
                        disk_sr = disk_params.get("sr")

                        if disk_sr_uuid is not None or disk_sr is not None:
                            # Check existence only. Ignore return value.
                            get_object_ref(
                                self.module,
                                disk_sr,
                                disk_sr_uuid,
                                obj_type="SR",
                                fail=True,
                                msg_prefix=f"VM check disks[{position}]: ",
                            )
                        elif self.default_sr_ref == "OpaqueRef:NULL":
                            self.module.fail_json(
                                msg=f"VM check disks[{position}]: no default SR found! You must specify SR explicitly."
                            )

                        if not vbd_userdevices_allowed:
                            self.module.fail_json(msg=f"VM check disks[{position}]: maximum number of devices reached!")

                        disk_userdevice = None

                        # Place a new disk after the highest-numbered existing
                        # disk so disk positions correspond to the order of the
                        # disk specifications in module parameters. The
                        # position must not be occupied by another device, such
                        # as a CD-ROM. Reserve position 3 for the CD-ROM drive;
                        # booting from an ISO may fail if the CD-ROM is placed
                        # above position 3 (#11624).
                        for userdevice in vbd_userdevices_allowed:
                            if userdevice != "3" and int(userdevice) > int(vm_disk_userdevice_highest):
                                disk_userdevice = userdevice
                                vbd_userdevices_allowed.remove(userdevice)
                                vm_disk_userdevice_highest = userdevice
                                break

                        # If no position was found.
                        if disk_userdevice is None:
                            # The highest occupied position could belong to a
                            # CD-ROM, so include all devices when calculating
                            # the out-of-bounds position.
                            disk_userdevice = str(int(self.vm_params["VBDs"][-1]["userdevice"]) + 1)
                            self.module.fail_json(
                                msg=f"VM check disks[{position}]: new disk position {disk_userdevice} is out of bounds!"
                            )

                        # For new disks we only track their position.
                        config_new_disks.append((position, disk_userdevice))

            # Append config_changes_disks only when at least one disk changed.
            for disk_change in config_changes_disks:
                if disk_change:
                    config_changes.append({"disks_changed": config_changes_disks})
                    break

            if config_new_disks:
                config_changes.append({"disks_new": config_new_disks})

            config_changes_networks = []
            config_new_networks = []

            # Find allowed devices.
            vif_devices_allowed = self.xapi_session.xenapi.VM.get_allowed_VIF_devices(self.vm_ref)

            if self.module.params["networks"]:
                # The number of VIFs defined in module parameters must be at
                # least the number of VIFs already attached to the VM.
                # VIF removal is not supported.
                if len(self.module.params["networks"]) < len(self.vm_params["VIFs"]):
                    self.module.fail_json(
                        msg=f"VM check networks: provided networks configuration has less interfaces than the target "
                        f"VM ({len(self.module.params['networks'])} < {len(self.vm_params['VIFs'])})!"
                    )

                # Find the highest occupied device.
                if not self.vm_params["VIFs"]:
                    vif_device_highest = "-1"
                else:
                    vif_device_highest = self.vm_params["VIFs"][-1]["device"]

                for position in range(len(self.module.params["networks"])):
                    if position < len(self.vm_params["VIFs"]):
                        vm_vif_params = self.vm_params["VIFs"][position]
                    else:
                        vm_vif_params = None

                    network_params = self.module.params["networks"][position]

                    network_name = network_params.get("name")

                    if network_name is not None and not network_name:
                        self.module.fail_json(
                            msg=f"VM check networks[{position}]: network name cannot be an empty string!"
                        )

                    if network_name:
                        # Check existence only. Ignore return value.
                        get_object_ref(
                            self.module,
                            network_name,
                            uuid=None,
                            obj_type="network",
                            fail=True,
                            msg_prefix=f"VM check networks[{position}]: ",
                        )

                    network_mac = network_params.get("mac")

                    if network_mac is not None:
                        network_mac = network_mac.lower()

                        if not is_mac(network_mac):
                            self.module.fail_json(
                                msg=f"VM check networks[{position}]: specified MAC address '{network_mac}' is not valid!"
                            )

                    # IPv4 reconfiguration.
                    network_type = network_params.get("type")
                    network_ip = network_params.get("ip")
                    network_netmask = network_params.get("netmask")
                    network_prefix = None

                    # If networks.ip is specified and networks.type is not,
                    # then set networks.type to 'static'.
                    if not network_type and network_ip:
                        network_type = "static"

                    # XenServer/XCP-ng natively supports only 'none' and
                    # 'static' type with 'none' being the same as 'dhcp'.
                    if self.vm_params["customization_agent"] == "native" and network_type and network_type == "dhcp":
                        network_type = "none"

                    if network_type and network_type == "static":
                        if network_ip is not None:
                            network_ip_split = network_ip.split("/")
                            network_ip = network_ip_split[0]

                            if network_ip and not is_valid_ip_addr(network_ip):
                                self.module.fail_json(
                                    msg=f"VM check networks[{position}]: specified IPv4 address '{network_ip}' is not valid!"
                                )

                            if len(network_ip_split) > 1:
                                network_prefix = network_ip_split[1]

                                if not is_valid_ip_prefix(network_prefix):
                                    self.module.fail_json(
                                        msg=f"VM check networks[{position}]: specified IPv4 prefix '{network_prefix}' is not valid!"
                                    )

                        if network_netmask is not None:
                            if not is_valid_ip_netmask(network_netmask):
                                self.module.fail_json(
                                    msg=f"VM check networks[{position}]: specified IPv4 netmask '{network_netmask}' is not valid!"
                                )

                            network_prefix = ip_netmask_to_prefix(network_netmask, skip_check=True)
                        elif network_prefix is not None:
                            network_netmask = ip_prefix_to_netmask(network_prefix, skip_check=True)

                    # If any parameter is overridden at this point, update it.
                    if network_type:
                        network_params["type"] = network_type

                    if network_ip:
                        network_params["ip"] = network_ip

                    if network_netmask:
                        network_params["netmask"] = network_netmask

                    if network_prefix:
                        network_params["prefix"] = network_prefix

                    network_gateway = network_params.get("gateway")

                    # The gateway can be an empty string to remove the
                    # configuration, but validate it if it is not empty.
                    if network_gateway and not is_valid_ip_addr(network_gateway):
                        self.module.fail_json(
                            msg=f"VM check networks[{position}]: specified IPv4 gateway '{network_gateway}' is not valid!"
                        )

                    # IPv6 reconfiguration.
                    network_type6 = network_params.get("type6")
                    network_ip6 = network_params.get("ip6")
                    network_prefix6 = None

                    # If networks.ip6 is specified and networks.type6 is not,
                    # then set networks.type6 to 'static'.
                    if not network_type6 and network_ip6:
                        network_type6 = "static"

                    # XenServer/XCP-ng natively supports only 'none' and
                    # 'static' type with 'none' being the same as 'dhcp'.
                    if self.vm_params["customization_agent"] == "native" and network_type6 and network_type6 == "dhcp":
                        network_type6 = "none"

                    if network_type6 and network_type6 == "static":
                        if network_ip6 is not None:
                            network_ip6_split = network_ip6.split("/")
                            network_ip6 = network_ip6_split[0]

                            if network_ip6 and not is_valid_ip6_addr(network_ip6):
                                self.module.fail_json(
                                    msg=f"VM check networks[{position}]: specified IPv6 address '{network_ip6}' is not valid!"
                                )

                            if len(network_ip6_split) > 1:
                                network_prefix6 = network_ip6_split[1]

                                if not is_valid_ip6_prefix(network_prefix6):
                                    self.module.fail_json(
                                        msg=f"VM check networks[{position}]: specified IPv6 prefix '{network_prefix6}' is not valid!"
                                    )

                    # If any parameter is overridden at this point, update it.
                    if network_type6:
                        network_params["type6"] = network_type6

                    if network_ip6:
                        network_params["ip6"] = network_ip6

                    if network_prefix6:
                        network_params["prefix6"] = network_prefix6

                    network_gateway6 = network_params.get("gateway6")

                    # The gateway can be an empty string to remove the
                    # configuration, but validate it if it is not empty.
                    if network_gateway6 and not is_valid_ip6_addr(network_gateway6):
                        self.module.fail_json(
                            msg=f"VM check networks[{position}]: specified IPv6 gateway '{network_gateway6}' is not valid!"
                        )

                    # For an existing VIF.
                    if vm_vif_params and vm_vif_params["network"]:
                        network_changes = []

                        if network_name and network_name != vm_vif_params["network"]["name_label"]:
                            network_changes.append("name")

                        if network_mac and network_mac != vm_vif_params["MAC"].lower():
                            network_changes.append("mac")

                        if self.vm_params["customization_agent"] == "native":
                            if network_type and network_type != vm_vif_params["ipv4_configuration_mode"].lower():
                                network_changes.append("type")

                            if network_type and network_type == "static":
                                if network_ip and (
                                    not vm_vif_params["ipv4_addresses"]
                                    or not vm_vif_params["ipv4_addresses"][0]
                                    or network_ip != vm_vif_params["ipv4_addresses"][0].split("/")[0]
                                ):
                                    network_changes.append("ip")

                                if network_prefix and (
                                    not vm_vif_params["ipv4_addresses"]
                                    or not vm_vif_params["ipv4_addresses"][0]
                                    or network_prefix != vm_vif_params["ipv4_addresses"][0].split("/")[1]
                                ):
                                    network_changes.append("prefix")
                                    network_changes.append("netmask")

                                if network_gateway is not None and network_gateway != vm_vif_params["ipv4_gateway"]:
                                    network_changes.append("gateway")

                            if network_type6 and network_type6 != vm_vif_params["ipv6_configuration_mode"].lower():
                                network_changes.append("type6")

                            if network_type6 and network_type6 == "static":
                                if network_ip6 and (
                                    not vm_vif_params["ipv6_addresses"]
                                    or not vm_vif_params["ipv6_addresses"][0]
                                    or network_ip6 != vm_vif_params["ipv6_addresses"][0].split("/")[0]
                                ):
                                    network_changes.append("ip6")

                                if network_prefix6 and (
                                    not vm_vif_params["ipv6_addresses"]
                                    or not vm_vif_params["ipv6_addresses"][0]
                                    or network_prefix6 != vm_vif_params["ipv6_addresses"][0].split("/")[1]
                                ):
                                    network_changes.append("prefix6")

                                if network_gateway6 is not None and network_gateway6 != vm_vif_params["ipv6_gateway"]:
                                    network_changes.append("gateway6")

                        elif self.vm_params["customization_agent"] == "custom":
                            vm_xenstore_data = self.vm_params["xenstore_data"]

                            if network_type and network_type != vm_xenstore_data.get(
                                f"vm-data/networks/{vm_vif_params['device']}/type", "none"
                            ):
                                network_changes.append("type")
                                need_poweredoff = True

                            if network_type and network_type == "static":
                                if network_ip and network_ip != vm_xenstore_data.get(
                                    f"vm-data/networks/{vm_vif_params['device']}/ip", ""
                                ):
                                    network_changes.append("ip")
                                    need_poweredoff = True

                                if network_prefix and network_prefix != vm_xenstore_data.get(
                                    f"vm-data/networks/{vm_vif_params['device']}/prefix", ""
                                ):
                                    network_changes.append("prefix")
                                    network_changes.append("netmask")
                                    need_poweredoff = True

                                _device_gw_path = f"vm-data/networks/{vm_vif_params['device']}/gateway"
                                if network_gateway is not None and network_gateway != vm_xenstore_data.get(
                                    _device_gw_path, ""
                                ):
                                    network_changes.append("gateway")
                                    need_poweredoff = True

                            if network_type6 and network_type6 != vm_xenstore_data.get(
                                f"vm-data/networks/{vm_vif_params['device']}/type6", "none"
                            ):
                                network_changes.append("type6")
                                need_poweredoff = True

                            if network_type6 and network_type6 == "static":
                                if network_ip6 and network_ip6 != vm_xenstore_data.get(
                                    f"vm-data/networks/{vm_vif_params['device']}/ip6", ""
                                ):
                                    network_changes.append("ip6")
                                    need_poweredoff = True

                                if network_prefix6 and network_prefix6 != vm_xenstore_data.get(
                                    f"vm-data/networks/{vm_vif_params['device']}/prefix6", ""
                                ):
                                    network_changes.append("prefix6")
                                    need_poweredoff = True

                                _device_gw6_path = f"vm-data/networks/{vm_vif_params['device']}/gateway6"
                                if network_gateway6 is not None and network_gateway6 != vm_xenstore_data.get(
                                    _device_gw6_path, ""
                                ):
                                    network_changes.append("gateway6")
                                    need_poweredoff = True

                        config_changes_networks.append(network_changes)
                    # For a new VIF.
                    else:
                        if not network_name:
                            self.module.fail_json(
                                msg=f"VM check networks[{position}]: network name is required for new network interface!"
                            )

                        if network_type and network_type == "static" and network_ip and not network_netmask:
                            self.module.fail_json(
                                msg=f"VM check networks[{position}]: IPv4 netmask or prefix is required for new network interface!"
                            )

                        if network_type6 and network_type6 == "static" and network_ip6 and not network_prefix6:
                            self.module.fail_json(
                                msg=f"VM check networks[{position}]: IPv6 prefix is required for new network interface!"
                            )

                        # A restart is needed when adding a network interface
                        # with IP or gateway parameters if a custom agent is used.
                        if self.vm_params["customization_agent"] == "custom":
                            for parameter in ["type", "ip", "prefix", "gateway", "type6", "ip6", "prefix6", "gateway6"]:
                                if network_params.get(parameter):
                                    need_poweredoff = True
                                    break

                        if not vif_devices_allowed:
                            self.module.fail_json(
                                msg=f"VM check networks[{position}]: maximum number of network interfaces reached!"
                            )

                        # Place a new network interface after the highest-
                        # numbered existing interface to keep its position
                        # aligned with the order of network specifications in
                        # module parameters.
                        vif_device = str(int(vif_device_highest) + 1)

                        if vif_device not in vif_devices_allowed:
                            self.module.fail_json(
                                msg=f"VM check networks[{position}]: new network interface position {vif_device} is out of bounds!"
                            )

                        vif_devices_allowed.remove(vif_device)
                        vif_device_highest = vif_device

                        # For new VIFs we only track their position.
                        config_new_networks.append((position, vif_device))

            # Append config_changes_networks only when at least one network changed.
            for network_change in config_changes_networks:
                if network_change:
                    config_changes.append({"networks_changed": config_changes_networks})
                    break

            if config_new_networks:
                config_changes.append({"networks_new": config_new_networks})

            config_changes_custom_params = []

            if self.module.params["custom_params"]:
                for position in range(len(self.module.params["custom_params"])):
                    custom_param = self.module.params["custom_params"][position]

                    custom_param_key = custom_param["key"]
                    custom_param_value = custom_param["value"]

                    if custom_param_key not in self.vm_params:
                        self.module.fail_json(
                            msg=f"VM check custom_params[{position}]: unknown VM param '{custom_param_key}'!"
                        )

                    if custom_param_value != self.vm_params[custom_param_key]:
                        # We only need to track the custom parameter position.
                        config_changes_custom_params.append(position)

            if config_changes_custom_params:
                config_changes.append({"custom_params": config_changes_custom_params})

            if need_poweredoff:
                config_changes.append("need_poweredoff")

            return config_changes

        except XenAPI.Failure as f:
            self.module.fail_json(msg=f"XAPI ERROR: {f.details}")

    def get_normalized_disk_size(self, disk_params: dict[str, t.Any], msg_prefix: str = "") -> int | None:
        """Parses disk size parameters and returns the size in bytes.

        This method tries to parse disk size module parameters. It fails
        with an error message if size cannot be parsed.

        Args:
            disk_params (dict): A dictionary of disk parameters.
            msg_prefix (str): A string to prefix error messages with
                (default: "").

        Returns:
            int | None: disk size in bytes if disk size is successfully parsed
            or None if no disk size parameters were found.
        """
        # There should be only one size specification, but collect all size
        # specifications just in case. The 'size' option takes priority;
        # otherwise, use the first 'size_tb', 'size_gb', 'size_mb', etc. found.
        disk_size_spec = [
            x for x in disk_params.keys() if disk_params[x] is not None and (x.startswith("size_") or x == "size")
        ]

        if disk_size_spec:
            try:
                # size
                if "size" in disk_size_spec:
                    size_regex = re.compile(r"(\d+(?:\.\d+)?)\s*(.*)")
                    disk_size_m = size_regex.match(disk_params["size"])

                    if disk_size_m:
                        size = disk_size_m.group(1)
                        unit = disk_size_m.group(2)
                    else:
                        raise ValueError
                # size_tb, size_gb, size_mb, size_kb, size_b
                else:
                    size = disk_params[disk_size_spec[0]]
                    unit = disk_size_spec[0].split("_")[-1]

                if not unit:
                    unit = "b"
                else:
                    unit = unit.lower()

                if re.match(r"\d+\.\d+", size):
                    # The value contains a decimal, so convert it to a float.
                    if unit == "b":
                        # For byte values, discard the fractional part.
                        size = int(float(size))
                    else:
                        size = float(size)
                else:
                    # Convert the value to an integer.
                    size = int(size)

                if not size or size < 0:
                    raise ValueError

            except (TypeError, ValueError, NameError):
                # Common failure
                self.module.fail_json(
                    msg=f"{msg_prefix}failed to parse disk size! Please review value provided using documentation."
                )

            disk_units = dict(tb=4, gb=3, mb=2, kb=1, b=0)

            if unit in disk_units:
                return int(size * (1024 ** disk_units[unit]))
            else:
                str_supported_units = "', '".join(sorted(disk_units.keys(), key=lambda key: disk_units[key]))
                self.module.fail_json(
                    msg=f"{msg_prefix}'{unit}' is not a supported unit for disk size! Supported units are ['{str_supported_units}']."
                )
        else:
            return None

    @staticmethod
    def get_cdrom_type(vm_cdrom_params: dict[str, t.Any]) -> str:
        """Returns the VM's CD-ROM type."""
        # TODO: Detect host CD-ROMs. No server with physical CD-ROM is
        #       available to test this at the moment.
        if vm_cdrom_params["empty"]:
            return "none"
        else:
            return "iso"


def get_argument_spec() -> ArgumentSpecT:
    argument_spec = xenserver_common_argument_spec()
    argument_spec.update(
        state=dict(type="str", default="present", choices=["present", "absent", "poweredon"]),
        name=dict(type="str", aliases=["name_label"]),
        name_desc=dict(type="str"),
        uuid=dict(type="str"),
        template=dict(type="str", aliases=["template_src"]),
        template_uuid=dict(type="str"),
        is_template=dict(type="bool", default=False),
        folder=dict(type="str"),
        hardware=dict(
            type="dict",
            options=dict(
                num_cpus=dict(type="int"),
                num_cpu_cores_per_socket=dict(type="int"),
                memory_mb=dict(type="int"),
            ),
        ),
        disks=dict(
            type="list",
            elements="dict",
            options=dict(
                size=dict(type="str"),
                size_tb=dict(type="str"),
                size_gb=dict(type="str"),
                size_mb=dict(type="str"),
                size_kb=dict(type="str"),
                size_b=dict(type="str"),
                name=dict(type="str", aliases=["name_label"]),
                name_desc=dict(type="str"),
                sr=dict(type="str"),
                sr_uuid=dict(type="str"),
            ),
            aliases=["disk"],
            mutually_exclusive=[
                ["size", "size_tb", "size_gb", "size_mb", "size_kb", "size_b"],
                ["sr", "sr_uuid"],
            ],
        ),
        cdrom=dict(
            type="dict",
            options=dict(
                type=dict(type="str", choices=["none", "iso"]),
                iso_name=dict(type="str"),
            ),
            required_if=[
                ["type", "iso", ["iso_name"]],
            ],
        ),
        networks=dict(
            type="list",
            elements="dict",
            options=dict(
                name=dict(type="str", aliases=["name_label"]),
                mac=dict(type="str"),
                type=dict(type="str", choices=["none", "dhcp", "static"]),
                ip=dict(type="str"),
                netmask=dict(type="str"),
                gateway=dict(type="str"),
                type6=dict(type="str", choices=["none", "dhcp", "static"]),
                ip6=dict(type="str"),
                gateway6=dict(type="str"),
            ),
            aliases=["network"],
            required_if=[
                ["type", "static", ["ip"]],
                ["type6", "static", ["ip6"]],
            ],
        ),
        home_server=dict(type="str"),
        custom_params=dict(
            type="list",
            elements="dict",
            options=dict(
                key=dict(type="str", required=True, no_log=False),
                value=dict(type="raw", required=True),
            ),
        ),
        wait_for_ip_address=dict(type="bool", default=False),
        state_change_timeout=dict(type="int", default=0),
        linked_clone=dict(type="bool", default=False),
        force=dict(type="bool", default=False),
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
        mutually_exclusive=[
            ["template", "template_uuid"],
        ],
    )

    result: ResultDict = {"failed": False, "changed": False}

    vm = XenServerVM(module)

    # Find the existing VM.
    if vm.exists():
        if module.params["state"] == "absent":
            vm.destroy()
            result["changed"] = True
        elif module.params["state"] == "present":
            config_changes = vm.reconfigure()

            if config_changes:
                result["changed"] = True

                # Make new disk and network changes more user-friendly
                # and informative.
                for change in config_changes:
                    if isinstance(change, dict):
                        if change.get("disks_new"):
                            disks_new = []

                            for position, userdevice in change["disks_new"]:
                                disk_new_params = {"position": position, "vbd_userdevice": userdevice}
                                disk_params = module.params["disks"][position]

                                for k in disk_params.keys():
                                    if disk_params[k] is not None:
                                        disk_new_params[k] = disk_params[k]

                                disks_new.append(disk_new_params)

                            if disks_new:
                                change["disks_new"] = disks_new

                        elif change.get("networks_new"):
                            networks_new = []

                            for position, device in change["networks_new"]:
                                network_new_params = {"position": position, "vif_device": device}
                                network_params = module.params["networks"][position]

                                for k in network_params.keys():
                                    if network_params[k] is not None:
                                        network_new_params[k] = network_params[k]

                                networks_new.append(network_new_params)

                            if networks_new:
                                change["networks_new"] = networks_new

            result["changes"] = config_changes

        elif module.params["state"] in [
            "poweredon",
            "poweredoff",
            "restarted",
            "shutdownguest",
            "rebootguest",
            "suspended",
        ]:
            result["changed"] = vm.set_power_state(module.params["state"])
    elif module.params["state"] != "absent":
        vm.deploy()
        result["changed"] = True

    if module.params["wait_for_ip_address"] and module.params["state"] != "absent":
        vm.wait_for_ip_address()

    result["instance"] = vm.gather_facts()

    # There was no error so exit cleanly.
    module.exit_json(**result)


if __name__ == "__main__":
    main()
