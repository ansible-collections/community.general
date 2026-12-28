#!/usr/bin/python

# Copyright (c) 2014, Chris Schmidt <chris.schmidt () contrastsecurity.com>
#
# Built using https://github.com/hamnis/useful-scripts/blob/master/python/download-maven-artifact
# as a reference and starting point.
#
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

DOCUMENTATION = r"""
module: maven_artifact
short_description: Downloads an Artifact from a Maven Repository
description:
  - Downloads an artifact from a maven repository given the maven coordinates provided to the module.
  - Can retrieve snapshots or release versions of the artifact and resolve the latest available version if one is not available.
author: "Chris Schmidt (@chrisisbeef)"
requirements:
  - lxml
  - boto if using a S3 repository (V(s3://...))
attributes:
  check_mode:
    support: none
  diff_mode:
    support: none
options:
  group_id:
    type: str
    description:
      - The Maven groupId coordinate.
    required: true
  artifact_id:
    type: str
    description:
      - The maven artifactId coordinate.
    required: true
  version:
    type: str
    description:
      - The maven version coordinate.
      - Mutually exclusive with O(version_by_spec).
  version_by_spec:
    type: str
    description:
      - The maven dependency version ranges.
      - See supported version ranges on U(https://cwiki.apache.org/confluence/display/MAVENOLD/Dependency+Mediation+and+Conflict+Resolution).
      - The range type V((,1.0],[1.2,\)) and V((,1.1\),(1.1,\)) is not supported.
      - Mutually exclusive with O(version).
    version_added: '0.2.0'
  classifier:
    type: str
    description:
      - The maven classifier coordinate.
    default: ''
  extension:
    type: str
    description:
      - The maven type/extension coordinate.
    default: jar
  repository_url:
    type: str
    description:
      - The URL of the Maven Repository to download from.
      - Use V(s3://...) if the repository is hosted on Amazon S3.
      - Use V(file://...) if the repository is local.
    default: https://repo1.maven.org/maven2
  username:
    type: str
    description:
      - The username to authenticate as to the Maven Repository. Use AWS secret key of the repository is hosted on S3.
    aliases: ["aws_secret_key"]
  password:
    type: str
    description:
      - The password to authenticate with to the Maven Repository. Use AWS secret access key of the repository is hosted on
        S3.
    aliases: ["aws_secret_access_key"]
  headers:
    description:
      - Add custom HTTP headers to a request in hash/dict format.
    type: dict
  force_basic_auth:
    description:
      - C(httplib2), the library used by the URI module only sends authentication information when a webservice responds to
        an initial request with a 401 status. Since some basic auth services do not properly send a 401, logins fail. This
        option forces the sending of the Basic authentication header upon initial request.
    default: false
    type: bool
    version_added: '0.2.0'
  dest:
    type: path
    description:
      - The path where the artifact should be written to.
      - If file mode or ownerships are specified and destination path already exists, they affect the downloaded file.
    required: true
  state:
    type: str
    description:
      - The desired state of the artifact.
    default: present
    choices: [present, absent]
  timeout:
    type: int
    description:
      - Specifies a timeout in seconds for the connection attempt.
    default: 10
  validate_certs:
    description:
      - If V(false), SSL certificates are not validated. This should only be set to V(false) when no other option exists.
    type: bool
    default: true
  client_cert:
    description:
      - PEM formatted certificate chain file to be used for SSL client authentication.
      - This file can also include the key as well, and if the key is included, O(client_key) is not required.
    type: path
    version_added: '1.3.0'
  client_key:
    description:
      - PEM formatted file that contains your private key to be used for SSL client authentication.
      - If O(client_cert) contains both the certificate and key, this option is not required.
    type: path
    version_added: '1.3.0'
  keep_name:
    description:
      - If V(true), the downloaded artifact's name is preserved, in other words the version number remains part of it.
      - This option only has effect when O(dest) is a directory and O(version) is set to V(latest) or O(version_by_spec) is
        defined.
      - See O(keep_name_only_when_resolved) about this option's scope when a fixed O(version) is given.
    type: bool
    default: false
  keep_name_only_when_resolved:
    description:
      - If V(false) (default), O(keep_name) also controls whether O(version) is part of the destination filename when
        a fixed O(version) is given (that is, not V(latest) and O(version_by_spec) is not used). This does not match
        the documented scope of O(keep_name).
      - If V(true), O(keep_name) only affects the filename when O(version=latest) or O(version_by_spec) is used, matching
        the documented behavior of O(keep_name); a fixed O(version) is then always kept in the destination filename.
      - A future community.general release will deprecate the V(false) behavior and eventually change the default to
        V(true).
    type: bool
    default: false
    version_added: '13.4.0'
  verify_checksum:
    type: str
    description:
      - When the checksum of the artifact is downloaded and verified.
      - The checksum algorithm is selected with O(checksum_alg).
    default: 'download'
    choices:
      never: The checksum is never downloaded and verified.
      download: The checksum is downloaded and verified only after artifact download. This is the default.
      change:
        - The checksum is downloaded and verified if the destination already exist, to verify if they
          are identical. Since it downloads the checksum before (maybe) downloading the artifact,
          and since some repository software, when acting as a proxy/cache, return a 404 error if the artifact has not been
          cached yet, it may fail unexpectedly. If you still need it, you should consider using V(always) instead - if you deal
          with a checksum, it is better to use it to verify integrity after download.
      always: Combines V(download) and V(change).
  checksum_alg:
    type: str
    description:
      - The algorithm used for checksums.
      - The values V(sha256) and V(sha512) have been added in community.general 13.5.0.
    default: 'md5'
    choices:
      md5: Checksums use the MD5 algorithm. This is the default.
      sha1: Checksums use the SHA1 algorithm. This can be used on systems configured to use FIPS-compliant algorithms,
        since MD5 is blocked on such systems.
      sha256: Checksums use the SHA-256 algorithm.
      sha512: Checksums use the SHA-512 algorithm.
    version_added: 3.2.0
  unredirected_headers:
    type: list
    elements: str
    version_added: 5.2.0
    description:
      - A list of headers that should not be included in the redirection. This headers are sent to the C(fetch_url) function.
      - Useful if the redirection URL does not need to have sensitive headers in the request.
    default: ["Authorization", "Cookie"]
  directory_mode:
    type: str
    description:
      - Filesystem permission mode applied recursively to O(dest) when it is a directory.
extends_documentation_fragment:
  - ansible.builtin.files
  - community.general._attributes
"""

