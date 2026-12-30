#!/usr/bin/python

# Copyright (c) 2016, Shinichi TAMURA (@tmshn)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: timezone
short_description: Configure timezone setting
description:
  - This module configures the timezone setting, both of the system clock and of the hardware clock. If you want to set up
    the NTP, use M(ansible.builtin.service) module.
  - It is recommended to restart C(crond) after changing the timezone, otherwise the jobs may run at the wrong time.
  - Several different tools are used depending on the OS/Distribution involved. For Linux it can use C(timedatectl) or edit
    C(/etc/sysconfig/clock) or C(/etc/timezone) and C(hwclock). On SmartOS, C(sm-set-timezone), for macOS, C(systemsetup),
    for BSD, C(/etc/localtime) is modified. On AIX, C(chtz) is used. When using C(timedatectl), C(/etc/timezone) is also
    updated if it exists.
  - Make sure that the zoneinfo files are installed with the appropriate OS package, like C(tzdata) (usually always installed,
    when not using a minimal installation like Alpine Linux).
  - Windows and HPUX are not supported, please let us know if you find any other OS/distro in which this fails.
extends_documentation_fragment:
  - community.general._attributes
attributes:
  check_mode:
    support: full
  diff_mode:
    support: full
options:
  name:
    description:
      - Name of the timezone for the system clock.
      - Default is to keep current setting.
      - B(At least one) of O(name) and O(hwclock) are required.
      - On Debian and Ubuntu without C(timedatectl), C(dpkg-reconfigure) may replace the timezone name with an equivalent
        one, for example V(UTC) with V(Etc/UTC). Timezones with identical zoneinfo files are considered the same there,
        so changing between them reports no change.
    type: str
  hwclock:
    description:
      - Whether the hardware clock is in UTC or in local timezone.
      - Default is to keep current setting.
      - Note that this option is recommended not to change and may fail to configure, especially on virtual environments such
        as AWS.
      - B(At least one) of O(name) and O(hwclock) are required.
      - I(Only used on Linux).
    type: str
    aliases: [rtc]
    choices: [local, UTC]
notes:
  - On Ubuntu 24.04 and Debian 13 (Trixie), the C(util-linux-extra) package is required to provide the C(hwclock) command.
  - On SmartOS the C(sm-set-timezone) utility (part of the smtools package) is required to set the zone timezone.
  - On AIX only Olson/tz database timezones are usable (POSIX is not supported). An OS reboot is also required on AIX for
    the new timezone setting to take effect. Note that AIX 6.1+ is needed (OS level 61 or newer).
author:
  - Shinichi TAMURA (@tmshn)
  - Jasper Lievisse Adriaanse (@jasperla)
  - Indrajit Raychaudhuri (@indrajitr)
"""

EXAMPLES = r"""
- name: Set timezone to Asia/Tokyo
  become: true
  community.general.timezone:
    name: Asia/Tokyo

- name: Set timezone and hardware clock to UTC
  community.general.timezone:
    name: UTC
    hwclock: UTC
