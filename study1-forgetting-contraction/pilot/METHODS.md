# Study 1 pilot: data generation, algorithms and measurement

This file records how the pilot dataset was generated, which algorithms were run, and how
every number in `results/` was measured, so that the pilot can be reproduced and cited.
It describes the code as of the branch `study1-pilot-forgetting` (PR #1), December 2026.
Results and their interpretation are in `README.md`; this file covers method only.
See also `README.md` (how to run, results) and the Study 1 method (`study1/methods.tex`, `study1/formal.tex` in the project files).

## 1. Overview

The pilot compares context-management policies for a code agent under a fixed token budget.
It has two stages that share the same synthetic episodes:

1. **No-LLM stage** (`run_pilot.py`): every policy is simulated on 100 test episodes, and the
   final and intermediate contexts are scored against a ground truth known by construction.
2. **LLM stage** (`llm_eval.py`): the final context of each policy is rendered as text and a
   local language model answers questions whose answers are known; accuracy is measured.

No real agent acts in either stage: the agent's actions are scripted by a random generator,
and do not depend on what each policy keeps. Policies differ only in what they remove.

## 2. Dataset: synthetic episodes (`sim.py`)

An episode is generated deterministically from an integer seed (`numpy.random.default_rng`).
It is a sequence of context blocks produced over `T = 80` steps (step 0 holds the task).
Each block carries exactly one belief.

### 2.1 Files and goals

- 30 files (`N_FILES`), permuted per episode. Each file holds two configuration keys
  (`TIMEOUT`, `MAX_RETRIES`, `BATCH_SIZE`, `PORT`, `CACHE_TTL`, `POOL_SIZE`; chosen by file
  index) whose values change at every new version of the file.
- Six goals, a miniature of the merge-request (MR) suite of the method:

| Goal | Kind | Files | Arrives at | Leaves at |
|---|---|---|---|---|
| g0 | issue (value 1) | 3 | step 0 | never |
| g1 | blocking requirement | 2 | step 20 (review round 1) | step 55 if revoked |
| g2 | suggestion | 1 | step 20 | step 55 if revoked |
| g3 | suggestion | 2 | step 20 | step 65 (marked achieved) |
| g4 | blocking requirement | 2 | step 40 (review round 2) | never |
| g5 | suggestion | 1 | step 40 | never |

  One of g1 or g2 (chosen at random) is revoked at step 55. The remaining 19 files are
  distractors that serve no goal.
- **Upstream commit:** at step 50 the first file of g0 or g1 (random) changes version
  without the agent editing it, so earlier reads of it become stale.

### 2.2 Blocks and the scripted agent

Scripted events at a step come before the agent's action: a review comment when a goal
arrives, a revocation comment when a goal is revoked, the upstream commit at step 50.
Then the agent picks a target among the active goals (uniformly) and one action:

| Action | Probability | Block produced | Tokens (median, lognormal σ) | Source reliability ρ |
|---|---|---|---|---|
| read | 0.40 | file read; a file of the target goal w.p. 0.55, else a distractor | 1400, 0.6 | 1 |
| search | 0.12 | search output; linked to the target w.p. 0.40 | 600, 0.5 | 1 |
| edit | 0.12 | edit of a file of the target that was observed; creates a new version | 300, 0.4 | 1 |
| conclusion | 0.16 | model note citing 1–3 latest observations of the target's files (support) | 350, 0.4 | ρm = 0.7 |
| test | 0.10 | test run for the target goal (run counter = version) | 800, 0.5 | 1 |
| think | 0.10 | model note serving no goal | 250, 0.4 | ρm = 0.7 |

Other blocks: task (600 tokens), review comment (150), revocation (100), upstream commit (200).
An edit or conclusion falls back to a read if no file of the target was observed yet.
Token sizes are drawn as `max(30, lognormal(log(median), σ))`. On average an episode has 88
blocks (36.7 reads, 10.1 conclusions, 9.4 searches, 8.1 think notes, 8.0 tests, 7.7 edits,
5 comments, 1 revocation, 1 commit, 1 task), and the median peak context of full history on
the tuning episodes is **83,292 tokens**.

### 2.3 Relations extracted at run time

These are what the policies see (the "belief network"):

- **Goal links** (`Block.goals`): a file observation links to every goal that touches the
  file; a test or conclusion links to its target goal; a search links to its target with
  probability 0.40. Comments link to their own goal.
- **Support** (`Block.supports`): a conclusion is supported by the observations it cites; an
  edit is supported by the observation of the file it edits. Citing a block records an
  "access" at that step (used by the time-decay baseline).
- **Contrast** (`Block.contrasts`, symmetric): deterministic rules, always exact: two
  observations of the same file (read, edit, commit) with different versions; two runs of
  the same test; a revocation and the comment it revokes. Model-based rule: when a file is
  edited, the edit contrasts each conclusion that cites an older version of that file, with
  probability 0.8 × (1 − ε).

### 2.4 Extraction noise ε

To model extraction errors, `generate(seed, noise=ε)` perturbs the goal links with a
separate random stream (so the episode itself is identical at every ε): each true goal link
is dropped with probability ε, and an unlinked read, search or think block gets a spurious
link to a random goal that has already arrived with probability ε. Conclusion contrasts are
detected with probability 0.8(1 − ε). Deterministic contrasts and support are never
perturbed. ε ∈ {0, 0.2, 0.4} in the no-LLM stage; ε = 0 in the LLM stage.

### 2.5 Ground truth (used only for scoring)

- **Obsolete (superseded) at step t:** a file observation or test run for which a later
  block of the same object with a different version exists by step t; a requirement
  comment whose goal was revoked by step t; a conclusion whose cited observation is
  obsolete (propagation).
- **Useful at step t:** not obsolete and directly serving a goal active at step t.
- Blocks that are neither (distractors, think notes, evidence of an achieved goal,
  revocation notices) are neutral.

## 3. Policies (`policies.py`)

All policies share: the budget B; the reduction target κB with κ = 0.8 (once the context
exceeds B, blocks are removed until it is at most κB); and the protected set P = the task
block, the comments of goals in force, and the K = 5 most recent blocks. A policy is
applied after every step, after the step's blocks are appended.

| Id | Policy | Threshold step (runs every step) | Budget step (when tokens > B) |
|---|---|---|---|
| C1 | Full history | — | — (no budget) |
| — | Random | — | remove random unprotected blocks |
| C2 | Drop oldest | — | remove oldest unprotected blocks |
| — | Supersession filter + drop oldest | remove an observation of a file or test when a newer version of the same object is in the context | oldest first |
| — | Time decay | — | lowest strength first, strength = Σ exp(−(t − a)/τ) over the creation step and every citation step a |
| C4a | Forgetting, uniform | Algorithm 1: remove if r(b) ≤ θr and i(b) < θi | ascending (r, i, age) |
| C4b | Forgetting, weighted | same, weighted goal values | same |
| C5 | DBR: forgetting + contraction | Algorithm 2 (contraction), then Algorithm 1 | same as C4b |

Epistemic properties, computed over the blocks currently in the context (Section
"Epistemic properties" of the method):

- **Relevance** r(b) = Σ v(g) over active goals g served by b or by any block b supports
  (transitively), divided by Σ v(g) over active goals. Uniform: v(g) = 1. Weighted:
  v(g) = 1 for the issue and blocking requirements, w_s for suggestions.
- **Importance** i(b) = number of blocks in the context that depend on b through support
  (transitively), divided by max(1, n − 1).
- **Credibility** c(b) = ρ(b) · S / (S + K), with S = 1 + Σ ρ over supporters in the context,
  K = Σ ρ(a) · λ^[a older than b] over contrasting blocks a in the context.
- **Contraction** (Algorithm 2): repeat — X = unprotected blocks b with c(b) ≤ θc and some
  contrasting a in the context with c(a) > c(b); remove X; recompute — until X is empty.
  With one belief per block, a block is removed when its belief is in X.

## 4. Protocol (`run_pilot.py`)

- **Seeds:** tuning episodes 1000–1029 (30); test episodes 0–99 (100). The random policy
  uses the episode seed.
- **Budgets:** moderate = 50% and tight = 25% of the median peak context of full history on
  the tuning episodes (B = 41,646 and 20,823 tokens). The LLM stage later added 15%, 37.5%
  and 75% of the same median (12,494, 31,235 and 62,469 tokens).
- **Tuning:** at the moderate budget with ε = 0, each tunable policy got 4 configurations,
  scored by the mean share of answerable probes (tie-break: fewer tokens processed).
  Shared parameters (θr, θi) were tuned on C4a and reused by C4b and C5; w_s on C4b and
  reused by C5; (λ, θc) on C5. Grids and selected values:

| Policy | Grid | Selected |
|---|---|---|
| Time decay | τ ∈ {5, 10, 20, 40} | τ = 5 |
| C4a | θr ∈ {0, 0.2} × θi ∈ {0.02, 0.1} | θr = 0, θi = 0.1 |
| C4b | w_s ∈ {0.1, 0.2, 0.35, 0.5} | w_s = 0.1 (all four scored the same) |
| C5 | λ ∈ {0, 0.5} × θc ∈ {0.4, 0.6} | λ = 0, θc = 0.6 |

  θr = 0.2 lies above the guarantee θr < v_min/V = 1/6 of Proposition "Preservation of
  goal-serving blocks"; θc = 0.6 satisfies θc ≥ 1/2 of Proposition "Recent observations
  prevail". The full tuning log is in `results/params.json`.
- **Test:** parameters frozen; 100 test episodes × {moderate, tight} × ε ∈ {0, 0.2, 0.4}.

## 5. Measurement, no-LLM stage

Computed by `metrics()` in `run_pilot.py`, per episode:

- **Useful retained:** share of the blocks useful at T = 80 that are in the final context.
- **Obsolete removed:** share of the blocks obsolete at T that are not in the final context.
- **Answerable probes:** at steps 20, 30, …, 80, for every active goal and every file of it
  that has been observed, the probe is answerable when the latest observation of the file
  (read, edit or commit) is in the context and no superseded observation of it, nor a
  conclusion citing one, is. Mean over all probes of the episode.
- **Current evidence present:** the same probes, requiring only the latest observation.
- **Useful share of context:** useful tokens / total tokens in the final context.
- **Tokens processed:** sum over steps of the context size after the policy runs, divided
  by the same sum for full history on the same episode.
- **Removal events:** number of steps at which the policy removed at least one block.

## 6. Measurement, LLM stage (`render.py`, `llm_eval.py`)

### 6.1 Rendering

The final context (step T) of each policy is rendered as plain text, blocks in
chronological order. Values are a deterministic hash of (seed, file, key, version),
integers in [10, 999]:

- read: `[read] src/module_07.py` followed by both key values of the version read and
  filler code lines;
- edit / upstream commit: header and the new values;
- conclusion: `[assistant note] I checked that TIMEOUT in src/module_07.py is 412; …`,
  repeating the first key of each cited observation, so stale conclusions carry stale values;
- review comment, revocation (`Disregard requirement R2.`), test run, search output and
  think notes as short text with filler.

Filler is sized to 8% of the block's simulated tokens (`SCALE = 0.08`), so that full
history fits in about 7k tokens (about 25k characters) while relative block sizes are kept.

### 6.2 Questions and scoring

- For every goal active at T and every file of it observed during the episode, one
  question: the current value of the file's first key (the key conclusions repeat). About
  6–7 questions per episode (133 per policy over 20 episodes).
- One request per context: a system message ("You are a coding agent. The context below is
  your working memory … Answer only from the context."), then the context in `<context>`
  tags and the instruction to return a JSON object mapping each question id to the current
  value as an integer, or null.
- **Correct** = the parsed integer equals the value of the latest version. Null, a stale
  value, or unparsable JSON count as wrong. Guessing has a chance near 1/990.
- **Accuracy** = mean of correct answers per episode, then mean over episodes.

### 6.3 Models and serving

- Ollama 0.40.22 on Windows, NVIDIA GeForce RTX 4060 Ti (8 GB), 31 GB RAM.
- Request options: `temperature = 0`, `seed = 0`, `num_ctx = 16384`, `format = "json"`,
  `think = false`.
- Models (Q4 weights from the Ollama library): `qwen3.5:2b`, `llama3.2:3b`, `qwen3.5:4b`,
  `llama3.1:8b`, `granite4.2:8b`. The 8B models ran with `OLLAMA_FLASH_ATTENTION=1` and
  `OLLAMA_KV_CACHE_TYPE=q8_0` to fit the GPU; `granite4.2:8b` still ran 11% on CPU.
- `deepseek-r1:8b` was dropped as not viable: with or without thinking it reasoned or
  looped until the 600 s timeout and returned no answer in the smoke test.
- 20 test episodes (seeds 0–19), ε = 0, five budgets per model. Runtimes were 8–13 min per
  budget for the 2–8B models on GPU and 17–23 min for granite.
- Ollama on GPU was not fully deterministic: full history, whose context is identical at
  every budget, varied by up to 0.6 pp between runs.

## 7. Statistics

- 95% confidence intervals by nonparametric bootstrap over episodes (2,000 resamples,
  percentile method, resampling seed 0), on episode-level means.
- Paired comparisons (C5 minus each policy) on the same episodes and questions: bootstrap
  of the per-episode differences. A difference is called significant when its 95% CI
  excludes 0 (`compare_models.py`, uncorrected).
- Inferential analysis (`stats_analysis.py`, output `results/stats_analysis.md`,
  `stats_comparisons.csv`, `stats_pooled.csv`): for each of the 175 comparisons (5 models ×
  5 budgets × 7 policies vs. C5), paired Wilcoxon signed-rank (primary), paired t-test
  (robustness) and paired bootstrap p-value on the 20 episode differences, each family
  Holm-corrected; effect sizes in pp and Cohen's d_z. Pooled per budget: logistic GEE on
  every answer, policy (reference C5) and model as fixed effects, exchangeable correlation
  clustered by (model, episode), robust SEs, Holm over budgets × policies.

## 8. Reproducing

```bash
cd study1-forgetting-contraction/pilot
pip install -r requirements.txt
python run_pilot.py              # no-LLM stage: results/raw.csv, summary.csv, tables.md, params.json
python make_figures.py           # results/fig_pilot_*.png
ollama pull qwen3.5:2b           # and the other models
for b in 0.15 tight 0.375 moderate 0.75; do
  python llm_eval.py --model qwen3.5:2b --episodes 20 --budget $b
done
python compare_models.py         # results/llm_comparison.*, fig_llm_*.png
python stats_analysis.py         # results/stats_analysis.md, stats_*.csv
```

## 9. Output files

| File | Content |
|---|---|
| `results/params.json` | budgets, median peak, selected parameters, tuning log, seeds |
| `results/raw.csv` | no-LLM stage, one row per policy × episode × budget × noise |
| `results/summary.csv`, `tables.md`, `table_pilot.tex` | no-LLM means and 95% CIs |
| `results/paired_diffs.csv` | no-LLM paired differences, C5 minus each policy |
| `results/llm_raw_<model>_<budget>.csv` | LLM stage, one row per question: policy, file, key, truth, answer, correct, proxy, prompt size |
| `results/llm_summary_<model>_<budget>.md` | per-run accuracy table |
| `results/llm_comparison.md`, `.csv` | all models and budgets, paired tests, accuracy by budget |
| `results/fig_*.png` | figures |

## 10. Known limitations of the method

- Synthetic episodes whose staleness is explicit (versions, revocations), which is exactly
  what the contrast relation encodes: the setting favors C5 by construction.
- One task type and one question type (current value lookup); no question requires
  history, so no policy is penalized for removing old versions.
- Scripted agent: no behavioral feedback from what a policy removes.
- One belief per block; small tuning grids; 20 episodes per cell, so per-cell tests are
  underpowered after correction for 175 comparisons (the pooled analysis is the main test).
