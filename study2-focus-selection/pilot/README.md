# Study 2 pilot: DBR focus and selection over heterogeneous sources

A cheap pilot of Study 2, run only with local LLMs: does the DBR way of deciding **what enters the
context** (focus: where to look; selection: what to admit) let a model answer better than the usual
alternatives when the sources disagree and some of them are outdated or wrong?

Synthetic episodes with known ground truth, five local models (Ollama), 20 episodes per model,
12 questions per episode, the same five token budgets as the Study 1 pilot. Results, figures and
tests are in [`results/`](results/); the full tables are in [`results/summary.md`](results/summary.md).

## 1. Episodes (`sim.py`)

A software project observed at the end of one year (day 365). It has 36 integer settings (e.g.
`http.timeout_ms`) in 12 components of three similarly named settings. Each setting has an
initial value; 60% change once during the year (day 60 to 280) and a third of those change a
second time. In each episode one setting per component is a **goal**: the agent must report its
current value. The two others are distractors with similar names.

Evidence lives in five sources; each holds at most one item per setting:

| Source | Coverage | What it states | Item size |
|---|---|---|---|
| code | 75% | current value (3% random error), dated at the last change | long (~110 tokens) |
| ci | 35% | current value (5% error), recent run | short |
| docs | 90% | after a change, still the old value in 60% of the cases (5% error) | medium |
| prs | 60% | the value in force on the day of the PR (5% error) | medium |
| chat | 60% | recent; in 40% of the cases a proposed value that was never applied | short |

Each item is rendered as text with its source and date (a code excerpt, a CI log line, a doc
paragraph, a PR description, a chat message).

## 2. DBR quantities (`policies.py`)

The agent does not know the true reliability of the sources. It holds a **prior** per source
(code 0.9, ci 0.85, docs 0.6, prs 0.5, chat 0.3), perturbed per episode by Gaussian noise
(sd 0.1), so that DBR does not receive the generator's ground truth.

