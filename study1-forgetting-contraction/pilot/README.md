# Study 1 pilot: the DBR model against simple forgetting policies

A small, cheap experiment for preliminary results, before running SWE-bench. Synthetic
episodes of a code agent (one issue plus two review rounds, a revoked requirement, an
achieved suggestion and an upstream commit) produce context blocks whose ground truth is
known. Every policy decides what leaves the context under the **same token budget**, the
same reduction target (κB, κ = 0.8) and the same protected set (task, requirements in
force, the K = 5 most recent blocks).

| Policy | What it removes |
|---|---|
| Full history (C1) | nothing (reference) |
| Random | random unprotected blocks when over budget (floor) |
| Drop oldest (C2) | oldest unprotected blocks when over budget |
| Supersession filter + drop oldest | older versions of the same file or test, then drop-oldest; isolates the deterministic contrast rule without the DBR model |
| Time decay | lowest strength first, strength = Σ exp(−(t − a)/τ) over creation and every later citation (decay with rehearsal) |
| Forgetting, uniform (C4a) | Algorithm 1, uniform relevance |
| Forgetting, weighted (C4b) | Algorithm 1, weighted relevance |
| DBR (C5) | Algorithm 2 (contraction by credibility), then Algorithm 1 |

The full method (data generation, algorithms, measurement) is in [METHODS.md](METHODS.md).

Relevance, importance and credibility follow Equations (relevance), (importance) and
(credibility) of the method, computed over the beliefs in the current context. Each block
carries one belief.

## How to run

```bash
pip install -r requirements.txt
python run_pilot.py        # no LLM: tuning + test, about 20 s; writes results/
python make_figures.py     # results/fig_pilot_*.png
```

Optional LLM stage, with a local model (see below):

```bash
ollama pull llama3.2:3b
python llm_eval.py --model llama3.2:3b --episodes 20            # moderate budget
python llm_eval.py --model llama3.2:3b --episodes 20 --budget tight
python llm_eval.py --dry-run                                    # show one prompt, no model
```

`--api openai --url http://localhost:8080/v1` points it at any OpenAI-compatible local
server (llama.cpp server, LM Studio, vLLM).

## Protocol

- **Budgets.** Moderate = 50% and tight = 25% of the median peak context of full history
  on the tuning episodes (as in the method).
- **Tuning.** 30 tuning episodes, moderate budget, exact extraction. Each tunable policy
  gets 4 configurations (time decay: τ; C4a: θr, θi on both sides of the guarantee
  θr < v_min/V; C4b: w_s; C5: λ, θc). Shared parameters are tuned on C4a and reused.
  Objective: probes answerable; tie-break: tokens processed. Values in
  `results/params.json`.
- **Test.** 100 new episodes × {moderate, tight} × extraction noise {0, 0.2, 0.4}.
  Noise drops each true goal link and adds a spurious one to an unrelated block with
  probability ε, and misses the contrast between an edit and a conclusion with
  probability 1 − 0.8(1 − ε). It affects only C4a, C4b and C5; deterministic rules (file
  versions, test runs, revocations) stay exact, as in the method.
- **Metrics.** At the end of the episode: share of useful blocks retained (current and
  serving an active goal) and share of obsolete blocks removed (superseded file
  versions, revoked requirements, conclusions drawn from superseded reads). At steps 20,
  30, …, 80: for every file of every active goal, a probe is **answerable** when the
  latest observation of the file is in the context and no superseded version of it (or
  conclusion drawn from one) is. Also: tokens processed over the episode relative to C1,
  and number of removal events (relevant to the cache model, Proposition break-even).
- Mean and 95% bootstrap CI over episodes; paired differences in `results/paired_diffs.csv`.

## Results without LLM (moderate budget, exact extraction)

![metrics](results/fig_pilot_metrics.png)

| Policy | Useful retained | Obsolete removed | Answerable | Tokens (× C1) | Removal events |
|---|---|---|---|---|---|
| Full history (C1) | 100.0 | 0.0 | 52.6 | 1.00 | 0 |
| Random | 65.5 | 67.8 | 48.5 | 0.66 | 4.7 |
| Drop oldest (C2) | 73.3 | 75.0 | 56.7 | 0.67 | 4.7 |
| Supersession filter + drop oldest | 76.4 | 91.2 | 72.8 | 0.62 | 15.3 |
| Time decay | 72.9 | 74.4 | 57.7 | 0.67 | 4.7 |
| Forgetting, uniform (C4a) | 89.2 | 41.0 | 52.7 | 0.55 | 30.9 |
| Forgetting, weighted (C4b) | 89.9 | 34.9 | 51.6 | 0.55 | 31.0 |
| **DBR (C5)** | **99.3** | **95.8** | **90.7** | **0.39** | 39.8 |

All tables with CIs, the tight budget and the noise levels: `results/tables.md`.
LaTeX version of the main table: `results/table_pilot.tex`.

What the pilot suggests (preliminary, synthetic):

