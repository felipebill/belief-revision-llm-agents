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

# The action format of OpenHands, for models fine-tuned on its trajectories
OPENHANDS = """You are a helpful software engineer assistant that can interact with a computer to solve tasks.

You have access to the following functions:

---- BEGIN FUNCTION #1: execute_bash ----
Description: Execute a bash command in /testbed, without network.
Parameters:
  (1) command (string, required): The bash command to execute.
---- END FUNCTION #1 ----

---- BEGIN FUNCTION #2: str_replace_editor ----
Description: View, create and edit files.
Parameters:
  (1) command (string, required): One of `view`, `create`, `str_replace`.
  (2) path (string, required): Absolute path to a file or directory, such as /testbed/file.py.
  (3) file_text (string, optional): Required by `create`, the content of the file.
  (4) old_str (string, optional): Required by `str_replace`, the lines to replace, copied exactly from the file. It must occur once.
  (5) new_str (string, optional): Required by `str_replace`, the lines that replace old_str.
  (6) view_range (array, optional): Used by `view`, such as [11, 60]. A view shows at most 100 lines.
---- END FUNCTION #2 ----

---- BEGIN FUNCTION #3: finish ----
Description: Signals that the issue is solved in the source code.
---- END FUNCTION #3 ----

If you choose to call a function ONLY reply in the following format with NO suffix:

<function=example_function_name>
<parameter=example_parameter_1>value_1</parameter>
<parameter=example_parameter_2>
This is the value for the second parameter
that can span
multiple lines
</parameter>
</function>

Call one function at a time and wait for its result. Make a minimal change to the source, not to the tests, then finish."""

# The native call format of the GLM family, for models that fall back to it whatever the prompt says
GLM = """You are a software engineer. You fix one issue in the Python repository at /testbed.

# Tools

You may call one function per turn. The function signatures are within <tools></tools> XML tags:
<tools>
{"name": "shell", "description": "Run a bash command in /testbed, without network.", "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}
{"name": "view", "description": "Show 100 lines of a file from start_line.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "start_line": {"type": "integer"}}, "required": ["path"]}}
{"name": "edit", "description": "Replace old_str, the few current lines to change, copied exactly with their indentation, with new_str. old_str must occur exactly once in the file.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "old_str": {"type": "string"}, "new_str": {"type": "string"}}, "required": ["path", "old_str", "new_str"]}}
{"name": "submit", "description": "Finish, when the issue is solved in the source code.", "parameters": {"type": "object", "properties": {}}}
</tools>

Write one short sentence of reasoning, then the function name and arguments within the following XML format:
<tool_call>function-name<arg_key>arg-key-1</arg_key><arg_value>arg-value-1</arg_value><arg_key>arg-key-2</arg_key><arg_value>arg-value-2</arg_value></tool_call>

Procedure: locate the code, view it, make a minimal edit to the source (not to the tests), check it, submit.
Stop after one call and wait for its result. If a call fails, do not repeat it unchanged; try something else."""

FORMAT_ERROR = "Error: no valid action found ({why}). Nothing was run. Write one action exactly in one of the forms above."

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


def parse_openhands(text):
    """The same as `parse_action`, for the OpenHands format."""
    m = re.search(r"<function=(\w+)>(.*?)(?:</function>|\Z)", text, re.S)
    if not m:
        raise ValueError("no function call")
    name, given = m.group(1), {}
    for key, value in re.findall(r"<parameter=(\w+)>(.*?)</parameter>", m.group(2), re.S):
        given[key] = value.removeprefix("\n").removesuffix("\n")
    if name == "finish":
        return "submit", {}
    if name == "execute_bash" and given.get("command", "").strip():
        return "shell", {"command": given["command"]}
    if name != "str_replace_editor" or not given.get("path", "").strip():
        raise ValueError(f"{name} is unknown or a parameter is missing")
    command, path = given.get("command", "").strip(), given["path"].strip()
    if command == "view":
        lines = re.match(r"\s*\[?\s*(\d+)", given.get("view_range", ""))
        if not lines and "." not in path.rsplit("/", 1)[-1]:   # a directory
            return "shell", {"command": f"find {shlex.quote(path)} -maxdepth 2 -not -path '*/.*' | sort | head -200"}
        return "view", {"path": path, "start_line": int(lines.group(1)) if lines else 1}
    if command == "create" and "file_text" in given:
        return "create", {"path": path, "text": given["file_text"] + "\n"}
    if command == "str_replace" and "old_str" in given:
        return "edit", {"path": path, "old_str": given["old_str"], "new_str": given.get("new_str", "")}
    raise ValueError(f"str_replace_editor has no command {command!r} or a parameter is missing")


