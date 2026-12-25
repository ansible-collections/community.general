# Copyright (c) 2017 Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

import hashlib
import io
import sys
from pathlib import Path

import pytest
from ansible.module_utils import basic

from ansible_collections.community.general.plugins.modules import maven_artifact

from .uthelper import TestCaseMock as MockBase
from .uthelper import UTHelper


class ArtifactRepositoryMock(MockBase):
    name = "artifact_repository"
    content = b"artifact content"
    artifact_url = "https://repo.example.com/com/example/demo/1.0/demo-1.0.jar"

    def fixtures(self):
        @pytest.fixture
        def artifact_directory(monkeypatch, tmp_path):
            monkeypatch.chdir(tmp_path)

        return {"artifact_directory": artifact_directory}

    def setup(self, mocker):
        self.requested_urls = []
        self.dest = Path("demo.jar")
        existing_content = self.mock_specs["existing_content"]
        if existing_content is not None:
            self.dest.write_bytes(existing_content)

        def fetch_url(module, url, **kwargs):
            self.requested_urls.append(url)
            if url == self.artifact_url:
                return io.BytesIO(self.content), {"status": 200}
            checksum_alg = module.params["checksum_alg"]
            assert url == f"{self.artifact_url}.{checksum_alg}"
            digest = hashlib.new(checksum_alg, self.content).hexdigest()
            return io.BytesIO(f"{digest.upper()}  demo-1.0.jar\n".encode()), {"status": 200}

        mocker.patch.object(maven_artifact, "fetch_url", side_effect=fetch_url)

    def check(self, test_case, results):
        assert not results.get("failed", False)
        changed = test_case.output["changed"]
        existing_content = self.mock_specs["existing_content"]
        checksum_alg = test_case.input["checksum_alg"]
        verify_checksum = test_case.input["verify_checksum"]
        assert self.dest.read_bytes() == (self.content if changed else existing_content)
        assert self.requested_urls.count(self.artifact_url) == int(changed)
        checksum_requests = int(existing_content is not None and verify_checksum in ("change", "always"))
        checksum_requests += int(changed and verify_checksum in ("download", "always"))
        assert self.requested_urls.count(f"{self.artifact_url}.{checksum_alg}") == checksum_requests


TEST_SPEC = dict(
    test_cases=[
        dict(
            id=f"checksum_{checksum_alg}_{verify_checksum}_{existing_state}",
            input=dict(
                group_id="com.example",
                artifact_id="demo",
                version="1.0",
                repository_url="https://repo.example.com",
                dest="demo.jar",
                checksum_alg=checksum_alg,
                verify_checksum=verify_checksum,
            ),
            output=dict(
                changed=existing_state == "absent" or (existing_state == "different" and verify_checksum != "download")
            ),
            mocks=dict(artifact_repository=dict(existing_content=existing_content)),
        )
        for checksum_alg in ("md5", "sha1", "sha256", "sha512")
        for verify_checksum in ("download", "change", "always")
        for existing_state, existing_content in (
            ("absent", None),
            ("matching", b"artifact content"),
            ("different", b"old artifact"),
        )
    ]
)

UTHelper.from_spec(maven_artifact, sys.modules[__name__], TEST_SPEC, mocks=[ArtifactRepositoryMock])


@pytest.mark.usefixtures("patch_ansible_module")
@pytest.mark.parametrize("patch_ansible_module", [None])
@pytest.mark.parametrize("checksum_alg", ["sha256", "sha512"])
@pytest.mark.parametrize("remote_checksum", [b"incorrect", b"", None])
def test_download_invalid_checksum(mocker, tmp_path, checksum_alg, remote_checksum):
    downloader = maven_artifact.MavenDownloader(basic.AnsibleModule, "https://repo.example.com")
    mocker.patch.object(downloader, "_request", return_value=io.BytesIO(b"artifact content"))
    get_content = mocker.patch.object(downloader, "_getContent", return_value=remote_checksum)
    artifact = maven_artifact.Artifact("com.example", "demo", "1.0", None)
    dest = tmp_path / "demo.jar"
    dest.write_bytes(b"existing artifact")
    error = downloader.download(str(tmp_path), artifact, True, str(dest), checksum_alg)

    assert error is not None
    assert "checksum" in error.lower()
    get_content.assert_called_once_with(
        f"https://repo.example.com/com/example/demo/1.0/demo-1.0.jar.{checksum_alg}",
        "Failed to retrieve checksum",
        False,
    )
    assert dest.read_bytes() == b"existing artifact"
    assert list(tmp_path.iterdir()) == [dest]


