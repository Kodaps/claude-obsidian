# Design note: vector candidates and fusion for wiki-retrieve

Status: proposal, not implemented. Nothing in `scripts/` changes with this note.

## Problem

`wiki-retrieve` selects candidates with BM25 only. The optional Nomic step
reorders that shortlist, so a page with no word in common with the query never
reaches it. Queries phrased in different words from the notes miss.

## Evidence (one local trial, 2026-11-19)

A throwaway comparison against [QMD](https://github.com/tobi/qmd) used a copy of
one small vault (20 wiki pages, 30 Markdown files with clippings). Each tool
indexed its own copy; the vault itself was not modified.

- wiki-retrieve was run with `--no-rerank`: Ollama is not installed, so the
  Nomic rerank was never exercised.
- QMD used its default models: embeddinggemma-300M for vectors, a 1.7B model for
  query expansion and Qwen3-Reranker-0.6B.
- A hit means one of the top three results is a page on the right topic. I
  wrote the queries and the topic labels myself, after reading the pages.

| Query set | wiki-retrieve BM25 | qmd search (BM25) | qmd vsearch (vectors) | qmd query (hybrid) |
|---|---|---|---|---|
| 7 queries sharing words with pages, plus 1 unanswerable | 7 of 8 | 5 of 8 | 8 of 8 | 7 of 8 |
| 5 queries reworded to share no key words | 3 of 5 | 1 of 5 | 5 of 5 | 5 of 5 |

Measured time per query: wiki-retrieve about 0.2 s; `qmd search` about 0.2 s;
`qmd vsearch` 1 to 5 s; `qmd query` 8 to 44 s on this machine.

What the trial supports:

- Vector search recovers pages that keyword search misses when the wording
  differs. This is the gap described above.
- QMD's own BM25 mode was weaker than wiki-retrieve's here. Contextual
  prefixes and the vault's own phrasing plausibly explain it, but I did not test
  why.
- The unanswerable query exposed a weakness in wiki-retrieve: it returned
  three unrelated pages because common words matched. `qmd vsearch` returned
  nothing, and `qmd query` returned unrelated pages.
- The hybrid mode gained nothing over plain vector search and cost 5 to 40
  times more time. Query expansion and cross-encoder reranking are not
  justified at this vault size.

Limits: tiny corpus, eight and five queries, labels written by the person who
knew the answers, one run, no variance. Do not quote the table as a benchmark.
Repeat with the `bench` command and held-out labels first.

## Proposal

1. Embed every chunk with an installed local model and store vectors under
   `.vault-meta/`, keyed by chunk hash and model digest, like the existing
   embedding cache. No automatic model pull; local-only endpoint rules stay
   exactly as in `prefix-providers.md`.
2. Retrieve candidates from BM25 and from vectors separately.
3. Merge with Reciprocal Rank Fusion (`score = sum(1 / (60 + rank))`). It needs
   no score calibration, so the old rule against mixing BM25 and cosine scales
   still holds.
4. Add a minimum-similarity floor on the vector side so an unanswerable query
   can return nothing. Add a minimum BM25 score or a stopword list for the same
   reason; the dentist query shows the current index has neither.
5. Keep failure behavior: if the embedding service or model is missing, fall
   back to BM25 order for the complete result set and say so.

Optional, lower priority: one-line descriptions per folder returned with each
result, and filtering by frontmatter fields (`type`, `tags`, `status`) before
ranking. Both are cheap and are the other QMD features worth borrowing.

Do not adopt: a query-expansion model, a cross-encoder reranker, a Node or Bun
runtime, or about 2 GB of model downloads. They break the standard-library-only
core and the no-automatic-download rule for no measured gain here.

## Acceptance

- Extend the labeled query set from `retrieval-evaluation.md` with reworded
  queries and several negative cases. Keep a holdout set.
- Report recall and MRR for BM25 only, vectors only and fused, on a vault
  larger than 20 pages.
- Success: fused recall beats BM25 on reworded queries, no loss on exact-word
  queries, and negative queries return fewer irrelevant pages than today.
- Cost: record embedding build time and per-query latency; reject the change if
  build or query time grows by an order of magnitude.

## Using QMD directly instead

QMD can sit beside this product on a vault's `wiki/` and `inbox/` folders and
exposes an MCP server. Check first:

- Its index lives in `~/.cache/qmd`, outside the vault, and it indexes raw
  clippings as well as ledger-backed pages.
- Its results are not evidence. Treat them as pointers and read the page and its
  ledger records before citing a claim.
- Its HTTP mode has no authentication; use stdio.
