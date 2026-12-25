# Copyright (c) 2018, Ivan Aragones Muniesa <ivan.aragones.muniesa@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later
"""
Counter enabled Ansible callback plugin (See DOCUMENTATION for more information)
"""

from __future__ import annotations

DOCUMENTATION = r"""
author: Unknown (!UNKNOWN)
name: counter_enabled
type: stdout
short_description: Adds counters to the output items (tasks and hosts/task)
description:
  - Use this callback when you need a kind of progress bar on a large environments.
  - You can see how many tasks has the playbook to run, and which one is actually running.
  - Tasks from M(ansible.builtin.include_tasks) are added to the total when the file is included. Tasks that cannot
    be known in advance, such as tasks from M(ansible.builtin.include_role) or from C(rescue) sections, are added
    to the total when they start.
  - You can see how many hosts may run a task, and which of them is actually running.
extends_documentation_fragment:
  - ansible.builtin.default_callback
requirements:
  - set as stdout callback in C(ansible.cfg) (C(stdout_callback = counter_enabled))
"""

import typing as t

from ansible import constants as C
from ansible.module_utils.parsing.convert_bool import boolean
from ansible.playbook.block import Block
from ansible.playbook.handler import Handler
from ansible.playbook.helpers import load_list_of_blocks
from ansible.playbook.task import Task
from ansible.playbook.task_include import TaskInclude
from ansible.plugins.callback import CallbackBase
from ansible.utils.color import colorize, hostcolor

if t.TYPE_CHECKING:  # pragma: no cover
    from ansible.playbook.included_file import IncludedFile


