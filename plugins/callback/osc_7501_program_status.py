# Copyright (c) 2026, tadsache
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
author: "tadsache (@tadsache)"
name: osc_7501_program_status
type: notification
version_added: 14.2.0
short_description: Report playbook status to the terminal
description:
  - Reports whether a playbook is running, waiting for input, finished, or failed to the terminal,
    using the Program Status Protocol (OSC 7501).
  - Terminals that support the protocol can show this for example in a tab header.
    Other terminals ignore it. So does tmux (tested with 3.5a and 3.6a), so no status is shown inside it,
    even if the terminal it runs in supports the protocol.
  - Nothing is written if standard output is not a terminal.
  - A playbook interrupted with Ctrl+C is reported as idle. One that stops early because of a fatal error is reported
    as failed.
  - Failed hosts still count as failed after C(clear_host_errors) of M(ansible.builtin.meta), so the playbook is reported
    as failed.
  - Prompts shown before callbacks are loaded, such as the ones for C(--ask-become-pass) and vault passwords,
    are not reported. The same is true for the prompts of C(--step) and of the task debugger.
  - A M(ansible.builtin.pause) task that sets O(ansible.builtin.pause#module:seconds) or
    O(ansible.builtin.pause#module:minutes) is reported as running, even if a template in that option omits the value
    and the task waits for input. If one of these options is only set through C(module_defaults), the task is reported
    as waiting for input, even though it continues by itself.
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
  callbacks_enabled = community.general.osc_7501_program_status

---
# Enable callback with environment variables:
environment_variable: |-
  ANSIBLE_CALLBACKS_ENABLED=community.general.osc_7501_program_status
"""

import atexit
import base64
import os
import signal
import sys
import typing as t
import unicodedata

from ansible.plugins.callback import CallbackBase

from ansible_collections.community.general.plugins.module_utils._secrets import mask_secrets

if t.TYPE_CHECKING:  # pragma: no cover
    from types import FrameType

    from ansible.executor.stats import AggregateStats
    from ansible.executor.task_result import CallbackTaskResult
    from ansible.playbook import Playbook
    from ansible.playbook.play import Play
    from ansible.playbook.task import Task

APP = "ansible-playbook"
# Limit of the protocol for the UTF-8 encoded message, before base64.
MAX_MESSAGE_BYTES = 2048
PAUSE_ACTIONS = frozenset(("pause", "ansible.builtin.pause", "ansible.legacy.pause"))

OSC = "\033]"  # Operating System Command, starts the sequence
ST = "\033\\"  # String Terminator, ends the sequence
ELLIPSIS = "\u2026"
CONTROL_CHARACTER = "Cc"  # Unicode category


def encode_message(message: str) -> str:
    # Mask before encoding: Display cannot recognize secrets in base64.
    message = mask_secrets(str(message))
    # Terminals must discard a report whose message contains control characters.
    message = "".join(" " if unicodedata.category(c) == CONTROL_CHARACTER else c for c in message)
    encoded = " ".join(message.split()).encode("utf-8", "replace")
    if len(encoded) > MAX_MESSAGE_BYTES:
        ellipsis = ELLIPSIS.encode("utf-8")
        # Decoding with "ignore" drops a character that was cut in the middle.
        shortened = encoded[: MAX_MESSAGE_BYTES - len(ellipsis)].decode("utf-8", "ignore")
        encoded = shortened.encode("utf-8") + ellipsis
    return base64.b64encode(encoded).decode("ascii")


def format_report(state: str, message: str, kind: str | None = None) -> str:
    pairs = [f"state={state}"]
    if kind:
        pairs.append(f"kind={kind}")
    pairs.append(f"app={APP}")
    pairs.append(f"msg={encode_message(message)}")
    return f"{OSC}7501;{':'.join(pairs)}{ST}"


def waits_for_user(task: Task) -> bool:
    """Whether the task is a pause without a time limit."""
    return task.action in PAUSE_ACTIONS and task.args.get("seconds") is None and task.args.get("minutes") is None


class CallbackModule(CallbackBase):
    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "notification"
    CALLBACK_NAME = "community.general.osc_7501_program_status"
    CALLBACK_NEEDS_ENABLED = True

    def __init__(self, *args: t.Any, **kwargs: t.Any) -> None:
        super().__init__(*args, **kwargs)
        self._waiting_task: str | None = None
        self._failed_tasks: dict[str, str] = {}  # host name -> task name
        self._interrupted = False
        if not sys.stdout.isatty() or os.environ.get("TERM") == "dumb":
            self.disabled = True
            return
        previous_handler = signal.getsignal(signal.SIGINT)
        if callable(previous_handler):

            def note_interrupt(signum: int, frame: FrameType | None) -> None:
                self._interrupted = True
                previous_handler(signum, frame)

            signal.signal(signal.SIGINT, note_interrupt)

    def _report(self, state: str, message: str, kind: str | None = None) -> None:
        # screen_only keeps the sequence out of ANSIBLE_LOG_PATH.
        self._display.display(format_report(state, message, kind), screen_only=True, newline=False)
        # Without a newline the report would otherwise stay in the buffer.
        sys.stdout.flush()

    def _task_finished(self, result: CallbackTaskResult) -> None:
        if self._waiting_task is not None and result.task._uuid == self._waiting_task:
            self._waiting_task = None
            self._report("working", result.task.get_name())

    def _stopped_early(self) -> None:
        if self._interrupted:
            # The protocol asks for idle, not error, when the user interrupts a program.
            self._report("idle", "Interrupted")
        else:
            self._report("error", "Stopped before finishing")

    def v2_playbook_on_start(self, playbook: Playbook) -> None:
        # Interrupts and fatal errors end the process without calling v2_playbook_on_stats.
        atexit.register(self._stopped_early)
        self._report("working", os.path.basename(playbook._file_name))

    def v2_playbook_on_vars_prompt(
        self, varname: str, private: bool = True, prompt: str | None = None, *args: t.Any, **kwargs: t.Any
    ) -> None:
        if sys.stdin.isatty():
            self._report("blocked", prompt or varname, kind="question")

    def v2_playbook_on_play_start(self, play: Play) -> None:
        self._report("working", play.get_name())

    def v2_playbook_on_task_start(self, task: Task, is_conditional: bool) -> None:
        # Without a terminal on stdin, pause does not wait.
        if waits_for_user(task) and sys.stdin.isatty():
            self._waiting_task = task._uuid
            self._report("blocked", task.get_name(), kind="question")
        else:
            self._waiting_task = None
            self._report("working", task.get_name())

    def v2_playbook_on_handler_task_start(self, task: Task) -> None:
        self.v2_playbook_on_task_start(task, False)

    def v2_runner_on_ok(self, result: CallbackTaskResult) -> None:
        self._task_finished(result)

    def v2_runner_on_skipped(self, result: CallbackTaskResult) -> None:
        self._task_finished(result)

    def v2_runner_on_failed(self, result: CallbackTaskResult, ignore_errors: bool = False) -> None:
        if not ignore_errors:
            self._failed_tasks[result.host.get_name()] = result.task.get_name()
        self._task_finished(result)

    def v2_runner_on_unreachable(self, result: CallbackTaskResult) -> None:
        self.v2_runner_on_failed(result, ignore_errors=result.task.ignore_unreachable)

    def v2_playbook_on_stats(self, stats: AggregateStats) -> None:
        atexit.unregister(self._stopped_early)
        total = len(stats.processed)
        noun = "host" if total == 1 else "hosts"
        # Stats do not count ignored and rescued failures.
        failed = [host for host in stats.processed if stats.failures.get(host) or stats.dark.get(host)]
        if not failed:
            self._report("done", f"Finished on {total} {noun}")
            return
        tasks = {self._failed_tasks.get(host) for host in failed}
        subject = f"{tasks.pop()} failed" if len(tasks) == 1 else "Failed"
        self._report("error", f"{subject} on {len(failed)} of {total} {noun}")
