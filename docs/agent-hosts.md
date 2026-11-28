# Shared workflows across agent hosts

`AGENTS.md` is the shared contract. `skills/<name>/SKILL.md` contains each
workflow; `claude_obsidian/` implements deterministic local operations. Host
entry points route to those files rather than maintaining separate policies.
The product directory and the user vault remain separate on every host.

## Codex and other hosts with local access

The existing installer previews links without writing:

```bash
bash /absolute/product/scripts/setup-multi-agent.sh --host codex --check
bash /absolute/product/scripts/setup-multi-agent.sh --host codex --dry-run
```

Use `--apply` for the reviewed host scope. Existing files and links pointing
elsewhere are preserved. Links refer to the product checkout: moving or removing
it breaks discovery. Recheck after a move; resolve conflicts before replacing
any user-managed destination. See [installation](install-guide.md) for the
existing host destinations and workspace options.

Discovery installs skills only. It does not select a vault, install hooks, or
copy instructions into user projects. From a vault, resolve the skill's real
product location and invoke its helper by absolute path with `--vault PATH`.
For a host without automatic discovery, explicitly load `AGENTS.md` and the
selected skill. A request such as “Use the wiki-query workflow in this product
with vault /absolute/vault to answer …” supplies both scope and routing.

## ChatGPT or another environment without the local checkout

A conversation reference does not grant access to the local product or vault.
Provide the shared contract, the selected skill and required references, and
only the source files needed for the requested operation through the environment's
available file or connector access. Resolve missing context before making
claims about local state.

Read and draft against the available evidence. When no local execution path is
available, return the proposed changes and their intended paths for handoff to
an agent or operator with access. The receiving agent must reread current
files, record current hashes, build and inspect the transaction, and apply it
through the portable core. A draft or copied command is not an applied operation.
Do not replace this process with direct note writes through a connector.

## Claude compatibility

The existing `.claude-plugin/`, `hooks/`, `agents/`, and namespaced skills remain
the Claude adapter. See [installation modes](../skills/wiki/references/install-modes.md).
The root `CLAUDE.md` is reserved for optional host-only development context and
is intentionally omitted from releases; shared behavior belongs in `AGENTS.md`.
Keep existing CLI, environment variable, configuration, and schema names stable.

## Capability checks

Verify discovery with installer `--check`. Verify the portable core with
`python3 /absolute/product/scripts/claude-obsidian.py --help`. Select a vault
explicitly before running its read-only `doctor` command. These checks establish
local readiness, not end-to-end acceptance of every agent host. Claude-specific
hooks are optional; their absence does not authorize substituting automatic
context injection, commits, network calls, or vault writes.
