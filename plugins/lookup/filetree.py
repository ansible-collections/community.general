# Copyright (c) 2016 Dag Wieers <dag@wieers.com>
# Copyright (c) 2017 Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

DOCUMENTATION = r"""
name: filetree
author: Dag Wieers (@dagwieers) <dag@wieers.com>
short_description: Recursively match all files in a directory tree
description:
  - This lookup enables you to template a complete tree of files on a target system while retaining permissions and ownership.
  - Supports directories, files and symlinks, including SELinux and other file properties.
  - If you provide more than one path, it implements a first_found logic, and does not process entries it already processed
    in previous paths. This enables merging different trees in order of importance, or add role_vars to specific paths to
    influence different instances of the same role.
options:
  _terms:
    description: Path(s) of files to read.
    required: true
    type: list
    elements: string
  exclude:
    description:
      - A regular expression string to exclude files. Applies to the base name of the file or directory.
    type: str
    version_added: 12.0.0
  path_resolution:
    description:
      - How relative paths in the terms are resolved.
      - A term that cannot be found produces no entries.
    type: str
    choices:
      legacy:
        - Search for the parent directory of each term in the C(files/) subdirectory of the role or playbook directory,
          and in a few other places, including the C(files/) subdirectory of the current working directory.
        - The result may depend on the directory from which C(ansible-playbook) is executed.
      search_path:
        - Search for each term in the same paths as other lookups such as P(ansible.builtin.fileglob#lookup),
          that is, the role and playbook directories listed in C(ansible_search_path) and their C(files/) subdirectories.
        - The current working directory is not searched.
    default: legacy
    version_added: 14.2.0
"""

EXAMPLES = r"""
- name: Create directories
  ansible.builtin.file:
    path: /web/{{ item.path }}
    state: directory
    mode: '{{ item.mode }}'
  with_community.general.filetree: web/
  when: item.state == 'directory'

- name: Template files (explicitly skip directories in order to use the 'src' attribute)
  ansible.builtin.template:
    src: '{{ item.src }}'
    # Your template files should be stored with a .j2 file extension,
    # but should not be deployed with it. splitext|first removes it.
    dest: /web/{{ item.path | splitext | first }}
    mode: '{{ item.mode }}'
  with_community.general.filetree: web/
  when: item.state == 'file'

- name: Recreate symlinks
  ansible.builtin.file:
    src: '{{ item.src }}'
    dest: /web/{{ item.path }}
    state: link
    follow: false  # avoid corrupting target files if the link already exists
    force: true
    mode: '{{ item.mode }}'
  with_community.general.filetree: web/
  when: item.state == 'link'

- name: list all files under web/
  ansible.builtin.debug:
    msg: "{{ lookup('community.general.filetree', 'web/') }}"

- name: list all files under web/, searching only the role and playbook directories
  ansible.builtin.debug:
    msg: "{{ lookup('community.general.filetree', 'web/', path_resolution='search_path') }}"

- name: list all files under web/; exclude .git and .node_modules
  ansible.builtin.debug:
    msg: >-
      {{ lookup('community.general.filetree', 'web/', exclude='^(\.git|\.node_modules)$') }}
"""

RETURN = r"""
_raw:
  description: List of dictionaries with file information.
  type: list
  elements: dict
  contains:
    src:
      description:
        - Full path to file.
        - Not returned when RV(_raw[].state) is set to V(directory).
      type: path
    root:
      description: Allows filtering by original location.
      type: path
    path:
      description: Contains the relative path to root.
      type: path
    mode:
      description: The permissions the resulting file or directory.
      type: str
    state:
      description:
        - Type of the resulting file or directory.
        - V(directory) for a directory, V(file) for a regular file, V(link) for a symbolic link.
        - Other file types are skipped and not returned.
      type: str
      choices: [directory, file, link]
    owner:
      description: Name of the user that owns the file/directory.
      type: raw
    group:
      description: Name of the group that owns the file/directory.
      type: raw
    seuser:
      description: The user part of the SELinux file context.
      type: raw
    serole:
      description: The role part of the SELinux file context.
      type: raw
    setype:
      description: The type part of the SELinux file context.
      type: raw
    selevel:
      description: The level part of the SELinux file context.
      type: raw
    uid:
      description: Owner ID of the file/directory.
      type: int
    gid:
      description: Group ID of the file/directory.
      type: int
    size:
      description: Size of the target.
      type: int
    mtime:
      description: Time of last modification.
      type: float
    ctime:
      description: Time of last metadata update or creation (depends on OS).
      type: float
"""

