# Copyright (c) 2026, tadsache
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
author: "tadsache (@tadsache)"
name: program_status
type: notification
version_added: 14.2.0
short_description: Report playbook status to the terminal
description:
  - Reports whether a playbook is running, waiting for input, finished, or failed to the terminal,
    using the Program Status Protocol (OSC 7501).
  - Terminals that support the protocol can show this for example in a tab header.
    Other terminals ignore it.
  - Nothing is written if standard output is not a terminal.
  - Prompts shown before callbacks are loaded, such as the ones for C(--ask-become-pass) and vault passwords,
    are not reported. The same is true for the prompts of C(--step) and of the task debugger.
  - A M(ansible.builtin.pause) task that sets O(ansible.builtin.pause#module:seconds) or
    O(ansible.builtin.pause#module:minutes) is reported as running, even if a template in that option omits the value
    and the task waits for input.
requirements:
  - enable in configuration
seealso:
  - name: Program Status Protocol
    description: Specification of OSC 7501.
    link: https://www.superlogical.com/rex/docs/build/program-status
"""

EXAMPLES = r"""
---
# Enable callback in ansible.cfg:
ansible_config: |-
  [defaults]
  callbacks_enabled = community.general.program_status

---
# Enable callback with environment variables:
environment_variable: |-
  ANSIBLE_CALLBACKS_ENABLED=community.general.program_status
"""

import atexit
import base64
import os
import sys
import unicodedata

from ansible.plugins.callback import CallbackBase

from ansible_collections.community.general.plugins.module_utils._secrets import mask_secrets

APP = "ansible-playbook"
# The protocol allows 2048 bytes; this is at most 800 bytes of UTF-8.
MAX_MESSAGE_CHARS = 200
PAUSE_ACTIONS = frozenset(("pause", "ansible.builtin.pause", "ansible.legacy.pause"))


def encode_message(message):
    # Mask before encoding: Display cannot recognize secrets in base64.
    message = mask_secrets(str(message))
    # Terminals must discard a report whose message contains control characters.
    message = "".join(" " if unicodedata.category(c) == "Cc" else c for c in message)
    message = " ".join(message.split())
    if len(message) > MAX_MESSAGE_CHARS:
        message = message[: MAX_MESSAGE_CHARS - 1] + "\u2026"
    return base64.b64encode(message.encode("utf-8", "replace")).decode("ascii")


def format_report(state, message, kind=None):
    pairs = [f"state={state}"]
    if kind:
        pairs.append(f"kind={kind}")
    pairs.append(f"app={APP}")
    pairs.append(f"msg={encode_message(message)}")
    return f"\033]7501;{':'.join(pairs)}\033\\"


def waits_for_user(task):
    """Whether the task is a pause without a time limit."""
    return task.action in PAUSE_ACTIONS and task.args.get("seconds") is None and task.args.get("minutes") is None


class CallbackModule(CallbackBase):
    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "notification"
    CALLBACK_NAME = "community.general.program_status"
    CALLBACK_NEEDS_ENABLED = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._waiting_task = None
        self._failed_tasks = {}  # host name -> task name
        if not sys.stdout.isatty() or os.environ.get("TERM") == "dumb":
            self.disabled = True

    def _report(self, state, message, kind=None):
        # screen_only keeps the sequence out of ANSIBLE_LOG_PATH.
        self._display.display(format_report(state, message, kind), screen_only=True, newline=False)
        # Without a newline the report would otherwise stay in the buffer.
        sys.stdout.flush()

    def _task_finished(self, result):
        if self._waiting_task is not None and result.task._uuid == self._waiting_task:
            self._waiting_task = None
            self._report("working", result.task.get_name())

    def _stopped_early(self):
        self._report("error", "Stopped before finishing")

    def v2_playbook_on_start(self, playbook):
        # Interrupts and fatal errors end the process without calling v2_playbook_on_stats.
        atexit.register(self._stopped_early)
        self._report("working", os.path.basename(playbook._file_name))

    def v2_playbook_on_vars_prompt(self, varname, private=True, prompt=None, *args, **kwargs):
        if sys.stdin.isatty():
            self._report("blocked", prompt or varname, kind="question")

    def v2_playbook_on_play_start(self, play):
        self._report("working", play.get_name())

    def v2_playbook_on_task_start(self, task, is_conditional):
        # Without a terminal on stdin, pause does not wait.
        if waits_for_user(task) and sys.stdin.isatty():
            self._waiting_task = task._uuid
            self._report("blocked", task.get_name(), kind="question")
        else:
            self._waiting_task = None
            self._report("working", task.get_name())

    def v2_playbook_on_handler_task_start(self, task):
        self.v2_playbook_on_task_start(task, False)

    def v2_runner_on_ok(self, result):
        self._task_finished(result)

    def v2_runner_on_skipped(self, result):
        self._task_finished(result)

    def v2_runner_on_failed(self, result, ignore_errors=False):
        if not ignore_errors:
            self._failed_tasks[result.host.get_name()] = result.task.get_name()
        self._task_finished(result)

    def v2_runner_on_unreachable(self, result):
        self.v2_runner_on_failed(result, ignore_errors=result.task.ignore_unreachable)

    def v2_playbook_on_stats(self, stats):
        atexit.unregister(self._stopped_early)
        total = len(stats.processed)
        # Stats do not count ignored and rescued failures.
        failed = [host for host in stats.processed if stats.failures.get(host) or stats.dark.get(host)]
        if not failed:
            self._report("done", f"Finished on {total} hosts")
            return
        tasks = {self._failed_tasks.get(host) for host in failed}
        subject = f"{tasks.pop()} failed" if len(tasks) == 1 else "Failed"
        self._report("error", f"{subject} on {len(failed)} of {total} hosts")
