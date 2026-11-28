# Weekly review: `/journal weekly`

Reads the week's daily pages, shows what the week was really about, and
produces a content plan. Same rules as SKILL.md: the user's words stay verbatim,
The assistant's proposals are labelled, nothing is invented, every vault write is a
reviewed transaction (`operation_type: markdown`, no log or hot writes), and
this skill stops at plans and handoffs rather than drafting posts or scripts.

## Scope

The last full ISO week (Monday to Sunday) unless the user names another.
Page: `wiki/journal/weekly/YYYY-Www.md`. If it already exists, read it, record
its SHA-256 and ask whether to extend it (replace, hash-bound) or stop.
Create the `weekly/` folder implicitly by writing the page.

## Read

1. The daily pages of that week in `wiki/journal/` (up to 7).
2. All seeds with status `idea` or `drafted`: the `## Content seeds` sections of
   recent daily pages and every page in `wiki/seeds/`. Read `status`, `theme`,
   `format` and `hook` first; open full seeds only when needed.
3. Last week's weekly page, for its "question to carry forward".

If the week has fewer than 3 daily pages, say so and ask whether to continue
with what exists.

## Run (about 5 to 8 minutes, conversational)

1. Say back in a few lines: recurring themes, one thing that changed during the
   week, loops closed and loops left open. Cite dates, never generalities.
2. Ask the user, one at a time:
   - Which moment of the week would you tell a friend about? (anchors the week's story)
   - Anything here that surprised you when you read it back?
   - Last week's question: did this week answer it?
3. Seed triage. For each stale `idea` seed (older than 14 days), offer
   **keep**, **promote** or **drop**. Promote follows the Save procedure in
   SKILL.md. Drop sets `status: dropped` (a hash-bound replace); never delete.
4. Propose a content plan, as suggestions: at most 3 posts, 1 short and 1
   long-video angle, each pointing at a seed or a concrete journal line, each
   naming the framework it fits (see "Content framework fit" in
   [prompts.md](prompts.md)). Proposing fewer is fine; never pad.
5. Ask for one question to carry into next week.

## Page format

```markdown
---
type: session
title: "Weekly review 2026-W47"
created: 2026-11-23
updated: 2026-11-23
status: developing
tags:
  - journal
  - weekly
week: 2026-W47
themes:
  - ai-dev
---

# Weekly review 2026-W47

Previous: [[2026-W46]] · Hub: [[journal]]

## The week in my words

...the user's own answers, verbatim...

## What the entries show

The assistant's reading, with dates and [[2026-11-18]]-style links to the dailies.

## Seed triage

- [[seed-slug]]: keep | promoted | dropped, one line why

## Content plan (suggestions)

- post: hook, seed link, framework
- short: ...
- long-video: ...

## Question to carry forward

...verbatim...
```

Report: operation ID and exact changed paths. Then offer, never automatically,
a handoff of the plan's items to `/writing-fragments` (explore) or
`video-scripter`.

## Preview and save

Follow Setup and Preview and save in [SKILL.md](SKILL.md): select the vault,
resolve the portable core, read current targets and record hashes, and build
one Markdown transaction. Include the review, any approved seed-status edits,
and missing hub/index links together. Preserve existing answers and content.
Show the path, create/replace actions and proposed plan; ask once “Save?”
and apply only on yes, using the inspected approval hash. Proposed status
changes take effect only when accepted. Never infer a publication or draft date.
Optional writing handoffs require the named skill to be available.
