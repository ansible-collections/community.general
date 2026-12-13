# Copyright (c) 2026, Alexei Znamensky <russoz@gmail.com>
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import pytest
from ansible.parsing.dataloader import DataLoader
from ansible.plugins.loader import lookup_loader


def make_tree(path, name="file"):
    path.mkdir(parents=True)
    (path / name).write_text("x")


@pytest.fixture
def layout(tmp_path, monkeypatch):
    """Playbook dir and a decoy ``files/dir2`` in the current working directory."""
    play_dir = tmp_path / "play"
    make_tree(play_dir / "dir2")
    make_tree(tmp_path / "files" / "dir2")
    monkeypatch.chdir(tmp_path)
    return tmp_path, play_dir


@pytest.fixture
def filetree(layout):
    tmp_path, play_dir = layout
    loader = DataLoader()
    loader.set_basedir(str(play_dir))
    return lookup_loader.get("community.general.filetree", loader=loader)


def roots(result):
    return sorted({entry["root"] for entry in result})


def test_legacy_searches_cwd(layout, filetree):
    tmp_path, play_dir = layout
    assert roots(filetree.run(["dir2"], {})) == [str(tmp_path / "files" / "dir2")]


def test_search_path_ignores_cwd(layout, filetree):
    tmp_path, play_dir = layout
    result = filetree.run(["dir2"], {}, path_resolution="search_path")
    assert roots(result) == [str(play_dir / "dir2")]
    assert [entry["path"] for entry in result] == ["file"]


def test_search_path_prefers_files_subdir(layout, filetree):
    tmp_path, play_dir = layout
    make_tree(play_dir / "files" / "dir2", "preferred")
    result = filetree.run(["dir2"], {}, path_resolution="search_path")
    assert roots(result) == [str(play_dir / "files" / "dir2")]
    assert [entry["path"] for entry in result] == ["preferred"]


def test_search_path_uses_ansible_search_path(layout, filetree):
    tmp_path, play_dir = layout
    other_dir = tmp_path / "role"
    make_tree(other_dir / "files" / "dir2", "other")

    result = filetree.run(
        ["dir2"], {"ansible_search_path": [str(other_dir), str(play_dir)]}, path_resolution="search_path"
    )
    assert roots(result) == [str(other_dir / "files" / "dir2")]
    assert [entry["path"] for entry in result] == ["other"]


def test_search_path_skips_missing_term(layout, filetree):
    tmp_path, play_dir = layout
    result = filetree.run(["missing", "dir2"], {}, path_resolution="search_path")
    assert roots(result) == [str(play_dir / "dir2")]
