# Codex Setup & Internals

This repo is a Codex marketplace — Codex reads `.claude-plugin/marketplace.json`, so no extra catalog file is needed.

`<repo>` below is your local clone of `https://github.com/ronail/jev-cost-guard`.

---

## Plugin Marketplace Install

```sh
codex plugin marketplace add ronail/jev-cost-guard
codex plugin add jev-cost-guard@jev-cost-guard
codex plugin list     # jev-cost-guard   installed, enabled
codex mcp list        # jev -> mcp/jev/server.py
```

The plugin manifest deliberately carries **no** `env_vars` and no `${…}` placeholders: Codex validates `mcp.json` against the plugin schema (an `env_vars` key makes it drop the server silently, and `${VAR}` is not expanded inside `env`). Keys therefore belong in `~/.codex/config.toml` or `$PLUGIN_DATA/api_key`.

---

## Codex Desktop App & `~/.codex/config.toml`

The ChatGPT desktop app, Codex CLI, and IDE extension share `~/.codex/config.toml` (and **Settings → Integrations → Plugins → MCPs**):

1. **Settings → Integrations → Plugins → MCPs**
2. Add a server: name `jev`, transport **STDIO**, command `python3`, argument `<repo>/mcp/jev/server.py`
3. Add env vars `TYPESAFE_API_KEY` (your key) and `JEV_REQUIRE_TYPESAFE` (`1`)
4. **Restart**

Or add directly to `~/.codex/config.toml`:

```toml
[mcp_servers.jev.env]
TYPESAFE_API_KEY = "ts-…"
JEV_REQUIRE_TYPESAFE = "1"
```

### Editable Server vs. Read-Only Plugin Entry

A plugin-declared server appears under **MCPs → From plugins** (read-only). For an editable entry under **MCPs → Servers**, register it in `~/.codex/config.toml` and disable the plugin's copy so you don't get two:

```toml
[plugins."jev-cost-guard@jev-cost-guard".mcp_servers.jev]
enabled = false

[mcp_servers.jev]
command = "python3"
args = ["<repo>/mcp/jev/server.py"]
env_vars = ["TYPESAFE_API_KEY"]

[mcp_servers.jev.env]
JEV_REQUIRE_TYPESAFE = "1"
```

Two caveats for the desktop app: re-saving from the UI can drop hand-added tables, and GUI-launched apps don't read your shell profile so `env_vars` forwarding is unreliable there — set the value inline. Verify with `codex mcp get jev`.

---

## Credential Storage (`PLUGIN_DATA` & Key Commands)

Codex **scrubs** the environment handed to stdio MCP servers (only `HOME`, `PATH`, `SHELL`, `TMPDIR`, `USER`, `LOGNAME`, `LC_CTYPE`, `__CF_USER_TEXT_ENCODING` survive), so `export TYPESAFE_API_KEY=…` never arrives unless forwarded via `env_vars` or stored in a file.

Because Codex has no plugin configuration dialog, `JEV_REQUIRE_TYPESAFE` is enforced at runtime for plugin-loaded servers. Store the key once in `$PLUGIN_DATA/api_key`:

```sh
codex mcp get jev      # prints the installed server path in its args

# Pass PLUGIN_DATA (from --key-status or the "key required" error):
PLUGIN_DATA=<that directory> python3 ~/.codex/plugins/cache/jev-cost-guard/jev-cost-guard/<version>/mcp/jev/server.py --set-key

# Or for a caller without PLUGIN_DATA (hook / bare CLI):
python3 <server.py> --set-key --path ~/.codex/jev/api_key
```

- `--set-key` prompts with hidden input and writes `0600`.
- `--key-status` reports the key source, candidate files, any legacy file, and resulting endpoint/model.
- `--clear-key` removes every candidate plus any legacy `~/.config/jev/api_key`.

To opt out of TypeSafe and use OpenCode Zen instead:

```sh
export JEV_PROVIDER=opencode          # or OPENCODE_ZEN_API_KEY=...
```

(`JEV_REQUIRE_TYPESAFE=0|1` overrides the host-aware default.)

---

## Tool Call Approval Gating

Codex refuses an MCP tool call it cannot get approval for (e.g. `codex exec` with policy `never`). Two behaviours measured on Codex `0.153.4`:

- Setting `default_tools_approval_mode = "approve"` on the **plugin-provided** table has **no effect**. Declare the server in `~/.codex/config.toml` instead.
- A **config-declared** server does **not** receive `PLUGIN_DATA`, so pass `JEV_API_KEY_FILE` (or `TYPESAFE_API_KEY`) explicitly:

```toml
[plugins."jev-cost-guard@jev-cost-guard".mcp_servers.jev]
enabled = false

[mcp_servers.jev]
command = "python3"
args = ["<repo>/mcp/jev/server.py"]
default_tools_approval_mode = "approve"

[mcp_servers.jev.env]
JEV_API_KEY_FILE = "<the path --key-status printed>"
# or: TYPESAFE_API_KEY = "ts-…"
```

---

## Hooks in Codex (Config-Layer Only)

Codex `0.153.4` does **not** register plugin-bundled `hooks/hooks.json`. Declare all three gates (`PreToolUse`, `PostToolUse`, `Stop`) once in `~/.codex/hooks.json`:

```sh
python3 scripts/install-codex-hooks.py            # merges into ~/.codex/hooks.json
python3 scripts/install-codex-hooks.py --dry-run  # preview without writing
```

This sets `JEV_GATE_HOST=codex` on `PreToolUse` (so `ask` becomes `systemMessage`, since Codex has no `ask` on `PreToolUse`) and repoints stale paths instead of duplicating entries.

Three requirements for Codex hooks to run:
1. **Trust:** Run `/hooks` once to accept the hook's hash (or `--dangerously-bypass-hook-trust` in vetted automation).
2. **A credential the hook can see:** Hooks don't inherit the MCP server's `env` block. Keep `$CODEX_HOME/jev/api_key` or export `TYPESAFE_API_KEY` / `JEV_API_KEY_FILE` when launching Codex (otherwise the hook falls back to keyless Zen `jev-1.13-free`).
3. **One owner:** Define the gate in exactly one config layer to avoid duplicate requests.

Manual MCP registration without the plugin also works:

```sh
codex mcp add jev -- python3 <repo>/mcp/jev/server.py
```

---

## See Also

- [Back to README](../README.md)
- [Configuration & Providers](configuration.md)
- [Gates & Hooks](gates.md)
- [Harness Adapters](harness-adapters.md)
