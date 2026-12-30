# Study 1 pilot on SWE-bench Lite (C1, full history), 30 December 2026

**Question.** Can task accuracy give statistically meaningful results for Study 1 with a quantized local
model on the easiest tasks of SWE-bench Lite?

**Answer.** Not with `llama3.1:8b`, which solves 3% of the runs. With `qwen3.5:4b`, which solves 33%, yes for
differences of about 5 points or more, with 10 runs per task. The study now uses this model, a margin of 0.05
and 10 runs per task.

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

## Limits

- 11 tasks: the rates and the variance are rough, and the tasks have the smallest patches of the pool, so the
  rate on the whole pool may be lower. The power is computed again on the 27 tuning tasks.
- Any policy-by-task effect raises the number of tasks needed.
- The prompt, the action format, the model and the window were chosen on these tasks, so they belong to the
  tuning split. With the first complete version `llama3.1:8b` solved 0 of 33 runs (`first-prompt-llama3.1-8b.csv`).
- The tasks are the easiest ones on purpose: conclusions hold for easy tasks and a small model, and the resolve
  rates are not comparable with those of other studies.
- The benchmark is public and may be in the training data of the models.
