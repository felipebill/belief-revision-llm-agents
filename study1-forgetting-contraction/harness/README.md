# Study 1 harness: a code agent on a local model

Runs a coding agent on SWE-bench Lite tasks with a model served by Ollama, and changes only the
policy that decides which blocks leave the context. Everything runs on one machine, without an API.

| File | Role |
|---|---|
| `select_tasks.py`, `tasks.csv` | fixed rule for the easy tasks of SWE-bench Lite (tiers A and B, pilot subset, tuning and test split) |
| `agent.py` | system prompt, action format, agent loop, log |
| `container.py` | tools (shell, view, edit) in the task's evaluation image, without network |
| `policies.py` | context blocks, placeholder, and the policies of C1 to C8 |
| `network.py` | belief network of C4a, C4b and C5: extraction rules, relevance, importance, credibility, forgetting, contraction |
| `optimize_guideline.py` | learns the summary guideline of C6 from runs that C1 solved and C3 did not |
| `ollama_client.py` | chat request, token counts split into reused and evaluated, model identity |
| `run.py` | runs tasks under one condition; finished runs are skipped, so it can be resumed |
| `evaluate.py` | official SWE-bench evaluation of a run or of the reference patches |
| `tune.py` | runs the tuning grid of C2 to C8 and ranks the configurations |
| `leak_check.py` | lists the runs that looked for a finished fix in git history, installed packages or the network |
| `summarize.py`, `power.py` | per-run table, peak contexts, power of the accuracy tests |

## Conditions

    python run.py --run-id c2 --condition C2 --budget 6000 --tasks django__django-10914
    python run.py --run-id c5 --condition C5 --budget 6000 --param keep_recent=2 theta_i=0.1 --tasks ...
    python optimize_guideline.py --full c1 --compressed c3 --out guidelines      # both runs evaluated first
    python run.py --run-id c6 --condition C6 --budget 6000 --guideline guidelines/guideline-1.txt --tasks ...

| Id | Policy | Acts |
|---|---|---|
| C1 | full history | never |
| C2 | masks the oldest tool results, down to `kappa` * budget | above the budget |
| C3 | a summary by the same model replaces everything before the recent steps | above the budget |
| C4a | forgetting, every goal with the same value | every step, and above the budget |
| C4b | forgetting, suggestions of a reviewer worth `suggestion` | same |
| C5 | contraction, then C4b | same |
| C6 | C3 with a learned guideline | above the budget |
| C7 | C4b, with notes written about the blocks that the budget step removes | above the budget |
| C8 | C7 after contraction; the notes are told what was contradicted | at every step |

All of them keep the steps since the `keep_recent`-th latest tool result. The parameter values in the code are
starting points, not tuned ones. On issues without a reviewer there is one goal, so C4a and C4b do the same.

How the belief network is built:

- Files changed by a tool call are found by comparing hashes, so `sed -i` counts as an edit.
- A view, or `cat`, `head`, `tail`, `sed -n` of a file, is a read of its current version. A change contrasts every
  earlier read of the file. The last read supports the edit.
- Two outcomes of the same command contrast when the repository changed between them.
- A belief is linked to a goal when it contains a file, symbol or call named in the goal.
- Text the model writes before an action goes to the same model with a JSON schema, which returns the claims, the
  blocks they cite and the earlier claims they contradict. About half of the replies in the pilot have such text.
- Tool calls stay in the context. Requirements and revocations (`review`, `revoke`, `upstream`) have rules and
  tests, but nothing produces them until the merge-request suite exists.

## Setup

Docker, Ollama and Python 3.13. The server needs `OLLAMA_FLASH_ATTENTION=1` and `OLLAMA_KV_CACHE_TYPE=q8_0`.

    pip install -r requirements.txt
    ollama pull qwen3.5:4b
    python select_tasks.py
    python evaluate.py --gold --tasks django__django-11179     # check an image with the reference patch
    python run.py --run-id c1-pilot --pilot --repeats 3
    python evaluate.py --run-id c1-pilot
    python summarize.py --run-id c1-pilot --out ../pilot-swebench
    python power.py --run-id c1-pilot --out ../pilot-swebench/power.md
    python -m unittest discover tests

