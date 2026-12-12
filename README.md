# jev-cost-guard

Token-economy guard for agent harnesses (**Hermes, Claude Code, Codex, and Antigravity**) packaged as a single **portable plugin** (skills + zero-dependency MCP server). It targets the two largest token leaks in long-running agent sessions:

1. **Fixed prompt bloat** (re-sent on every API call): tool schemas and the skills index are audited and kept lean by `jev-skill-gate` and `jev-prompt-budget-audit`.
2. **Tool-output bloat** (re-sent in the transcript): large files and command outputs are triaged **on demand** by a System One decision model (TypeSafe, OpenCode Zen, or Liquid `d1.2` as backup) through the `jev` MCP tools.

> **Why judge, not replace.** `jev` returns typed probability verdicts (`noul` / `choice` / `score`), never prose — so a verdict never silently replaces the bytes it judged, and context managers keep every retained line verbatim.

---

## Quick Start

Pick your harness:

| Harness | Install | Detailed Guide |
|---|---|---|
| **Hermes** | `hermes -p dev plugins install ronail/jev-cost-guard`<br>`hermes -p dev plugins enable jev-cost-guard`<br>`hermes -p dev mcp list` | [Configuration & Providers](docs/configuration.md) · [Native Skill Router](docs/hermes-skill-router.md) |
| **Claude Code** | `/plugin marketplace add ronail/jev-cost-guard`<br>`/plugin install jev-cost-guard@jev-cost-guard` | [Claude Code Guide](docs/claude-code.md) |
| **Codex** | `codex plugin marketplace add ronail/jev-cost-guard`<br>`codex plugin add jev-cost-guard@jev-cost-guard` | [Codex Guide](docs/codex.md) |
| **Antigravity** | `agy plugin validate .`<br>`agy plugin install .` | [Antigravity Guide](docs/antigravity.md) |

No key is required to try it out: without `TYPESAFE_API_KEY`, the MCP server defaults to the keyless OpenCode Zen free relay (`Bearer public`, `jev-1.13-free`). Set `TYPESAFE_API_KEY` (or run `python3 mcp/jev/server.py --set-key`) to route directly to TypeSafe (`jev-1.13.0`). See [Configuration & Providers](docs/configuration.md) for all env vars and fallback order.

---

## Skills

| skill | purpose |
|---|---|
| `jev-skill-gate` | keep the skills index ≤ ~2.5 KB (fat is re-sent every call) |
| `jev-context-economy` | per-turn hygiene: batch calls, grep-then-read, cap output |
| `jev-prompt-budget-audit` | fixed-prompt audit loop |
| `jev-context-firewall` | delegate bulk tool output off the main transcript |
| `jev-delegate-guard` | pick the leanest child profile; break-even gate |
| `jev-test-output-triage` | triaging test/log bloat |
| `jev-source-digest` | triaging web/page bloat |
| **`jev-analytics`** | opt-in per-turn cost report: tokens `jev` saved, what the verdict changed, and diff |
| **`jev-mcp-model-server`** | usage guide: driving the decision model (TypeSafe / Zen / Liquid backup) via MCP |

Skills are **harness-neutral by design** — they never shell out to another runtime's CLI and degrade to portable estimates when a harness has no native measurement. See [`docs/harness-adapters.md`](docs/harness-adapters.md), or run locally:

```sh
python3 scripts/prompt_budget.py --harness auto      # per-skill index cost, no CLI/lock/network
python3 scripts/check_harness_agnostic.py            # guards the no-cross-harness invariant
```

---

## MCP Tools

A pure-stdlib, dual-frame (`Content-Length` + newline-delimited JSON) stdio server in [`mcp/jev/server.py`](mcp/jev/server.py) exposing four tools:

| tool | what it does |
|---|---|
| `jev_find` | Two-stage file ranking (free lexical prefilter + per-candidate `noul` relevance) — returns **paths + probabilities**, never file bodies |
| `jev_screen` | Triages already-fetched content for prompt injection and task relevance — returns `ADMIT` / `QUARANTINE` / `NOISE`, never content |
| `jev_summarize` | Asks a binary `noul` success question over a tool-result body and returns a **~7–24 token verdict** |
| `jev_health` | Probes model reachability with a `noul` check |

**Providers & fallback:** `TYPESAFE_API_KEY` selects TypeSafe (`jev-1.13.0`); otherwise OpenCode Zen (`jev-1.13-free`) is used. On OpenCode free-tier exhaustion with a real key, the paid fallback order is **TypeSafe `jev-1.13.0` → Liquid `d1.2` → OpenCode paid `jev-1.13`**. See [Configuration & Providers](docs/configuration.md) and [Liquid `d1.2` Evaluation](docs/liquid-d1.2-evaluation.md).

---

## Optional Gates & Hooks

Because models rarely invoke `jev` tools unprompted, optional lifecycle hooks enforce or advise automatically (all fail-open, exiting `0` on errors):

- **`PostToolUse` soft verdict gate** — judges large tool outputs (`> 4000` chars) via `server.py --verdict` and injects a single advisory line without altering the output.
- **`PreToolUse` permission gate** — three-tier check (deterministic `RISK_BELTS` → single `jev` risk + destructiveness check → session cache) that honours human grant scopes; **audit-only by default**.
- **`Stop` completion gate** — verifies whether a closing completion claim matches the turn's run facts (edits vs. passing checks) before allowing a stop.

