# Study 1: design decisions and open proposals

Recorded on 2026-12-30, updated on 2026-12-31. The paper (`paper/main.tex`) does not include these points yet; it will be updated once the
local model is settled. Nothing here comes from the test split, which has not been run.

## Decided

- **Main model: Qwen3.5-35B-A3B** (2026-12-31), in place of the 4B model. In C1 it solves 67% of the easy runs against
  40%, and 36% of the medium ones. Flint 1.1 was tested and not chosen (`pilot-swebench/README.md`).
- **76 easy plus 33 medium test tasks, 10 repeats per task and condition** (2026-12-31), in place of 76 easy tasks with
  20 repeats. The number is fixed before the test split runs. Adding repeats
  after seeing the results would invalidate the tests.
- **Raise the capability of the local agent before tuning the policies.** Every change applies to all conditions.
  1. Accept commands written directly after `ACTION:`. Replayed on the 322 rejected actions of the first C1 runs on
     the 26 valid tuning tasks, the new parser accepts 265.
  2. Test a larger mixture-of-experts model (Qwen3.5-35B-A3B, compact quantization) split between GPU and RAM.
  3. ~~Test an 8B model already trained for software tasks (SWE-Lego-Qwen3-8B).~~ Dropped on 2026-12-30, after one
     finished task and without a resolve rate. It follows only the OpenHands action format, which the policies do not
     read, and with a window of 32,768 tokens it does not fit in the GPU (22 tokens per second).
  4. Test several attempts per task with a verifier that picks one (`harness/best_of_n.py`).
- **No agent orchestration.** It is itself a way to manage context and would mix with the policies under study.

Fine-tuning our own model was considered and is not planned.

## Why 20 repeats and not 100

Repeats reduce the randomness of the model, not the differences between tasks. If a policy helps on some tasks and
hurts on others, only more tasks help. Approximate power of the non-inferiority test at the first Holm step (76 test
tasks, margin 0.05, alpha 0.05/6), with the within-task variance of the first C1 runs on 26 tasks (0.141):

| Repeats | Power, same effect on every task | Power, effect varies with a standard deviation of 10 points | GPU hours, 6 conditions |
|---|---|---|---|
| 10 | 58% | 43% | 34 |
| 20 | 90% | 66% | 68 |
| 30 | 98% | 77% | 102 |
| 50 | 100% | 86% | 170 |
| 100 | 100% | 93% | 339 |

The hours assume the pace of C1 (27 s per run) and that C4a and C4b, which act the same on this suite, are run once.
Conditions with extra model calls should take longer. The variation of the effect between tasks has not been measured;
tuning will estimate it. If it is large, add tasks before going past 30 repeats. These figures must be computed again
if the model or the harness changes.
They are for the 4B model; the figures for the 35B model are below.

## Power and time with the 35B model

Approximate power at the first Holm step (margin 0.05, alpha 0.05/6) and GPU
hours with the 35B model:

| Tasks | Repeats | Power, same effect on every task | Power, effect SD of 10 points | GPU hours, 5 conditions |
|---|---|---|---|---|
| 76 easy | 10 | 95% | 72% | 69 |
| 76 easy | 20 | 100% | 86% | 137 |
| 76 easy + 33 medium | 5 | 74% | 59% | 62 |
| **76 easy + 33 medium** | **10** | **97%** | **82%** | **124** |
| 76 easy + 33 medium | 20 | 100% | 94% | 247 |

- The power is about the same as with 20 repeats of the easy tasks alone, for slightly less time. The reason to prefer
  it is the longer histories: every medium run passed 3,000 tokens and 78% passed 6,000, against 87% and 50% of the easy.
- Five distinct conditions, because C4a and C4b do the same on this suite. The hours assume the pace of C1 and one
  budget; summaries will take longer, and a second budget adds to them.
- The 33 medium tasks have not been run or checked. The table assumes they behave like the 12 of the pilot. The variance
  between repeats comes from two or three runs per task.
- Large tasks (21% solved, 8 tasks) stay out of the main part.

## Tuning plan

Written on 2026-12-31 before any tuning run (`harness/tune.py`).

- 26 easy tasks (30 steps) and the 12 medium tasks of the pilot (50 steps), two runs each: 76 runs per configuration.
  Budget of 6,000 tokens. The tight budget reuses the parameters.
- Six configurations for C2, C3 and C4a, which are tuned alone; four for C5, C6 and C7, which start from the choice of
  another condition; none for C8. `m` is the number of latest tool results always kept.

