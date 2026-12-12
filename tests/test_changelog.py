"""The changelog must agree with the manifests.

A release bump that forgets the changelog is the same defect as a doc that
describes retired behaviour: the file stays readable and becomes wrong. This
pins the newest released heading to the version every portable manifest
carries, so `test_every_manifest_carries_one_version` and this test fail
together on a half-done bump.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CHANGELOG = REPO / "CHANGELOG.md"

_RELEASED = re.compile(r"^## \[(\d+\.\d+\.\d+)\] - (\d{4}-\d{2}-\d{2})$", re.M)


def _changelog() -> str:
    assert CHANGELOG.is_file(), "CHANGELOG.md is missing"
    return CHANGELOG.read_text(encoding="utf-8")


def _released_versions() -> list[tuple[str, str]]:
    return _RELEASED.findall(_changelog())


def test_changelog_headings_are_well_formed():
    found = _released_versions()
    assert found, "no '## [x.y.z] - YYYY-MM-DD' heading found"


def test_newest_release_matches_the_manifests():
    version = json.loads((REPO / "plugin.json").read_text())["version"]
    newest, _date = _released_versions()[0]  # headings are newest-first
    assert newest == version, (
        f"CHANGELOG's newest release is {newest} but plugin.json is {version}; "
        "bump the changelog with the manifests"
    )


def test_native_plugin_version_is_not_ahead_of_the_release():
    # The native hook has its own 0.1.x line; it may lag the portable plugin
    # but must never claim a version the portable plugin has not reached.
    def parse(text: str) -> str:
        for line in text.splitlines():
            if line.startswith("version:"):
                return line.split(":", 1)[1].strip()
        raise AssertionError("no version: line in plugin.yaml")

    native = parse((REPO / "native" / "skill-router" / "plugin.yaml").read_text())
    portable = json.loads((REPO / "plugin.json").read_text())["version"]
    n_major, n_minor = (int(p) for p in native.split(".")[:2])
    p_major, p_minor = (int(p) for p in portable.split(".")[:2])
    assert (n_major, n_minor) <= (p_major, p_minor), (native, portable)


def test_changelog_is_linked_from_the_readme():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "](CHANGELOG.md)" in readme, "README's documentation table must link the changelog"
