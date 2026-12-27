#!/usr/bin/python

# Copyright (c) 2017 John Kwiatkoski (@JayKayy) <jkwiat40@gmail.com>
# Copyright (c) 2018 Alexander Bethke (@oolongbrothers) <oolongbrothers@gmx.net>
# Copyright (c) 2017 Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: flatpak
short_description: Manage flatpaks
description:
  - Allows users to add or remove flatpaks.
  - See the M(community.general.flatpak_remote) module for managing flatpak remotes.
author:
  - John Kwiatkoski (@JayKayy)
  - Alexander Bethke (@oolongbrothers)
requirements:
  - flatpak
extends_documentation_fragment:
  - community.general._attributes
attributes:
  check_mode:
    support: partial
    details:
      - If O(state=latest) or O(state=latest_all), the module always returns RV(ignore:changed=true).
  diff_mode:
    support: none
options:
  executable:
    description:
      - The path to the C(flatpak) executable to use.
      - By default, this module looks for the C(flatpak) executable on the path.
    type: path
    default: flatpak
  method:
    description:
      - The installation method to use.
      - Defines if the C(flatpak) is supposed to be installed globally for the whole V(system) or only for the current V(user).
    type: str
    choices: [system, user]
    default: system
  name:
    description:
      - The name of the flatpak to manage. To operate on several packages this can accept a list of packages.
      - Required unless O(state=latest_all). It cannot be used with O(state=latest_all).
      - Should be specified as the unique reverse DNS name that identifies a flatpak (for example V(org.gnome.gedit)).
      - A bare ID matches any installed branch. Use V(org.freedesktop.Platform//23.08) to select a branch or
        V(runtime/org.freedesktop.Platform/x86_64/23.08) to also specify the kind and architecture.
      - With O(from_url) or O(from_file), the source determines what gets installed. If O(name) specifies a ref,
        the module verifies it after installation. Check mode cannot verify the source contents.
      - When supplying a reverse DNS name, you can use the O(remote) option to specify on what remote to look for the flatpak.
      - When used with O(state=present), O(name) can also be specified as a C(https://) or C(http://) URL to a C(flatpakref) file.
        However, it is recommended you use O(from_url) instead to get reliable idempotency.
        Passing URLs in O(name) will be deprecated in the future.
      - When used with O(state=absent) or O(state=latest), always specify the name in the reverse DNS format.
      - When supplying a URL with O(state=absent) or O(state=latest), the module tries to match the installed flatpak based
        on the name of the flatpakref to remove or update it. However, there is no guarantee that the names of the flatpakref
        file and the reverse DNS name of the installed flatpak do match.
    type: list
    elements: str
  from_url:
    description:
      - A C(http://) or C(https://) URL pointing to a C(.flatpakref) file to install from.
      - When this option is set, O(name) must contain exactly one entry specifying the reverse DNS application ID of the
        flatpak (for example V(com.onepassword.OnePassword)). This is used to check whether the flatpak is already installed.
      - O(name) and O(from_url) cannot both contain URLs.
      - This option is recommended instead of passing a URL in O(name); passing URLs in O(name) will be deprecated in the future.
    type: str
    version_added: "12.6.0"
  from_file:
    description:
      - Path to a local C(.flatpakref) or C(.flatpak) (bundle) file to install from.
      - The type of the file is determined by its extension. Files with the extension C(.flatpakref) are installed with
        C(flatpak install --from), files with the extension C(.flatpak) are installed with C(flatpak install --bundle).
        Files with any other extension make the module fail.
      - When this option is set, O(name) must contain exactly one entry specifying the reverse DNS application ID of the
        flatpak (for example V(com.onepassword.OnePassword)). This is used to check whether the flatpak is already installed.
      - O(name) cannot contain URLs when this option is set.
      - When O(state=latest) and the flatpak is already installed, it is updated from the remote it was installed from,
        not from the file. Flatpaks installed from a bundle can only be updated if the bundle references a repository.
    type: path
    version_added: "14.1.0"
  no_dependencies:
    description:
      - If installing runtime dependencies should be omitted or not.
      - This parameter is primarily implemented for integration testing this module. There might however be some use cases
        where you would want to have this, like when you are packaging your own flatpaks.
    type: bool
    default: false
    version_added: 3.2.0
  remote:
    description:
      - The flatpak remote (repository) to install the flatpak from.
      - By default, V(flathub) is assumed, but you do need to add the flathub flatpak_remote before you can use this.
      - See the M(community.general.flatpak_remote) module for managing flatpak remotes.
    type: str
    default: flathub
  state:
    description:
      - Indicates the desired package state.
      - The value V(latest) is supported since community.general 8.6.0.
      - The value V(latest_all) updates every installed flatpak of the chosen O(method).
        It has been added in community.general 14.2.0. O(name), O(from_url) and O(from_file) cannot be used with it.
      - With V(latest_all), flatpak 1.9.1 and later also uninstalls runtimes that are unused and end-of-life,
        unless O(no_dependencies=true).
      - Flatpaks installed from a C(.flatpakref) file or URL are updated from the remote that file defines.
        Flatpaks installed from a C(.flatpak) bundle are only updated if the bundle references a repository.
    choices: [absent, present, latest, latest_all]
    type: str
    default: present
"""

EXAMPLES = r"""
- name: Install the spotify flatpak
  community.general.flatpak:
    name: com.spotify.Client
    from_url: https://s3.amazonaws.com/alexlarsson/spotify-repo/spotify.flatpakref
    state: present

- name: Install the gedit flatpak package without dependencies (not recommended)
  community.general.flatpak:
    name: org.gnome.gedit
    from_url: https://git.gnome.org/browse/gnome-apps-nightly/plain/gedit.flatpakref
    state: present
    no_dependencies: true

- name: Install a flatpak from a local bundle file
  community.general.flatpak:
    name: com.example.App
    from_file: /tmp/com.example.App.flatpak
    state: present

- name: Install the gedit package from flathub for current user
  community.general.flatpak:
    name: org.gnome.gedit
    state: present
    method: user

- name: Install the Gnome Calendar flatpak from the gnome remote system-wide
  community.general.flatpak:
    name: org.gnome.Calendar
    state: present
    remote: gnome

- name: Install GIMP using custom flatpak binary path
  community.general.flatpak:
    name: org.gimp.GIMP
    state: present
    executable: /usr/local/bin/flatpak-dev

- name: Install multiple packages
  community.general.flatpak:
    name:
      - org.gimp.GIMP
      - org.inkscape.Inkscape
      - org.mozilla.firefox

- name: Update the spotify flatpak
  community.general.flatpak:
    name: com.spotify.Client
    from_url: https://s3.amazonaws.com/alexlarsson/spotify-repo/spotify.flatpakref
    state: latest

- name: Update the gedit flatpak package without dependencies (not recommended)
  community.general.flatpak:
    name: org.gnome.gedit
    from_url: https://git.gnome.org/browse/gnome-apps-nightly/plain/gedit.flatpakref
    state: latest
    no_dependencies: true

- name: Update the gedit package from flathub for current user
  community.general.flatpak:
    name: org.gnome.gedit
    state: latest
    method: user

- name: Update the Gnome Calendar flatpak from the gnome remote system-wide
  community.general.flatpak:
    name: org.gnome.Calendar
    state: latest
    remote: gnome

- name: Update multiple packages
  community.general.flatpak:
    name:
      - org.gimp.GIMP
      - org.inkscape.Inkscape
      - org.mozilla.firefox
    state: latest

- name: Update all installed flatpaks
  community.general.flatpak:
    state: latest_all

- name: Remove the gedit flatpak
  community.general.flatpak:
    name: org.gnome.gedit
    state: absent

- name: Remove multiple packages
  community.general.flatpak:
    name:
      - org.gimp.GIMP
      - org.inkscape.Inkscape
      - org.mozilla.firefox
    state: absent
"""

RETURN = r"""
command:
  description: The exact flatpak command that was executed.
  returned: When a flatpak command has been executed
  type: str
  sample: "/usr/bin/flatpak install --user --nontinteractive flathub org.gnome.Calculator"
"""

from pathlib import PurePath
from urllib.parse import urlparse

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.community.general.plugins.module_utils._version import LooseVersion

OUTDATED_FLATPAK_VERSION_ERROR_MESSAGE = "Unknown option --columns=ref"
FROM_FILE_INSTALL_OPTIONS = {".flatpakref": "--from", ".flatpak": "--bundle"}


def install_flat(module, binary, remote, names, method, no_dependencies, from_url=None, from_file=None):
    """Add new flatpaks."""
    global result  # pylint: disable=global-variable-not-assigned
    uri_names = []
    id_names = []
    for name in names:
        if name.startswith("http://") or name.startswith("https://"):
            uri_names.append(name)
        else:
            id_names.append(name)
    base_command = [binary, "install", f"--{method}"]
    flatpak_version = _flatpak_version(module, binary)
    if LooseVersion(flatpak_version) < LooseVersion("1.1.3"):
        base_command += ["-y"]
    else:
        base_command += ["--noninteractive"]
    if no_dependencies:
        base_command += ["--no-deps"]
    if from_url:
        command = base_command + ["--from", from_url]
        _flatpak_command(module, module.check_mode, command)
    elif from_file:
        install_option = FROM_FILE_INSTALL_OPTIONS[PurePath(from_file).suffix]
        command = base_command + [install_option, from_file]
        _flatpak_command(module, module.check_mode, command)
    else:
        if uri_names:
            command = base_command + uri_names
            _flatpak_command(module, module.check_mode, command)
        if id_names:
            command = base_command + [remote] + id_names
            _flatpak_command(module, module.check_mode, command)
    result["changed"] = True


def update_flat(module, binary, names, method, no_dependencies):
    """Update existing flatpaks."""
    global result  # pylint: disable=global-variable-not-assigned
    command = [binary, "update", f"--{method}"]
    flatpak_version = _flatpak_version(module, binary)
    if LooseVersion(flatpak_version) < LooseVersion("1.1.3"):
        command += ["-y"]
    else:
        command += ["--noninteractive"]
    if no_dependencies:
        command += ["--no-deps"]
    command += names
    stdout = _flatpak_command(module, module.check_mode, command)
    result["changed"] = (
        True if module.check_mode else (stdout.find("Nothing to do.") == -1 and stdout.find("Nothing to update.") == -1)
    )


def uninstall_flat(module, binary, names, method):
    """Remove existing flatpaks."""
    global result  # pylint: disable=global-variable-not-assigned
    command = [binary, "uninstall"]
    flatpak_version = _flatpak_version(module, binary)
    if LooseVersion(flatpak_version) < LooseVersion("1.1.3"):
        command += ["-y"]
    else:
        command += ["--noninteractive"]
    command += [f"--{method}"] + names
    _flatpak_command(module, module.check_mode, command)
    result["changed"] = True


def parse_flatpak_ref(name: str) -> tuple[str, str, str, str]:
    """Split [kind/]ID[/arch[/branch]], leaving unspecified fields empty."""
    kind, separator, rest = name.partition("/")
    if separator and kind in ("app", "runtime"):
        name = rest
    else:
        kind = ""
    app_id, _separator, suffix = name.partition("/")
    arch, _separator, branch = suffix.partition("/")
    return kind, app_id, arch, branch


def parse_flatpak_name(name: str) -> tuple[str, str, str, str]:
    if name.startswith(("http://", "https://")):
        filename = urlparse(name).path.split("/")[-1]
        return "", filename.rpartition(".")[0], "", ""
    return parse_flatpak_ref(name)


def list_flatpak_refs(module, binary, method, kind):
    command = [binary, "list", f"--{method}"]
    if kind:
        command.append(f"--{kind}")
    output = _flatpak_command(module, False, command + ["--columns=ref"], ignore_failure=True)
    legacy = result["rc"] != 0
    if legacy:
        if OUTDATED_FLATPAK_VERSION_ERROR_MESSAGE not in result["stderr"]:
            module.fail_json(msg=result["stderr"], **result)
        # Before Flatpak 1.2 the first column contains the ref.
        output = _flatpak_command(module, False, command)
    refs = {}
    for row in output.splitlines():
        if not row.strip():
            continue
        ref = row.split()[0]
        ref_kind, ref_id, arch, branch = parse_flatpak_ref(ref)
        if kind and ref_kind and kind != ref_kind:
            continue
        if legacy and kind and not ref_kind:
            ref = f"{kind}/{ref}"
        refs.setdefault(ref_id.lower(), []).append((ref_id, arch, branch, ref if legacy else None))
    return refs


def flatpak_exists(module, binary, names, method):
    """Resolve installed IDs while preserving explicit ref constraints."""
    refs = {}
    installed = []
    not_installed = []
    for name in names:
        kind, app_id, arch, branch = parse_flatpak_name(name)
        # The ref column can omit the kind, so filter by it in Flatpak.
        if kind not in refs:
            refs[kind] = list_flatpak_refs(module, binary, method, kind)
        candidates = refs[kind].get(app_id.lower(), [])
        for ref_id, ref_arch, ref_branch, legacy_ref in candidates:
            if (arch and arch != ref_arch) or (branch and branch != ref_branch):
                continue
            target = f"{kind}/{ref_id}" if kind else ref_id
            if arch or branch:
                target += f"/{arch}"
            if branch:
                target += f"/{branch}"
            # Leave ambiguous branch selection to Flatpak rather than choosing the first listed ref.
            installed.append(legacy_ref if legacy_ref and len(candidates) == 1 else target)
            break
        else:
            not_installed.append(name)
    return installed, not_installed, refs


def _flatpak_version(module, binary):
    global result  # pylint: disable=global-variable-not-assigned
    command = [binary, "--version"]
    output = _flatpak_command(module, False, command)
    version_number = output.split()[1]
    return version_number


def _flatpak_command(module, noop, command, ignore_failure=False):
    global result  # pylint: disable=global-variable-not-assigned
    result["command"] = " ".join(command)
    if noop:
        result["rc"] = 0
        return ""

    result["rc"], result["stdout"], result["stderr"] = module.run_command(command, check_rc=not ignore_failure)
    return result["stdout"]


def main():
    # This module supports check mode
    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type="list", elements="str"),
            from_url=dict(type="str"),
            from_file=dict(type="path"),
            remote=dict(type="str", default="flathub"),
            method=dict(type="str", default="system", choices=["user", "system"]),
            state=dict(type="str", default="present", choices=["absent", "present", "latest", "latest_all"]),
            no_dependencies=dict(type="bool", default=False),
            executable=dict(type="path", default="flatpak"),
        ),
        mutually_exclusive=[("from_url", "from_file")],
        required_if=[
            ("state", "present", ["name"]),
            ("state", "absent", ["name"]),
            ("state", "latest", ["name"]),
        ],
        supports_check_mode=True,
    )

    name = module.params["name"]
    from_url = module.params["from_url"]
    from_file = module.params["from_file"]
    state = module.params["state"]
    remote = module.params["remote"]
    no_dependencies = module.params["no_dependencies"]
    method = module.params["method"]
    executable = module.params["executable"]
    binary = module.get_bin_path(executable, None)

    global result
    result = dict(changed=False)

    # If the binary was not found, fail the operation
    if not binary:
        module.fail_json(msg=f"Executable '{executable}' was not found on the system.", **result)

    module.run_command_environ_update = dict(LANGUAGE="C", LC_ALL="C")

    if state == "latest_all":
        if name is not None or from_url is not None or from_file is not None:
            module.fail_json(msg="With state=latest_all, 'name', 'from_url' and 'from_file' cannot be used.", **result)
        update_flat(module, binary, [], method, no_dependencies)
        module.exit_json(**result)

    url_names = [n for n in name if n.startswith("http://") or n.startswith("https://")]
    if from_url is not None:
        if not (from_url.startswith("http://") or from_url.startswith("https://")):
            module.fail_json(msg="The 'from_url' parameter must be an http:// or https:// URL.", **result)
        if url_names:
            module.fail_json(msg="The 'name' and 'from_url' parameters cannot both contain URLs.", **result)
        if len(name) != 1:
            module.fail_json(msg="When 'from_url' is used, 'name' must contain exactly one entry.", **result)
    if from_file is not None:
        if PurePath(from_file).suffix not in FROM_FILE_INSTALL_OPTIONS:
            module.fail_json(
                msg="The 'from_file' parameter must be a path to a .flatpakref or .flatpak file.", **result
            )
        if url_names:
            module.fail_json(msg="The 'name' parameter cannot contain URLs when 'from_file' is used.", **result)
        if len(name) != 1:
            module.fail_json(msg="When 'from_file' is used, 'name' must contain exactly one entry.", **result)

    installed, not_installed, before = flatpak_exists(module, binary, name, method)
    if state == "absent" and installed:
        uninstall_flat(module, binary, installed, method)
    else:
        if state == "latest" and installed:
            update_flat(module, binary, installed, method, no_dependencies)
        if state in ("present", "latest") and not_installed:
            install_flat(module, binary, remote, not_installed, method, no_dependencies, from_url, from_file)
            if (from_url or from_file) and not module.check_mode and "/" in name[0]:
                install_result = result.copy()
                _installed, missing, after = flatpak_exists(module, binary, name, method)
                result = install_result
                if missing:
                    result["changed"] = before != after
                    module.fail_json(msg=f"The source did not install the requested ref {name[0]}.", **result)

    module.exit_json(**result)


if __name__ == "__main__":
    main()
