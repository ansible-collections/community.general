# Copyright (c) 2018 Matt Martz <matt@sivel.net>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
author: Unknown (!UNKNOWN)
name: cgroup_memory_recap
type: aggregate
requirements:
  - The Linux cgroup memory controller must be available.
  - Ansible must execute inside a dedicated memory cgroup.
  - The configured memory usage file must be readable.
  - The configured peak memory file must support resetting the counter.
short_description: Profiles maximum memory usage of tasks and full execution using cgroups
description:
  - This is an Ansible callback plugin that profiles maximum memory usage of Ansible and individual tasks, and displays a
    recap at the end using cgroups.
notes:
  - The callback profiles memory consumption of the cgroup containing the Ansible controller process.
  - Use a dedicated cgroup containing only the Ansible execution to avoid including unrelated processes.
  - For cgroup v1, create a memory cgroup using C(cgcreate) and run Ansible inside it using C(cgexec).
  - For example, create a cgroup with C(sudo cgcreate -a USER:USER -t USER:USER -g memory:ansible_profile).
  - Then execute the playbook using C(cgexec -g memory:ansible_profile ansible-playbook playbook.yml).
  - For cgroup v2, systemd-managed scopes can provide dedicated cgroups.
  - For example, C(systemd-run --user --scope ansible-playbook playbook.yml) starts Ansible inside a temporary scope.
  - On cgroup v2, C(memory.current) reports current memory usage and C(memory.peak) reports peak memory usage.
  - The callback currently resets the configured peak memory file by writing C(0) and subsequently reads it using a new file descriptor.
  - The callback resets the peak memory file by writing C(0).
  - On cgroup v2, resetting C(memory.peak) affects subsequent reads through the same file descriptor.
  - The current implementation closes this descriptor before reading the peak value.
  - The user running Ansible must have appropriate permissions to access the configured memory files.
options:
  max_mem_file:
    required: true
    description:
      - Path to the cgroup peak memory usage file.
      - For cgroup v1, use C(memory.max_usage_in_bytes).
      - For cgroup v2, the corresponding interface is C(memory.peak).
      - The current reset implementation does not preserve cgroup v2 file-descriptor-specific reset behavior.
    type: str
    env:
      - name: CGROUP_MAX_MEM_FILE
    ini:
      - section: callback_cgroupmemrecap
        key: max_mem_file
  cur_mem_file:
    required: true
    description:
      - Path to the cgroup current memory usage file.
      - For cgroup v1, use C(memory.usage_in_bytes).
      - For cgroup v2, use C(memory.current).
    type: str
    env:
      - name: CGROUP_CUR_MEM_FILE
    ini:
      - section: callback_cgroupmemrecap
        key: cur_mem_file
"""

import threading
import time

from ansible.plugins.callback import CallbackBase


class MemProf(threading.Thread):
    """Python thread for recording memory usage"""

    def __init__(self, path, obj=None):
        threading.Thread.__init__(self)
        self.obj = obj
        self.path = path
        self.results = []
        self.running = True

    def run(self):
        while self.running:
            with open(self.path) as f:
                val = f.read()
            self.results.append(int(val.strip()) / 1024 / 1024)
            time.sleep(0.001)


class CallbackModule(CallbackBase):
    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "aggregate"
    CALLBACK_NAME = "community.general.cgroup_memory_recap"
    CALLBACK_NEEDS_WHITELIST = True

    def __init__(self, display=None):
        super().__init__(display)

        self._task_memprof = None

        self.task_results = []

    def set_options(self, task_keys=None, var_options=None, direct=None):
        super().set_options(task_keys=task_keys, var_options=var_options, direct=direct)

        self.cgroup_max_file = self.get_option("max_mem_file")
        self.cgroup_current_file = self.get_option("cur_mem_file")

        with open(self.cgroup_max_file, "w+") as f:
            f.write("0")

    def _profile_memory(self, obj=None):
        prev_task = None
        results = None
        try:
            self._task_memprof.running = False
            results = self._task_memprof.results
            prev_task = self._task_memprof.obj
        except AttributeError:
            pass

        if obj is not None:
            self._task_memprof = MemProf(self.cgroup_current_file, obj=obj)
            self._task_memprof.start()

        if results is not None:
            self.task_results.append((prev_task, max(results)))

    def v2_playbook_on_task_start(self, task, is_conditional):
        self._profile_memory(task)

    def v2_playbook_on_stats(self, stats):
        self._profile_memory()

        with open(self.cgroup_max_file) as f:
            max_results = int(f.read().strip()) / 1024 / 1024

        self._display.banner("CGROUP MEMORY RECAP")
        self._display.display(f"Execution Maximum: {max_results:0.2f}MB\n\n")

        for task, memory in self.task_results:
            self._display.display(f"{task.get_name()} ({task._uuid}): {memory:0.2f}MB")