import grp
import os
import pwd
import re
import stat

HAVE_SELINUX = False
try:
    import selinux

    HAVE_SELINUX = True
except ImportError:
    pass

from ansible.errors import AnsibleLookupError
from ansible.module_utils.common.text.converters import to_native, to_text
from ansible.plugins.lookup import LookupBase
from ansible.utils.display import Display

from ansible_collections.community.general.plugins.plugin_utils._lookup import check_for_wrong_terms

display = Display()


# If selinux fails to find a default, return an array of None
def selinux_context(path):
    context = [None, None, None, None]
    if HAVE_SELINUX and selinux.is_selinux_enabled():
        try:
            # note: the selinux module uses byte strings on python2 and text
            # strings on python3
            ret = selinux.lgetfilecon_raw(to_native(path))
        except OSError:
            return context
        if ret[0] != -1:
            # Limit split to 4 because the selevel, the last in the list,
            # may contain ':' characters
            context = ret[1].split(":", 3)
    return context


def file_props(root, path):
    """Returns dictionary with file properties, or return None on failure"""
    abspath = os.path.join(root, path)

    try:
        st = os.lstat(abspath)
    except OSError as e:
        display.warning(f"filetree: Error using stat() on path {abspath} ({e})")
        return None

    ret = dict(root=root, path=path)

    if stat.S_ISLNK(st.st_mode):
        ret["state"] = "link"
        ret["src"] = os.readlink(abspath)
    elif stat.S_ISDIR(st.st_mode):
        ret["state"] = "directory"
    elif stat.S_ISREG(st.st_mode):
        ret["state"] = "file"
        ret["src"] = abspath
    else:
        display.warning(f"filetree: Error file type of {abspath} is not supported")
        return None

    ret["uid"] = st.st_uid
    ret["gid"] = st.st_gid
    try:
        ret["owner"] = pwd.getpwuid(st.st_uid).pw_name
    except KeyError:
        ret["owner"] = st.st_uid
    try:
        ret["group"] = to_text(grp.getgrgid(st.st_gid).gr_name)
    except KeyError:
        ret["group"] = st.st_gid
    ret["mode"] = f"0{stat.S_IMODE(st.st_mode):03o}"
    ret["size"] = st.st_size
    ret["mtime"] = st.st_mtime
    ret["ctime"] = st.st_ctime

    if HAVE_SELINUX and selinux.is_selinux_enabled() == 1:
        context = selinux_context(abspath)
        ret["seuser"] = context[0]
        ret["serole"] = context[1]
        ret["setype"] = context[2]
        ret["selevel"] = context[3]

    return ret


class LookupModule(LookupBase):
    def run(self, terms, variables=None, **kwargs):
        self.set_options(var_options=variables, direct=kwargs)
        check_for_wrong_terms(self, direct=kwargs)

        basedir = self.get_basedir(variables)

        # Regular expression for exclude
        exclude = self.get_option("exclude")
        if exclude:
            try:
                exclude_pattern = re.compile(exclude)
            except re.error as e:
                raise AnsibleLookupError(f"Invalid exclude regular expression {exclude!r}: {e}") from e
        else:
            exclude_pattern = None

        path_resolution = self.get_option("path_resolution")

        ret = []
        for term in terms:
            if path_resolution == "search_path":
                path = self.find_file_in_search_path(variables or {}, "files", term, ignore_missing=True)
                if path is None:
                    display.vvv(f"filetree: '{term}' not found in search path")
                    continue
            else:
                term_file = os.path.basename(term)
                dwimmed_path = self._loader.path_dwim_relative(basedir, "files", os.path.dirname(term))
                path = os.path.join(dwimmed_path, term_file)
            display.debug(f"Walking '{path}'")
            for root, dirs, files in os.walk(path, topdown=True):
                # Filter files and directories using a regular expression
                if exclude_pattern is not None:
                    dirs[:] = [d for d in dirs if not exclude_pattern.match(d)]
                    files[:] = [f for f in files if not exclude_pattern.match(f)]

                for entry in dirs + files:
                    relpath = os.path.relpath(os.path.join(root, entry), path)

                    # Skip if relpath was already processed (from another root)
                    if relpath not in [entry["path"] for entry in ret]:
                        props = file_props(path, relpath)
                        if props is not None:
                            display.debug(f"  found '{os.path.join(path, relpath)}'")
                            ret.append(props)

        return ret