@pytest.mark.usefixtures("patch_ansible_module")
@pytest.mark.parametrize("patch_ansible_module", [None])
@pytest.mark.parametrize("checksum_alg", ["md5", "sha1", "sha256", "sha512"])
@pytest.mark.parametrize("matching", [True, False])
def test_local_checksum(tmp_path, checksum_alg, matching):
    source = tmp_path / "source.jar"
    dest = tmp_path / "dest.jar"
    content = b"artifact content" * 1024
    source.write_bytes(content)
    dest.write_bytes(content if matching else content + b"changed")
    downloader = maven_artifact.MavenDownloader(basic.AnsibleModule, tmp_path.as_uri(), local=True)

    assert downloader._local_checksum(checksum_alg, str(source)) == hashlib.new(checksum_alg, content).hexdigest()
    error = downloader.is_invalid_checksum(str(dest), source.as_uri(), checksum_alg)
    if matching:
        assert error is None
    else:
        assert error.startswith("Checksum does not match:")


maven_metadata_example = b"""<?xml version="1.0" encoding="UTF-8"?>
<metadata>
   <groupId>junit</groupId>
   <artifactId>junit</artifactId>
   <versioning>
      <latest>4.13-beta-2</latest>
      <release>4.13-beta-2</release>
      <versions>
         <version>3.7</version>
         <version>3.8</version>
         <version>3.8.1</version>
         <version>3.8.2</version>
         <version>4.0</version>
         <version>4.1</version>
         <version>4.2</version>
         <version>4.3</version>
         <version>4.3.1</version>
         <version>4.4</version>
         <version>4.5</version>
         <version>4.6</version>
         <version>4.7</version>
         <version>4.8</version>
         <version>4.8.1</version>
         <version>4.8.2</version>
         <version>4.9</version>
         <version>4.10</version>
         <version>4.11-beta-1</version>
         <version>4.11</version>
         <version>4.12-beta-1</version>
         <version>4.12-beta-2</version>
         <version>4.12-beta-3</version>
         <version>4.12</version>
         <version>4.13-beta-1</version>
         <version>4.13-beta-2</version>
      </versions>
      <lastUpdated>20190202141051</lastUpdated>
   </versioning>
</metadata>
"""


@pytest.mark.parametrize(
    "patch_ansible_module, version_by_spec, version_choosed",
    [
        (None, "(,3.9]", "3.8.2"),
        (None, "3.0", "3.8.2"),
        (None, "[3.7]", "3.7"),
        (None, "[4.10, 4.12]", "4.12"),
        (None, "[4.10, 4.12)", "4.11"),
        (None, "[2.0,)", "4.13-beta-2"),
    ],
)
@pytest.mark.usefixtures("patch_ansible_module")
def test_find_version_by_spec(mocker, version_by_spec, version_choosed):
    _getContent = mocker.patch(
        "ansible_collections.community.general.plugins.modules.maven_artifact.MavenDownloader._getContent"
    )
    _getContent.return_value = maven_metadata_example

    artifact = maven_artifact.Artifact("junit", "junit", None, version_by_spec, "jar")
    mvn_downloader = maven_artifact.MavenDownloader(basic.AnsibleModule, "https://repo1.maven.org/maven2")

    assert mvn_downloader.find_version_by_spec(artifact) == version_choosed


def _metadata(*versions):
    entries = "".join(f"<version>{version}</version>" for version in versions)
    return f"<metadata><versioning><versions>{entries}</versions></versioning></metadata>".encode()


