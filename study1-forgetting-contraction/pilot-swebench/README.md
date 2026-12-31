# Study 1 pilot on SWE-bench Lite (C1, full history), 30 December 2026

**Question.** Can task accuracy give statistically meaningful results for Study 1 with a quantized local
model on the easiest tasks of SWE-bench Lite?

**Answer (first pilot).** Not with `llama3.1:8b`, which solves 3% of the runs. With `qwen3.5:4b`, which solves 33%, yes for
differences of about 5 points or more, with 10 runs per task. The margin is 0.05.

**Update, 31 December 2026.** `Qwen3.5-35B-A3B` solves 67% of the easy runs and 36% of the medium ones on the same
machine, and is the model proposed for the study. See the sections from "A larger model" on.

## Setup

- Hardware: RTX 4060 Ti (8 GB), 31 GB RAM, desktop in use. Ollama 0.40.24, flash attention, KV cache `q8_0`.
- Both models are Q4_K_M: `llama3.1:8b` (digest 46e0c10c039e) and `qwen3.5:4b` (digest d8b0f5e9760c, reasoning
  phase off). Temperature 0.2, top-p 0.9, at most 768 output tokens and 30 steps.
- Tasks: the pilot tasks of `../harness/tasks.csv`, 12 tasks with the smallest reference patches among those
  annotated as under 15 minutes, taken in turn from each repository. The reference patch passes on 11;
  `psf__requests-2317` fails some tests on this machine and was dropped.
- Three runs per task with different seeds, evaluated with the official SWE-bench harness (5.0.2).

## Results

| | llama3.1:8b | qwen3.5:4b | qwen3.5:4b (chosen) |
|---|---|---|---|
| Window (tokens) | 16,384 | 16,384 | 65,536 |
| Runs solved | 1 of 33 (3%) | 7 of 33 (21%) | 11 of 33 (33%) |
| 95% interval (bootstrap over tasks) | 0% to 9% | 6% to 36% | 12% to 58% |
| Tasks solved at least once | 1 of 11 | 5 of 11 | 6 of 11 |
| Runs without any change | 15 | 17 | 17 |
| Runs that filled the window | 4 | 11 | 0 |
| Peak context: median, 75%, 90% | 3,924 / 7,876 / 15,282 | 9,378 / 15,654 / 16,292 | 6,227 / 16,202 / 20,289 |
| Prompt tokens reused from the KV cache | 94% | 91% | 92% |
| Mean time per run, with the container | 49 s | 26 s | 27 s |
| Data and power | `c1-final-llama3.1-8b.csv`, `power-llama3.1-8b.md` | `c1-final-qwen3.5-4b.csv`, `power-qwen3.5-4b.md` | `c1-qwen3.5-4b-64k.csv`, `power-qwen3.5-4b-64k.md` |

The difference between the two windows (7 and 11 solved) is within the noise of 33 runs. The larger window was
chosen because no run fills it, so C1 is a true full history and its peak context is not cut.

`granite4.2:8b` was started and stopped before it finished a task: it does not fit in the GPU at 16,384 tokens
and its steps took up to 34 s. It has no result.

## Power

For the chosen setting, 80% power, no true difference and no policy-by-task effect:

| Goal | Tasks, alpha 0.05 | Tasks, alpha 0.05/6 (first Holm step) |
|---|---|---|
| Non-inferiority, margin 0.05, 10 runs per task | 60 | 102 |
| Non-inferiority, margin 0.05, 3 runs per task | 200 | 339 |
| Non-inferiority, margin 0.03, 10 runs per task | 167 | 282 |

The test split has 76 tasks. With 10 runs each, the non-inferiority test has 88% power at alpha 0.05 and 66% at
0.05/6, and the smallest gain a superiority test detects with 80% power is 4.4 and 5.8 points.

At 27 s per run, 76 tasks, 10 runs and 7 conditions take about 40 hours of GPU. Conditions that write
summaries will take longer.

## All tuning tasks (C1)

The 15 other tuning tasks were run in the same way (window of 65,536 tokens, three runs each). Their reference
patches all pass. Together with the 11 pilot tasks (`c1-tuning26.csv`, `power-c1-tuning26.md`):