- **Credibility** of an item i about setting f (Paglieri's DBR): `c_i = rho_i * S_i / (S_i + K_i)`,
  where `S_i` sums the priors of the items stating the same value (i included) and `K_i` the
  priors of the items stating another value, weighted by `lambda = 0.5` when the contrasting item
  is older than i.
- **Selection** admits an item only if `c_i >= 0.5 * max c` over the items about the same setting
  (the others are contrasted by more credible evidence).
- **Relevance**: 1 for the goal settings of the task, 0 for the distractors.

All parameters were fixed before the runs; nothing was tuned.

## 3. Experiments and policies

**Experiment A, selection under a token budget.** Retrieval is the same for every policy: every
source is searched for every goal, and each search also returns, with probability 1/2, the item
of the same source about each sibling setting. The pool has a median of 3,678 tokens. Each policy
orders the pool; items enter the context in that order while they fit in the budget (15, 25,
37.5, 50 or 75% of the median pool). Except for retrieval order, policies take the best item of
every setting first, then the second best, and so on (round robin), so they differ only in the
score:

| Policy | Score |
|---|---|
| Retrieval order (top-k) | search similarity (biased towards prose: docs > prs > chat > code > ci) |
| Most recent wins | date |
| Majority vote | number of items stating the same value |
| Source prior only | prior of the source (no support or contrast) |
| DBR credibility, no relevance | credibility, with contraction, over every setting |
| **DBR** | credibility, with contraction, over the goal settings only |
| Full pool (reference) | everything, no budget |

**Experiment B, focus under a budget of tool calls.** No token budget; two calls per goal (24
per episode). A call names a source and a setting and returns that source's item, plus sibling
items as above. Everything retrieved enters the context.

| Policy | Calls |
|---|---|
| Random source | two random sources per goal |
| Fixed order | docs, then code |
| Unified index (RAG top-2) | the two most similar items about the goal across all sources |
| **DBR focus** | first the most credible source per goal until one item is found; then the remaining calls go, one at a time, to the goal whose best evidence is least credible, at its next most credible source |

## 4. Measurement (`run_llm.py`)

For each episode and condition the context is rendered in chronological order (the same for all
policies, so order is not a confound) and the model is asked, in one request, for the current
value of the 12 goal settings, as JSON. Ollama, temperature 0, seed 0, `num_ctx` 8192,
`format: json`, no thinking. Identical contexts in one episode are sent once. Each answer is
**correct** (current value), **stale** (an earlier value of the setting), **wrong** (any other
value) or **null**. Models: qwen3.5:2b, llama3.2:3b, qwen3.5:4b, llama3.1:8b and granite4.2:8b on
an RTX 4060 Ti 8 GB; the run took 3 h 47 min (37 to 56 min per model).

## 5. Statistics (`analyze.py`)

Accuracy per episode with 95% bootstrap CIs (2,000 resamples). Pooled per budget: logistic GEE on
every answer, policy (reference DBR) and model as fixed effects, exchangeable correlation clustered
by (model, episode), Holm correction over budgets x policies. Per model and budget: paired
Wilcoxon on episode accuracy, Holm over the 165 tests.

## 6. Results

![Selection by budget](results/fig_selection_by_budget.png)

Experiment A, mean of the five models (%):

| Policy | 15% | 25% | 37.5% | 50% | 75% |
|---|---|---|---|---|---|
| Retrieval order | 14 | 23 | 35 | 46 | 64 |
| Most recent wins | 49 | 62 | 67 | 74 | 78 |
| Majority vote | 59 | 69 | 69 | 75 | 80 |
| Source prior only | 34 | 49 | 67 | 82 | 82 |
| DBR, no relevance | 22 | 38 | 64 | 80 | 86 |
| **DBR** | 58 | **83** | **83** | **84** | **84** |
| Full pool, no budget | 82 | 82 | 82 | 82 | 82 |

- From 25% of the budget on, DBR matches the full pool (no significant difference in the pooled
  test from 25 to 75%) with about a quarter to a third of its tokens. At 15% it is worse than the
  full pool and ties with majority vote: its preference for code, reliable but long, covers fewer
  settings. DBR stops adding items once the goal settings are covered, so 50% and 75% use the same
  context (about 1,350 tokens on average).
- In the pooled tests, DBR is significantly better than every alternative at 25% and 37.5%; at
  50% it ties with source prior and DBR without relevance; at 75% it is better only than retrieval
  order. Per model, 49 of 165 Wilcoxon comparisons favor DBR after Holm, and 3 favor the other
  policy.
- **Where the gain comes from.** At low budgets, most of it is relevance: without it, credibility
  alone (DBR, no relevance) spends the budget on distractor settings and leaves most questions
  without evidence (60% null answers at 25%). Credibility shows its own effect against majority
  and recency: their errors are wrong values (chat proposals win on recency) or stale ones
  (outdated docs win the vote), which DBR avoids. With the full pool, the current value is in the
  context for 97% of the questions, but the models answer only 82% correctly: 14% of the answers
  are stale or wrong, so the models do not resolve the conflicts by themselves.
- qwen3.5:2b is the exception: DBR stays below the full pool and varies widely across episodes.

![Focus](results/fig_focus.png)

Experiment B: DBR focus 84%, fixed order 74%, RAG top-2 70%, random 61% (mean of models), with
fewer tokens than fixed order. DBR focus is better than each alternative in the pooled test
(odds ratios 1.9 to 3.4, p < 0.001) and first in 4 of the 5 models; in qwen3.5:4b fixed order is
ahead (82% vs. 78%).

## 7. Threats to validity

- **Synthetic, planted structure.** The sources, their error rates and the obsolescence are
  planted by us, and the source priors given to DBR follow the same order as the true
  reliabilities (with noise). A real project may have a different order (for example, docs more
  reliable than code for operational settings); the result shows what DBR does when the prior
  order is roughly right, not that it is.
- **Relevance is given.** The goal settings are named in the questions, so relevance is exact. In
  a real agent, relevance must be estimated from the task.
- **Single task type.** Point questions about the current value of a setting. No reasoning over
  several facts, no edits, no tests.
- **Token cost ignored by DBR.** DBR does not weigh credibility against item size, which explains
  its loss at 15%; a cost-aware variant is an obvious next step.
- **Baselines are ours.** They follow common practice but are simple; learned routers, bandits over
  source success and LLM-judged selection (as in Self-RAG) were not run.
- **Small models, one run each.** Five local models of 2 to 8 billion parameters, temperature 0;
  stronger models may resolve conflicts in the full pool better, which would reduce the gap.

## Reproduce

```
pip install -r requirements.txt
python run_llm.py --dry-run                 # sizes of every condition and one prompt
python run_llm.py --model llama3.2:3b       # one model (Ollama running locally)
powershell -ExecutionPolicy Bypass -File run_all.ps1   # the five models, on Windows
python analyze.py                           # tables, figures and tests
```
