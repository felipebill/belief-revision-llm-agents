"""Agent loop: one task, one condition, one repeat, with a full log.

Actions are plain text with fenced blocks, parsed by `parse_action`. Two formats were rejected:
the native tool-calling template of Llama 3.1 in Ollama prints the tool definitions only next to
the last user message, so they vanish after the first tool result; and JSON actions constrained
by a schema corrupt code with backslashes, because the grammar forces a valid JSON escape.
"""
import json
import re
import shlex
import time

import ollama_client
from container import Container
from policies import Block, estimate, messages

SYSTEM = """You are a software engineer. You fix one issue in the Python repository at /testbed.

At every turn write one short sentence of reasoning and then exactly one action, in one of these four forms.

ACTION: shell
```
grep -rn "def parse_date" --include=*.py .
```

ACTION: view
PATH: path/of/file.py
LINE: 1

ACTION: edit
PATH: path/of/file.py
OLD:
```
    if value == None:
        return default
```
NEW:
```
    if value is None:
        return default
```

ACTION: submit

The shell runs bash in /testbed without network. A view shows 100 lines from LINE. In an edit, OLD holds the few current lines to change, copied exactly with
their indentation, and must occur exactly once in the file; NEW holds the lines that replace them.
Procedure: locate the code, view it, make a minimal edit to the source (not to the tests), check it, submit.
Stop after one action and wait for its result. If an action fails, do not repeat it unchanged; try something else."""

FORMAT_ERROR = "Error: no valid action found ({why}). Nothing was run. Write one action exactly in one of the four forms."

REPEAT = "\nNote: you already ran this exact action {n} times in a row, with the result above. Take a different action."""

TASK = """Resolve this issue in {repo}:

<issue>
{issue}
</issue>"""


COMMANDS = ("cat|cd|echo|egrep|find|git|grep|head|ls|pip|pwd|pytest|python3?|rg|sed|tail|tree|wc|which|xargs")


def parse_action(text):
    """Return (tool, args) for the first action in the reply. Raises ValueError when there is none."""
    m = re.search(r"ACTION:\W*(shell|view|edit|submit)\b[^\n]*\n?", text)
    if not m:
        # small models often write the command itself, or a tool that does not exist, after ACTION:
        direct = re.search(rf"ACTION:[ \t]*`?((?:{COMMANDS})\b[^\n]*)", text)
        if direct:
            return "shell", {"command": direct.group(1).strip("` ")}
        listing = re.search(r"ACTION:[ \t]*list\b[^\n]*\n\s*PATH:[ \t]*`?([^\s`]+)", text)
        if listing:
            return "shell", {"command": f"ls -la {shlex.quote(listing.group(1))}"}
        raise ValueError("no ACTION line")
    tool, rest = m.group(1), text[m.end():]
    if tool == "submit":
        return tool, {}
    if tool == "shell":
        block = re.search(r"```[a-z]*\n(.*?)\n?```", rest, re.S)
        command = block.group(1) if block else rest.split("\n\n")[0].strip("` \n")   # fences left out
        if not command.strip():
            raise ValueError("shell needs a command between ``` lines")
        return tool, {"command": command}
    path = re.search(r"PATH:[ \t]*`?([^\s`]+)", rest)
    if not path:
        raise ValueError(f"{tool} needs a PATH line")
    args = {"path": path.group(1)}
    if tool == "view":
        line = re.search(r"LINE:\s*(\d+)", rest)
        return tool, {**args, "start_line": int(line.group(1)) if line else 1}
    block = re.search(r"OLD:\s*?\n?```[a-z]*\n(.*?)\n?```\s*NEW:\s*?\n?```[a-z]*\n(.*?)\n?```", rest, re.S)
    if not block and "```" not in rest:   # fences left out; OLD still has to match the file exactly
        block = re.search(r"OLD:[ \t]*\n(.*?)\n[ \t]*NEW:[ \t]*\n(.*?)\s*\Z", rest, re.S)
    if not block:
        raise ValueError("edit needs OLD: and NEW:, each followed by code between ``` lines")
    return tool, {**args, "old_str": block.group(1), "new_str": block.group(2)}


def split_reply(text):
    """Text the model wrote before its action, and the action."""
    at = text.find("ACTION:")
    if at < 0:
        return text, ""
    at = text.rfind("\n", 0, at) + 1
    return (text[:at], text[at:]) if text[:at].strip() else ("", text)


