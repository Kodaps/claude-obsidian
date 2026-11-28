# Monthly and quarterly rollups: `/journal monthly`, `/journal quarterly`

Each level reads the level below, never the dailies. Monthly reads that month's
weekly pages; quarterly reads that quarter's monthly pages. Seeds are queried
directly because their status is the real signal. Same rules as SKILL.md: the
user's words verbatim, The assistant's proposals labelled, nothing invented, every
write a reviewed transaction (`operation_type: markdown`, no log or hot
writes), and no drafting of posts or scripts.

## Scope and paths

| Mode | Default scope | Reads | Page |
| --- | --- | --- | --- |
| monthly | last full calendar month | that month's `wiki/journal/weekly/*.md` | `wiki/journal/monthly/YYYY-MM.md` |
| quarterly | last full calendar quarter | that quarter's `wiki/journal/monthly/*.md` | `wiki/journal/quarterly/YYYY-Qn.md` |

If the page exists, read it, record its SHA-256 and ask whether to extend it
(hash-bound replace) or stop. A weekly belongs to the month in which its Thursday
falls. If the level below has gaps (for example a month with no weekly page),
say so and ask whether to run the missing review first or continue with what
exists. Only fall back to reading dailies for a gap when the user asks.

## Read

1. The pages of the level below for the scope.
2. Seeds across the scope by status and theme: `wiki/seeds/*.md` plus seeds
   still only in daily or weekly pages. Count by status: `idea`, `promoted`,
   `drafted`, `published`, `dropped`.
3. The previous page at the same level, for its "question to carry forward".

## Run (about 8 minutes, conversational)

1. Say back, citing the pages: recurring themes, which seeds moved
   (`idea` → `drafted` → `published`) and which stalled, and how the questions
   carried forward were answered.
2. Ask, one at a time:
   - Which theme did you actually care about, versus the ones you only logged?
   - Which seed that went nowhere should have, and what stopped it?
   - Monthly: what do you want next month to be about?
     Quarterly: what do you want to be known for by the end of next quarter?
3. Propose, as suggestions:
   - Monthly: one theme to double down on, one to drop, and up to 3 seeds to
     push to `drafted`.
   - Quarterly: 2 to 3 recurring themes or series for the next quarter, each
     with a format mix (post, short, long-video) and the existing seeds that
     already support it.
4. Ask for one question to carry forward.

## Page format

```markdown
---
type: session
title: "Monthly review 2026-11"
created: 2026-12-01
updated: 2026-12-01
status: developing
tags:
  - journal
  - monthly
period: 2026-11
themes:
  - ai-dev
---

# Monthly review 2026-11

Previous: [[2026-10]] · Hub: [[journal]]

## In my words

...the user's answers, verbatim...

## What the weeks show

The assistant's reading, linking [[2026-W47]]-style weekly pages and seeds.

## Seeds: moved and stalled

- [[seed-slug]]: idea → drafted (date) | stalled since (date)

## Next month (suggestions)

- double down: ...
- drop: ...
- push to drafted: [[seed-slug]], ...

## Question to carry forward

...verbatim...
```

For quarterly use `period: 2026-Q4`, title `Quarterly review 2026-Q4`, tag
`quarterly`, and replace "Next month" with `## Next quarter (suggestions)`
listing the 2 to 3 themes or series with format mix and supporting seeds.

Report: operation ID and exact changed paths. Offer, never automatically, a
handoff of chosen themes to `/writing-fragments` or `video-scripter`.

## Preview and save

Follow Setup and Preview and save in [SKILL.md](SKILL.md): select the vault,
resolve the portable core, read current targets and record hashes, and build
one Markdown transaction. Include the review, any approved seed-status edits,
and missing hub/index links together. Preserve existing answers and content.
Show the path, create/replace actions and proposed plan; ask once “Save?”
and apply only on yes, using the inspected approval hash. Proposed status
changes take effect only when accepted. Never infer a publication or draft date.
Optional writing handoffs require the named skill to be available.
