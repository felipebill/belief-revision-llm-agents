# Studies included in the systematic mapping

The 279 peer-reviewed studies (2023 to 2026) on how LLM agents decide what stays in, enters or leaves their context, with the classification used in [the paper](mapping_consolidated.pdf). Use it to find work on compaction, summarization, forgetting, contraction and agent memory.

- [`included_studies.csv`](included_studies.csv): opens in the browser, with a search box.
- [`included_studies.xlsx`](included_studies.xlsx): the same rows, with filters.

## Columns

A cell can hold several values, separated by `; `. A study counts once for each value, so some columns add up to more than 279.

| Column | Content |
|---|---|
| `id` | Identifier used in the study |
| `title`, `authors`, `year`, `venue` | Reference, with the first author only |
| `doi`, `url` | DOI when one was found, and a link to the paper |
| `found_by` | Database or snowballing step that found the study |
| `community` | NLP, ML/AI/Data, SE (software engineering) or Other |
| `research_type` | Proposal, empirical study, benchmark, formal work or tool |
| `direction` | Acts on what leaves the context (Out), what enters it (In), or both |
| `operation` | remove, summarize, fold, hide, revise, filter, retrieve, externalize, reorder |
| `target` | trajectory, tool observations, reasoning, external memory, search results, tool descriptions |
| `who_decides` | Fixed rule, learned policy, the agent itself, external controller, belief model or human |
| `criterion` | What the decision is based on, such as age, size, similarity or relation to goals |
| `validity_signals` | Signals that content is still true: recency, version, contradiction, status, reliability, provenance |
| `formal_guarantees` | yes (with proof), partial or no |
| `domain`, `benchmarks`, `metrics` | How the method was evaluated |
| `prefix_cache` | Whether cost under prefix caching is measured, modeled or mentioned |
| `sources` | One source of content, or several |
| `model_access` | Open models, closed models or both |
| `coded_from` | Full text, or abstract when no full text was available |

`n/a` means that the field does not apply. `not recorded`, `not assessed` and `not coded` mean that the field was not filled. In `prefix_cache`, two studies are marked as measured: the paper counts one, because the other measures cache reuse on a device and not the cost under prefix caching.

## Limits

An LLM (Claude) coded the fields, and the author checked a sample of 55 studies. Expect some errors, and check the paper before relying on one cell. The paper describes the protocol, the agreement between the LLM and the author, and the threats to validity.

Abstracts, database exports and screening sheets are not here, because they contain records from Scopus and publishers.

Found an error or a missing study? [Open an issue](https://github.com/felipebill/belief-revision-llm-agents/issues).
