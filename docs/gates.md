# Gates & Hooks (`PreToolUse`, `PostToolUse`, `Stop`)

jev-cost-guard ships optional lifecycle hooks for **Claude Code**, **Codex**, and **Antigravity**. All gates are fail-open (exit `0` on errors, timeouts, or missing keys) and share one policy file: [`../hooks/gate-policy.json`](../hooks/gate-policy.json).

---

## 1. `PostToolUse` Soft Verdict Gate

- **Claude Code / Codex:** [`../hooks/claude-codex-jev-verdict.py`](../hooks/claude-codex-jev-verdict.py) (matches `Bash|exec|apply_patch|Edit|Write`).
- **Antigravity:** [`../hooks/antigravity-jev-verdict.py`](../hooks/antigravity-jev-verdict.py) (runs on `PreInvocation`, reading `GENERIC` tool-result rows from the transcript; see [Antigravity Guide](antigravity.md)).

When a tool output exceeds `JEV_VERDICT_THRESHOLD_CHARS` (`4000`), the hook pipes it to `mcp/jev/server.py --verdict` (a one-shot CLI — no MCP server is hosted in the hook) and injects one advisory line:

```text
[jev] Bash: 4100 chars judged, noul=0.1 -> likely-failure
      (model=jev-1.13.0, endpoint=https://api.typesafe.ai/v1/systemone).
      Advisory only — the tool output above is unchanged; …
```

The original tool output is untouched, and the hook always exits `0`.

### Quick Verification

```sh
printf '{"tool_name":"bash","tool_result":{"output":"%s"}}' "$(python3 -c "print('x'*8000)")" \
  | JEV_VERDICT_THRESHOLD_CHARS=1 python3 hooks/claude-codex-jev-verdict.py
```

Prints `[jev-gate] bash: ...` and exits `0` regardless of the jev outcome.

---

## 2. `PreToolUse` Permission Gate

`PostToolUse` answers *"was that output good?"* after bytes are already paid for. `PreToolUse` ([`../hooks/pretool-gate.py`](../hooks/pretool-gate.py)) answers **should this command run at all** — and it is **audit-only by default**.

### Three Tiers (Cheapest First)

| tier | what it is | cost |
|---|---|---|
| 0 | deterministic belts (`RISK_BELTS`: recursive delete, history rewrite, `DROP TABLE`, `dd of=`, global install, publish/deploy, remote copy, network upload, pipe-to-shell, `sudo`, container/system wipe, credential read) | free — routine commands (`npm test`, `git status`, `rg`) never leave this tier |
| 1 | one jev request, two questions: a `choice` risk call (`allow` / `ask` / `deny`) + a `noul` *"destroys state outside the working tree?"* cross-check | ~1 s, one request, only for commands tier 0 flagged |
| 2 | session-scoped cache (`session` + `cwd` in key, 24 h pruning) + a 12,000-char state cap | `ask`/`deny` is not re-asked in the same place; `allow` is judged again every time; oversized commands are answered locally |

### Invariants

- **Jev may only narrow.** A confident `allow` returns *nothing*, so the harness's own permission flow still applies. `allowMode: "passthrough"` is the default; `"allow"` is opt-in.
- **A hard action needs a decisive answer.** Below the confidence bar (`0.70`), every answer degrades to `ask`; a `noul destructive` of `0.50` or more forces `ask` even when `choice` said `allow`.

### Audit vs. Enforce Mode

Audit mode judges for real, writes one line to `$TMPDIR/jev-gate/decisions.jsonl` (`JEV_GATE_STATE_DIR`), and never touches the turn:

```json
{"gate":"pre_tool","host":"claude","tool":"Bash","decision":"ask","source":"jev",
 "belts":["recursive delete","delete without recycle"],"command_prefix":"rm -rf ./build …",
 "reason":"worth a human glance (100% confidence, 95% destructive).","mode":"audit",
 "answers":{"risk":{"choice":"ask","confidence":1.0},"destructive":{"noul":0.95}}}
```

Flip to enforcement in [`../hooks/gate-policy.json`](../hooks/gate-policy.json) (`"mode": "enforce"`), or per shell with `JEV_GATE_MODE=enforce`:

