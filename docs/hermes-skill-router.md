# Native Skill-Routing Hook (`native/skill-router`, Hermes)

The portable plugin (`plugin.json` + `skills/` + `mcp/`) cannot see *when the model is about to answer* — it only reacts to tool calls or results. To gate a model call **before** it is made (so natural prompts route to `jev` tools without a manual `/jev` invocation), `jev-cost-guard` ships an optional **native** Hermes Python plugin under [`../native/skill-router/`](../native/skill-router/).

It mirrors the [`typesafe-skill-router`](https://github.com/DECRUX9812/typesafe-skill-router) pattern and is **shadow-first, fail-open** — it never rewrites a turn and never breaks one.

> The portable plugin is the **default** path and is unaffected by this native entry. Keep both enabled only if you want prompt-time auto-routing in addition to on-demand MCP tools.

---

## How It Runs

1. Registers a host `pre_llm_call` hook (`provides_hooks: [pre_llm_call]` requires a native `__init__.py` + `plugin.yaml`).
2. On each fresh user turn, asks **jev** via [`../mcp/jev/server.py`](../mcp/jev/server.py) (`_systemone_post`) which installed skill fits — sending **only** the live skill roster of the active profile (name + first 200 chars of each `description`, chunked at 240; shortlisted candidates also send the first 700 chars of `SKILL.md`). "Live" means what the profile can actually load: archived and cache directories are skipped, and sibling profiles are never scanned. No history, files, or credentials are sent.
3. If a skill passes the `gate` + `fits` thresholds, it logs the decision; in `live` mode it injects **one advisory line** naming the skill (the model still chooses whether to load it).

---

## Install & Enable

```sh
# from this repo checkout
hermes -p dev plugins install "$(pwd)/native/skill-router"
hermes -p dev plugins enable jev-cost-guard-skill-router
hermes -p dev plugins config jev-cost-guard-skill-router set enabled=true mode=live
```

No key is required for the Zen free tier (`Bearer public`, `jev-1.13-free`); `TYPESAFE_API_KEY` in the profile env switches to TypeSafe (`jev-1.13.0`). The hook reuses `mcp/jev/server.py` at the repo root, `JEV_SERVER_PATH`, or an installed `jev-cost-guard` plugin, and stays inert (fail-open) if none is found.

---

## Configuration

| key | default | meaning |
|---|---|---|
| `enabled` | `false` | master switch; nothing is sent anywhere until `true` |
| `mode` | `shadow` | `shadow` = decide + log, inject nothing; `live` = inject suggestion line; `off` = idle |
| `gate` | `0.30` | mean of gate Nouls (one inverted); below this, nothing is suggested |
| `fits` | `0.40` | winner's *"does this skill do the specific thing asked"* Noul; below this, no suggestion |
| `shortlist` | `3` | candidates whose `SKILL.md` excerpt is sent in the narrow request |
| `chunk` | `240` | skills per TypeSafe request (API caps a question at 255 options) |
| `excerpt` | `700` | first N chars of `SKILL.md` for shortlisted candidates |
| `suggest_chars` | `4000` | turns longer than this are left alone |
| `timeout` | `10.0` | TypeSafe wall-clock budget for one routing decision |
| `model` | *auto* | empty = `_resolve_jev_target` picks `jev-1.13.0` (TypeSafe) or `jev-1.13-free` (keyless Zen) |
| `roster_dir` | *auto* | comma-separated skill dirs; empty = the active profile's `<hermes_home>/skills` plus `<hermes_home>/plugins/*/skills`, skipping archived and cache dirs. Sibling profiles are never scanned |
| `cache_path` | *off* | JSON cache keyed by `mode|model|roster|turn` to skip repeat API calls |
| `log_path` | *off* | one line per routed turn |

---

## Verify (No Network)

```sh
cd native/skill-router
python -m pytest tests -q            # 18/18 offline probes (transport mocked)
hermes plugins validate .            # manifest parses; register() runs isolated
hermes -p dev plugins call jev-skill-router status
```

---

## See Also

- [Back to README](../README.md)
- [Configuration & Providers](configuration.md)
- [Harness Adapters](harness-adapters.md)