EXAMPLES = r"""
- name: Download the latest version of the JUnit framework artifact from Maven Central
  community.general.maven_artifact:
    group_id: junit
    artifact_id: junit
    dest: /tmp/junit-latest.jar

- name: Download JUnit 4.11 from Maven Central
  community.general.maven_artifact:
    group_id: junit
    artifact_id: junit
    version: 4.11
    dest: /tmp/junit-4.11.jar

- name: Download an artifact from a private repository requiring authentication
  community.general.maven_artifact:
    group_id: com.company
    artifact_id: library-name
    repository_url: 'https://repo.company.com/maven'
    username: user
    password: pass
    dest: /tmp/library-name-latest.jar

- name: Download an artifact from a private repository requiring certificate authentication
  community.general.maven_artifact:
    group_id: com.company
    artifact_id: library-name
    repository_url: 'https://repo.company.com/maven'
    client_cert: /path/to/cert.pem
    client_key: /path/to/key.pem
    dest: /tmp/library-name-latest.jar

- name: Download a WAR File to the Tomcat webapps directory to be deployed
  community.general.maven_artifact:
    group_id: com.company
    artifact_id: web-app
    extension: war
    repository_url: 'https://repo.company.com/maven'
    dest: /var/lib/tomcat7/webapps/web-app.war

- name: Keep a downloaded artifact's name, i.e. retain the version
  community.general.maven_artifact:
    version: latest
    artifact_id: spring-core
    group_id: org.springframework
    dest: /tmp/
    keep_name: true

- name: Download the latest version of the JUnit framework artifact from Maven local
  community.general.maven_artifact:
    group_id: junit
    artifact_id: junit
    dest: /tmp/junit-latest.jar
    repository_url: "file://{{ lookup('env','HOME') }}/.m2/repository"

- name: Download the latest version between 3.8 and 4.0 (exclusive) of the JUnit framework artifact from Maven Central
  community.general.maven_artifact:
    group_id: junit
    artifact_id: junit
    version_by_spec: "[3.8,4.0)"
    dest: /tmp/
"""

