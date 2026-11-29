# Agent activity log

Records where your coding-agent time went each day, so the evening journal can
compare it with the morning's top priority. Off by default.

## How it works

1. With `CLAUDE_OBSIDIAN_ACTIVITY_LOG=1`, the Claude Code `Stop` hook appends
   one line per finished turn to `.vault-meta/activity/YYYY-MM-DD.jsonl` in
   the selected vault. This is runtime state, like a queue. It is not
   knowledge, is never under `wiki/`, and no hook reads it back into a model.
2. `claude-obsidian activity summary` turns a day's lines into totals per
   project. It is read-only.
3. The evening `journal` session copies those totals into the daily page's
   properties and an `## Agent activity` section, through the normal reviewed
   transaction. An Obsidian Base then shows every day as a row.

Each line holds only:

| Field | Value |
|---|---|
| `ts` | Local time the turn ended, with offset |
| `session` | First 16 hex digits of the SHA-256 of the session ID |
| `project` | Name of the working folder (not its path) |
| `branch` | Checked-out git branch, read from `.git/HEAD` |

Prompts, responses, tool calls and paths are never recorded.

## Turn it on

The hook runs in every project, so point it at your vault explicitly. In
`~/.claude/settings.json`:

```json
{
  "env": {
    "CLAUDE_OBSIDIAN_ACTIVITY_LOG": "1",
    "CLAUDE_OBSIDIAN_VAULT": "/absolute/path/to/vault"
  }
}
```

The vault must already have a `.vault-meta/` directory (any vault created with
`init` or `adopt` does). A project's own `.claude-obsidian.json` cannot send
records to a vault outside that project.

## Read a day

```bash
python3 scripts/claude-obsidian.py activity summary --vault VAULT --date 2026-11-18
python3 scripts/claude-obsidian.py activity summary --vault VAULT --format markdown
```

| Property | Meaning |
|---|---|
| `agent_sessions` | Distinct sessions that finished a turn |
| `agent_turns` | Finished turns |
| `agent_minutes` | Sum of each session's active spans |
| `agent_wall_minutes` | Clock time covered by any session |
| `agent_projects` | Project folder names |

Minutes are estimates. A gap of more than 30 minutes ends a span, and each span
gets one minute for the turn that opened it. When `agent_minutes` is well above
`agent_wall_minutes`, several sessions ran in parallel.

## Limits

- A day's file stops growing at 1 MiB; later turns that day are dropped.
- Symlinked `.vault-meta` or `activity` directories are refused.
- Recording never prints anything and never fails the hook.
- Delete `.vault-meta/activity/` at any time; nothing else depends on it.
