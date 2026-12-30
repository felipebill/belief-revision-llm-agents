# Study 1 harness: a code agent on a local model

Runs a coding agent on SWE-bench Lite tasks with a model served by Ollama, and changes only the
policy that decides which blocks leave the context. Everything runs on one machine, without an API.

| File | Role |
|---|---|
| `select_tasks.py`, `tasks.csv` | fixed rule for the easy tasks of SWE-bench Lite (tiers A and B, pilot subset, tuning and test split) |
| `agent.py` | system prompt, action format, agent loop, log |
| `container.py` | tools (shell, view, edit) in the task's evaluation image, without network |
| `policies.py` | context blocks, placeholder, C1 (full history) and C2 (drop oldest) |
| `ollama_client.py` | chat request, token counts split into reused and evaluated, model identity |
| `run.py` | runs tasks under one condition; finished runs are skipped, so it can be resumed |
| `evaluate.py` | official SWE-bench evaluation of a run or of the reference patches |
| `summarize.py`, `power.py` | per-run table, peak contexts, power of the accuracy tests |

Conditions C3 to C6 are not implemented yet.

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

## Log

`runs/<run-id>/<task>.s<seed>.jsonl` has one event per line: `start` (model digest, options, server), `block`
(full content, once), `request` (ids of the blocks sent, ids replaced by a placeholder, tokens reused and
evaluated, output tokens, times), `removal` (position, tokens removed X, tokens kept after them S), `end`.
Any request can be rebuilt from the blocks. X and S are estimates (characters / 4); request totals are exact.

## Design notes

- The native tool template of `llama3.1` in Ollama prints the tool definitions beside the last user message
  only. They disappear after the first tool result, and their position changes the prompt prefix at every
  step. The tools are therefore in the system prompt.
- JSON actions constrained by a schema corrupted code with backslashes (`\w`, `\A`): the grammar accepts only
  valid JSON escapes. Actions are plain text with fenced code.
- `view` prints no line numbers, because the 8B model copied them into its edits.
- `qwen3.5:4b` fits in 8 GB of GPU memory with a desktop running at every window up to 65,536 tokens (4.5 GB,
  about 65 tokens/s with 40,000 tokens of context). `llama3.1:8b` fits only up to 16,384.