@pytest.mark.parametrize(
    "patch_ansible_module, versions, version_by_spec, version_choosed",
    [
        (None, ["9.4.5.0", "9.4.5.1", "10.0.1.0"], "[9,10)", "9.4.5.1"),
        (None, ["9.4.5.0", "9.4.5.1", "10.0.1.0"], "[9,10]", "9.4.5.1"),
        (None, ["9.4.5.0", "9.4.5.1", "10.0.1.0"], "[9.4.5.1]", "9.4.5.1"),
        (None, ["9.4.5.0", "9.4.5.1", "9.4.6.0", "10.0.1.0"], "9.4.5.0", "9.4.5.1"),
        (None, ["9.4.5.0", "9.4.5.1", "10.0.1.0"], "[10,)", "10.0.1.0"),
        (None, ["1.2.9", "1.2.10", "1.10.0", "2.0.0"], "[1,2)", "1.10.0"),
        (None, ["1.2.3.RELEASE", "1.2.4.RELEASE", "1.3.0.RELEASE", "2.0.0.RELEASE"], "[1.2,2)", "1.3.0.RELEASE"),
        (None, ["1.2.3.RELEASE", "1.2.4.RELEASE", "2.0.0.RELEASE"], "[1.2.3,1.2.4]", "1.2.4.RELEASE"),
        (None, ["1.2.3.RELEASE", "1.2.4.RELEASE", "2.0.0.RELEASE"], "[1.2.3,1.2.4)", "1.2.3.RELEASE"),
        (None, ["5.3.1.Final", "5.3.2.Final", "6.0.0.Final"], "(,6.0.0)", "5.3.2.Final"),
        (None, ["1.0-SNAPSHOT", "1.0-alpha-1", "1.0-beta-1", "1.0-rc1", "1.0", "1.0-sp1"], "[1.0,)", "1.0-sp1"),
        (None, ["0.9", "1.0-SNAPSHOT", "1.0-alpha-1", "1.0-beta-1", "1.0-rc1", "1.0"], "(,1.0)", "0.9"),
        (None, ["1.0-alpha-1", "1.0-beta-1", "1.0-rc1", "1.0-SNAPSHOT"], "(,1.0]", "1.0-SNAPSHOT"),
        (None, ["1.0", "1.0.0", "1.0-ga"], "[1.0]", "1.0-ga"),
    ],
)
@pytest.mark.usefixtures("patch_ansible_module")
def test_find_version_by_spec_with_unusual_versions(mocker, versions, version_by_spec, version_choosed):
    _getContent = mocker.patch(
        "ansible_collections.community.general.plugins.modules.maven_artifact.MavenDownloader._getContent"
    )
    _getContent.return_value = _metadata(*versions)

    artifact = maven_artifact.Artifact("com.example", "demo", None, version_by_spec)
    mvn_downloader = maven_artifact.MavenDownloader(basic.AnsibleModule, "https://repo1.maven.org/maven2")

    assert mvn_downloader.find_version_by_spec(artifact) == version_choosed


@pytest.mark.parametrize(
    "patch_ansible_module, version_by_spec, message",
    [
        (None, "[3.0,3.1)", "No version found"),
        (None, "(,1.0],[1.2,)", "not supported"),
        (None, "[,]", "not supported"),
    ],
)
@pytest.mark.usefixtures("patch_ansible_module")
def test_find_version_by_spec_errors(mocker, version_by_spec, message):
    _getContent = mocker.patch(
        "ansible_collections.community.general.plugins.modules.maven_artifact.MavenDownloader._getContent"
    )
    _getContent.return_value = _metadata("1.0", "2.0")

    artifact = maven_artifact.Artifact("com.example", "demo", None, version_by_spec)
    mvn_downloader = maven_artifact.MavenDownloader(basic.AnsibleModule, "https://repo1.maven.org/maven2")

    with pytest.raises(ValueError, match=message):
        mvn_downloader.find_version_by_spec(artifact)


@pytest.mark.parametrize(
    "lower, higher",
    [
        ("9.4.5.0", "9.4.5.1"),
        ("1.2.9", "1.2.10"),
        ("1.0-alpha", "1.0-beta"),
        ("1.0-rc1", "1.0-SNAPSHOT"),
        ("1.0-SNAPSHOT", "1.0"),
        ("1.0", "1.0-sp1"),
        ("1.0-sp1", "1.0-foo"),
        ("1.2.3.RELEASE", "1.2.4.RELEASE"),
        ("1.2.3.RELEASE", "1.2.3.1"),
    ],
)
def test_compare_maven_versions(lower, higher):
    assert maven_artifact.compare_maven_versions(lower, higher) < 0
    assert maven_artifact.compare_maven_versions(higher, lower) > 0