```text
Claude Code / Codex   {"hookSpecificOutput":{"hookEventName":"PreToolUse",
                       "permissionDecision":"ask","permissionDecisionReason":"jev: …"}}
Antigravity           {"decision":"ask","reason":"jev: …"}
```

Codex has no `ask` on `PreToolUse`, so set `JEV_GATE_HOST=codex` there: `ask` becomes a `systemMessage` (pass through with the concern surfaced) and `deny` stays a denial.

### Approval Grant-Scope Honoring

[`../hooks/lib/approvals.py`](../hooks/lib/approvals.py) reads the transcript tail after a tool runs so an approval is honoured for the exact scope the human granted:

| recorded in the transcript (Claude Code) | meaning | reused? |
|---|---|---|
| `{"source":"user_temporary","grantScope":"once"}` | yes, this once | **no** — repeat asks again |
| `{"source":"user_temporary"}` | yes, don't ask again this session | **yes** — scoped to `session` + `cwd` + command |
| `{"source":"user_permanent","ruleSource":"localSettings"}` | always allow (persisted) | **yes** |
| `{"source":"config","reasonType":"classifier"}` | rule or classifier said yes; no human asked | **no** — no human, no grant |
| `{"decision":"reject", …}` | no | never — a refusal cannot be laundered |

`grantScope` is an internal field; if a future release renames it, the gate degrades to always-asking rather than always-allowing.

**Host differences (measured):**

| host | pre-tool `ask` | grant scope readable | behaviour |
|---|---|---|---|
| **Claude Code** | `PreToolUse` | **yes** — `permissionDecision.source` / `grantScope` | one-shot is never remembered; session/always is honoured |
| **Codex** | `PreToolUse` | no — rollouts carry `approval_policy`, not per-call grant | run recorded without a scope (`PostToolUse`) |
| **Antigravity** | `PreToolUse` | no — transcript has no permission rows | recorded without a scope (`jev-post-tool`) |
| **Hermes** | none — `pre_tool_call` cannot *ask* | n/a | gates stay advisory |

`cache.approvalScope` in `hooks/gate-policy.json` controls scope-less records: `"session"` (shipped default) counts any recorded run; `"host"` requires a named harness grant (so Codex/Antigravity keep asking). `cache.honorApprovals: false` disables caching everywhere, and `bypassPermissions` never records grants.

---

## 3. `Stop` Completion Gate

[`../hooks/stop-gate.py`](../hooks/stop-gate.py) asks one `noul` — *does this closing message claim completion the run facts do not support?* — after establishing run facts locally first (transcript normalization in [`../hooks/lib/transcript.py`](../hooks/lib/transcript.py), pure rules in [`../hooks/lib/gates.py`](../hooks/lib/gates.py)):

| order | check | outcome |
|---|---|---|
| 1 | no edits this turn | allow the stop |
| 2 | a check **passed after the last edit** | allow — verified |
| 3 | the message claims nothing (`DONE_HINT`) | allow — not a completion claim |
| 4 | otherwise | one jev `noul`; block only if `noul ≥ 0.70` **and** confidence `≥ 0.70` |

Checks are judged by their **output** (`check_outcome()`), not exit status, and failure wins over success (`"40 passed, 3 failed"` is a failure). Confidence is derived as `|2p−1|` (`confidence_of()`).

Loop guards: `stop_hook_active` (Claude Code), `terminationReason: error|max_steps_exceeded` and `fullyIdle: false` (Antigravity), a 60 s cooldown, and at most 3 blocks per session.

Enforcement speaks `{"decision":"block","reason":…}` on Claude Code / Codex and `{"decision":"continue","reason":…}` on Antigravity.

> **Hermes has no equivalent.** `agent_loop_stopped` is an observer whose return value is ignored, so this gate degrades to advice on the next turn (`pre_llm_call`) rather than blocking. See [Harness Adapters](harness-adapters.md).

---

## See Also

- [Back to README](../README.md)
- [Claude Code Guide](claude-code.md)
- [Codex Guide](codex.md)
- [Antigravity Guide](antigravity.md)