def parse_glm(text):
    """The same as `parse_action`, for the GLM format."""
    m = re.search(r"<tool_call>\s*(\w+)(.*?)(?:</tool_call>|\Z)", text, re.S)
    if not m:
        raise ValueError("no tool call")
    name = m.group(1)
    given = dict(re.findall(r"<arg_key>\s*(\w+)\s*</arg_key>\s*<arg_value>(.*?)</arg_value>", m.group(2), re.S))
    path = given.get("path", "").strip()
    if name == "submit":
        return name, {}
    if name == "shell" and given.get("command", "").strip():
        return name, {"command": given["command"]}
    if name == "view" and path:
        line = given.get("start_line", "1").strip()
        return name, {"path": path, "start_line": int(line) if line.isdigit() else 1}
    if name == "edit" and path and "old_str" in given and "new_str" in given:
        return name, {"path": path, "old_str": given["old_str"], "new_str": given["new_str"]}
    raise ValueError(f"{name} is unknown or a parameter is missing")


FORMATS = {   # system prompt, parser, start of an action
    "plain": (SYSTEM, parse_action, "ACTION:"),
    "openhands": (OPENHANDS, parse_openhands, "<function="),
    "glm": (GLM, parse_glm, "<tool_call>"),
}


def split_reply(text, start="ACTION:"):
    """Text the model wrote before its action, and the action."""
    at = text.find(start)
    if at < 0:
        return text, ""
    at = text.rfind("\n", 0, at) + 1
    return (text[:at], text[at:]) if text[:at].strip() else ("", text)


def run_task(task, policy, model, options, max_steps, log_path, max_repeats=6, think=None, actions="plain"):
    """Run one task. Returns the summary; writes one JSON event per line to log_path."""
    t0 = time.time()
    system, parse, start = FORMATS[actions]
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
            max_steps=max_steps, think=think, actions=actions, base_commit=task["base_commit"], server=ollama_client.describe(model),
            embedder=ollama_client.describe(ollama_client.EMBEDDER) if policy.needs_embeddings else None)
        add(0, "system", "system", system)
        policy.start(add(0, "task", "user", TASK.format(repo=task["repo"], issue=task["problem_statement"])),
                     task["problem_statement"])

        status, last, repeats, peak, invalid = "max_steps", None, 0, 0, 0
        totals = {"prompt_tokens": 0, "cached_tokens": 0, "evaluated_tokens": 0, "output_tokens": 0, "wall_s": 0.0}
        policy_tokens, removals = {"summary": 0, "extraction": 0, "embedding": 0}, {}
        step, files = 0, {}

        def ask(prompt, purpose, num_predict, schema=None):
            """A request made by the policy, charged to the run."""
            if purpose == "embedding":   # a list of texts; another model, so its tokens are counted apart
                vectors, usage = ollama_client.embed(prompt)
                log("policy_request", step=step, purpose=purpose, **usage)
                totals["wall_s"] += usage["wall_s"]
                policy_tokens[purpose] += usage["tokens"]
                return vectors, usage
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
            claim, action = split_reply(text, start)
            said = add(step, "claim", "assistant", claim) if claim else None
            if action:
                add(step, "call", "assistant", action, msg=said.msg if said else None)
            if usage["done_reason"] == "length" and size >= options["num_ctx"] - 1:
                status = "context_exhausted"
                break
            try:
                tool, args = parse(text)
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
                   "extraction_tokens": policy_tokens["extraction"],
                   "embedding_tokens": policy_tokens["embedding"], "removals": removals, "elapsed_s": round(time.time() - t0, 1),
                   "patch_lines": sum(1 for l in patch.splitlines()
                                      if l[:1] in "+-" and l[:3] not in ("+++", "---")),
                   "placement": ollama_client.placement(model)}
        log("end", **summary)
    return summary, patch