| | 11 pilot tasks | 15 other tasks | 26 tasks |
|---|---|---|---|
| Runs solved | 11 of 33 (33%) | 14 of 45 (31%) | 25 of 78 (32%, 95% interval 19% to 46%) |
| Tasks solved at least once | 6 | 9 | 15 |
| Median peak context (tokens) | 6,227 | 6,278 | 6,253 |
| Runs above 6,000 tokens | 17 | 25 | 42 (54%) |

The resolve rate holds on tasks that were not used to choose the model. The variance between repeats is higher than
in the pilot (0.141 against 0.121), so the 76 test tasks with 10 runs give less power than first computed: 83% at
alpha 0.05 and 58% at 0.05/6, and detectable gains of 4.8 and 6.2 points.

About 25% of the actions in these logs (304 of 1,197 when 75 of the 78 runs were done) were rejected as invalid.
In 231 of them the model wrote a command such as `grep` directly after `ACTION:`.

## C1 after accepting direct commands

The harness now accepts a command written directly after `ACTION:`, a `list` action, and an edit without code fences.
The same 26 tasks were run again, three times each (`c1-v2.csv`, `power-c1-v2.md`):

| | Before | After |
|---|---|---|
| Runs solved | 25 of 78 (32%) | 31 of 78 (40%, 95% interval 26% to 55%) |
| Tasks solved at least once | 15 | 17 |
| Rejected actions | 322 of 1,298 (25%) | 88 of 1,372 (6%) |
| Runs with a patch | 40 | 57 |
| Runs above 6,000 tokens | 42 (54%) | 50 (64%) |

The paired difference is 7.7 points (95% interval 1.3 to 15.4, bootstrap over tasks). The parser was changed after
reading logs of these same tasks, so the gain on other tasks may be smaller. The variance between repeats is the same
(0.141), so the power figures do not change.

## Several attempts and a verifier

`best_of_n.py` treats the three repeats as attempts. The same 4B model reads the issue and each patch, without the
tests, and the patch with the highest probability of being right is chosen:

| Attempts | One at random | Most common patch | Verifier | Any attempt right |
|---|---|---|---|---|
| 1 | 40% | 40% | 40% | 40% |
| 2 | 40% | 47% | 53% | 54% |
| 3 | 40% | 50% | 62% | 65% |

Part of the gain comes only from discarding runs without a patch: a random choice among the patches that exist gives
49%. The verifier picked a right patch in 7 of the 8 tasks that had both right and wrong patches, which is too few to
trust the size of the gain. Across tasks it separates right from wrong patches only moderately (AUC 0.65).

## A larger model: Qwen3.5-35B-A3B

A mixture-of-experts model, file `Qwen3.5-35B-A3B-UD-IQ3_XXS.gguf` (13.1 GB, about 3 bits per weight) from
`unsloth/Qwen3.5-35B-A3B-GGUF`, SHA-256 `9f7f59280fcac9373f9122de0ed7a19e014fc14120a68b343ea46ac5f5dd96cd`. Ollama
splits it between the GPU and the RAM (44% on the GPU with a window of 65,536 tokens) and it writes about 43 tokens
per second. C1 on the same 26 tasks, two runs each (`c1-qwen3.5-35b-iq3.csv`):

| | 35B, two runs per task | 4B, three runs per task |
|---|---|---|
| Runs solved | 35 of 52 (67%, 95% interval 50% to 83%) | 31 of 78 (40%, 26% to 55%) |
| Tasks solved at least once | 19 of 26 | 17 of 26 |
| Rejected actions | 19 of 668 (3%) | 88 of 1,372 (6%) |
| Runs above 6,000 tokens | 26 (50%) | 50 (64%) |
| Runs above 3,000 tokens | 45 (87%) | |
| Mean time per run | 65 s | 36 s |
| Variance between repeats (w) | 0.058 | 0.141 |

Only 3 of the 26 tasks changed outcome between the two runs, so w is estimated from few cases. If it holds, fewer
repeats are needed than with the 4B model. It solves the easy tasks with short histories, which leaves the policies
little to remove.

## Medium tasks

12 tasks drawn at random (seed 2026) from the 45 of SWE-bench Lite annotated "15 min - 1 hour" by SWE-bench Verified.
The official patch passes on all 12 here. They are tuning tasks from now on. C1 with the 35B model, three runs each, up
to 50 steps (`c1-medium12-35b.csv`):