See [Gates & Hooks](docs/gates.md) for policy configuration, host differences, and verification commands. For prompt-time skill auto-routing in Hermes, see the optional [Native Skill Router (`native/skill-router`)](docs/hermes-skill-router.md).

---

## How It Saves Tokens

```mermaid
sequenceDiagram
  participant U as User
  participant M as Main Model
  participant J as "jev (Decision Model)"
  participant T as "Tools / Files"

  U->>M: Ask task
  opt Optional Skill Router (Hermes pre_llm_call / Antigravity PreInvocation)
    M->>J: Match live skill roster
    J-->>M: 1-line skill hint
  end
  opt Optional PreToolUse gate (risky commands)
    M->>J: RISK_BELTS + risk / destructiveness check
    J-->>M: allow / ask / deny
  end
  M->>J: jev_find / jev_screen / jev_summarize / jev_health
  J->>T: Read & score full bytes once (off-transcript)
  J-->>M: Typed verdict (~7-24 tok) + logs usage to jev-analytics
  M->>T: Read ONLY the matched lines verbatim
  opt Optional PostToolUse gate (output > 4,000 chars)
    T->>J: server.py --verdict
    J-->>M: 1 advisory line (output unchanged)
  end
  opt Optional Stop gate (completion check)
    M->>J: Closing claim + run facts (edits vs passing checks)
    J-->>M: Allow stop, or block/continue if unverified
  end
  M-->>U: Full-quality, verified answer (~5,000 tok body never bloats transcript)
```

```mermaid
flowchart TD
  Fixed["Fixed Prompt (Tools + Skills Index)"] --> PromptSkills["jev-skill-gate / jev-prompt-budget-audit"]
  PromptSkills --> Lean["Lean Fixed Prompt (<= 2.5 KB)"]
  Lean --> Main["Main Model (reads only needed lines verbatim)"]
  TurnSkills["Context & Triage Skills (context-economy, context-firewall, delegate-guard, test-output-triage, source-digest)"] --> Main
  Bloat["Large Tool Output / Files"] --> MCP["jev MCP (jev_find / jev_screen / jev_summarize / jev_health)"]
  MCP --> Providers["Providers & Fallback (TypeSafe jev-1.13.0 -> Liquid d1.2 -> OpenCode Zen)"]
  MCP --> Verdict["Typed Verdict (~7-24 tok)"]
  Verdict --> Main
  MCP --> Analytics["jev-analytics Ledger (calls.jsonl -> opt-in cost report)"]
  Router["Optional Skill Router (Hermes pre_llm_call / Antigravity PreInvocation)"] --> Main
  Main --> Gates["Optional Gates (PreToolUse / PostToolUse / Stop)"]
  Gates --> Verified["Safe commands, output verdicts & verified completion"]
```

A `jev_summarize` call reads a large result body **once** (`~(1.7 × body + ~280)` input tokens) and returns a constant **~24-token** `noul` verdict (of which the agent persists ~7 tokens). Instead of re-sending a ~5,000-token body across every subsequent turn, the transcript carries only the verdict:

- **Break-even:** ~2–3 subsequent model calls
- **Measured example:** a 4,000-char (~1,000-token) body carried across 5 later calls drops from ~5,000 tokens to ~2,105 tokens (**~2,900 tokens saved**)

See [Token Savings & Benchmarks](docs/token-savings.md) for the full measured tables and per-turn `jev-analytics` accounting.

---

## Documentation

| doc | contents |
|---|---|
| [Configuration & Providers](docs/configuration.md) | Provider routing, paid fallback order, credential resolution, and all env vars |
| [Gates & Hooks](docs/gates.md) | `PreToolUse`, `PostToolUse`, and `Stop` gates, grant scopes, and `gate-policy.json` |
| [Harness Adapters](docs/harness-adapters.md) | Capability → tool/command map across Hermes, Claude Code, Codex, and Antigravity |
| [Claude Code Guide](docs/claude-code.md) | Marketplace install, `userConfig` key dialog, manual install, and `PostToolUse` hook |
| [Codex Guide](docs/codex.md) | Marketplace install, `config.toml`, `PLUGIN_DATA` keys, approval gating, and config-layer hooks |
| [Antigravity Guide](docs/antigravity.md) | `agy plugin` layout, `hooks.json` traps, `PreInvocation` verdict gate, and `.agents/` install |
| [Native Skill Router](docs/hermes-skill-router.md) | Optional Hermes `pre_llm_call` skill-routing hook (`native/skill-router`) |
| [Token Savings & Benchmarks](docs/token-savings.md) | Measured `jev_summarize` benchmarks, fixed-prompt cuts, and `jev-analytics` |
| [Liquid `d1.2` Evaluation](docs/liquid-d1.2-evaluation.md) | Measured Liquid `d1.2` A/B comparison and TypeSafe-first fallback decision |
| [Decision Model Options](docs/decision-model-options.md) | Decision-model research & decision (2026-12-12): jev vs Liquid d1.3 vs Decider v1.3 vs Gemini, per-path verdict, A/B criteria |
| [Changelog](CHANGELOG.md) | Release notes, starting at `0.10.1` |

Licensed under [MIT](LICENSE).
