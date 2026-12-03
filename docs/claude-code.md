# Claude Code Setup & Internals

Claude Code loads `jev-cost-guard` as a self-contained plugin (MCP server + skills + `PostToolUse` hook). With no Hermes env vars set, `mcp/jev/server.py` never reads a Hermes profile — only the env in its own config.

`<repo>` below is your local clone of `https://github.com/ronail/jev-cost-guard`.

---

## Plugin Marketplace (Recommended)

This repo is its own Claude Code marketplace ([`../.claude-plugin/marketplace.json`](../.claude-plugin/marketplace.json)). From a Claude Code session:

```text
/plugin marketplace add ronail/jev-cost-guard
/plugin install jev-cost-guard@jev-cost-guard
```

This installs:
- the `jev` MCP server ([`../.mcp.json`](../.mcp.json))
- the `jev-*` skills ([`../skills/`](../skills/))
- the `PostToolUse` soft gate ([`../hooks/hooks.json`](../hooks/hooks.json))

Validate a local checkout with:

```sh
claude plugin validate .
```

### Setting Your Key

On enable, Claude Code opens a configuration dialog because `typesafe_api_key` is marked `required` in [`.claude-plugin/plugin.json`](../.claude-plugin/plugin.json):

- Enter your **TypeSafe key** (calls go to `api.typesafe.ai`), or
- Enter the literal word **`none`** to stay on the OpenCode Zen relay.

`none` is a sentinel the server treats as "not using TypeSafe" so Zen-only users aren't trapped. The optional `opencode_zen_api_key` field is only consulted when TypeSafe is `none` (leave empty for the keyless free tier `Bearer public`, or paste a Zen key). Both fields are `sensitive`, stored in the OS keychain rather than `settings.json`. If you dismiss the dialog, re-enable from `/plugin` → **Installed**.

An unfilled `${user_config.*}` placeholder is ignored by the server (`_clean_key`) rather than sent as a credential.

Environment variables still take precedence — `env` in `~/.claude/settings.json` is inherited by both the MCP server and the hook:

```json
{ "env": { "TYPESAFE_API_KEY": "ts-..." } }
```

---

## Manual Install (No Marketplace)

Use the one-command installer to write `mcpServers` and `hooks` into `claude_desktop_config.json`:

```sh
python3 scripts/install-claude-plugin.py                 # keyless (Zen free tier)
python3 scripts/install-claude-plugin.py --key ts_proj_xxx   # or --env-file .env
```

It resolves your clone path and takes the key from `--key`, `--env-file`, this repo's `.env`, or the shell env (never a Hermes profile).

A ready-to-edit template also ships as [`../claude_desktop_config.json.example`](../claude_desktop_config.json.example) (replace `<repo>` with your clone path and restart Claude Code). Skills triggers are indexed in [`../claude-code/index.json`](../claude-code/index.json).

```json
{
  "mcpServers": {
    "jev": {
      "command": "python3",
      "args": ["<repo>/mcp/jev/server.py"],
      "env": {
        "TYPESAFE_API_KEY": "<your TypeSafe key; never commit>"
      }
    }
  },
  "hooks": {
    "PostToolUse": [
      {
        "command": "python3",
        "args": ["<repo>/hooks/claude-codex-jev-verdict.py"],
        "env": {
          "TYPESAFE_API_KEY": "<your TypeSafe key>",
          "JEV_VERDICT_THRESHOLD_CHARS": "4000"
        }
      }
    ]
  }
}
```

Substitute `OPENCODE_ZEN_API_KEY` for `TYPESAFE_API_KEY` (and optionally `JEV_MODEL=jev-1.13-free`) to use the Zen relay instead.

---

## `PostToolUse` Hook Behavior

`PostToolUse` fires after each tool. When output exceeds `JEV_VERDICT_THRESHOLD_CHARS` (`4000`), [`../hooks/claude-codex-jev-verdict.py`](../hooks/claude-codex-jev-verdict.py) pipes it to `mcp/jev/server.py --verdict` (a one-shot CLI — no MCP server is hosted in the hook), prints a JSON `is_successful` `noul` verdict, and **always exits `0`** so a jev slip never stalls a session.

---

## See Also

- [Back to README](../README.md)
- [Configuration & Providers](configuration.md)
- [Gates & Hooks](gates.md)