import hashlib
import os
import posixpath
import re
import shutil
import tempfile
import traceback
from urllib.parse import urlparse

from ansible.module_utils.ansible_release import __version__ as ansible_version

LXML_ETREE_IMP_ERR = None
try:
    from lxml import etree

    HAS_LXML_ETREE = True
except ImportError:
    LXML_ETREE_IMP_ERR = traceback.format_exc()
    HAS_LXML_ETREE = False

BOTO_IMP_ERR = None
try:
    import boto3

    HAS_BOTO = True
except ImportError:
    BOTO_IMP_ERR = traceback.format_exc()
    HAS_BOTO = False

from ansible.module_utils.basic import AnsibleModule, missing_required_lib
from ansible.module_utils.common.text.converters import to_bytes, to_text
from ansible.module_utils.urls import fetch_url

# Known Maven qualifiers in ascending order, see org.apache.maven.artifact.versioning.ComparableVersion.
_MAVEN_QUALIFIERS = ("alpha", "beta", "milestone", "rc", "snapshot", "", "sp")
_MAVEN_QUALIFIER_ALIASES = {"cr": "rc", "ga": "", "final": "", "release": ""}
_MAVEN_RELEASE_RANK = _MAVEN_QUALIFIERS.index("")


def _parse_maven_version(version):
    version = version.lower()
    items = []
    for token in re.finditer(r"\d+|[a-z]+", version):
        text = token.group()
        if text.isdigit():
            items.append(("n", int(text)))
            continue
        if token.end() < len(version) and version[token.end()].isdigit():
            text = {"a": "alpha", "b": "beta", "m": "milestone"}.get(text, text)
        text = _MAVEN_QUALIFIER_ALIASES.get(text, text)
        while items and items[-1] == ("n", 0):
            items.pop()
        if text in _MAVEN_QUALIFIERS:
            items.append(("q", _MAVEN_QUALIFIERS.index(text), ""))
        else:
            items.append(("q", len(_MAVEN_QUALIFIERS), text))
    while items and (items[-1] == ("n", 0) or items[-1] == ("q", _MAVEN_RELEASE_RANK, "")):
        items.pop()
    return items


def _compare_maven_items(left, right):
    if left is None and right is None:
        return 0
    if left is None:
        return -_compare_maven_items(right, None)
    if right is None:
        if left[0] == "n":
            return int(left[1] > 0)
        return (left[1] > _MAVEN_RELEASE_RANK) - (left[1] < _MAVEN_RELEASE_RANK)
    if left[0] != right[0]:
        return 1 if left[0] == "n" else -1
    return (left[1:] > right[1:]) - (left[1:] < right[1:])


def compare_maven_versions(left, right):
    left_items = _parse_maven_version(left)
    right_items = _parse_maven_version(right)
    for index in range(max(len(left_items), len(right_items))):
        result = _compare_maven_items(
            left_items[index] if index < len(left_items) else None,
            right_items[index] if index < len(right_items) else None,
        )
        if result:
            return result
    return 0


def _maven_compatible_upper_bound(version):
    """Exclusive upper bound for a bare version: bump the second to last numeric component, drop the last one."""
    prefix = re.match(r"\d+(?:\.\d+)*", version)
    if not prefix:
        return None
    parts = [int(part) for part in prefix.group().split(".")]
    index = max(len(parts) - 2, 0)
    return ".".join(str(part) for part in parts[:index] + [parts[index] + 1])