def run_task(task, policy, model, options, max_steps, log_path, max_repeats=6, think=None):
    """Run one task. Returns the summary; writes one JSON event per line to log_path."""
    t0 = time.time()
    with open(log_path, "w", encoding="utf-8", newline="\n") as f, Container(task["image"]) as box:
        def log(event, **kw):
            f.write(json.dumps({"event": event, "t": round(time.time() - t0, 3), **kw}) + "\n")
            f.flush()

        blocks = []

        def add(step, kind, role, content, call="", msg=None, at=None):
            b = Block(len(blocks), step, kind, role, content, call, estimate(content))
            b.msg = b.id if msg is None else msg
            blocks.insert(len(blocks) if at is None else at, b)
            log("block", id=b.id, step=step, kind=kind, role=role, call=call, msg=b.msg, content=content)
            return b

        log("start", instance_id=task["instance_id"], condition=policy.name, policy=policy.params(), options=options,
            max_steps=max_steps, think=think, base_commit=task["base_commit"], server=ollama_client.describe(model))
        add(0, "system", "system", SYSTEM)
        policy.start(add(0, "task", "user", TASK.format(repo=task["repo"], issue=task["problem_statement"])),
                     task["problem_statement"])

        status, last, repeats, peak, invalid = "max_steps", None, 0, 0, 0
        totals = {"prompt_tokens": 0, "cached_tokens": 0, "evaluated_tokens": 0, "output_tokens": 0, "wall_s": 0.0}
        policy_tokens, removals = {"summary": 0, "extraction": 0}, {}
        step, files = 0, {}

        def ask(prompt, purpose, num_predict, schema=None):
            """A request made by the policy, charged to the run."""
            opts = {**options, "seed": options["seed"] * 1000 + 500 + step, "num_predict": num_predict}
            try:
                text, usage = ollama_client.chat(model, prompt, opts, think, schema)
            except RuntimeError as e:   # the policy does nothing; the next agent request decides the outcome
                log("error", step=step, purpose=purpose, message=str(e))
                return "", None
            log("policy_request", step=step, purpose=purpose, reply=text, **usage)
            for k in totals:
                totals[k] += usage[k] or 0
            policy_tokens[purpose] += usage["prompt_tokens"] + usage["output_tokens"]
            return text, usage

        def finish_step(size):
            """The policy acts on the context the next request would send."""
            for event in policy.act(blocks, size + blocks[-1].tokens, ask,
                                    lambda at, kind, role, content, msg: add(step, kind, role, content, "", msg, at)):
                log("removal", step=step, **event)
                removals[event["reason"]] = removals.get(event["reason"], 0) + event["X"]
        for step in range(1, max_steps + 1):
            opts = {**options, "seed": options["seed"] * 1000 + step}
            try:
                text, usage = ollama_client.chat(model, messages(blocks), opts, think)
            except RuntimeError as e:
                status = "context_exhausted" if "context" in str(e).lower() else "server_error"
                log("error", step=step, message=str(e))
                break
            log("request", step=step, blocks=[b.id for b in blocks if not b.dropped], removed=[b.id for b in blocks if b.removed],
                **usage)
            for k in totals:
                totals[k] += usage[k] or 0
            size = usage["prompt_tokens"] + usage["output_tokens"]
            peak = max(peak, size)
            claim, action = split_reply(text)
            said = add(step, "claim", "assistant", claim) if claim else None
            if action:
                add(step, "call", "assistant", action, msg=said.msg if said else None)
            if usage["done_reason"] == "length" and size >= options["num_ctx"] - 1:
                status = "context_exhausted"
                break
            try:
                tool, args = parse_action(text)
            except ValueError as e:
                invalid += 1
                repeats, last = (repeats + 1 if text == last else 1), text
                add(step, "result", "user", FORMAT_ERROR.format(why=e), "invalid")
                if repeats >= max_repeats:
                    status = "repetition"
                    break
                if said:
                    policy.claimed(said, blocks, ask)
                policy.observe(blocks[-1], "invalid", {}, [])
                finish_step(size)
                continue
            call = f"{tool} {json.dumps(args)}"
            repeats = repeats + 1 if call == last else 1
            last = call
            if said and tool != "submit":
                policy.claimed(said, blocks, ask)
            changed = []
            if tool == "submit":
                if box.patch():
                    status = "submitted"
                    break
                add(step, "result", "user", "Error: nothing to submit, no file was changed yet.", "submit")
            else:
                result = box.run(tool, args)
                if repeats > 1:
                    result += REPEAT.format(n=repeats)
                add(step, "result", "user", result, call[:200])
                if policy.needs_changes and tool != "view":
                    now = box.changes()
                    changed = sorted(f for f in files.keys() | now.keys() if files.get(f) != now.get(f))
                    files = now
            if repeats >= max_repeats:
                status = "repetition"
                break
            policy.observe(blocks[-1], tool, args, changed)
            finish_step(size)
        patch = box.patch()
        summary = {"instance_id": task["instance_id"], "condition": policy.name, "seed": options["seed"],
                   "status": status, "steps": step, "invalid_actions": invalid, "peak_context": peak,
                   **{k: round(v, 2) for k, v in totals.items()}, "summary_tokens": policy_tokens["summary"],
                   "extraction_tokens": policy_tokens["extraction"], "removals": removals, "elapsed_s": round(time.time() - t0, 1),
                   "patch_lines": sum(1 for l in patch.splitlines()
                                      if l[:1] in "+-" and l[:3] not in ("+++", "---")),
                   "placement": ollama_client.placement(model)}
        log("end", **summary)
    return summary, patch