1. **C5 is ahead of every baseline** with exact extraction: +34 pp of answerable probes
   over drop-oldest, +33 pp over time decay and +18 pp over the supersession filter
   (moderate budget; all 95% CIs exclude zero). It keeps almost every useful block and
   removes 96% of obsolete ones, with 39% of the tokens of full history.
2. **Forgetting alone does not handle obsolescence.** C4a and C4b retain the most useful
   content among the baselines, but stale reads are still relevant to the goal, so they
   are kept and answerability stays at the level of full history. The gain of C5 over C4b
   (+39 pp) comes from contraction, which supports Hypothesis 4 in the MR setting.
3. **Weighted and uniform relevance do not differ here.** The generator rarely creates
   the case of Proposition priority (blocks serving several suggestions competing with one
   blocking requirement), so the pilot says nothing about Hypothesis 3.
4. **The advantage depends on extraction quality.** At noise 0.2, C5 is still ahead of
   the supersession filter by 5 pp (moderate) and 10 pp (tight); at noise 0.4 it falls
   8 pp behind it (moderate) and ties (tight). Break-even lies between ε ≈ 0.3 (moderate) and 0.4 (tight), so measuring
   extraction quality on the annotated sample, as the method plans, is essential.
5. **Many more removal events.** C4 and C5 remove something at most steps (threshold
   step), 8× more often than drop-oldest. Under prompt caching this can raise cost even
   when tokens fall (Propositions break-even and batching); the cache-aware gating of the
   threshold step should be part of the real experiment.

![noise](results/fig_pilot_noise.png)

## Threats to validity (pilot)

- **Planted facts favor the model that reads them.** The generator and the DBR model
  share the same ontology: obsolescence is created as new versions of the same object and
  as revocations, which is exactly what the contrast relation encodes, and usefulness is
  defined by goal links, which is what relevance uses. With exact extraction C5 is
  therefore close to an oracle. The noise sweep and the supersession-filter baseline
  bound this effect but do not remove it; the results are evidence that the
  implementation behaves as the formal properties predict, not an estimate of the
  effect on real agents.
- **No behavioral feedback.** The scripted agent acts the same whatever the context
  contains; a real agent would re-read removed files or take more steps (the behavioral
  component of the cost model). Accuracy of a real agent is not measured.
- **Proxy metric.** "Answerable" treats any stale version in the context as a conflict.
  A reader that always trusts the most recent entry would answer correctly from full
  history; the LLM stage measures how much stale content actually misleads a model.
- **Simplifications.** One belief per block (no mixed blocks, Proposition result of
  contraction); exact deterministic contrasts; small tuning grids (4 configurations per
  policy) and a single synthetic task family.

## LLM stage (optional, local model)

`llm_eval.py` renders each policy's final context as text (reads show configuration
values of the version read, edits and upstream commits show the new values, model notes
repeat the values of the reads they cite) at 8% of the simulated size, so that full
history fits in about 7k tokens. For every file of every active goal it asks the current
value of one key, in one request per context, and scores exact matches against the
latest version. It writes `results/llm_raw_<model>_<budget>.csv` and
`results/llm_summary_<model>_<budget>.md`, including the agreement between LLM
correctness and the no-LLM proxy.

### Accuracy by budget (5 budgets × 5 models, 20 episodes each)

![by budget](results/fig_llm_by_budget.png)

Budgets of 15%, 25% (tight), 37.5%, 50% (moderate) and 75% of the median peak context
of full history; numbers in `results/llm_comparison.md` (section "Accuracy by budget"),
with paired C5-vs-policy tests for every budget.

- **15%:** every policy collapses (43–62%); the context cannot hold what the questions
  need, and C5 is at most a few points ahead.
- **25% and 37.5%:** C5 leads the best budgeted baseline by 4.5–14 pp with every model.
- **50%:** C5 leads with 4 of 5 models; llama3.2:3b ties (−1.1 pp, CI includes 0).
- **75%:** curves converge. C5 leads by 0.7–2.6 pp with three models and 7.1 pp with
  qwen3.5:2b; with llama3.2:3b the supersession filter is ahead by 6.7 pp (significant).
- **C5 saturates near 37.5%:** above that it keeps about the same context, so extra
  budget does not raise its accuracy while it helps the policies that keep more.
- **Against full history:** C5 is above it from 25–37.5% upward for qwen3.5:2b,
  granite4.2:8b and llama3.1:8b, ties with qwen3.5:4b at 50–75%, and stays below it at
  every budget with llama3.2:3b.
- Full history varied by up to 0.6 pp between identical runs (GPU non-determinism in
  Ollama, even at temperature 0 with a fixed seed).

### Results across local models (Ollama, RTX 4060 Ti 8 GB, 20 test episodes each)

Full tables: `results/llm_comparison.md` (and `.csv`); figures: `results/fig_llm_all_policies.png`
(every policy), `results/fig_llm_models.png` (C5 vs. best baseline vs. full history),
`results/fig_llm_heatmap.png`. Rebuild with `python compare_models.py`.