def _is_before_upper_bound(version, upper, inclusive):
    result = compare_maven_versions(version, upper)
    if result >= 0:
        return result == 0 and inclusive
    if not inclusive:
        # Pre-releases of an exclusive upper bound (such as 4.12-beta-1 for "[4.10,4.12)") are not part of the range.
        release = re.match(r"\d+(?:\.\d+)*", version)
        return not (release and compare_maven_versions(release.group(), upper) == 0)
    return True


def build_maven_version_matcher(version_by_spec):
    """Return a predicate telling whether a version satisfies the given Maven version range, or None if unsupported."""
    spec = version_by_spec.strip()
    bound = r"[0-9A-Za-z._+-]*"
    exact = re.match(rf"^\[\s*(?P<version>{bound})\s*\]$", spec)
    ranged = re.match(rf"^(?P<open>[\[(])\s*(?P<lower>{bound})\s*,\s*(?P<upper>{bound})\s*(?P<close>[\])])$", spec)
    bare = re.match(rf"^(?P<version>{bound})$", spec)

    if exact and exact.group("version"):
        wanted = exact.group("version")
        return lambda version: compare_maven_versions(version, wanted) == 0
    if ranged:
        lower, upper = ranged.group("lower"), ranged.group("upper")
        if not lower and not upper:
            return None
        lower_inclusive = ranged.group("open") == "["
        upper_inclusive = ranged.group("close") == "]"

        def matches_range(version):
            if lower:
                result = compare_maven_versions(version, lower)
                if result < 0 or (result == 0 and not lower_inclusive):
                    return False
            return not upper or _is_before_upper_bound(version, upper, upper_inclusive)

        return matches_range
    if bare and bare.group("version"):
        lower = bare.group("version")
        upper = _maven_compatible_upper_bound(lower)
        if upper is None:
            return lambda version: compare_maven_versions(version, lower) == 0
        return lambda version: (
            compare_maven_versions(version, lower) >= 0 and _is_before_upper_bound(version, upper, False)
        )
    return None


def split_pre_existing_dir(dirname):
    """
    Return the first pre-existing directory and a list of the new directories that will be created.
    """
    head, tail = os.path.split(dirname)
    b_head = to_bytes(head, errors="surrogate_or_strict")
    if not os.path.exists(b_head):
        if head == dirname:
            return None, [head]
        else:
            (pre_existing_dir, new_directory_list) = split_pre_existing_dir(head)
    else:
        return head, [tail]
    new_directory_list.append(tail)
    return pre_existing_dir, new_directory_list


def adjust_recursive_directory_permissions(pre_existing_dir, new_directory_list, module, directory_args, changed):
    """
    Walk the new directories list and make sure that permissions are as we would expect
    """
    if new_directory_list:
        first_sub_dir = new_directory_list.pop(0)
        if not pre_existing_dir:
            working_dir = first_sub_dir
        else:
            working_dir = os.path.join(pre_existing_dir, first_sub_dir)
        directory_args["path"] = working_dir
        changed = module.set_fs_attributes_if_different(directory_args, changed)
        changed = adjust_recursive_directory_permissions(
            working_dir, new_directory_list, module, directory_args, changed
        )
    return changed


