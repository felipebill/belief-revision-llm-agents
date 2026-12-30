# Study 1 pilot on SWE-bench Lite (C1, full history), 30 December 2026

**Question.** Can task accuracy give statistically meaningful results for Study 1 with a quantized local
model on the easiest tasks of SWE-bench Lite?

**Answer.** Not with `llama3.1:8b`: it solves 3% of the runs, too close to zero to compare policies. With
`qwen3.5:4b`, which solves 21% on the same tasks, accuracy is measurable, but the planned margin of 0.03 needs
more tasks than the easy pool has. A margin of 0.05 with 10 runs per task is within reach.

## Setup

- Hardware: RTX 4060 Ti (8 GB), 31 GB RAM, desktop in use. Ollama 0.40.24, flash attention, KV cache `q8_0`.
- Both models are Q4_K_M: `llama3.1:8b` (digest 46e0c10c039e) and `qwen3.5:4b` (digest d8b0f5e9760c, reasoning
  phase off). Window 16,384 tokens, temperature 0.2, top-p 0.9, at most 768 output tokens and 30 steps.
- Tasks: the pilot tasks of `../harness/tasks.csv`, 12 tasks with the smallest reference patches among those
  annotated as under 15 minutes, taken in turn from each repository. The reference patch passes on 11;
  `psf__requests-2317` fails some tests on this machine and was dropped.
- Three runs per task with different seeds, evaluated with the official SWE-bench harness (5.0.2).

## Results

| | llama3.1:8b | qwen3.5:4b |
|---|---|---|
| Runs solved | 1 of 33 (3%) | 7 of 33 (21%) |
| 95% interval (bootstrap over tasks) | 0% to 9% | 6% to 36% |
| Tasks solved at least once | 1 of 11 | 5 of 11 |
| Runs without any change | 15 | 17 |
| Runs that filled the window | 4 | 11 |
| Peak context: median, 75%, 90% | 3,924 / 7,876 / 15,282 | 9,378 / 15,654 / 16,292 |
| Prompt tokens reused from the KV cache | 94% | 91% |
| Mean time per run, with the container | 49 s | 26 s |

Peaks are cut at the window, so the upper quantiles are lower bounds. Per-run data are in the CSV files.

`granite4.2:8b` was started and stopped before it finished a task: it does not fit in the GPU at this window
and its steps took up to 34 s. It has no result.

## Power

Full tables: `power-llama3.1-8b.md` and `power-qwen3.5-4b.md`. For `qwen3.5:4b`, 80% power, alpha 0.05 in a
single test (the Holm correction asks for about 70% more tasks at its first step):

| Goal | 3 runs per task | 10 runs per task |
|---|---|---|
| Non-inferiority, margin 0.03 | 694 tasks | 209 tasks |
| Non-inferiority, margin 0.05 | 250 tasks | 76 tasks |
| Smallest gain detected with the 103 easy tasks | 7.8 points | 4.3 points |

The easy pool has 103 tasks (45 annotated as under 15 minutes, 58 chosen by patch size), and some go to the
tuning split. With `llama3.1:8b` the required numbers look smaller only because the variance vanishes near
zero: a policy that solves nothing would lose about 0.03 and still sit at the margin.

At 26 s per run, 100 tasks, 10 runs and 7 conditions take about 51 hours of GPU with `qwen3.5:4b`.

## Limits

- 11 tasks: the rates and the variance are rough, and the tasks have the smallest patches of the pool, so the
  rate on the whole pool may be lower.
- The power model has no policy-by-task effect; any such effect raises the numbers.
- The prompt and the action format were adjusted on these tasks during the pilot. With the first complete
  version `llama3.1:8b` solved 0 of 33 runs (`first-prompt-llama3.1-8b.csv`). These tasks belong to the tuning split.
- The benchmark is public and may be in the training data of the models.
- Contexts are short with `llama3.1:8b`: a budget of half the median peak is about 2,000 tokens, so token savings
  would be measured on contexts far smaller than those of agents in practice.
