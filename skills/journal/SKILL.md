---
name: journal
description: "Run a short morning or evening journaling session that saves a daily page into the user's claude-obsidian second brain and extracts content seeds (hooks, stories, takeaways) for later social posts and videos. Also runs weekly, monthly and quarterly reviews that roll past entries up into a content plan. Triggers: /journal, /journal morning, /journal evening, /journal weekly, /journal monthly, /journal quarterly, journal, morning check-in, evening review, morning pages, weekly review."
---

# Journal: daily capture that feeds content

A conversational 5-minute session. Output is one daily page in the vault plus
suggested content seeds. This skill is an input skill: it stops at seeds and
never drafts posts or scripts.

## Rules that never bend

- The user's words are saved verbatim, lightly cleaned for typos only. Never
  rewrite, improve or summarise them inside the "In my words" sections.
- Anything the assistant proposes lives only under `## Content seeds`, marked as
  suggestions. Never put The assistant's words in the user's sections.
- Never invent quotes, numbers, sources or evidence. An empty `evidence` field
  is correct when nothing checkable exists.
- Vault writes go through the product's transaction protocol, never host
  Write/Edit and never the Obsidian CLI. Read-only access is fine.
- Never push, commit or checkpoint unless asked.

Resolve linked references relative to this skill's own directory under `$PRODUCT_ROOT`,
not the vault or the host discovery-link directory.

## 1. Setup

1. Resolve the vault using the shared precedence: explicit `--vault`, then
   `CLAUDE_OBSIDIAN_VAULT`, nearest `.claude-obsidian.json`, then an
   unambiguous initialized vault at or above the working directory. The product
   checkout is not a user vault. Stop if selection is missing or ambiguous.
2. Resolve the real location of this skill (following installation symlinks).
   Its product root is two directories above `skills/journal/`. Use the
   absolute `scripts/claude-obsidian.py` path there as `CORE`; confirm it exists.
   Read [operation-transactions.md](../wiki/references/operation-transactions.md)
   before building any mutation. Without local access or execution, conduct the
   conversation and return an unapplied draft for handoff; never claim it saved.
3. Read [prompts.md](prompts.md) completely.
4. Decide the mode. `weekly`, `monthly` or `quarterly` as the argument: stop
   here and follow [weekly.md](weekly.md) (weekly) or [rollups.md](rollups.md)
   (monthly, quarterly) instead of the rest of this file. Otherwise an explicit
   `morning` / `evening` argument wins. With none, before 14:00 in the user's local timezone is
   morning, otherwise evening. Use the host-provided local date and time; ask
   when unavailable rather than guessing from the execution machine.
5. Today's page: `wiki/journal/YYYY-MM-DD.md` (local date). Read it if it
   exists and record its SHA-256 (for the evening append and for any
   re-run). Also list the last 7 pages in `wiki/journal/` and read only their
   `rotating_prompt` and `themes` properties for rotation.
6. If the hub `wiki/journal/journal.md` does not exist, this is a first run:
   include the hub creation and the one-line link from `wiki/index.md`
   (replace, with the expected hash) in this session's transaction, and tell
   the user. See "First-run hub" below. For every new daily or review page,
   add a dated link to the hub in the same transaction. Preserve existing hub
   content and add only missing links; repair a missing index-to-hub link too.

If the session type has already been done today, say so and ask whether to
append a second pass or stop.

### Using the past (daily sessions only, keep it light)

- **Loop closing (morning, always):** read yesterday's page only (most recent
  page if yesterday has none). Open with one line: yesterday's top priority and
  way of working, and the "tomorrow" answer if the evening gave one. Then go
  straight into the prompts. No report, no list.
- **Seed resurfacing (at most once per session):** while the user answers,
  if today's material clearly touches the theme of an existing seed with
  status `idea` (in a recent daily page or in `wiki/seeds/`), say so in one
  line and offer to strengthen that seed with today's story rather than
  create a near-duplicate. If the match is not clear, say nothing.
- **Review nudge (once per day, in the first session of the day):** a weekly
  review is due when no `wiki/journal/weekly/YYYY-Www.md` exists for the last
  full ISO week; a monthly one when no `wiki/journal/monthly/YYYY-MM.md` exists
  for the last full month; a quarterly one when no
  `wiki/journal/quarterly/YYYY-Qn.md` exists for the last full quarter. If
  something is due, add one line after the session starts: "Weekly review is
  due: now or later?" On "later", drop it for the day. Never start a review
  without a yes. Skip the nudge entirely when the vault has fewer than 5 daily
  pages.