| Condition | Configurations |
|---|---|
| C2 | m in {1, 2, 4} x kappa in {0.5, 0.8} |
| C3 | m in {1, 2, 4, 6} with 400 tokens of summary; m in {2, 4} with 800 |
| C4a | (m, kappa) in {(2, 0.5), (4, 0.8)} x relevance in {names, cosine, combined}, theta_i 0.1 |
| C5 | the choice of C4a, with theta_c in {0.3, 0.5} x discount in {0, 0.5} |
| C6 | four learned guidelines, with the m chosen for C3 |
| C7 | the choice of C4a, with keep_i in {0, 0.1} x notes of {400, 800} tokens |
| C8 | the choices of C5 and C7, nothing else to choose |

- **Relevance by cosine** was added on 2026-12-31, before any tuning run of C4a, because it is how Study 4 obtains
  relevance. It is the highest cosine between a piece of the block (2,000 characters) and the goal text, from
  `nomic-embed-text` on the CPU, averaged over the goals by their value. The names rule, defined in the paper, gives only
  0 or 1 with one goal. With cosine, C4a makes no extraction request; C5 keeps it to find contradicted claims. If cosine
  is chosen, the paper must change the definition of relevance and review Propositions 2 and 3, which assume that a
  belief either serves a goal or does not.
- **Combined score, C7 and C8** were added on 2026-12-31 at the request of the author, after the first repeat of three of
  the four C2 configurations was graded and before any tuning run of C3, C4a or later conditions.
  - *Combined score.* With cosine, relevance is almost never 0 or tied, so the threshold step hardly fires and importance
    hardly changes the order. The combined version orders the budget step by the mean of relevance and importance, each
    scaled to [0, 1] over the blocks that can leave. The weight, 0.5, is not tuned. Importance needs the claims of the
    model, so this version pays for their extraction. The threshold step is unchanged.
  - *C7, epistemic summary.* C4b, but the blocks the budget step removes are first condensed into one block of notes, if
    their importance is at least keep_i. What stays is verbatim. C3 summarizes everything old with the same request.
  - *C8.* C7 after contraction. The notes are told which claims were contradicted.
  - C2 and C3 got two more configurations each, so that the extra versions give C4a no advantage in tuning.
  - C7 and C8 are exploratory. They are not in the hypotheses nor in the Holm correction.
- Choice: the highest share of solved runs over the 76 runs; ties go to fewer tokens processed. With 76 runs the noise
  is of several points, so tuning avoids bad settings and does not find the best one. The rates of the chosen
  configurations are optimistic and are not evidence for a policy.
- C4b does the same as C4a here (one goal), so the suggestion weight waits for the merge-request suite. theta_r stays 0,
  because relevance is 0 or 1. The reliability of model claims stays 0.5.
- The test split starts only after the parameters are frozen and with explicit approval.

## Proposed, not decided

**Searching for the finished fix.** Forbid it in the prompt of every condition, or report the matches of
`harness/leak_check.py`. The 35B model did it in none of 112 runs.

**Two-part design.** All comparisons are between policies, within one model and the same tasks. The local model is
never compared with the API model.

| Part | Model | Tasks | Role |
|---|---|---|---|
| Main | local | 76 easy test tasks, 20 repeats; medium tasks if they qualify (they did: 36%) | test the hypotheses |
| Replication | larger, through a paid API | a few harder tasks, fewer repeats, plus about 10 of the easy ones | exploratory: does the effect keep its direction? |

- The easy tasks in the replication are the bridge. Without them, a different effect on the harder tasks could come
  from the difficulty or from the model.
- With about 20 tasks and 5 repeats, only differences of roughly 12 points or more would show. Report this part with
  confidence intervals, as exploratory.
- Medium tasks enter the main part only if the local model solves at least about 10% of them in tuning.
- The task lists are fixed before any policy is compared. The 27 tuning tasks stay out of the final results.
- The token budgets (6,000 and 3,000) were set for short runs. The harder tasks need budgets set by a rule fixed in
  advance, from a small pilot on the API.
- To limit cost, run only C1, C2, C4 and C5 on the API, and measure the real cost on 3 tasks first. **No spending
  without explicit approval.** The provider is open (OpenAI, Anthropic or a hosted Qwen model).

**How to describe the policies of related work.** C2 (drop the oldest) and C3 (summarization) stand for the policies
compared in the Complexity Trap, and C6 follows the idea of ACON. They are our reimplementations in one harness. The
paper should say so and should not compare our resolve rates with the published ones.

**Priority.** The merge-request suite matters more than harder SWE-bench tasks, because only it tests contraction.

## Hardware notes

- `qwen3.5:4b` runs fully on the 8 GB GPU with a window of 65,536 tokens; the largest context seen so far is about
  30,000. What limits the harder tasks is the capability of a model of this size, not the window. This is an
  expectation: those tasks have not been run with it. The 35B model reached 39,717 tokens on the medium ones.
- Keeping the context in RAM (`--no-kv-offload` in llama.cpp) is possible but slow, and saves only about 1 GB with
  Qwen3.5. For a mixture-of-experts model, keeping the context on the GPU and part of the weights in RAM is the
  better first test.
