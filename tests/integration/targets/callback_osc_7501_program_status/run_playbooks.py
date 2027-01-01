# Copyright (c) 2026, tadsache
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Run playbooks in a pseudo-terminal and check the reports they emit.

The callback is silent without a terminal, so the shared 'callback' target cannot be used.
"""

from __future__ import annotations

import base64
import os
import pty
import re
import select
import subprocess
import tempfile
import time

REPORT = re.compile(rb"\x1b\]7501;([^\x1b\x07]*)\x1b\\")
HEADER = "- name: P\n  hosts: all\n  gather_facts: false\n"
FINISHED = ("done", None, "Finished on 1 host")


def environment(**extra):
    return {
        **os.environ,
        "ANSIBLE_CALLBACKS_ENABLED": "community.general.osc_7501_program_status",
        "TERM": "xterm-256color",
        **extra,
    }


def command(tmp, playbook, hosts):
    inventory = os.path.join(tmp, "hosts")
    with open(inventory, "w") as f:
        f.writelines(f"{host} ansible_host=127.0.0.1 ansible_connection=local\n" for host in hosts)
    path = os.path.join(tmp, "test.yml")
    with open(path, "w") as f:
        f.write(HEADER + playbook)
    return ["ansible-playbook", "-i", inventory, path]


def parse(output):
    reports = []
    for body in REPORT.findall(output):
        pairs = dict(pair.split("=", 1) for pair in body.decode().split(":"))
        assert pairs["app"] == "ansible-playbook"
        reports.append((pairs["state"], pairs.get("kind"), base64.b64decode(pairs["msg"]).decode()))
    return reports


def run(playbook, hosts="a", answers=(), **env):
    """Return exit code and reports. Answers are (text to wait for, bytes to send) pairs."""
    with tempfile.TemporaryDirectory() as tmp:
        args = command(tmp, playbook, hosts)
        pid, fd = pty.fork()
        if pid == 0:
            os.execvpe(args[0], args, environment(**env))
        output, answers, deadline = b"", list(answers), time.time() + 120
        while True:
            if time.time() > deadline:
                os.kill(pid, 9)
                raise AssertionError(f"timed out: {output!r}")
            if select.select([fd], [], [], 0.2)[0]:
                try:
                    data = os.read(fd, 4096)
                except OSError:  # Linux reports the end of the output as an error
                    break
                if not data:
                    break
                output += data
            if answers and answers[0][0] in output:
                time.sleep(0.5)  # the prompt is shown shortly before input is read
                os.write(fd, answers.pop(0)[1])
        os.close(fd)
        return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), parse(output)


def test_success():
    rc, reports = run("  tasks: [{name: T, ansible.builtin.debug: {msg: hi}}]\n")
    assert rc == 0, rc
    assert reports == [("working", None, "test.yml"), ("working", None, "P"), ("working", None, "T"), FINISHED], reports


def test_failures():
    for tasks, expected in [
        ("[{name: T, ansible.builtin.fail: {}, when: inventory_hostname != 'c'}]", "T failed on 2 of 3 hosts"),
        (
            "[{name: T, ansible.builtin.fail: {}, when: inventory_hostname == 'a'},"
            " {name: U, ansible.builtin.fail: {}, when: inventory_hostname == 'b'}]",
            "Failed on 2 of 3 hosts",
        ),
        (
            "[{name: I, ansible.builtin.fail: {}, ignore_errors: true},"
            " {name: T, ansible.builtin.fail: {}, when: inventory_hostname == 'a'}]",
            "T failed on 1 of 3 hosts",
        ),
        # Ignored failures after the real one do not replace its name.
        (
            "[{block: [{name: T, ansible.builtin.fail: {}}],"
            " always: [{name: A, ansible.builtin.fail: {}, ignore_errors: true},"
            " {name: U, ansible.builtin.ping: {}, ignore_unreachable: true,"
            " vars: {ansible_connection: ssh, ansible_port: 1}}]}]",
            "T failed on 3 of 3 hosts",
        ),
        # Port 1 refuses connections, so the hosts are unreachable.
        (
            "[{name: T, ansible.builtin.ping: {}, vars: {ansible_connection: ssh, ansible_port: 1}}]",
            "T failed on 3 of 3 hosts",
        ),
    ]:
        rc, reports = run(f"  tasks: {tasks}\n", hosts="abc")
        assert rc != 0, tasks
        assert reports[-1] == ("error", None, expected), reports
    rc, reports = run("  tasks: [{name: T, ansible.builtin.fail: {}}]\n")
    assert rc != 0, rc
    assert reports[-1] == ("error", None, "T failed on 1 of 1 host"), reports


def test_handled_failures_are_done():
    for tasks in [
        "[{ansible.builtin.fail: {}, ignore_errors: true}]",
        "[{block: [{ansible.builtin.fail: {}}], rescue: [{ansible.builtin.debug: {msg: ok}}]}]",
    ]:
        rc, reports = run(f"  tasks: {tasks}\n")
        assert rc == 0, tasks
        assert reports[-1] == FINISHED, reports


def test_vars_prompt_and_pause():
    rc, reports = run(
        "  vars_prompt: [{name: who, prompt: Who, private: false}]\n"
        "  tasks:\n    - {name: Approve, ansible.builtin.pause: {prompt: Go}}\n"
        "    - {name: Timed, ansible.builtin.pause: {seconds: 1}}\n",
        answers=[(b"Who", b"bob\r"), (b"Go:", b"\r")],
    )
    assert rc == 0, rc
    assert reports == [
        ("working", None, "test.yml"),
        ("blocked", "question", "Who"),
        ("working", None, "P"),
        ("blocked", "question", "Approve"),
        ("working", None, "Approve"),
        ("working", None, "Timed"),
        FINISHED,
    ], reports


def test_skipped_pause_unblocks():
    rc, reports = run("  tasks: [{name: A, ansible.builtin.pause: {prompt: Go}, when: false}]\n")
    assert rc == 0, rc
    assert reports[-2:] == [("working", None, "A"), FINISHED], reports


def test_templated_pause_is_working():
    rc, reports = run(
        "  tasks: [{name: A, ansible.builtin.pause: {prompt: Go, seconds: '{{ undefined_var | default(omit) }}'}}]\n",
        answers=[(b"Go:", b"\r")],
    )
    assert rc == 0, rc
    assert reports[-2:] == [("working", None, "A"), FINISHED], reports


def test_interrupt_is_idle():
    interrupted = ("idle", None, "Interrupted")
    rc, reports = run(
        "  vars_prompt: [{name: who, prompt: Who, private: false}]\n  tasks: []\n", answers=[(b"Who", b"\x03")]
    )
    assert rc != 0, rc
    assert reports[-2:] == [("blocked", "question", "Who"), interrupted], reports
    # Wait for the report of task S itself, since the terminal discards unread output on Ctrl+C.
    report = b"msg=" + base64.b64encode(b"S")
    rc, reports = run("  tasks: [{name: S, ansible.builtin.raw: sleep 60}]\n", answers=[(report, b"\x03")])
    assert rc != 0, rc
    assert reports[-2:] == [("working", None, "S"), interrupted], reports


def test_fatal_error_is_an_error():
    # The free strategy does not support pause and aborts the run.
    rc, reports = run("  strategy: free\n  tasks: [{name: A, ansible.builtin.pause: {}}]\n")
    assert rc != 0, rc
    assert reports[-2:] == [("working", None, "P"), ("error", None, "Stopped before finishing")], reports


def test_reports_stay_out_of_the_log():
    with tempfile.TemporaryDirectory() as tmp:
        log = os.path.join(tmp, "log")
        rc, reports = run("  tasks: [{ansible.builtin.debug: {msg: hi}}]\n", ANSIBLE_LOG_PATH=log)
        with open(log) as f:
            content = f.read()
    assert reports[-1] == FINISHED, reports
    assert "PLAY RECAP" in content
    assert "]7501;" not in content


def test_dumb_terminal_is_silent():
    assert run("  tasks: [{ansible.builtin.debug: {msg: hi}}]\n", TERM="dumb") == (0, [])


def test_piped_output_is_silent():
    with tempfile.TemporaryDirectory() as tmp:
        args = command(tmp, "  tasks: [{ansible.builtin.debug: {msg: hi}}]\n", "a")
        result = subprocess.run(args, env=environment(), capture_output=True, check=True)
    assert b"PLAY RECAP" in result.stdout
    assert b"]7501;" not in result.stdout + result.stderr


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            print(name, flush=True)
            test()
