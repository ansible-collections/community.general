<!--
Copyright (c) Ansible Project
GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
SPDX-License-Identifier: GPL-3.0-or-later
-->

# Cleaning up `aliases` skips

The skip statements in `tests/integration/targets/*/aliases` files may contain specific OSes and their versions.

For example:

    skip/rhel10.1
    skip/centos6
    skip/macos

Those items being skipped are called `remotes` and they come from the file `test/lib/ansible_test/_data/completion/remote.txt`
in the `ansible-core` repository. The integration tests of this collection only run on some of them, as configured
in `antsibull-nox.toml`, and the remotes used there change over time,
but the skips for the ones no longer used keep silently cluttering the aliases files here.

The scripts `list-remotes` and `clean-aliases-skips` can help you remove those entries from the `aliases` files.
`list-remotes` must be run from the root of the collection, in a Python environment with `antsibull-nox` installed
(the same one used to run `nox`):

```shell
./tests/utils/list-remotes
```

It prints, to the standard error, the remotes used by the integration test sessions that actually run in CI,
for each branch and `ansible-core` version.
The branches are the current checkout and the supported stable branches, that is, those scheduled in
`.azure-pipelines/azure-pipelines.yml`. The stable branches are read from the git remote pointing to the
`ansible-collections/community.general` repository, so make sure to fetch them first.
Remotes that are commented out in `antsibull-nox.toml` are not taken into account.
To the standard output, it prints all the platform skip aliases matching those remotes, such as `rhel` and `rhel/9.8`.
`clean-aliases-skips` also keeps the legacy form of the latter, `rhel9.8`, as well as all `skip/docker` and `skip/python*` entries.

To remove all the skips that are **not** in that list, you should run:

```shell
./tests/utils/list-remotes | ./tests/utils/clean-aliases-skips
```

Make sure to thoroughly review the changes before committing!