The defaults of `run.py` are those of the study: `qwen3.5:4b`, reasoning phase off, window of 65,536 tokens.
Each evaluation image is about 4.2 GB on disk (1.1 GB to download) and shares layers with images of the same
repository. Docker Hub limits anonymous downloads (100 per hour when we ran), so fetch the images in batches.
Set `HF_HUB_OFFLINE=1` after the first run to skip the online check of the dataset.

## State of the conditions

All seven conditions run. Each was tried on two or three tuning tasks only to check the mechanism, with untuned
parameters, so these runs say nothing about which policy is better. What they showed about the design:

- Replaying C2 and C4a on the 33 pilot logs with a budget of 3,100 tokens (half of the median peak), C2 keeps on
  average 0.1 older tool result (over 100 tokens) once it has started to remove, so there is almost nothing left
  to choose and the policies can hardly differ. With 6,000 tokens it keeps 1.3, and 17 of the 33 pilot runs still
  exceed the budget; with 9,000 it keeps 4.0, and 15 runs exceed it.
  The study therefore uses 6,000 tokens (moderate) and 3,000 (tight).
- With 3,100 tokens, C3 writes a summary at almost every step once it is over the budget.
- With one goal, relevance by names is 0 or 1 (`--param relevance=cosine` gives a graded one from embeddings), so importance and age decide most removals of the budget step.
- The optimizer of C6 uses the local 4B model. In a trial its guideline copied details of the failed task although
  the prompt forbids it, so candidates have to be read and compared on the tuning split.

## Other action formats

`--actions openhands` prompts and parses the function calls of OpenHands, for models fine-tuned on its trajectories
such as SWE-Lego. It works only with C1, because the policies read the plain format. Give the model name with its tag
(`name:tag`), as `ollama list` prints it.

`--actions glm` does the same for the `<tool_call>` format of the GLM family, which Flint 1.1 writes whatever the prompt
asks. Ollama's own parser for that format rejects tools that were not declared, so the model must be created without a
`PARSER` line. It also works only with C1.

## Several attempts per task

`python best_of_n.py --run-id ID` groups the repeats of an evaluated run into attempts, scores each patch with a verifier
model and prints the resolve rate of each way of choosing. It makes no new agent runs.

## Log

`runs/<run-id>/<task>.s<seed>.jsonl` has one event per line: `start` (model digest, options, server), `block`
(full content, once), `request` (ids of the blocks sent, ids replaced by a placeholder, tokens reused and
evaluated, output tokens, times), `policy_request` (a summary or a claim extraction,
with its reply and tokens), `removal` (reason, blocks, position, tokens removed X, tokens kept after them S), `end`.
The token totals of a run include the policy requests.
Any request can be rebuilt from the blocks. X and S are estimates (characters / 4); request totals are exact.

## Design notes

- The native tool template of `llama3.1` in Ollama prints the tool definitions beside the last user message
  only. They disappear after the first tool result, and their position changes the prompt prefix at every
  step. The tools are therefore in the system prompt.
- JSON actions constrained by a schema corrupted code with backslashes (`\w`, `\A`): the grammar accepts only
  valid JSON escapes. Actions are plain text with fenced code.
- The summary of C3 and C6 is started with "Done so far:". Without that opening the model often went on with the
  task instead of summarizing.
- Text of the model that leaves the context leaves no marker. With `[Removed.]` in its place, the model began to
  write `[Removed.]` itself.
- `view` prints no line numbers, because the 8B model copied them into its edits.
- `qwen3.5:4b` fits in 8 GB of GPU memory with a desktop running at every window up to 65,536 tokens (4.5 GB,
  about 65 tokens/s with 40,000 tokens of context). `llama3.1:8b` fits only up to 16,384.
