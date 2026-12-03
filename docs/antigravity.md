# Antigravity Setup & Internals

The Antigravity App, IDE, and CLI (`agy`) load this repo as a single plugin: [`../plugin.json`](../plugin.json) + [`../mcp_config.json`](../mcp_config.json) + [`../skills/`](../skills/) + [`../hooks.json`](../hooks.json).

---

## Plugin Install & Validation

```sh
agy plugin validate .        # ✔ skills: 8 processed, ✔ mcpServers: 1 processed
agy plugin install .         # or: agy plugin install <path>@<marketplace>
agy plugin list --json       # components + install path under ~/.gemini/config/plugins/
```

Two measured details (verified on `agy` `1.2.12`):
- **MCP filename is `mcp_config.json`, not `mcp.json`.** Both files ship here for multi-host support (`mcp.json` for Hermes/portable, `mcp_config.json` for Antigravity).
- **Root `plugin.json` is what CLI reads;** [`.antigravity-plugin/plugin.json`](../.antigravity-plugin/plugin.json) carries App/IDE Marketplace metadata (`displayName`, `logo`, `suggestedPrompts`).

MCP tool names are namespaced by plugin: `jev-cost-guard_jev_jev_find` / `…_jev_summarize` / `…_jev_screen` / `…_jev_health`. Skills appear as slash commands (e.g. `/jev-skill-gate`).

### Setting Your Key

Antigravity exports `PLUGIN_ROOT` and `PLUGIN_DATA` to every plugin MCP server:

```sh
PLUGIN_DATA=<the plugin data directory> python3 <plugin-root>/mcp/jev/server.py --set-key
```

With no key, the server uses the keyless OpenCode Zen relay (`Bearer public`, `jev-1.13-free`).

### Expected `agy plugin validate` Warnings

Because this repo serves four hosts from one tree, `agy plugin validate .` prints four expected warnings for the other hosts' files:
- `.mcp.json` (Claude Code)
- `hooks/hooks.json` (Claude Code)
- `mcp.json` (Hermes/portable)
- `plugin.json` vs `.antigravity-plugin/plugin.json`

Validation still passes (`skills 8 · hooks 1 · mcpServers 1`).

---

## Hooks in Antigravity

Unlike Codex, Antigravity fires all six events (`SessionStart` → `PreInvocation` → `PreToolUse` → `PostToolUse` → `PostInvocation` → `Stop`) directly from the plugin's root [`../hooks.json`](../hooks.json) with no `/hooks` trust step.

### Payload Keys (Verified on `agy` `1.2.12`)

| event | keys |
|---|---|
| `SessionStart` | `conversationId`, `workspacePaths`, `transcriptPath`, `artifactDirectoryPath`, `modelName` |
| `PreToolUse` | `toolCall{name,args}`, `stepIdx`, + common |
| `PostToolUse` | `toolCall{name,args}`, `stepIdx`, `error`, `lastUserInput`, + common |
| `PreInvocation` / `PostInvocation` | `invocationNum`, `initialNumSteps`, + common |
| `Stop` | `executionNum`, `terminationReason`, `fullyIdle`, `error`, + common |

### Three Traps to Know

1. **`${PLUGIN_ROOT}` is not expanded in hook commands.** Antigravity runs hooks with `cwd` set to the plugin root and no plugin env vars, so `hooks.json` uses relative paths (`python3 "./hooks/x.py"`). (`PLUGIN_ROOT` *is* exported to MCP servers.)
2. **`PreToolUse` must answer `{"decision": …}`.** Returning `{}` is treated as a **deny**.
3. **CLI vs. App/IDE tool names differ.** CLI sends `name: "read_file"` with `args.Path` (App/IDE docs say `view_file` with `args.AbsolutePath`) and MCP calls arrive as `name: "call_mcp_tool"` with `args.ServerName` + `args.ToolName`. Matchers should use `.*` or cover both.

### Verdict Gate (`PreInvocation`)

Antigravity's `PostToolUse` carries no tool output, so [`../hooks/antigravity-jev-verdict.py`](../hooks/antigravity-jev-verdict.py) runs on `PreInvocation`:
1. Reads `transcriptPath`, collects `GENERIC` tool-result rows newer than the last judged step (only after model turns with `tool_calls`).
2. Picks the **single largest** output above `JEV_VERDICT_THRESHOLD_CHARS` (`4000`).
3. Calls `mcp/jev/server.py --verdict` once and injects one line via `injectSteps[].ephemeralMessage`.

State is tracked per conversation under `$TMPDIR/jev-agy-verdict` (`JEV_AGY_STATE_DIR`). jev's own MCP results are never judged, and all failures exit `0`.

### Optional Skill Hint (`PreInvocation`, Disabled by Default)

[`../hooks/antigravity-jev-route.py`](../hooks/antigravity-jev-route.py) reads the last `USER_INPUT` on `PreInvocation` `#0`, ranks the live roster (deterministic, zero jev calls), and injects one hint line. It ships `"enabled": false` in `hooks.json`; set `"enabled": true` under `jev-skill-hint` to enable.

---

## Workspace Install (No Plugin)

Antigravity also reads workspace-scoped `.agents/` files. Merge into an existing workspace without touching other servers/hooks:

```sh
python3 scripts/install-antigravity.py                    # cwd as the workspace
python3 scripts/install-antigravity.py --workspace ~/app --no-hook
```

This writes `.agents/mcp_config.json` (absolute path) and `.agents/hooks.json`.

### Measure the Roster

```sh
python3 scripts/prompt_budget.py --harness antigravity
```

---

## See Also

- [Back to README](../README.md)
- [Configuration & Providers](configuration.md)
- [Gates & Hooks](gates.md)
- [Harness Adapters](harness-adapters.md)