| | 12 medium tasks |
|---|---|
| Runs solved | 13 of 36 (36%, 95% interval 14% to 58%) |
| Tasks solved at least once | 6 of 12 |
| Runs above 6,000 and 3,000 tokens | 28 (78%) and 36 (100%) |
| Largest context | 39,717 tokens |
| Mean time per run | 120 s |
| Variance between repeats (w) | 0.111 |

The rate is above the 10% set beforehand for medium tasks to enter the main part, and the longer histories give the
policies more to act on.

## Large tasks

8 tasks of SWE-bench Lite, 3 annotated as 1 to 4 hours and 5 without annotation whose official patch changes more than 12
lines. The official patch passes on all 8. C1 with the 35B model, three runs each, up to 50 steps (`c1-large8-35b.csv`):
5 of 24 runs solved (21%, 95% interval 4% to 46%), 3 of 8 tasks solved at least once, 92 s per run, largest context
31,116 tokens. Too few tasks and too few solved runs for the main part of the study.

## Flint 1.1

A 40B mixture-of-experts model compressed to about 3 bits per weight, run through Ollama with 65% on the CPU and 35% on
the GPU at a window of 65,536 tokens (43 to 47 tokens per second). It ignored the plain action format, so it uses
`--actions glm`. C1 only, reasoning off:

| | Easy, 26 tasks | Medium, 12 tasks | Large, 8 tasks |
|---|---|---|---|
| 35B | 35 of 52 (67%) | 13 of 36 (36%) | 5 of 24 (21%) |
| Flint, temperature 0.2 | 15 of 52 (29%) | 3 of 36 (8%) | 2 of 16 (13%) |
| Flint, temperature 1.0 (recommended by its vendor) | 11 of 26 (42%, 95% interval 23% to 62%) | 3 of 12 (25%, 0% to 50%) | not run |
| Flint at 1.0, mean time per run | 85 s | 181 s | |

- At 0.2, the temperature of the other models, 84 of the 104 runs ended in a loop of repeated actions, so those numbers
  understate the model. At 1.0 only 2 of 38 did; 31 of 38 reached the step limit instead.
- 35B minus Flint at 1.0, paired by task: 25 points on the easy tasks (95% interval 6 to 44) and 11 on the medium ones
  (-3 to 28). The Flint side has one run per task, and the medium difference is not established.
- The two models used different action formats and temperatures. This compares two settings, not the models in general.
- With reasoning on (temperature 1.0), 1 of 4 easy tasks was solved at about 1,000 s per run. Those 4 were taken from
  tasks that Flint had failed at 0.2 and the 35B had solved, so 1 of 4 is not a general rate.
- A presence penalty of 1.5 on 8 tasks selected in the same way solved 4, as many as without it.

Files: `c1-flint-*.csv` (0.2) and `flint-t1*.csv` (1.0).

## Runs that look for the finished fix

Some Flint runs searched for the published fix: git history, the whole disk, `pip download` of a newer release, GitHub.
The containers have no network and their history stops before the fix. `harness/leak_check.py` lists such commands. It is
a wide filter that also matches a harmless `git log`:

| Runs | With a match |
|---|---|
| 35B, all | 0 of 112 |
| 4B, `c1-v2` | 0 of 78 |
| Flint, temperature 0.2 | 7 of 104 |
| Flint, temperature 1.0 | 12 of 38 |

In the matches read, no search returned the fix. Only the beginning of each result was read, so this is not a full audit.

SWE-bench is public and the model may have seen some of these fixes in training. That inflates the resolve rate, for
all conditions alike.

## Limits

- The rates and variances come from 26 easy, 12 medium and 8 large tasks with one to three runs each. They are rough.
- Any policy-by-task effect raises the number of tasks needed.
- The prompt, the action formats, the models and the window were chosen on these tasks, so they all belong to the
  tuning split. With the first complete version `llama3.1:8b` solved 0 of 33 runs (`first-prompt-llama3.1-8b.csv`).
- The easy tasks were chosen for being easy, and the harness is our own: the resolve rates are not comparable with those
  of other studies.
- Every run here is C1. Nothing here says which policy is better.
- The benchmark is public and may be in the training data of the models.