## 2. Run the session

- Ask the prompts from `prompts.md` in order: the fixed spine, then one
  rotating prompt (rule in `prompts.md`), then the content lens last.
- One or two prompts at a time, never the whole list in one message.
- Evening only: first say back today's morning top priority and way of working in one
  line, then start the spine.
- Use at most 2 follow-up moves per session, only when an answer contains a
  story, a concrete detail or a strong opinion. If the user is brief, accept it.
- Prompts are in English. Accept answers in English or French and save them in
  the language given.
- Keep it near 5 minutes. If the user says "skip", skip without comment.

## 3. Extract content seeds

After the last answer, draft 0 to 3 seeds. Zero is a fine result; do not pad.
A seed must rest on something the user actually said.

Each seed has these fields:

| Field | Content |
| --- | --- |
| `hook` | One line that would stop a scroll. The assistant's suggestion. |
| `story` | The user's own words, verbatim, from the session. |
| `takeaway` | One sentence the audience should leave with. |
| `format` | `post`, `short` or `long-video`. |
| `theme` | One tag from: `ai-dev`, `ecotree`, `faith`, `work-life`, `learning`, `other`. |
| `status` | Always `idea` at creation. |
| `source` | Link to this daily page. |
| `audience` | Who it is for, in a phrase. |
| `evidence` | Anything checkable it rests on. Empty if none. Never invented. |

Sensitivity pass before presenting seeds: flag any line mentioning third
parties by name, health, money, or EcoTree-internal or confidential matters.
Seeds must be written anonymized and in a publishable register (no names, no
confidential figures). Ask before including any flagged line, and leave the line
out of the seed if the user declines. The daily page itself keeps what the user
said.

## 3b. Agent activity (evening only)

When the vault has activity records for today, the evening page also gets the
day's agent activity. Records exist only when the user opted in with
`CLAUDE_OBSIDIAN_ACTIVITY_LOG=1` (see [activity-log.md](../../docs/activity-log.md)).

1. Run `python3 "$CORE" activity summary --vault "$VAULT" --date YYYY-MM-DD`
   (read-only JSON). If `agent_turns` is 0, skip this step silently.
2. Set these flat properties on the daily page from the JSON, verbatim:
   `agent_sessions`, `agent_turns`, `agent_minutes`, `agent_wall_minutes`,
   `agent_projects` (a list). Never estimate or round them yourself.
3. Add or replace a `## Agent activity` section after the evening section with
   the output of the same command plus `--format markdown`. It is machine
   output: never put it inside an "In my words" section.