class Artifact:
    def __init__(self, group_id, artifact_id, version, version_by_spec, classifier="", extension="jar"):
        self.group_id = group_id
        self.artifact_id = artifact_id
        self.version = version
        self.version_by_spec = version_by_spec
        self.classifier = classifier

        if not extension:
            self.extension = "jar"
        else:
            self.extension = extension

    def is_snapshot(self):
        return self.version and self.version.endswith("SNAPSHOT")

    def path(self, with_version=True):
        base = posixpath.join(self.group_id.replace(".", "/"), self.artifact_id)
        if with_version and self.version:
            timestamp_version_match = re.match("^(.*-)?([0-9]{8}\\.[0-9]{6}-[0-9]+)$", self.version)
            if timestamp_version_match:
                base = posixpath.join(base, f"{timestamp_version_match.group(1)}SNAPSHOT")
            else:
                base = posixpath.join(base, self.version)
        return base

    def _generate_filename(self):
        filename = f"{self.artifact_id}-{self.classifier}.{self.extension}"
        if not self.classifier:
            filename = f"{self.artifact_id}.{self.extension}"
        return filename

    def get_filename(self, filename=None):
        if not filename:
            filename = self._generate_filename()
        elif os.path.isdir(filename):
            filename = os.path.join(filename, self._generate_filename())
        return filename

    def __str__(self):
        result = f"{self.group_id}:{self.artifact_id}:{self.version}"
        if self.classifier:
            result = f"{self.group_id}:{self.artifact_id}:{self.extension}:{self.classifier}:{self.version}"
        elif self.extension != "jar":
            result = f"{self.group_id}:{self.artifact_id}:{self.extension}:{self.version}"
        return result