@pytest.mark.parametrize("left, right", [("1.0", "1.0.0"), ("1.2.3.RELEASE", "1.2.3"), ("1.0-GA", "1.0.Final")])
def test_compare_maven_versions_equal(left, right):
    assert maven_artifact.compare_maven_versions(left, right) == 0


# Metadata with multiple snapshotVersion entries per extension (as produced by GitHub Packages).
# The entries are deliberately NOT in chronological order to verify that
# resolution uses the <updated> timestamp rather than relying on list position.
snapshot_metadata_multiple_entries = b"""<?xml version="1.0" encoding="UTF-8"?>
<metadata>
  <groupId>com.example</groupId>
  <artifactId>my-lib</artifactId>
  <version>1.0.0-SNAPSHOT</version>
  <versioning>
    <snapshot>
      <timestamp>20260210.152345</timestamp>
      <buildNumber>3</buildNumber>
    </snapshot>
    <lastUpdated>20260210153158</lastUpdated>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>1.0.0-20260205.091032-2</value>
        <updated>20260205091858</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>jar</extension>
        <value>1.0.0-20260210.152345-3</value>
        <updated>20260210153154</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>pom</extension>
        <value>1.0.0-20260210.152345-3</value>
        <updated>20260210153153</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>jar</extension>
        <value>1.0.0-20260203.123107-1</value>
        <updated>20260203123944</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>pom</extension>
        <value>1.0.0-20260203.123107-1</value>
        <updated>20260203123943</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>pom</extension>
        <value>1.0.0-20260205.091032-2</value>
        <updated>20260205091857</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
"""

# Metadata without a <snapshot> block but with <snapshotVersions> only.
snapshot_metadata_no_snapshot_block = b"""<?xml version="1.0" encoding="UTF-8"?>
<metadata>
  <groupId>com.example</groupId>
  <artifactId>my-lib</artifactId>
  <version>1.0.0-SNAPSHOT</version>
  <versioning>
    <lastUpdated>20260210153158</lastUpdated>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>1.0.0-20260203.123107-1</value>
        <updated>20260203123944</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>pom</extension>
        <value>1.0.0-20260203.123107-1</value>
        <updated>20260203123943</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
"""


@pytest.mark.parametrize("patch_ansible_module", [None])
@pytest.mark.usefixtures("patch_ansible_module")
def test_find_uri_for_snapshot_resolves_to_latest(mocker):
    """When metadata has multiple snapshotVersion entries per extension,
    the entry with the newest updated timestamp should be resolved."""
    _getContent = mocker.patch(
        "ansible_collections.community.general.plugins.modules.maven_artifact.MavenDownloader._getContent"
    )
    _getContent.return_value = snapshot_metadata_multiple_entries

    artifact = maven_artifact.Artifact("com.example", "my-lib", "1.0.0-SNAPSHOT", None, "", "jar")
    mvn_downloader = maven_artifact.MavenDownloader(basic.AnsibleModule, "https://repo.example.com")

    uri = mvn_downloader.find_uri_for_artifact(artifact)
    assert "1.0.0-20260210.152345-3.jar" in uri


@pytest.mark.parametrize("patch_ansible_module", [None])
@pytest.mark.usefixtures("patch_ansible_module")
def test_find_uri_for_snapshot_without_snapshot_block_uses_snapshot_versions(mocker):
    """When metadata lacks a <snapshot> block, fall back to scanning
    <snapshotVersions> entries."""
    _getContent = mocker.patch(
        "ansible_collections.community.general.plugins.modules.maven_artifact.MavenDownloader._getContent"
    )
    _getContent.return_value = snapshot_metadata_no_snapshot_block

    artifact = maven_artifact.Artifact("com.example", "my-lib", "1.0.0-SNAPSHOT", None, "", "jar")
    mvn_downloader = maven_artifact.MavenDownloader(basic.AnsibleModule, "https://repo.example.com")

    uri = mvn_downloader.find_uri_for_artifact(artifact)
    assert "1.0.0-20260203.123107-1.jar" in uri