4. In the evening spine, you may offer one line comparing the morning top
   priority with where agent time went (for example "Most agent time went to
   X, not the sales indicator"). State it as an observation from the numbers,
   then let the user answer in their own words.

Other numeric properties already on the page (for example ones the user types
in, or a collector script fills) are preserved exactly. Never invent a value.

## 4. Preview and save (one transaction)

Build one `claude-obsidian.transaction.v1` bundle with
`operation_type: markdown`, per
[operation-transactions.md](../wiki/references/operation-transactions.md).
Journal captures and reviews use the journal hub as their active MOC. They do
not write `wiki/log.md` or `wiki/hot.md`; a separately requested seed promotion
follows Save's coupled-write requirements instead. Include all journal edits
from the session and their navigation updates in the same inspected bundle.

- Morning, new page: `create`, expected hash `null`.
- Morning, existing evening-only page or approved second pass: `replace`,
  expected hash = the recorded SHA-256; preserve all previous answers and seeds.
  Label additional passes and append new seeds without replacing earlier ones.
- Evening, existing page: `replace`, expected hash = the SHA-256 recorded in
  setup, content = the existing page with the evening section appended.
- Evening, no page yet: `create` with an evening section only.
- `operation_id`: `journal-YYYYMMDD-morning` or `journal-YYYYMMDD-evening`
  (choose an unused numeric suffix for a repeat). Review operation IDs include
  the mode and reviewed period. Reuse an ID only with an identical bundle.

Write the draft and bundle to the host's writable scratch directory outside
the vault. Inspect first; the apply command below runs only after approval:

```bash
python3 "$CORE" transaction inspect BUNDLE.json --vault "$VAULT"
python3 "$CORE" transaction apply BUNDLE.json --vault "$VAULT" \
  --approved-plan-sha256 "$APPROVAL_SHA256"
```

Show the user a one-line preview (path, create or replace, seed count) plus the
seeds, and ask once: "Save?". Apply only on yes. If `inspect` rejects the bundle
(for example it insists on a log or catalog write for this operation type), do
not work around it: report the exact error and ask the user how to proceed. If
apply reports a hash conflict (the file changed in Obsidian), re-read, preserve
existing sections and seeds, rebuild and inspect a new bundle. Show the revised
preview before applying.

Report the operation ID and exact changed paths.

## Daily page format

```markdown
---
type: session
title: "Journal 2026-11-18"
created: 2026-11-18
updated: 2026-11-18
status: developing
tags:
  - journal
rotating_prompt: morning-fear
themes:
  - ai-dev
agent_sessions: 4
agent_turns: 61
agent_minutes: 212
agent_wall_minutes: 140
agent_projects:
  - EcoTree
  - claude-obsidian
---

# Journal 2026-11-18

Previous: [[2026-11-17]] · Hub: [[journal]]

## Morning

### In my words

**Energy and mood.** ...verbatim answer...

**Top priority.** ...

**Way of working.** ...

**Rotating (fear).** ...

**Content lens.** ...

## Evening

### In my words

...same structure; first line: loop closed against the morning priority and way of working...

## Content seeds

> Suggestions from the assistant. The `story` fields quote the user verbatim.

### Seed: <short title>

- hook: ...
- story: "…verbatim…"
- takeaway: ...
- format: post
- theme: ai-dev
- status: idea
- source: [[2026-11-18]]
- audience: ...
- evidence:
```

The `agent_*` properties appear only when step 3b ran.

`rotating_prompt` records the prompt label used. When both sessions run on one
page, store both as a list: `morning-fear`, `evening-surprise`. `themes` is the
union of the seed themes. Omit the `Previous` link on the first page.

## Promoting a seed

Only when the user says to promote a seed (for example "promote the first
seed"): follow the repo's `save` skill at
[Save](../save/SKILL.md)
in full, as a normal Save transaction (note, index, log, hot cache).

- Destination `wiki/seeds/<slug>.md`, `type: concept`, `status: seed`, tags
  `content-seed` plus the theme, `sources` linking the daily page.
- Body: the seed fields above, plus a `## Used in` section (empty) for later
  links to the posts and videos made from it.
- Update the daily page's seed from `status: idea` to `status: promoted` and
  link the new page, in the same transaction (replace, hash-bound).
- Seed status then moves `idea` → `drafted` → `published` by the user's word;
  each move is a small Save update.

## Handing off

When the user wants to turn seeds into content, point them to
`/writing-fragments` (explore), `/writing-beats` (structure) or the
`video-scripter` skill. Pass the seed page path when those optional skills are available. Otherwise
provide a brief handoff for the user's chosen writing tool. Do not draft here.

## First-run hub

`wiki/journal/journal.md`:

```markdown
---
type: meta
title: "Journal"
created: YYYY-MM-DD
updated: YYYY-MM-DD
status: evergreen
tags:
  - journal
  - index
---

# Journal

Daily morning and evening pages, newest at the bottom of Obsidian's file list.
Promoted content seeds are linked from their originating daily pages.

## Daily entries

## Weekly reviews

## Monthly reviews

## Quarterly reviews
```

Add a missing link to `wiki/index.md` under `## Journal`, linking
`[[wiki/journal/journal|Journal]]`. Preserve any existing heading and links.
Use vault-relative wikilinks in hub lists to avoid ambiguous date basenames.
Create the hub and root link for a first review too, even without daily pages.

## Days table (Obsidian Bases)

When `wiki/journal/journal.base` is missing, offer once to create it so every
daily page shows as a row and every property as a column. On yes, create it in
its own transaction with `operation_type: base` (a markdown transaction may not
write `.base` files), following [obsidian-bases](../obsidian-bases/SKILL.md):

```yaml
filters:
  and:
    - file.inFolder("wiki/journal")
    - 'type == "session"'
views:
  - type: table
    name: "Days"
    order:
      - file.name
      - agent_minutes
      - agent_wall_minutes
      - agent_sessions
      - agent_projects
      - themes
      - rotating_prompt
```

When the user adds their own numeric property to daily pages, offer to add it
to `order` with a hash-bound `replace` in a base transaction.