| Model | Budget | C5 | Best baseline | Full history | C5 − best baseline (pp) |
|---|---|---|---|---|---|
| qwen3.5:2b | moderate | 93.8 [88, 98] | Supersession filter 85.9 | 81.7 | +7.9 |
| qwen3.5:2b | tight | 85.3 [73, 94] | Supersession filter 71.1 | 81.7 | +14.2 |
| llama3.2:3b | moderate | 85.2 [78, 92] | Drop oldest 86.3 | 87.6 | −1.1 |
| llama3.2:3b | tight | 79.8 [72, 87] | Supersession filter 68.4 | 87.6 | +11.5 |
| qwen3.5:4b | moderate | 98.5 [96, 100] | C4b 94.5 | 98.2 | +4.0 |
| qwen3.5:4b | tight | 90.6 [85, 96] | C4b 79.9 | 98.2 | +10.7 |
| llama3.1:8b | moderate | 97.0 [94, 99] | C4a 92.6 | 92.0 | +4.4 |
| llama3.1:8b | tight | 88.6 [82, 94] | C4a 78.0 | 92.0 | +10.7 |

Under the tight budget C5 is 10–14 pp above the best baseline with every model; under the
moderate budget it is the best policy for 3 of 4 models (tie with drop-oldest for
llama3.2:3b). Its prompt is 29% (moderate) and 21% (tight) of full history. The 8B models
ran with Ollama's KV cache quantized to q8_0 (flash attention on) to fit in 8 GB of VRAM.
granite4.2:8b was added later (it runs 11% on CPU at num_ctx 16384). deepseek-r1:8b was
dropped as not viable: it kept reasoning or looping and timed out without answering, with
or without thinking enabled.

### Results with Llama 3.2 3B (Ollama, GPU, 20 test episodes, exact extraction)

Accuracy (%) with 95% bootstrap CI over episodes; prompt size in characters. Full
tables: `results/llm_summary_llama3-2-3b_*.md`; one row per question in `results/llm_raw_*.csv`.

| Policy | Moderate: accuracy | Moderate: prompt | Tight: accuracy | Tight: prompt |
|---|---|---|---|---|
| Full history (C1) | 87.6 [82.1, 92.3] | 25,350 | 87.6 [82.1, 92.3] | 25,350 |
| Random | 78.0 [71.0, 84.7] | 11,543 | 53.3 [42.7, 63.1] | 5,851 |
| Drop oldest (C2) | 86.3 [79.8, 92.2] | 11,894 | 62.2 [55.8, 68.6] | 5,727 |
| Supersession filter + drop oldest | 84.2 [77.8, 90.3] | 11,814 | 68.4 [61.1, 75.4] | 5,785 |
| Time decay | 81.5 [76.2, 87.1] | 11,508 | 56.1 [49.2, 63.5] | 5,809 |
| Forgetting, uniform (C4a) | 76.8 [68.7, 84.1] | 10,601 | 67.8 [61.2, 74.2] | 5,442 |
| Forgetting, weighted (C4b) | 77.1 [70.4, 84.2] | 10,315 | 57.2 [49.9, 64.8] | 5,469 |
| **DBR (C5)** | **85.2 [78.1, 91.7]** | **7,445** | **79.8 [72.5, 87.0]** | 5,320 |

- **Tight budget:** C5 is ahead of every policy with the same budget (79.8% against
  53–68%; its CI does not overlap those of random, drop-oldest, time decay or C4b) and
  close to full history with a prompt almost 5 times smaller.
- **Moderate budget:** C5 ties with full history, drop-oldest and the supersession
  filter, with the smallest prompt (about 60% of the others).
- **Stale content barely misleads this model.** Breaking the questions down by what the
  context holds, accuracy is 88% with only the current observation and 85% with the
  current observation plus a stale version (moderate; 84% and 81% under the tight
  budget). Llama 3.2 3B usually picks the most recent entry, so the no-LLM proxy, which
  counts any stale version as a conflict, is too strict (agreement with the LLM: 61% and
  68% of questions). The LLM-stage advantage of C5 comes mainly from **keeping the
  current evidence under a tight budget** (removing stale versions frees room for it),
  not from avoiding confusion. Questions answered correctly without any observation of
  the file in the context (40% moderate, 28% tight) are answered from model notes that
  repeat the current value, which the proxy does not count as evidence.
- The setting is easy for recency (values are explicit, contexts are short); longer
  contexts, implicit staleness or smaller budgets could change the second point.

The pipeline was tested end to end against a mock server that always takes the most
recent value it reads; that reader scored 100% on full history, which shows that the
LLM stage, unlike the proxy, can reward keeping stale content when the model handles
recency well. Whether Llama 3.2 3B does is exactly what the stage measures.
With 20 episodes it makes 160 requests of up to ~7k tokens: minutes on a GPU, about an
hour on CPU.