class MavenDownloader:
    def __init__(self, module, base, local=False, headers=None):
        self.module = module
        if base.endswith("/"):
            base = base.rstrip("/")
        self.base = base
        self.local = local
        self.headers = headers
        self.user_agent = f"Ansible {ansible_version} maven_artifact"
        self.latest_version_found = None
        self.metadata_file_name = "maven-metadata-local.xml" if local else "maven-metadata.xml"

    def find_version_by_spec(self, artifact):
        path = f"/{artifact.path(False)}/{self.metadata_file_name}"
        content = self._getContent(self.base + path, f"Failed to retrieve the maven metadata file: {path}")
        xml = etree.fromstring(content)
        versions = xml.xpath("/metadata/versioning/versions/version/text()")

        matcher = build_maven_version_matcher(artifact.version_by_spec)
        if matcher is None:
            raise ValueError(f"The spec version {artifact.version_by_spec} is not supported! ")

        selected_version = None
        for version in versions:
            # On ties (for example 1.0 and 1.0.0) the version listed last in the metadata wins.
            if matcher(version) and (
                selected_version is None or compare_maven_versions(version, selected_version) >= 0
            ):
                selected_version = version

        if selected_version is None:
            raise ValueError(f"No version found with this spec version: {artifact.version_by_spec}")

        return selected_version

    def find_latest_version_available(self, artifact):
        if self.latest_version_found:
            return self.latest_version_found
        path = f"/{artifact.path(False)}/{self.metadata_file_name}"
        content = self._getContent(self.base + path, f"Failed to retrieve the maven metadata file: {path}")
        xml = etree.fromstring(content)
        v = xml.xpath("/metadata/versioning/versions/version[last()]/text()")
        if v:
            self.latest_version_found = v[0]
            return v[0]

    def find_uri_for_artifact(self, artifact):
        if artifact.version_by_spec:
            artifact.version = self.find_version_by_spec(artifact)

        if artifact.version == "latest":
            artifact.version = self.find_latest_version_available(artifact)

        if artifact.is_snapshot():
            if self.local:
                return self._uri_for_artifact(artifact, artifact.version)
            path = f"/{artifact.path()}/{self.metadata_file_name}"
            content = self._getContent(self.base + path, f"Failed to retrieve the maven metadata file: {path}")
            xml = etree.fromstring(content)

            candidates = []
            for snapshot_artifact in xml.xpath("/metadata/versioning/snapshotVersions/snapshotVersion"):
                classifier = snapshot_artifact.xpath("classifier/text()")
                extension = snapshot_artifact.xpath("extension/text()")
                if (classifier[0] if classifier else "") == artifact.classifier and (
                    extension[0] if extension else ""
                ) == artifact.extension:
                    value = snapshot_artifact.xpath("value/text()")
                    updated = snapshot_artifact.xpath("updated/text()")
                    if value:
                        candidates.append((updated[0] if updated else "", value[0]))
            if candidates:
                # updated is yyyymmddHHMMSS, so lexical max == newest
                return self._uri_for_artifact(artifact, max(candidates, key=lambda item: item[0])[1])
            timestamp_xmlpath = xml.xpath("/metadata/versioning/snapshot/timestamp/text()")
            build_number_xmlpath = xml.xpath("/metadata/versioning/snapshot/buildNumber/text()")
            if timestamp_xmlpath and build_number_xmlpath:
                timestamp = timestamp_xmlpath[0]
                build_number = build_number_xmlpath[0]
                return self._uri_for_artifact(
                    artifact, artifact.version.replace("SNAPSHOT", f"{timestamp}-{build_number}")
                )

        return self._uri_for_artifact(artifact, artifact.version)

    def _uri_for_artifact(self, artifact, version=None):
        if artifact.is_snapshot() and not version:
            raise ValueError(f"Expected uniqueversion for snapshot artifact {artifact}")
        elif not artifact.is_snapshot():
            version = artifact.version
        if artifact.classifier:
            return posixpath.join(
                self.base,
                artifact.path(),
                f"{artifact.artifact_id}-{version}-{artifact.classifier}.{artifact.extension}",
            )

        return posixpath.join(self.base, artifact.path(), f"{artifact.artifact_id}-{version}.{artifact.extension}")

    # for small files, directly get the full content
    def _getContent(self, url, failmsg, force=True):
        if self.local:
            parsed_url = urlparse(url)
            if os.path.isfile(parsed_url.path):
                with open(parsed_url.path, "rb") as f:
                    return f.read()
            if force:
                raise ValueError(f"{failmsg} because can not find file: {url}")
            return None
        response = self._request(url, failmsg, force)
        if response:
            return response.read()
        return None

    # only for HTTP request
    def _request(self, url, failmsg, force=True):
        url_to_use = url
        parsed_url = urlparse(url)

        if parsed_url.scheme == "s3":
            parsed_url = urlparse(url)
            bucket_name = parsed_url.netloc
            key_name = parsed_url.path[1:]
            client = boto3.client(
                "s3",
                aws_access_key_id=self.module.params["username"],
                aws_secret_access_key=self.module.params["password"],
            )
            url_to_use = client.generate_presigned_url(
                "get_object", Params={"Bucket": bucket_name, "Key": key_name}, ExpiresIn=10
            )

        req_timeout = self.module.params["timeout"]

        # Hack to add parameters in the way that fetch_url expects
        self.module.params["url_username"] = self.module.params["username"]
        self.module.params["url_password"] = self.module.params["password"]
        self.module.params["http_agent"] = self.user_agent

        kwargs = {}
        if self.module.params["unredirected_headers"]:
            kwargs["unredirected_headers"] = self.module.params["unredirected_headers"]

        response, info = fetch_url(self.module, url_to_use, timeout=req_timeout, headers=self.headers, **kwargs)

        if info["status"] == 200:
            return response
        if force:
            raise ValueError(f"{failmsg} because of {info['msg']}for URL {url_to_use}")
        return None

    def download(self, tmpdir, artifact, verify_download, filename=None, checksum_alg="md5"):
        if (not artifact.version and not artifact.version_by_spec) or artifact.version == "latest":
            artifact = Artifact(
                artifact.group_id,
                artifact.artifact_id,
                self.find_latest_version_available(artifact),
                None,
                artifact.classifier,
                artifact.extension,
            )
        url = self.find_uri_for_artifact(artifact)
        tempfd, tempname = tempfile.mkstemp(dir=tmpdir)

        try:
            # copy to temp file
            if self.local:
                parsed_url = urlparse(url)
                if os.path.isfile(parsed_url.path):
                    shutil.copy2(parsed_url.path, tempname)
                else:
                    return f"Can not find local file: {parsed_url.path}"
            else:
                response = self._request(url, f"Failed to download artifact {artifact}")
                with os.fdopen(tempfd, "wb") as f:
                    shutil.copyfileobj(response, f)

            if verify_download:
                invalid_checksum = self.is_invalid_checksum(tempname, url, checksum_alg)
                if invalid_checksum:
                    # if verify_change was set, the previous file would be deleted
                    os.remove(tempname)
                    return invalid_checksum
        except Exception as e:
            os.remove(tempname)
            raise e

        # all good, now copy temp file to target
        shutil.move(tempname, artifact.get_filename(filename))
        return None

    def is_invalid_checksum(self, file, remote_url, checksum_alg="md5"):
        if os.path.exists(file):
            local_checksum = self._local_checksum(checksum_alg, file)
            if self.local:
                parsed_url = urlparse(remote_url)
                remote_checksum = self._local_checksum(checksum_alg, parsed_url.path)
            else:
                try:
                    remote_checksum = to_text(
                        self._getContent(f"{remote_url}.{checksum_alg}", "Failed to retrieve checksum", False),
                        errors="strict",
                    )
                except UnicodeError as e:
                    return f"Cannot retrieve a valid {checksum_alg} checksum from {remote_url}: {e}"
                if not remote_checksum:
                    return f"Cannot find {checksum_alg} checksum from {remote_url}"
            try:
                # Check if remote checksum only contains the digest or the digest + filename
                _remote_checksum = remote_checksum.split(None, 1)[0]
                remote_checksum = _remote_checksum
                # remote_checksum is empty so we continue and keep original checksum string
                # This should not happen since we check for remote_checksum before
            except IndexError:
                pass
            if local_checksum.lower() == remote_checksum.lower():
                return None
            else:
                return (
                    f"Checksum does not match: we computed {local_checksum} but the repository states {remote_checksum}"
                )

        return f"Path does not exist: {file}"

    def _local_checksum(self, checksum_alg, file):
        if checksum_alg.lower() == "md5":
            hash = hashlib.md5()
        elif checksum_alg.lower() == "sha1":
            hash = hashlib.sha1()
        elif checksum_alg.lower() == "sha256":
            hash = hashlib.sha256()
        elif checksum_alg.lower() == "sha512":
            hash = hashlib.sha512()
        else:
            raise ValueError(f"Unknown checksum_alg {checksum_alg}")
        with open(file, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                hash.update(chunk)
        return hash.hexdigest()


def _should_keep_version_in_filename(keep_name, keep_name_only_when_resolved, version_resolved_dynamically):
    if version_resolved_dynamically:
        return keep_name
    if keep_name_only_when_resolved:
        return True
    return keep_name


def main():
    module = AnsibleModule(
        argument_spec=dict(
            group_id=dict(required=True),
            artifact_id=dict(required=True),
            version=dict(),
            version_by_spec=dict(),
            classifier=dict(default=""),
            extension=dict(default="jar"),
            repository_url=dict(default="https://repo1.maven.org/maven2"),
            username=dict(aliases=["aws_secret_key"]),
            password=dict(no_log=True, aliases=["aws_secret_access_key"]),
            headers=dict(type="dict"),
            force_basic_auth=dict(default=False, type="bool"),
            state=dict(default="present", choices=["present", "absent"]),
            timeout=dict(default=10, type="int"),
            dest=dict(type="path", required=True),
            validate_certs=dict(default=True, type="bool"),
            client_cert=dict(type="path"),
            client_key=dict(type="path"),
            keep_name=dict(default=False, type="bool"),
            keep_name_only_when_resolved=dict(default=False, type="bool"),
            verify_checksum=dict(default="download", choices=["never", "download", "change", "always"]),
            checksum_alg=dict(default="md5", choices=["md5", "sha1", "sha256", "sha512"]),
            unredirected_headers=dict(type="list", elements="str", default=["Authorization", "Cookie"]),
            directory_mode=dict(type="str"),
        ),
        add_file_common_args=True,
        mutually_exclusive=([("version", "version_by_spec")]),
    )

    if not HAS_LXML_ETREE:
        module.fail_json(msg=missing_required_lib("lxml"), exception=LXML_ETREE_IMP_ERR)

    repository_url = module.params["repository_url"]
    if not repository_url:
        repository_url = "https://repo1.maven.org/maven2"
    try:
        parsed_url = urlparse(repository_url)
    except AttributeError as e:
        module.fail_json(msg=f"url parsing went wrong {e}")

    local = parsed_url.scheme == "file"

    if parsed_url.scheme == "s3" and not HAS_BOTO:
        module.fail_json(
            msg=missing_required_lib("boto3", reason="when using s3:// repository URLs"), exception=BOTO_IMP_ERR
        )

    group_id = module.params["group_id"]
    artifact_id = module.params["artifact_id"]
    version = module.params["version"]
    version_by_spec = module.params["version_by_spec"]
    classifier = module.params["classifier"]
    extension = module.params["extension"]
    headers = module.params["headers"]
    state = module.params["state"]
    dest = module.params["dest"]
    b_dest = to_bytes(dest, errors="surrogate_or_strict")
    keep_name = module.params["keep_name"]
    keep_name_only_when_resolved = module.params["keep_name_only_when_resolved"]
    verify_checksum = module.params["verify_checksum"]
    verify_download = verify_checksum in ["download", "always"]
    verify_change = verify_checksum in ["change", "always"]
    checksum_alg = module.params["checksum_alg"]

    downloader = MavenDownloader(module, repository_url, local, headers)

    if not version_by_spec and not version:
        version = "latest"

    if not group_id:
        module.fail_json(msg="group_id must be set")
    if not artifact_id:
        module.fail_json(msg="artifact_id must be set")

    artifact = Artifact(group_id, artifact_id, version, version_by_spec, classifier, extension)

    changed = False
    prev_state = "absent"

    if dest.endswith(os.sep):
        b_dest = to_bytes(dest, errors="surrogate_or_strict")
        if not os.path.exists(b_dest):
            (pre_existing_dir, new_directory_list) = split_pre_existing_dir(dest)
            os.makedirs(b_dest)
            directory_args = module.load_file_common_arguments(module.params)
            directory_mode = module.params["directory_mode"]
            if directory_mode is not None:
                directory_args["mode"] = directory_mode
            else:
                directory_args["mode"] = None
            changed = adjust_recursive_directory_permissions(
                pre_existing_dir, new_directory_list, module, directory_args, changed
            )

    if os.path.isdir(b_dest):
        version_part = version
        version_resolved_dynamically = version == "latest" or bool(version_by_spec)
        if version == "latest":
            version_part = downloader.find_latest_version_available(artifact)
        elif version_by_spec:
            version_part = downloader.find_version_by_spec(artifact)

        keep_version = _should_keep_version_in_filename(
            keep_name, keep_name_only_when_resolved, version_resolved_dynamically
        )
        filename = f"{artifact_id}{(f'-{version_part}' if keep_version else '')}{(f'-{classifier}' if classifier else '')}.{extension}"
        dest = posixpath.join(dest, filename)

        b_dest = to_bytes(dest, errors="surrogate_or_strict")

    if os.path.lexists(b_dest) and (
        (not verify_change)
        or not downloader.is_invalid_checksum(dest, downloader.find_uri_for_artifact(artifact), checksum_alg)
    ):
        prev_state = "present"

    if prev_state == "absent":
        try:
            download_error = downloader.download(module.tmpdir, artifact, verify_download, b_dest, checksum_alg)
            if download_error is None:
                changed = True
            else:
                module.fail_json(msg=f"Cannot retrieve the artifact to destination: {download_error}")
        except ValueError as e:
            module.fail_json(msg=e.args[0])

    file_args = module.load_file_common_arguments(module.params, path=dest)
    changed = module.set_fs_attributes_if_different(file_args, changed)
    if changed:
        module.exit_json(
            state=state,
            dest=dest,
            group_id=group_id,
            artifact_id=artifact_id,
            version=version,
            classifier=classifier,
            extension=extension,
            repository_url=repository_url,
            changed=changed,
        )
    else:
        module.exit_json(state=state, dest=dest, changed=changed)


if __name__ == "__main__":
    main()