# Metadata with a <snapshot> block that has <timestamp> but no <buildNumber>.
# This is schema-valid but non-standard (e.g. produced by non-Maven tools).
# The module should fall back to <snapshotVersions> scanning.
snapshot_metadata_incomplete_snapshot_block = b"""<?xml version="1.0" encoding="UTF-8"?>
<metadata>
  <groupId>com.example</groupId>
  <artifactId>my-lib</artifactId>
  <version>1.0.0-SNAPSHOT</version>
  <versioning>
    <snapshot>
      <timestamp>20260210.152345</timestamp>
    </snapshot>
    <lastUpdated>20260210153158</lastUpdated>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>1.0.0-20260210.152345-3</value>
        <updated>20260210153154</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>pom</extension>
        <value>1.0.0-20260210.152345-3</value>
        <updated>20260210153153</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
"""


@pytest.mark.parametrize("patch_ansible_module", [None])
@pytest.mark.usefixtures("patch_ansible_module")
def test_find_uri_for_snapshot_incomplete_snapshot_block_uses_snapshot_versions(mocker):
    """When the <snapshot> block is incomplete (e.g. missing <buildNumber>),
    fall back to <snapshotVersions> instead of raising an error."""
    _getContent = mocker.patch(
        "ansible_collections.community.general.plugins.modules.maven_artifact.MavenDownloader._getContent"
    )
    _getContent.return_value = snapshot_metadata_incomplete_snapshot_block

    artifact = maven_artifact.Artifact("com.example", "my-lib", "1.0.0-SNAPSHOT", None, "", "jar")
    mvn_downloader = maven_artifact.MavenDownloader(basic.AnsibleModule, "https://repo.example.com")

    uri = mvn_downloader.find_uri_for_artifact(artifact)
    assert "1.0.0-20260210.152345-3.jar" in uri


@pytest.mark.parametrize("patch_ansible_module", [None])
@pytest.mark.usefixtures("patch_ansible_module")
def test_find_uri_for_release_version_unaffected(mocker):
    """Non-SNAPSHOT versions must not be affected by snapshot resolution logic."""
    artifact = maven_artifact.Artifact("com.example", "my-lib", "2.1.0", None, "", "jar")
    mvn_downloader = maven_artifact.MavenDownloader(basic.AnsibleModule, "https://repo.example.com")

    uri = mvn_downloader.find_uri_for_artifact(artifact)
    assert uri == "https://repo.example.com/com/example/my-lib/2.1.0/my-lib-2.1.0.jar"


@pytest.mark.parametrize(
    "patch_ansible_module, keep_name, keep_name_only_when_resolved, version_resolved_dynamically, expected",
    [
        # version resolved dynamically (latest / version_by_spec): keep_name always decides
        (None, True, True, True, True),
        (None, True, False, True, True),
        (None, False, True, True, False),
        (None, False, False, True, False),
        # fixed version, new/documented scope (keep_name_only_when_resolved=True): version always kept
        (None, True, True, False, True),
        (None, False, True, False, True),
        # fixed version, legacy scope (keep_name_only_when_resolved=False, deprecated): keep_name decides
        (None, True, False, False, True),
        (None, False, False, False, False),  # regression case reported in issue 4796
    ],
)
@pytest.mark.usefixtures("patch_ansible_module")
def test_should_keep_version_in_filename(
    keep_name, keep_name_only_when_resolved, version_resolved_dynamically, expected
):
    assert (
        maven_artifact._should_keep_version_in_filename(
            keep_name, keep_name_only_when_resolved, version_resolved_dynamically
        )
        == expected
    )


@pytest.mark.xfail(reason="Simplified Maven comparison: 1.0.0-beta is not normalized to 1-beta")
def test_compare_maven_versions_trailing_zeros_before_qualifier():
    assert maven_artifact.compare_maven_versions("1.0.0-beta", "1-beta") == 0
