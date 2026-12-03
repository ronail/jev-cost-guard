# Configuration & Providers

`mcp/jev/server.py` is a zero-dependency (pure stdlib, no `pip`) MCP stdio server. It is **dual-frame**: it answers both `Content-Length`-framed requests (Claude Code, Codex — strict MCP clients) and newline-delimited JSON (Hermes' client), so the same server loads in every harness with no fork.

It also exposes a one-shot CLI (`--verdict`, `--set-key`, `--key-status`, `--clear-key`) used by hooks and setup scripts.

---

## Provider Selection & Routing

The server talks to TypeSafe, OpenCode Zen, or Liquid AI directly — never the agent's own provider — using System One decision models with the same typed answer shape.

- **TypeSafe (primary when `TYPESAFE_API_KEY` is set):** calls `https://api.typesafe.ai/v1/systemone`, pinned by default to `jev-1.13.0`, using `Bearer $TYPESAFE_API_KEY` and standard JSON headers.
- **OpenCode Zen (default when no TypeSafe key is set):** uses `JEV_MODEL` (default `jev-1.13-free`) at `JEV_ENDPOINT` (default `https://opencode.ai/zen/v1/systemone`). Supports `OPENCODE_ZEN_API_KEY` or the keyless free tier (`Bearer public`).
- **Liquid `d1.2` (explicit or backup):** not auto-selected as a primary. Force it for experiments with `JEV_PROVIDER=liquid`, or let it serve as the second paid fallback (`LIQUID_API_KEY`).

Force any route explicitly with `JEV_PROVIDER=typesafe|opencode|liquid`. No browser, OAuth, or device-flow is used.

### Paid Fallback Order

On OpenCode free-tier exhaustion (HTTP 429/403 with a real key), the paid fallback order is:

**TypeSafe `jev-1.13.0` → Liquid `d1.2` → OpenCode paid `jev-1.13`**

TypeSafe stays first because an A/B evaluation found Liquid's ranking drift too large to use as the primary; see [`liquid-d1.2-evaluation.md`](liquid-d1.2-evaluation.md). Set `JEV_FALLBACK_TO_PAID=0` to fail open instead of retrying paid tiers; keyless `Bearer public` never falls back.

---

## Credential Resolution

1. `TYPESAFE_API_KEY` (or `OPENCODE_ZEN_API_KEY` / `LIQUID_API_KEY`) in the process environment
2. `JEV_API_KEY_FILE` (explicit path to a `0600` key file)
3. `$PLUGIN_DATA/api_key` (host-managed per-plugin data directory, Agent Plugins spec §9.1)
4. Hermes profile `.env`: `~/.hermes/.env` first (shared across profiles), then the active profile `.env` (only when running under Hermes)
5. Keyless OpenCode Zen free relay (`Bearer public`)

> A generic MCP host (Claude Code, Codex, Antigravity) reads only its own config env and `$PLUGIN_DATA` — with no Hermes vars set, the server never reads a Hermes profile.

There is no global `~/.config/jev/api_key` fallback on purpose, so every stored credential is attributable to an owning application. If an older install left a file there, `--key-status` reports it as `legacy_file` and `--clear-key` deletes it.

---

## Environment Variables

| env | default | note |
|---|---|---|
| `JEV_PROVIDER` | *(auto)* | `typesafe` when `TYPESAFE_API_KEY` is set, else `opencode`; `liquid` is explicit only |
| `JEV_MODEL` | `jev-1.13-free` / `jev-1.13.0` / `d1.2` | optional — default depends on the selected provider |
| `JEV_ENDPOINT` | `https://opencode.ai/zen/v1/systemone` | optional — TypeSafe: `https://api.typesafe.ai/v1/systemone`; Liquid: `https://api.liquid.ai/decisions/v1/systemone` |
| `TYPESAFE_API_KEY` | env (Hermes: `~/.hermes/.env`, then profile `.env`) | TypeSafe direct key — its presence selects TypeSafe; first paid fallback |
| `LIQUID_API_KEY` | env (Hermes: `~/.hermes/.env`, then profile `.env`) | enables Liquid `d1.2` as the second paid fallback or an explicit `JEV_PROVIDER=liquid` route |
| `OPENCODE_ZEN_API_KEY` | env (Hermes: `~/.hermes/.env`, then profile `.env`) | required for the real-key Zen relay path |
| `JEV_API_KEY_FILE` | *(unset)* | path to a `0600` TypeSafe key file when `$PLUGIN_DATA` is unavailable |
| `JEV_REQUIRE_TYPESAFE` | *(host-aware)* | `1` requires a TypeSafe key at runtime (auto-enabled on Codex plugin-loaded servers); `0` allows Zen fallback |
| `JEV_FALLBACK_TO_PAID` | `1` | on OpenCode free exhaustion, retry TypeSafe → Liquid → OpenCode paid; `0` fails open; no-key never falls back |
| `JEV_FALLBACK_MODEL` | `jev-1.13` | OpenCode paid model tried last, on the same key/endpoint/UA |
| `JEV_FALLBACK_LIQUID_MODEL` | `d1.2` | Liquid model used by the second fallback |
| `JEV_FIND_MAX_CALLS` | `12` | default `max_calls` for `jev_find` (hard cap `40`) |
| `JEV_DEBUG` | `0` | optional — `verbose` = print masked provider/key diagnostics (**not** `1`: MCP env values must be strings) |
| `JEV_ANALYTICS_DIR` | `$PLUGIN_DATA/analytics` → `~/.local/state/jev-cost-guard` | ledger dir; resolved the same way on both sides, and the server publishes its resolved path so `report` finds the file from another process |
| `JEV_CALL_LOG` | `$JEV_ANALYTICS_DIR/calls.jsonl` | optional — where analytics rows are appended (one JSON line per jev tool call) |

Auth modes and failure modes are also documented in [`../mcp/jev/env.example`](../mcp/jev/env.example) and the [`../mcp/jev/server.py`](../mcp/jev/server.py) docstring.

---

## Tool Thresholds & Caps

- **`jev_find(query, root, glob, threshold, max_calls)`**: Stage 1 is a free lexical prefilter (skips `.git`, `node_modules`, virtualenvs, build dirs, binaries). Stage 2 bills one `noul` call per candidate (`max_calls` default `12`, hard cap `40`). Use `dry_run: true` for free lexical ranking.
- **`jev_screen(paths | root+glob, task, max_files)`**: One request carries two `noul` questions per file (prompt injection + task relevance) in parallel. Defaults: `inject_threshold` `0.7`, `relevance_threshold` `0.3`. Returns `ADMIT` / `QUARANTINE` / `NOISE` with probabilities and never the file content.

---

## See Also

- [Back to README](../README.md)
- [Liquid `d1.2` Evaluation](liquid-d1.2-evaluation.md)
- [Token Savings & Benchmarks](token-savings.md)