class CallbackModule(CallbackBase):
    """
    This is the default callback interface, which simply prints messages
    to stdout when new callback events are received.
    """

    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "stdout"
    CALLBACK_NAME = "community.general.counter_enabled"

    _task_counter = 1
    _task_total = 0
    _host_counter = 1
    _host_total = 0
    _current_batch_total = 0
    _previous_batch_total = 0

    def __init__(self):
        super().__init__()

        self._playbook = ""
        self._play = ""

    def _all_vars(self, host=None, task=None):
        # host and task need to be specified in case 'magic variables' (host vars, group vars, etc)
        # need to be loaded as well
        return self._play.get_variable_manager().get_vars(play=self._play, host=host, task=task)

    def _count_tasks(self, tasks: list[Task | Block]) -> int:
        count = 0
        for task in tasks:
            if isinstance(task, Block):
                # rescue tasks only run when something fails, the total grows when they start
                count += self._count_tasks(task.block) + self._count_tasks(task.always)
            elif not task.implicit:
                count += 1
        return count

    def _count_blocks(self, blocks: list[Block], all_vars: dict[str, t.Any]) -> int:
        return sum(self._count_tasks([block.filter_tagged_tasks(all_vars)]) for block in blocks)

    def _facts_gathered(self, host_name: str) -> bool:
        variable_manager = self._play.get_variable_manager()
        if hasattr(variable_manager, "_facts_gathered_for_host"):
            return variable_manager._facts_gathered_for_host(host_name)
        # ansible-core 2.18 and older
        return variable_manager._fact_cache.get(host_name, {}).get("_ansible_facts_gathered", False)

    def _count_setup_tasks(self, all_vars: dict[str, t.Any]) -> int:
        play = self._play
        gathering = C.DEFAULT_GATHERING  # type: ignore[attr-defined]
        implied = play.gather_facts is None or boolean(play.gather_facts, strict=False)
        if gathering == "explicit":
            gather = boolean(play.gather_facts, strict=False)
        elif gathering == "smart":
            # the inventory is restricted to the current batch, ansible_play_batch is not set yet
            hosts = play.get_variable_manager()._inventory.get_hosts(play.hosts)
            gather = implied and not all(self._facts_gathered(host.name) for host in hosts)
        else:
            gather = implied
        validate = bool(getattr(play, "validate_argspec", None))
        if not (gather or validate):
            return 0

        # same tags as the setup tasks added by the play iterator
        setup_block = Block(play=play)
        setup_task = Task(block=setup_block)
        setup_task.action = "gather_facts"
        if not play.tags:
            setup_task.tags = ["always"]
        setup_task.set_loader(play._loader)
        setup_block.block = [setup_task]
        if not setup_block.filter_tagged_tasks(all_vars).has_tasks():
            return 0
        return int(gather) + int(validate)

    def v2_playbook_on_start(self, playbook):
        self._playbook = playbook

    def v2_playbook_on_play_start(self, play):
        name = play.get_name().strip()
        if not name:
            msg = "play"
        else:
            msg = f"PLAY [{name}]"

        self._play = play

        self._display.banner(msg)
        self._play = play

        self._previous_batch_total = self._current_batch_total
        self._current_batch_total = self._previous_batch_total + len(self._all_vars()["vars"]["ansible_play_batch"])
        self._host_total = len(self._all_vars()["vars"]["ansible_play_hosts_all"])
        all_vars = self._all_vars()
        self._task_total = self._count_setup_tasks(all_vars) + self._count_blocks(self._play.compile(), all_vars)
        self._task_counter = 1

    def v2_playbook_on_include(self, included_file: IncludedFile) -> None:
        # tasks from include_role and from handlers are counted when they start
        if included_file._is_role or isinstance(included_file._task, Handler):
            return

        loader = self._play._loader
        data = loader.load_from_file(included_file._filename)
        if not data:
            return

        task_include = included_file._task.copy(exclude_parent=True)
        task_include._parent = included_file._task._parent
        task_include.vars = task_include.vars | included_file._vars
        blocks = load_list_of_blocks(
            data,
            play=self._play,
            parent_block=task_include.build_parent_block(),
            role=included_file._task._role,
            loader=loader,
            variable_manager=self._play.get_variable_manager(),
        )
        self._task_total += self._count_blocks(blocks, self._all_vars(task=task_include))

    def v2_playbook_on_stats(self, stats):
        self._display.banner("PLAY RECAP")

        hosts = sorted(stats.processed.keys())
        for host in hosts:
            stat = stats.summarize(host)

            self._display.display(
                f"{hostcolor(host, stat)} : {colorize('ok', stat['ok'], C.COLOR_OK)} {colorize('changed', stat['changed'], C.COLOR_CHANGED)} "
                f"{colorize('unreachable', stat['unreachable'], C.COLOR_UNREACHABLE)} {colorize('failed', stat['failures'], C.COLOR_ERROR)} "
                f"{colorize('rescued', stat['rescued'], C.COLOR_OK)} {colorize('ignored', stat['ignored'], C.COLOR_WARN)}",
                screen_only=True,
            )

            self._display.display(
                f"{hostcolor(host, stat, False)} : {colorize('ok', stat['ok'], None)} {colorize('changed', stat['changed'], None)} "
                f"{colorize('unreachable', stat['unreachable'], None)} {colorize('failed', stat['failures'], None)} "
                f"{colorize('rescued', stat['rescued'], None)} {colorize('ignored', stat['ignored'], None)}",
                log_only=True,
            )

        self._display.display("", screen_only=True)

        # print custom stats
        if self._plugin_options.get("show_custom_stats", C.SHOW_CUSTOM_STATS) and stats.custom:
            # fallback on constants for inherited plugins missing docs
            self._display.banner("CUSTOM STATS: ")
            # per host
            # TODO: come up with 'pretty format'
            for k in sorted(stats.custom.keys()):
                if k == "_run":
                    continue
                _custom_stats = self._dump_results(stats.custom[k], indent=1).replace("\n", "")
                self._display.display(f"\t{k}: {_custom_stats}")

            # print per run custom stats
            if "_run" in stats.custom:
                self._display.display("", screen_only=True)
                _custom_stats_run = self._dump_results(stats.custom["_run"], indent=1).replace("\n", "")
                self._display.display(f"\tRUN: {_custom_stats_run}")
            self._display.display("", screen_only=True)

    def v2_playbook_on_task_start(self, task, is_conditional):
        args = ""
        # args can be specified as no_log in several places: in the task or in
        # the argument spec.  We can check whether the task is no_log but the
        # argument spec can't be because that is only run on the target
        # machine and we haven't run it there yet at this time.
        #
        # So we give people a config option to affect display of the args so
        # that they can secure this if they feel that their stdout is insecure
        # (shoulder surfing, logging stdout straight to a file, etc).
        if not task.no_log and C.DISPLAY_ARGS_TO_STDOUT:
            args = ", ".join(f"{k}={v}" for k, v in task.args.items())
            args = f" {args}"
        if self._task_counter > self._task_total:
            self._task_total = self._task_counter
        self._display.banner(f"TASK {self._task_counter}/{self._task_total} [{task.get_name().strip()}{args}]")
        if self._display.verbosity >= 2:
            path = task.get_path()
            if path:
                self._display.display(f"task path: {path}", color=C.COLOR_DEBUG)
        self._host_counter = self._previous_batch_total
        self._task_counter += 1

    def _host_label(self, result):
        host_name = result._host.get_name()
        delegate_to = result._task.delegate_to
        if delegate_to and delegate_to != host_name:
            delegated_vars = result._result.get("_ansible_delegated_vars", {})
            ahost = delegated_vars.get("ansible_host", delegate_to)
            label = f"{host_name} -> {delegate_to}"
            if ahost != delegate_to:
                label += f"({ahost})"
            return f"[{label}]"
        return f"[{host_name}]"

    def _display_result_ok(self, result, counter_str="", item_suffix=""):
        if isinstance(result._task, TaskInclude):
            return
        elif result._result.get("changed", False):
            msg = f"changed: {counter_str}{self._host_label(result)}{item_suffix}"
            color = C.COLOR_CHANGED
        else:
            if not self._plugin_options.get("display_ok_hosts", True):
                return
            msg = f"ok: {counter_str}{self._host_label(result)}{item_suffix}"
            color = C.COLOR_OK

        self._handle_warnings(result._result)
        self._clean_results(result._result, result._task.action)
        if self._run_is_verbose(result):
            msg += f" => {self._dump_results(result._result)}"
        self._display.display(msg, color=color)

    def v2_runner_on_ok(self, result):
        self._host_counter += 1

        if self._play.strategy == "free" and self._last_task_banner != result._task._uuid:
            self._print_task_banner(result._task)

        if result._task.loop and "results" in result._result:
            self._process_items(result)
        else:
            self._display_result_ok(result, f"{self._host_counter}/{self._host_total} ")

    def v2_runner_item_on_ok(self, result):
        self._display_result_ok(result, item_suffix=f" => (item={self._get_item_label(result._result)})")

    def _display_result_failed(self, result, counter_str="", item_suffix=""):
        self._clean_results(result._result, result._task.action)
        self._handle_warnings(result._result)
        prefix = "failed" if item_suffix else "fatal"
        msg = f"{prefix}: {counter_str}{self._host_label(result)}{item_suffix}"
        self._display.display(f"{msg} => {self._dump_results(result._result)}", color=C.COLOR_ERROR)

    def v2_runner_item_on_failed(self, result):
        self._display_result_failed(result, item_suffix=f" (item={self._get_item_label(result._result)})")

    def _display_result_skipped(self, result, counter_str="", item_suffix=""):
        self._clean_results(result._result, result._task.action)
        msg = f"skipping: {counter_str}[{result._host.get_name()}]{item_suffix}"
        if self._run_is_verbose(result):
            msg += f" => {self._dump_results(result._result)}"
        self._display.display(msg, color=C.COLOR_SKIP)

    def v2_runner_item_on_skipped(self, result):
        if self._plugin_options.get("show_skipped_hosts", C.DISPLAY_SKIPPED_HOSTS):
            self._display_result_skipped(result, item_suffix=f" => (item={self._get_item_label(result._result)})")

    def v2_runner_on_failed(self, result, ignore_errors=False):
        self._host_counter += 1

        if self._play.strategy == "free" and self._last_task_banner != result._task._uuid:
            self._print_task_banner(result._task)

        self._handle_exception(result._result)

        if result._task.loop and "results" in result._result:
            self._process_items(result)
        else:
            self._display_result_failed(result, f"{self._host_counter}/{self._host_total} ", ": FAILED!")

        if ignore_errors:
            self._display.display("...ignoring", color=C.COLOR_SKIP)

    def v2_runner_on_skipped(self, result):
        self._host_counter += 1

        if self._plugin_options.get("show_skipped_hosts", C.DISPLAY_SKIPPED_HOSTS):
            if self._play.strategy == "free" and self._last_task_banner != result._task._uuid:
                self._print_task_banner(result._task)

            if result._task.loop and "results" in result._result:
                self._process_items(result)
            else:
                self._display_result_skipped(result, f"{self._host_counter}/{self._host_total} ")

    def v2_runner_on_unreachable(self, result):
        self._host_counter += 1

        if self._play.strategy == "free" and self._last_task_banner != result._task._uuid:
            self._print_task_banner(result._task)

        self._display.display(
            f"fatal: {self._host_counter}/{self._host_total} {self._host_label(result)}: UNREACHABLE! => {self._dump_results(result._result)}",
            color=C.COLOR_UNREACHABLE,
        )