"""

import errno
import filecmp
import os
import platform
import random
import re
import string
import tempfile

from ansible.module_utils.basic import AnsibleModule, get_distribution


class Timezone:
    """This is a generic Timezone manipulation class that is subclassed based on platform.

    A subclass may wish to override the following action methods:
        - get(key, phase)   ... get the value from the system at `phase`
        - set(key, value)   ... set the value to the current system
    """

    def __new__(cls, module):
        """Return the platform-specific subclass.

        It does not use load_platform_subclass() because it needs to judge based
        on whether the `timedatectl` command exists and is available.

        Args:
            module: The AnsibleModule.
        """
        if platform.system() == "Linux":
            timedatectl = module.get_bin_path("timedatectl")
            if timedatectl is not None:
                rc, stdout, stderr = module.run_command(timedatectl)
                if rc == 0:
                    return super(Timezone, SystemdTimezone).__new__(SystemdTimezone)
                else:
                    module.debug(f"timedatectl command was found but not usable: {stderr}. using other method.")
                    return super(Timezone, NosystemdTimezone).__new__(NosystemdTimezone)
            else:
                return super(Timezone, NosystemdTimezone).__new__(NosystemdTimezone)
        elif re.match("^joyent_.*Z", platform.version()):
            # platform.system() returns SunOS, which is too broad. So look at the
            # platform version instead. However we have to ensure that we're not
            # running in the global zone where changing the timezone has no effect.
            zonename_cmd = module.get_bin_path("zonename")
            if zonename_cmd is not None:
                (rc, stdout, dummy) = module.run_command(zonename_cmd)
                if rc == 0 and stdout.strip() == "global":
                    module.fail_json(msg="Adjusting timezone is not supported in Global Zone")

            return super(Timezone, SmartOSTimezone).__new__(SmartOSTimezone)
        elif platform.system() == "Darwin":
            return super(Timezone, DarwinTimezone).__new__(DarwinTimezone)
        elif re.match("^(Free|Net|Open)BSD", platform.platform()):
            return super(Timezone, BSDTimezone).__new__(BSDTimezone)
        elif platform.system() == "AIX":
            AIXoslevel = int(platform.version() + platform.release())
            if AIXoslevel >= 61:
                return super(Timezone, AIXTimezone).__new__(AIXTimezone)
            else:
                module.fail_json(msg=f"AIX os level must be >= 61 for timezone module (Target: {AIXoslevel}).")
        else:
            # Not supported yet
            return super(Timezone, Timezone).__new__(Timezone)

    def __init__(self, module):
        """Initialize of the class.

        Args:
            module: The AnsibleModule.
        """
        super().__init__()
        self.msg = []
        # `self.value` holds the values for each params on each phases.
        # Initially there's only info of "planned" phase, but the
        # `self.check()` function will fill out it.
        self.value = dict()
        for key in module.argument_spec:
            value = module.params[key]
            if value is not None:
                self.value[key] = dict(planned=value)
        self.module = module

    def abort(self, msg):
        """Abort the process with error message.

        This is just the wrapper of module.fail_json().

        Args:
            msg: The error message.
        """
        error_msg = ["Error message:", msg]
        if len(self.msg) > 0:
            error_msg.append("Other message(s):")
            error_msg.extend(self.msg)
        self.module.fail_json(msg="\n".join(error_msg))

    def execute(self, *commands, **kwargs):
        """Execute the shell command.

        This is just the wrapper of module.run_command().

        Args:
            *commands: The command to execute.
            **kwargs:  Only 'log' key is checked.
                If kwargs['log'] is true, record the command to self.msg.

        Returns:
            stdout: Standard output of the command.
        """
        (rc, stdout, stderr) = self.module.run_command(list(commands), check_rc=True)
        if kwargs.get("log", False):
            self.msg.append(f"executed `{' '.join(commands)}`")
        return stdout

    def diff(self, phase1="before", phase2="after"):
        """Calculate the difference between given 2 phases.

        Args:
            phase1, phase2: The names of phase to compare.

        Returns:
            diff: The difference of value between phase1 and phase2.
                This is in the format which can be used with the
                `--diff` option of ansible-playbook.
        """
        diff = {phase1: {}, phase2: {}}
        for key, value in self.value.items():
            diff[phase1][key] = value[phase1]
            diff[phase2][key] = value[phase2]
        return diff

    def check(self, phase):
        """Check the state in given phase and set it to `self.value`.

        Args:
            phase: The name of the phase to check.

        Returns:
            NO RETURN VALUE
        """
        if phase == "planned":
            return
        for key, value in self.value.items():
            value[phase] = self.get(key, phase)

    def change(self):
        """Make the changes effect based on `self.value`."""
        for key, value in self.value.items():
            if value["before"] != value["planned"]:
                self.set(key, value["planned"])

    # ===========================================
    # Platform specific methods (must be replaced by subclass).

    def get(self, key, phase):
        """Get the value for the key at the given phase.

        Called from self.check().

        Args:
            key:   The key to get the value
            phase: The phase to get the value

        Return:
            value: The value for the key at the given phase.
        """
        self.abort("get(key, phase) is not implemented on target platform")

    def set(self, key, value):
        """Set the value for the key (of course, for the phase 'after').

        Called from self.change().

        Args:
            key: Key to set the value
            value: Value to set
        """
        self.abort("set(key, value) is not implemented on target platform")

    def _verify_timezone(self):
        tz = self.value["name"]["planned"]
        tzfile = f"/usr/share/zoneinfo/{tz}"
        if not os.path.isfile(tzfile):
            self.abort(f'given timezone "{tz}" is not available')
        return tzfile


class SystemdTimezone(Timezone):
    """This is a Timezone manipulation class for systemd-powered Linux.

    It uses the `timedatectl` command to check/set all arguments.
    """

    regexps = dict(
        hwclock=re.compile(r"^\s*RTC in local TZ\s*:\s*([^\s]+)", re.MULTILINE),
        name=re.compile(r"^\s*Time ?zone\s*:\s*([^\s]+)", re.MULTILINE),
    )

    subcmds = dict(hwclock="set-local-rtc", name="set-timezone")

    # Some distributions (e.g. Debian) still keep this file, but timedatectl does not update it
    timezone_file = "/etc/timezone"

    def __init__(self, module):
        super().__init__(module)
        self.timedatectl = module.get_bin_path("timedatectl", required=True)
        self.status = dict()
        # Validate given timezone
        if "name" in self.value:
            self._verify_timezone()

    def _get_status(self, phase):
        if phase not in self.status:
            self.status[phase] = self.execute(self.timedatectl, "status")
        return self.status[phase]

    def read_timezone_file(self):
        if not os.path.isfile(self.timezone_file):
            return None
        try:
            with open(self.timezone_file) as file:
                return file.readline().strip()
        except OSError:
            self.abort(f'could not read "{self.timezone_file}"')

    def write_timezone_file(self, value):
        if not os.path.isfile(self.timezone_file):
            return
        try:
            fd, tmpfile = tempfile.mkstemp(dir=self.module.tmpdir)
            with os.fdopen(fd, "w") as file:
                file.write(f"{value}\n")
        except OSError:
            self.abort(f'could not write temporary file for "{self.timezone_file}"')
        self.module.atomic_move(tmpfile, self.timezone_file)
        self.msg.append(f"updated {self.timezone_file}")

    def get(self, key, phase):
        status = self._get_status(phase)
        value = self.regexps[key].search(status).group(1)
        if key == "hwclock":
            # For key='hwclock'; convert yes/no -> local/UTC
            if self.module.boolean(value):
                value = "local"
            else:
                value = "UTC"
        elif key == "name" and value == self.value["name"]["planned"]:
            file_value = self.read_timezone_file()
            if file_value is not None and file_value != value:
                value = file_value or "n/a"
        return value

    def set(self, key, value):
        # For key='hwclock'; convert UTC/local -> yes/no
        if key == "hwclock":
            if value == "local":
                value = "yes"
            else:
                value = "no"
        self.execute(self.timedatectl, self.subcmds[key], value, log=True)
        if key == "name":
            self.write_timezone_file(value)


class NosystemdTimezone(Timezone):
    """This is a Timezone manipulation class for non systemd-powered Linux.

    For timezone setting, it edits the following file and reflect changes:
        - /etc/sysconfig/clock  ... RHEL/CentOS
        - /etc/timezone         ... Debian/Ubuntu
    For hwclock setting, it executes `hwclock --systohc` command with the
    '--utc' or '--localtime' option.
    """

    conf_files = dict(
        name=None,  # To be set in __init__
        hwclock=None,  # To be set in __init__
        adjtime="/etc/adjtime",
    )

    # It is fine if all tree config files don't exist
    allow_no_file = dict(name=True, hwclock=True, adjtime=True)

    regexps = dict(
        name=None,  # To be set in __init__
        hwclock=re.compile(r"^UTC\s*=\s*([^\s]+)", re.MULTILINE),
        adjtime=re.compile(r"^(UTC|LOCAL)$", re.MULTILINE),
    )

    dist_regexps = dict(
        SuSE=re.compile(r'^TIMEZONE\s*=\s*"?([^"\s]+)"?', re.MULTILINE),
        redhat=re.compile(r'^ZONE\s*=\s*"?([^"\s]+)"?', re.MULTILINE),
    )

    dist_tzline_format = dict(SuSE='TIMEZONE="%s"\n', redhat='ZONE="%s"\n')

    def __init__(self, module):
        super().__init__(module)
        # Validate given timezone
        planned_tz = ""
        if "name" in self.value:
            tzfile = self._verify_timezone()
            planned_tz = self.value["name"]["planned"]
            # `--remove-destination` is needed if /etc/localtime is a symlink so
            # that it overwrites it instead of following it.
            self.update_timezone = [
                [self.module.get_bin_path("cp", required=True), "--remove-destination", tzfile, "/etc/localtime"]
            ]
        self.update_hwclock = self.module.get_bin_path("hwclock", required="hwclock" in self.value)
        distribution = get_distribution()
        self.conf_files["name"] = "/etc/timezone"
        self.regexps["name"] = re.compile(r"^([^\s]+)", re.MULTILINE)
        self.tzline_format = "%s\n"
        self.match_equivalent_zones = False
        # Distribution-specific configurations
        if self.module.get_bin_path("dpkg-reconfigure") is not None:
            # Debian/Ubuntu
            # dpkg-reconfigure may replace the zone name with an equivalent one (e.g. UTC -> Etc/UTC)
            self.match_equivalent_zones = True
            if "name" in self.value:
                self.update_timezone = [
                    [self.module.get_bin_path("ln", required=True), "-sf", tzfile, "/etc/localtime"],
                    [
                        self.module.get_bin_path("dpkg-reconfigure", required=True),
                        "--frontend",
                        "noninteractive",
                        "tzdata",
                    ],
                ]
            self.conf_files["hwclock"] = "/etc/default/rcS"
        elif distribution == "Alpine" or distribution == "Gentoo":
            self.conf_files["hwclock"] = "/etc/conf.d/hwclock"
            if distribution == "Alpine":
                self.update_timezone = [[self.module.get_bin_path("setup-timezone", required=True), "-z", planned_tz]]
        else:
            # RHEL/CentOS/SUSE
            if self.module.get_bin_path("tzdata-update") is not None:
                # tzdata-update cannot update the timezone if /etc/localtime is
                # a symlink so we have to use cp to update the time zone which
                # was set above.
                if not os.path.islink("/etc/localtime"):
                    self.update_timezone = [[self.module.get_bin_path("tzdata-update", required=True)]]
                # else:
                #   self.update_timezone       = 'cp --remove-destination ...' <- configured above
            self.conf_files["name"] = "/etc/sysconfig/clock"
            self.conf_files["hwclock"] = "/etc/sysconfig/clock"
            try:
                with open(self.conf_files["name"]) as f:
                    sysconfig_clock = f.read()
            except OSError as err:
                if self._allow_ioerror(err, "name"):
                    # If the config file doesn't exist detect the distribution and set regexps.
                    if distribution == "SuSE":
                        # For SUSE
                        self.regexps["name"] = self.dist_regexps["SuSE"]
                        self.tzline_format = self.dist_tzline_format["SuSE"]
                    else:
                        # For RHEL/CentOS
                        self.regexps["name"] = self.dist_regexps["redhat"]
                        self.tzline_format = self.dist_tzline_format["redhat"]
                else:
                    self.abort(f'could not read configuration file "{self.conf_files["name"]}"')
            else:
                # The key for timezone might be `ZONE` or `TIMEZONE`
                # (the former is used in RHEL/CentOS and the latter is used in SUSE linux).
                # So check the content of /etc/sysconfig/clock and decide which key to use.
                if re.search(r"^TIMEZONE\s*=", sysconfig_clock, re.MULTILINE):
                    # For SUSE
                    self.regexps["name"] = self.dist_regexps["SuSE"]
                    self.tzline_format = self.dist_tzline_format["SuSE"]
                else:
                    # For RHEL/CentOS
                    self.regexps["name"] = self.dist_regexps["redhat"]
                    self.tzline_format = self.dist_tzline_format["redhat"]

    def _allow_ioerror(self, err, key):
        # In some cases, even if the target file does not exist,
        # simply creating it may solve the problem.
        # In such cases, we should continue the configuration rather than aborting.
        if err.errno != errno.ENOENT:
            # If the error is not ENOENT ("No such file or directory"),
            # (e.g., permission error, etc), we should abort.
            return False
        return self.allow_no_file.get(key, False)

    def is_same_zone(self, zone1, zone2):
        if zone1 == zone2:
            return True
        if not self.match_equivalent_zones:
            return False
        try:
            return filecmp.cmp(f"/usr/share/zoneinfo/{zone1}", f"/usr/share/zoneinfo/{zone2}", shallow=False)
        except OSError:
            return False

    def _edit_file(self, filename, regexp, value, key):
        """Replace the first matched line with given `value`.

        If `regexp` matched more than once, other than the first line will be deleted.

        Args:
            filename: The name of the file to edit.
            regexp:   The regular expression to search with.
            value:    The line which will be inserted.
            key:      For what key the file is being edited.
        """
        # Read the file
        try:
            with open(filename) as file:
                lines = file.readlines()
        except OSError as err:
            if self._allow_ioerror(err, key):
                lines = []
            else:
                self.abort(f'tried to configure {key} using a file "{filename}", but could not read it')
        # Find the all matched lines
        matched_indices = []
        for i, line in enumerate(lines):
            if regexp.search(line):
                matched_indices.append(i)
        if len(matched_indices) > 0:
            insert_line = matched_indices[0]
        else:
            insert_line = 0
        # Remove all matched lines
        for i in matched_indices[::-1]:
            del lines[i]
        # ...and insert the value
        lines.insert(insert_line, value)
        # Write the changes
        try:
            with open(filename, "w") as file:
                file.writelines(lines)
        except OSError:
            self.abort(f'tried to configure {key} using a file "{filename}", but could not write to it')
        self.msg.append(f"Added 1 line and deleted {len(matched_indices)} line(s) on {filename}")

    def _get_value_from_config(self, key, phase):
        filename = self.conf_files[key]
        try:
            with open(filename) as file:
                status = file.read()
        except OSError as err:
            if self._allow_ioerror(err, key):
                if key == "hwclock":
                    return "n/a"
                elif key == "adjtime":
                    return "UTC"
                elif key == "name":
                    return "n/a"
            else:
                self.abort(f'tried to configure {key} using a file "{filename}", but could not read it')
        else:
            try:
                value = self.regexps[key].search(status).group(1)
            except AttributeError:
                if key == "hwclock":
                    # If we cannot find UTC in the config that's fine.
                    return "n/a"
                elif key == "adjtime":
                    # If we cannot find UTC/LOCAL in /etc/cannot that means UTC
                    # will be used by default.
                    return "UTC"
                elif key == "name":
                    if phase == "before":
                        # In 'before' phase UTC/LOCAL doesn't need to be set in
                        # the timezone config file, so we ignore this error.
                        return "n/a"
                    else:
                        self.abort(
                            f'tried to configure {key} using a file "{filename}", but could not find a valid value in it'
                        )
            else:
                if key == "hwclock":
                    # convert yes/no -> UTC/local
                    if self.module.boolean(value):
                        value = "UTC"
                    else:
                        value = "local"
                elif key == "adjtime":
                    # convert LOCAL -> local
                    if value != "UTC":
                        value = value.lower()
        return value

    def get(self, key, phase):
        planned = self.value[key]["planned"]
        if key == "hwclock":
            value = self._get_value_from_config(key, phase)
            if value == planned:
                # If the value in the config file is the same as the 'planned'
                # value, we need to check /etc/adjtime.
                value = self._get_value_from_config("adjtime", phase)
        elif key == "name":
            value = self._get_value_from_config(key, phase)
            if self.is_same_zone(value, planned):
                value = planned
                # If the planned values is the same as the one in the config file
                # we need to check if /etc/localtime is also set to the 'planned' zone.
                if os.path.islink("/etc/localtime"):
                    # If /etc/localtime is a symlink and is not set to the TZ we 'planned'
                    # to set, we need to return the TZ which the symlink points to.
                    if os.path.exists("/etc/localtime"):
                        # We use readlink() because on some distros zone files are symlinks
                        # to other zone files, so it is hard to get which TZ is actually set
                        # if we follow the symlink.
                        path = os.readlink("/etc/localtime")
                        # most linuxes has it in /usr/share/zoneinfo
                        # alpine linux links under /etc/zoneinfo
                        linktz = re.search(r"(?:/(?:usr/share|etc)/zoneinfo/)(.*)", path, re.MULTILINE)
                        if linktz:
                            valuelink = linktz.group(1)
                            if not self.is_same_zone(valuelink, planned):
                                value = valuelink
                        else:
                            # Set current TZ to 'n/a' if the symlink points to a path
                            # which isn't a zone file.
                            value = "n/a"
                    else:
                        # Set current TZ to 'n/a' if the symlink to the zone file is broken.
                        value = "n/a"
                else:
                    # If /etc/localtime is not a symlink best we can do is compare it with
                    # the 'planned' zone info file and return 'n/a' if they are different.
                    try:
                        if not filecmp.cmp("/etc/localtime", f"/usr/share/zoneinfo/{planned}"):
                            return "n/a"
                    except Exception:
                        return "n/a"
        else:
            self.abort(f'unknown parameter "{key}"')
        return value

    def set_timezone(self, value):
        self._edit_file(
            filename=self.conf_files["name"], regexp=self.regexps["name"], value=self.tzline_format % value, key="name"
        )
        for cmd in self.update_timezone:
            self.execute(*cmd)

    def set_hwclock(self, value):
        if value == "local":
            option = "--localtime"
            utc = "no"
        else:
            option = "--utc"
            utc = "yes"
        if self.conf_files["hwclock"] is not None:
            self._edit_file(
                filename=self.conf_files["hwclock"], regexp=self.regexps["hwclock"], value=f"UTC={utc}\n", key="hwclock"
            )
        self.execute(self.update_hwclock, "--systohc", option, log=True)
        if self._get_value_from_config("adjtime", "after") != value:
            # If /etc/adjtime has no UTC/LOCAL line (e.g. the one shipped by Fedora), `hwclock --localtime`
            # writes UTC to it. That line makes the second execution write the correct value.
            self.execute(self.update_hwclock, "--systohc", option, log=True)

    def set(self, key, value):
        if key == "name":
            self.set_timezone(value)
        elif key == "hwclock":
            self.set_hwclock(value)
        else:
            self.abort(f'unknown parameter "{key}"')


class SmartOSTimezone(Timezone):
    """This is a Timezone manipulation class for SmartOS instances.

    It uses the C(sm-set-timezone) utility to set the timezone, and
    inspects C(/etc/default/init) to determine the current timezone.

    NB: A zone needs to be rebooted in order for the change to be
    activated.
    """

    def __init__(self, module):
        super().__init__(module)
        self.settimezone = self.module.get_bin_path("sm-set-timezone", required=False)
        if not self.settimezone:
            module.fail_json(msg="sm-set-timezone not found. Make sure the smtools package is installed.")

    def get(self, key, phase):
        """Lookup the current timezone name in `/etc/default/init`. If anything else
        is requested, or if the TZ field is not set we fail.
        """
        if key == "name":
            tz_re = re.compile("^TZ=(.*)$")
            try:
                with open("/etc/default/init") as f:
                    for line in f:
                        m = tz_re.match(line.strip())
                        if m:
                            return m.groups()[0]
            except Exception:
                self.module.fail_json(msg="Failed to read /etc/default/init")
        else:
            self.module.fail_json(msg=f"{key} is not a supported option on target platform")

    def set(self, key, value):
        """Set the requested timezone through sm-set-timezone, an invalid timezone name
        will be rejected and we have no further input validation to perform.
        """
        if key == "name":
            cmd = ["sm-set-timezone", value]

            (rc, stdout, stderr) = self.module.run_command(cmd)

            if rc != 0:
                self.module.fail_json(msg=stderr)

            # sm-set-timezone knows no state and will always set the timezone.
            # XXX: https://github.com/joyent/smtools/pull/2
            m = re.match(rf"^\* Changed (to)? timezone (to)? ({value}).*", stdout.splitlines()[1])
            if not (m and m.groups()[-1] == value):
                self.module.fail_json(msg="Failed to set timezone")
        else:
            self.module.fail_json(msg=f"{key} is not a supported option on target platform")


class DarwinTimezone(Timezone):
    """This is the timezone implementation for Darwin which, unlike other *BSD
    implementations, uses the `systemsetup` command on Darwin to check/set
    the timezone.
    """

    regexps = dict(name=re.compile(r"^\s*Time ?Zone\s*:\s*([^\s]+)", re.MULTILINE))

    def __init__(self, module):
        super().__init__(module)
        self.systemsetup = module.get_bin_path("systemsetup", required=True)
        self.status = dict()
        # Validate given timezone
        if "name" in self.value:
            self._verify_timezone()

    def _get_current_timezone(self, phase):
        """Lookup the current timezone via `systemsetup -gettimezone`."""
        if phase not in self.status:
            self.status[phase] = self.execute(self.systemsetup, "-gettimezone")
        return self.status[phase]

    def _verify_timezone(self):
        tz = self.value["name"]["planned"]
        # Lookup the list of supported timezones via `systemsetup -listtimezones`.
        # Note: Skip the first line that contains the label 'Time Zones:'
        out = self.execute(self.systemsetup, "-listtimezones").splitlines()[1:]
        tz_list = [x.strip() for x in out]
        if tz not in tz_list:
            self.abort(f'given timezone "{tz}" is not available')
        return tz

    def get(self, key, phase):
        if key == "name":
            status = self._get_current_timezone(phase)
            value = self.regexps[key].search(status).group(1)
            return value
        else:
            self.module.fail_json(msg=f"{key} is not a supported option on target platform")

    def set(self, key, value):
        if key == "name":
            self.execute(self.systemsetup, "-settimezone", value, log=True)
        else:
            self.module.fail_json(msg=f"{key} is not a supported option on target platform")


class BSDTimezone(Timezone):
    """This is the timezone implementation for *BSD which works simply through
    updating the `/etc/localtime` symlink to point to a valid timezone name under
    `/usr/share/zoneinfo`.
    """

    def __init__(self, module):
        super().__init__(module)

    def __get_timezone(self):
        zoneinfo_dir = "/usr/share/zoneinfo/"
        localtime_file = "/etc/localtime"

        # Strategy 1:
        #   If /etc/localtime does not exist, assume the timezone is UTC.
        if not os.path.exists(localtime_file):
            self.module.warn("Could not read /etc/localtime. Assuming UTC.")
            return "UTC"

        # Strategy 2:
        #   Follow symlink of /etc/localtime
        zoneinfo_file = localtime_file
        while not zoneinfo_file.startswith(zoneinfo_dir):
            try:
                zoneinfo_file = os.readlink(localtime_file)
            except OSError:
                # OSError means "end of symlink chain" or broken link.
                break
        else:
            return zoneinfo_file.replace(zoneinfo_dir, "")

        # Strategy 3:
        #   (If /etc/localtime is not symlinked)
        #   Check all files in /usr/share/zoneinfo and return first non-link match.
        for dname, dummy, fnames in sorted(os.walk(zoneinfo_dir)):
            for fname in sorted(fnames):
                zoneinfo_file = os.path.join(dname, fname)
                if not os.path.islink(zoneinfo_file) and filecmp.cmp(zoneinfo_file, localtime_file):
                    return zoneinfo_file.replace(zoneinfo_dir, "")

        # Strategy 4:
        #   As a fall-back, return 'UTC' as default assumption.
        self.module.warn("Could not identify timezone name from /etc/localtime. Assuming UTC.")
        return "UTC"

    def get(self, key, phase):
        """Lookup the current timezone by resolving `/etc/localtime`."""
        if key == "name":
            return self.__get_timezone()
        else:
            self.module.fail_json(msg=f"{key} is not a supported option on target platform")

    def set(self, key, value):
        if key == "name":
            # First determine if the requested timezone is valid by looking in
            # the zoneinfo directory.
            zonefile = f"/usr/share/zoneinfo/{value}"
            try:
                if not os.path.isfile(zonefile):
                    self.module.fail_json(msg=f"{value} is not a recognized timezone")
            except Exception:
                self.module.fail_json(msg=f"Failed to stat {zonefile}")

            # Now (somewhat) atomically update the symlink by creating a new
            # symlink and move it into place. Otherwise we have to remove the
            # original symlink and create the new symlink, however that would
            # create a race condition in case another process tries to read
            # /etc/localtime between removal and creation.
            suffix = "".join([random.choice(string.ascii_letters + string.digits) for x in range(0, 10)])
            new_localtime = f"/etc/localtime.{suffix}"

            try:
                os.symlink(zonefile, new_localtime)
                os.rename(new_localtime, "/etc/localtime")
            except Exception:
                os.remove(new_localtime)
                self.module.fail_json(msg="Could not update /etc/localtime")
        else:
            self.module.fail_json(msg=f"{key} is not a supported option on target platform")


class AIXTimezone(Timezone):
    """This is a Timezone manipulation class for AIX instances.

    It uses the C(chtz) utility to set the timezone, and
    inspects C(/etc/environment) to determine the current timezone.

    While AIX time zones can be set using two formats (POSIX and
    Olson) the preferred method is Olson.
    See the following article for more information:
    https://developer.ibm.com/articles/au-aix-posix/

    NB: AIX needs to be rebooted in order for the change to be
    activated.
    """

    def __init__(self, module):
        super().__init__(module)
        self.settimezone = self.module.get_bin_path("chtz", required=True)

    def __get_timezone(self):
        """Return the current value of TZ= in /etc/environment"""
        try:
            with open("/etc/environment") as f:
                etcenvironment = f.read()
        except Exception:
            self.module.fail_json(msg="Issue reading contents of /etc/environment")

        match = re.search(r"^TZ=(.*)$", etcenvironment, re.MULTILINE)
        if match:
            return match.group(1)
        else:
            return None

    def get(self, key, phase):
        """Lookup the current timezone name in `/etc/environment`. If anything else
        is requested, or if the TZ field is not set we fail.
        """
        if key == "name":
            return self.__get_timezone()
        else:
            self.module.fail_json(msg=f"{key} is not a supported option on target platform")

    def set(self, key, value):
        """Set the requested timezone through chtz, an invalid timezone name
        will be rejected and we have no further input validation to perform.
        """
        if key == "name":
            # chtz seems to always return 0 on AIX 7.2, even for invalid timezone values.
            # It will only return non-zero if the chtz command itself fails, it does not check for
            #  valid timezones. We need to perform a basic check to confirm that the timezone
            #  definition exists in /usr/share/lib/zoneinfo
            # This does mean that we can only support Olson for now. The below commented out regex
            #  detects Olson date formats, so in the future we could detect Posix or Olson and
            #  act accordingly.

            # regex_olson = re.compile('^([a-z0-9_\-\+]+\/?)+$', re.IGNORECASE)
            # if not regex_olson.match(value):
            #     msg = 'Supplied timezone (%s) does not appear to a be valid Olson string' % value
            #     self.module.fail_json(msg=msg)

            # First determine if the requested timezone is valid by looking in the zoneinfo
            #  directory.
            zonefile = f"/usr/share/lib/zoneinfo/{value}"
            try:
                if not os.path.isfile(zonefile):
                    self.module.fail_json(msg=f"{value} is not a recognized timezone.")
            except Exception:
                self.module.fail_json(msg=f"Failed to check {zonefile}.")

            # Now set the TZ using chtz
            cmd = ["chtz", value]
            (rc, stdout, stderr) = self.module.run_command(cmd)

            if rc != 0:
                self.module.fail_json(msg=stderr)

            # The best condition check we can do is to check the value of TZ after making the
            #  change.
            TZ = self.__get_timezone()
            if value != TZ:
                msg = f"TZ value does not match post-change (Actual: {TZ}, Expected: {value})."
                self.module.fail_json(msg=msg)

        else:
            self.module.fail_json(msg=f"{key} is not a supported option on target platform")


def main():
    # Construct 'module' and 'tz'
    module = AnsibleModule(
        argument_spec=dict(
            hwclock=dict(type="str", choices=["local", "UTC"], aliases=["rtc"]),
            name=dict(type="str"),
        ),
        required_one_of=[["hwclock", "name"]],
        supports_check_mode=True,
    )
    module.run_command_environ_update = {"LANGUAGE": "C", "LC_ALL": "C"}
    tz = Timezone(module)

    # Check the current state
    tz.check(phase="before")
    if module.check_mode:
        diff = tz.diff("before", "planned")
        # In check mode, 'planned' state is treated as 'after' state
        diff["after"] = diff.pop("planned")
    else:
        # Make change
        tz.change()
        # Check the current state
        tz.check(phase="after")
        # Examine if the current state matches planned state
        (after, planned) = tz.diff("after", "planned").values()
        if after != planned:
            tz.abort(f"still not desired state, though changes have made - planned: {planned}, after: {after}")
        diff = tz.diff("before", "after")

    changed = diff["before"] != diff["after"]
    if len(tz.msg) > 0:
        module.exit_json(changed=changed, diff=diff, msg="\n".join(tz.msg))
    else:
        module.exit_json(changed=changed, diff=diff)


if __name__ == "__main__":
    main()
