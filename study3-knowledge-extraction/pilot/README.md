# Study 3 pilot: extracting agent output into long-term memory

A cheap pilot of Study 3, run only with local LLMs: when an agent's session reports are written
to long-term memory, does ontology-guided extraction with DBR revision give a memory from which
a later session answers better than direct indexing, free extraction or the revision rules of
existing memory systems? There is no human curation arm in this pilot.

Synthetic episodes with known ground truth, five local models (Ollama), 20 episodes per model,
6 sessions per episode, 16 questions per episode, the same five budgets as the Study 1 and 2
pilots. Full tables: [`results/summary.md`](results/summary.md).

## 1. Episodes (`sim.py`)

The project of the Study 2 pilot (36 integer settings in 12 components, values that change
during the year, five sources of different reliability) is worked on in **6 sessions** (days 60
to 360). In each session the agent touches 6 components and writes a report: one or two
observations per setting, each with its source and date (code: current; ci: recent; docs and
prs: often outdated; chat: recent but often a proposal never applied), two irrelevant lines and,
for 4 components, a **derived setting** with its rule (`http.limit = 3 x http.timeout_ms`). A
derived value written early becomes wrong when its base changes; the rule stays valid. After
the last session the model answers the current value of the 12 goal settings and of the 4
derived settings, from memory only.

## 2. Arms (`memory.py`)

The same LLM does all extraction (one call per session for each extraction prompt).

| Arm | Write | Revision |
|---|---|---|
| Direct indexing (RAG) | every report line stored as a chunk | none |
| Free triples | LLM extracts (s, p, o) triples, no schema | none (append) |
| Ontology, append-only | LLM fills a fixed schema (setting, value, source, date, derived_from, factor); a validator implementing the schema's constraints (the SHACL shapes, in Python) drops invalid records | none |
| Ontology, last write wins | same | per setting, the record of the latest session (Mem0-like) |
| Ontology, newest date wins | same | per setting, the record with the latest date (Zep-like) |
| **Ontology + DBR** | same | a source's latest statement replaces its earlier ones; credibility c = rho x S/(S+K) as in Study 2, contraction of records below 0.5 x the best c; **dependency propagation**: a derived record inconsistent with the admitted value of its base is invalidated and its rule kept |
| Ontology + DBR, no relevance | same | same; retrieval ignores the questions |

Retrieval under a budget (fraction of the median raw memory, 3,508 tokens): records that mention
a question's setting first, newest first, round robin per setting; DBR orders by relevance, then
importance (number of derived settings depending on a setting), then credibility.

## 3. Measurement (`run_llm.py`)

Ollama, temperature 0, seed 0, `num_ctx` 8192, JSON output, no thinking. Generation is capped at
3,000 tokens per extraction and 400 per answer (after llama3.2:3b looped in one extraction). A
call that fails with a model error counts as a failed extraction or a null answer (5 calls
in the whole run); if the server is unreachable the script waits and restarts it instead of scoring.
A first run lost to the Ollama server stopping was discarded and rerun. Answers are correct,
stale (an earlier value), wrong or null. Extraction is also scored against the gold statements
of each session. Statistics as in Study 2 (GEE pooled per budget, Holm; Wilcoxon per model).

## 4. Results

![By budget](results/fig_memory_by_budget.png)

Full memory, mean of the five models (%):

| Arm | Correct | Stale | Wrong | Null | Goal | Derived | Tokens |
|---|---|---|---|---|---|---|---|
| Direct indexing (RAG) | 60.6 | 28.8 | 4.0 | 6.6 | 62.4 | 55.2 | 3,493 |
| Free triples | 47.3 | 24.7 | 10.7 | 17.3 | 49.9 | 39.5 | 1,833 |
| Ontology, append-only | 57.4 | 22.5 | 12.8 | 7.3 | 61.8 | 44.2 | 1,222 |
| Ontology, last write wins | 60.3 | 18.4 | 14.0 | 7.2 | 65.1 | 46.0 | 419 |
| **Ontology, newest date wins** | **63.6** | 14.3 | 15.4 | 6.6 | **68.8** | 48.2 | 420 |
| Ontology + DBR | 55.6 | 23.2 | 8.4 | 12.8 | 65.1 | 27.2 | 711 |

- **Ontology-guided extraction works with small models.** Recall of the gold statements is 68%
  (qwen3.5:2b), 77% (llama3.2:3b) and 91 to 97% (the 4B and 8B models), with precision of 95 to
  100%; the validator drops 0.2 to 15% of the records. The structured memories are 3 to 8 times
  smaller than raw indexing and lose little accuracy; with a tight budget (15%) they beat raw
  indexing (62 vs. 52% for append-only). Free extraction without a schema is the worst arm.
- **DBR revision did not help here; it is significantly worse than newest-date-wins and
  last-write-wins at every budget** (pooled OR 0.71 and 0.82), and not different from raw
  indexing except with the full memory. Two causes, both visible in the data:
  1. *Derived settings:* propagation invalidates the stale derived value but keeps only the
     rule, and the models rarely recompute the value from rule and base: 39% of the derived
     answers are null under DBR, against 16% for newest-date-wins. Invalidation without
     re-derivation removes the answer without supplying the new one.
  2. *Goal settings:* DBR equals last-write-wins (65.1%) and is below newest-date-wins (68.8%).
     Contraction removes values supported only by chat, which are sometimes the current ones,
     and it keeps more stale values active (29% of questions vs. 14%) because outdated docs and
     PRs support each other. With dated, mostly reliable statements, recency is a strong rule.
- DBR with and without relevance are identical except at 15%, because the revised memory (711
  tokens) fits in every larger budget; the two lines overlap in the figure.

## 5. What this suggests for Study 3

- Propagation must **re-derive** (write the new derived value from rule and base), not only
  invalidate: in DBR terms, the support relation should produce the new belief.
- Credibility should combine with recency inside a source and across sources: the pilot's DBR
  lets old agreeing sources outweigh a newer one. The Study 2 formula, designed for one
  snapshot of evidence, does not carry over unchanged to memory built over time.
- Both are changes to test in the real study, not fixes to tune on this pilot.

## 6. Threats to validity

Synthetic reports with planted sources and errors, and priors that follow the true reliability
order; one task type (current value of a setting); derived settings follow one simple rule
type; no human curation; five small local models, one run each, temperature 0; the generation
caps and failure handling were added during the run (declared above).

## Reproduce

```
pip install -r requirements.txt
python run_llm.py --dry-run
python run_llm.py --model llama3.2:3b
powershell -ExecutionPolicy Bypass -File run_all.ps1
python analyze.py
```
