# Changelog

All notable changes to `jev-cost-guard`.

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning: [SemVer](https://semver.org/spec/v2.0.0.html) — `MAJOR` for a change
that breaks an install or a config, `MINOR` for a new tool, skill, or hook,
`PATCH` for a fix to shipped behaviour.

Entries begin at `0.10.1`. The project shipped without tags or a changelog
before that release, so earlier work lives in the commit log and merged pull
requests rather than a reconstruction here. Releases are identified by version
and date; the repository is untagged as of `0.10.1`.

## [0.10.1] - 2026-12-12

### Fixed

- `native/skill-router`: the `pre_llm_call` roster no longer offers skills the
  active profile cannot load. Skills under an archived or cache directory
  (`.archive`, `.curator_backups`, …) are skipped, and sibling profiles on disk
  are no longer scanned. On a 7-profile install the roster went 138 → 99 names;
  on a root home, 333 → 115. Every dropped name was archived — no live skill was
  lost. (#44, #45)

### Changed

- Portable manifests `0.10.0` → `0.10.1` (Hermes / Claude Code / Codex /
  Antigravity, kept in lockstep by `tests/test_antigravity_packaging.py`).
- `native/skill-router` plugin `0.1.0` → `0.1.1`.
- `roster_dir` is documented as the live roster it now is, in both
  `docs/hermes-skill-router.md` and the `plugin.yaml` description; the verify
  block names the current 18 offline probes.

### Added

- Roster regression tests for `native/skill-router`: archived skills, other
  dot-directories, profile scoping, root-home resolution, plugin skill roots,
  the `roster_dir` override, and excerpt lookup. The suite is at 249 tests.
