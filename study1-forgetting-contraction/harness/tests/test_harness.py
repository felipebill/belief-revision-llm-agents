"""Unit tests that need neither Docker nor Ollama: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from best_of_n import choose, key
from agent import parse_action, parse_glm, parse_openhands, split_reply
from container import Container, clip
from network import Network, contract, forget, names_in
from policies import Block, DropOldest, Forgetting, FullHistory, Summarize, estimate, make, messages, remove


class FakeBox(Container):
    """The container tools over an in-memory file system."""

    def __init__(self, files):
        self.files = files

    def _exec(self, argv, stdin=None, timeout=120):
        if argv[0] == "cat":
            return (0, self.files[argv[1]]) if argv[1] in self.files else (1, "No such file")
        self.files[argv[-1]] = stdin.decode()
        return 0, ""


def context(n):
    blocks = [Block(0, 0, "system", "system", "s", tokens=100), Block(1, 0, "task", "user", "t", tokens=100)]
    for i in range(n):
        blocks.append(Block(len(blocks), i + 1, "call", "assistant", "a", tokens=20))
        blocks.append(Block(len(blocks), i + 1, "result", "user", "r" * 4000, f"view {i}", 1000))
    return blocks


class Policies(unittest.TestCase):
    def test_full_history_removes_nothing(self):
        self.assertEqual(FullHistory().act(context(9), 10**6, None, None), [])

    def test_drop_oldest_acts_only_above_budget_and_keeps_recent(self):
        blocks = context(6)
        p = DropOldest(budget=5000, kappa=0.8, keep_recent=2)
        self.assertEqual(p.select(blocks, 5000), [])
        self.assertEqual(p.select(blocks, 6320), [3, 5, 7])     # a placeholder costs about 17 tokens
        self.assertEqual(p.select(blocks, 10**6), [3, 5, 7, 9])  # the two latest results stay

    def test_removal_leaves_placeholder_and_logs_x_and_s(self):
        blocks = context(3)
        e = remove(blocks, [3])
        self.assertIn("view 0", blocks[3].render())
        self.assertNotIn("rrr", blocks[3].render())
        self.assertEqual((e["position"], e["X"]), (3, 1000))
        self.assertGreaterEqual(e["S"], 2000)


def claims_context():
    """Issue about parse_date; a stale read, an edit, an unrelated read and recent results."""
    blocks = []

    def add(step, kind, role, content, call="", msg=None):
        b = Block(len(blocks), step, kind, role, content, call, estimate(content))
        b.msg = b.id if msg is None else msg
        blocks.append(b)
        return b

    return blocks, add


class Beliefs(unittest.TestCase):
    def test_goal_names(self):
        p = names_in("`parse_date` in django/utils/x.py fails for FooBar.baz_qux(1): print(self)")
        for s in ("parse_date", "django/utils/x.py", "x.py", "FooBar", "baz_qux"):
            self.assertTrue(p.search(f" {s} "), s)
        self.assertFalse(p.search("print self fails parse_dates"))
        self.assertIsNone(names_in("It is broken"))

    def test_relevance_follows_support_and_importance_counts_dependents(self):
        n = Network()
        n.add_goal(1, "fix parse_date")
        n.observe(3, "view", {"path": "a.py"}, "x = 1")            # no name of the goal
        n.observe(5, "view", {"path": "b.py"}, "y = 2")
        n.conclude(6, "parse_date", "parse_date uses x", cites={3})
        s = n.salience(set(), uniform=True)
        self.assertEqual((s[3], s[5], s[6]), ((1.0, 0.5), (0.0, 0.0), (1.0, 0.0)))
        self.assertEqual(n.salience({6}, True)[3], (0.0, 0.0))      # the link leaves with the claim

    def test_weighted_relevance_and_revocation(self):
        n = Network()
        n.require(1, "handle_blocking", 1.0)
        g = n.require(2, "rename_one", 0.25)
        n.observe(3, "view", {"path": "a.py"}, "rename_one")
        self.assertEqual(n.salience(set(), False)[3][0], 0.2)
        self.assertEqual(n.salience(set(), True)[3][0], 0.5)
        n.revoke(4, g)
        self.assertEqual(n.salience(set(), False)[3][0], 0.0)
        self.assertEqual(contract(n, [2, 3], set(), 0.5), [2])

    def test_current_evidence_prevails(self):   # Proposition on pairwise-contrasting observations
        for lam in (0.0, 0.5):
            n = Network(discount=lam)
            for t in range(1, 5):
                n.observe(t, "view", {"path": "a.py"}, "v")
                n.version["a.py"] += 1
            c, dominated = n.credibility(n.beliefs)
            for j in range(1, 5):
                self.assertAlmostEqual(c[j - 1], 1 / (1 + (4 - j) + (j - 1) * lam))
            self.assertEqual([dominated[i] for i in range(4)], [True, True, True, False])
            self.assertEqual(sorted(contract(n, [1, 2, 3, 4], set(), 0.5)), [1, 2, 3])

    def test_edit_makes_earlier_reads_stale(self):
        n = Network()
        n.observe(3, "view", {"path": "/testbed/a.py"}, "old")
        n.observe(5, "shell", {"command": "sed -n 1,9p a.py"}, "exit code 0\nold")
        n.observe(7, "view", {"path": "b.py"}, "other")
        self.assertEqual(contract(n, [3, 5, 7], set(), 0.5), [])    # vacuity
        n.observe(9, "edit", {"path": "a.py", "old_str": "o", "new_str": "n"}, "Edited. new", ["a.py"])
        self.assertEqual(contract(n, [3, 5, 7, 9], set(), 0.5), [3, 5])

    def test_repeated_test_replaces_the_result_from_before_a_change(self):
        n, cmd = Network(), {"command": "pytest a_test.py"}
        n.observe(3, "shell", cmd, "exit code 1\nfailed")
        n.observe(5, "shell", cmd, "exit code 1\nfailed")
        self.assertEqual(contract(n, [3, 5], set(), 0.5), [])       # same repository state
        n.observe(7, "shell", {"command": "sed -i s/a/b/ a.py"}, "exit code 0\n", ["a.py"])
        n.observe(9, "shell", cmd, "exit code 0\npassed")
        self.assertEqual(contract(n, [3, 5, 7, 9], set(), 0.5), [3, 5])

    def test_removing_support_exposes_a_contradicted_claim(self):   # propagation along support
        n = Network(rho_model=0.5, discount=0.0)
        n.observe(3, "view", {"path": "a.py"}, "old")
        n.conclude(4, "f", "f returns None", cites={3})
        n.conclude(6, "f", "f returns a list", contradicts={4})
        before = n.credibility(n.beliefs)[0][1]
        self.assertLess(n.credibility(n.live({3}))[0][1], before)
        self.assertIn(4, contract(n, [3, 4], set(), 0.5))

    def test_forget_threshold_then_budget_in_order(self):
        n = Network()
        n.add_goal(1, "fix parse_date")
        for b, text in ((3, "x"), (5, "parse_date"), (7, "parse_date"), (9, "parse_date")):
            n.observe(b, "view", {"path": f"f{b}.py"}, text)
        save = dict.fromkeys((3, 5, 7, 9), 100)
        self.assertEqual(forget(n, [3, 5, 7, 9], set(), 400, save, 1000, .8, 0, .1, True), ([3], []))
        self.assertEqual(forget(n, [3, 5, 7, 9], set(), 400, save, 250, .8, 0, .1, True), ([3], [5]))
        self.assertEqual(forget(n, [5, 7], set(), 400, save, 10, .8, 0, .1, True), ([], [5, 7]))


class Messages(unittest.TestCase):
    def test_split_reply_keeps_the_text(self):
        for t in ("I see.\n\nACTION: view\nPATH: a", "ACTION: submit", "**ACTION: submit**", "just text", "\nACTION: view"):
            self.assertEqual("".join(split_reply(t)), t)
        self.assertEqual(split_reply("I see.\n**ACTION: submit**"), ("I see.\n", "**ACTION: submit**"))

    def test_forgetting_keeps_calls_and_recent_steps(self):
        blocks, add = claims_context()
        add(0, "system", "system", "s")
        task = add(0, "task", "user", "fix parse_date")
        p = Forgetting(budget=10**6, name="C5", keep_recent=1)
        p.start(task, task.content)
        for i in range(3):
            said = add(i + 1, "claim", "assistant", "A long remark about something else. " * 5)
            add(i + 1, "call", "assistant", "ACTION: view", msg=said.msg)
            r = add(i + 1, "result", "user", "z" * 400, f"view f{i}.py")
            p.observe(r, "view", {"path": f"f{i}.py"}, [])
        events = p.act(blocks, 500, None, None)
        self.assertEqual([(e["reason"], e["blocks"]) for e in events], [("threshold", [2, 4, 5, 7])])
        m = messages(blocks)
        self.assertEqual([x["role"] for x in m], ["system", "user"] + ["assistant", "user"] * 3)
        self.assertEqual(m[2]["content"], "ACTION: view")
        self.assertEqual(messages([Block(0, 1, "claim", "assistant", "x", removed=True)])[0]["content"], "...")

    def test_cosine_relevance_orders_the_budget_step_without_extraction(self):
        blocks, add = claims_context()
        task = add(0, "task", "user", "fix it")
        p = Forgetting(budget=400, keep_recent=1, kappa=0.8, relevance="cosine")
        p.start(task, task.content)
        asked = []

        def ask(texts, purpose, n):
            asked.append((purpose, len(texts)))
            near = lambda t: 1.0 if "near" in t or "query" in t else 0.1
            return [[near(t), (1 - near(t) ** 2) ** .5] for t in texts], {}

        p.claimed(add(1, "claim", "assistant", "f is wrong"), blocks, ask)
        self.assertEqual(asked, [])                                   # no request to extract claims
        for i, text in enumerate(("near", "far", "far")):
            r = add(i + 2, "result", "user", (text + " ") * 600, f"view f{i}.py")
            p.observe(r, "view", {"path": f"f{i}.py"}, [])
        events = p.act(blocks, 900, ask, None)
        self.assertEqual([(e["reason"], e["blocks"]) for e in events], [("budget", [1, 3])])   # not 2, older but near
        self.assertEqual(asked, [("embedding", 1), ("embedding", 5)])   # the goal, then the pieces in reach
        self.assertEqual(p.act(blocks, 100, ask, None), [])   # names nothing of the goal, but the names rule is off
        with self.assertRaises(ValueError):
            Forgetting(budget=100, relevance="x")

    def test_combined_score_weighs_importance(self):
        n = Network()
        n.add_goal(1, "fix it")
        for b in (3, 5, 7):
            n.observe(b, "view", {"path": f"f{b}.py"}, "x")
        n.conclude(9, "f", "wrong", cites={3})
        n.similarity = {3: {0: .5}, 5: {0: .6}, 7: {0: .9}}
        save = dict.fromkeys((3, 5, 7), 100)
        go = lambda w: forget(n, [3, 5, 7], set(), 300, save, 250, .8, 0, .1, True, weight=w)
        self.assertEqual(go(None), ([], [3]))    # the least similar
        self.assertEqual(go(0.5), ([], [5]))     # a claim rests on block 3
        n.similarity = {b: {0: .5} for b in save}
        self.assertEqual(go(0.0), ([], [3]))     # all equal: the oldest

    def test_epistemic_summary(self):
        blocks, add = claims_context()
        task = add(0, "task", "user", "fix parse_date")
        for b in blocks:
            b.msg = b.id
        sent, reply = [], ["f0 defines g", "", "f0 defines g; f1 is unrelated"]

        def ask(prompt, purpose, n, schema=None):
            sent.append(prompt[0]["content"])
            return reply.pop(0), {}

        def insert(at, kind, role, content, msg):
            b = Block(len(blocks), 9, kind, role, content, "", estimate(content), msg=msg)
            blocks.insert(at, b)
            return b

        p = make("C8", 400, keep_recent=1, kappa=0.8)
        p.start(task, task.content)
        said = add(1, "claim", "assistant", "parse_date is in h.py")
        p.net.conclude(said.id, "parse_date", "in h.py")
        for i in range(5):
            r = add(i + 2, "result", "user", f"parse_date part{i} " * 40, f"view f{i}.py")
            p.observe(r, "view", {"path": f"f{i}.py"}, [])
        said = add(7, "claim", "assistant", "no, parse_date is in k.py")
        p.net.conclude(said.id, "parse_date", "in k.py", cites={2}, contradicts={1})
        events = p.act(blocks, 650, ask, insert)
        self.assertEqual([e["reason"] for e in events], ["contraction", "budget", "summary"])
        gone = events[1]["blocks"]
        self.assertEqual(events[2]["summarized"], gone)
        self.assertIn("- parse_date is in h.py", sent[0])                  # told that the claim was contradicted
        self.assertIn("part1", sent[0])
        self.assertNotIn("part4", sent[0])                                 # what stays is not summarized
        self.assertTrue(messages(blocks)[0]["content"].endswith("f0 defines g"))
        self.assertIn("[Removed from context", next(b for b in blocks if b.id == gone[0]).render())
        p.kappa, p.budget = 0.1, 100
        p.keep_recent = 2
        first = [b for b in blocks if b.kind == "summary"]
        p.act(blocks, 160, ask, insert)                                    # empty reply: the notes stay
        self.assertEqual([b for b in blocks if b.kind == "summary" and not b.dropped], first)
        p.keep_recent = 1
        add(8, "result", "user", "parse_date last " * 40, "view z.py")
        event = p.act(blocks, 900, ask, insert)[-1]
        self.assertEqual((event["blocks"], first[0].dropped), ([first[0].id], True))
        self.assertIn("f0 defines g", sent[-1])

    def test_unimportant_blocks_are_not_summarized(self):
        blocks, add = claims_context()
        task = add(0, "task", "user", "fix parse_date")
        p = make("C7", 300, keep_recent=1, kappa=0.5, keep_i=0.1)
        p.start(task, task.content)
        for i in range(3):
            r = add(i + 1, "result", "user", "parse_date " * 100, f"view f{i}.py")
            p.observe(r, "view", {"path": f"f{i}.py"}, [])
        self.assertEqual([e["reason"] for e in p.act(blocks, 900, None, None)], ["budget"])   # no request

    def test_claims_are_linked_and_bad_replies_ignored(self):
        blocks, add = claims_context()
        r = add(1, "result", "user", "text", "view a.py")
        c = add(2, "claim", "assistant", "f is wrong")
        p = Forgetting(budget=100)
        p.observe(r, "view", {"path": "a.py"}, [])
        p.claimed(c, blocks, lambda *a: ("{\"claims\": [", None))
        self.assertEqual(len(p.net.beliefs), 1)
        p.claimed(c, blocks, lambda *a: (
            '{"claims":[{"about":"f","claim":"wrong","cites":[0,99],"contradicts":[7]}]}', None))
        self.assertEqual((p.net.support, p.net.contrast), ({(0, 1)}, set()))

    def test_summary_replaces_the_past_and_extends_the_prompt(self):
        blocks = context(4)
        for b in blocks:
            b.msg = b.id
        sent = []

        def ask(prompt, purpose, n, schema=None):
            sent.append(prompt)
            return "did things\n\nACTION: shell\nls", {}

        def insert(at, kind, role, content, msg):
            b = Block(len(blocks), 9, kind, role, content, "", estimate(content), msg=msg)
            blocks.insert(at, b)
            return b

        full = messages(blocks)
        p = Summarize(budget=1000, keep_recent=1)
        self.assertEqual(p.act(blocks, 900, ask, insert), [])
        event, = p.act(blocks, 4400, ask, insert)
        self.assertEqual(event["blocks"], [2, 3, 4, 5, 6, 7])
        self.assertEqual(sent[0][:-2], full[:8])                    # shares the cached prefix
        self.assertEqual([m["role"] for m in messages(blocks)], ["system", "user", "assistant", "user"])
        self.assertTrue(messages(blocks)[1]["content"].endswith("did things"))
        self.assertEqual(p.act(blocks, 4400, ask, insert), [])       # nothing new to summarize
        blocks += [Block(20, 5, "call", "assistant", "a", tokens=1, msg=20),
                   Block(21, 5, "result", "user", "r" * 4000, "view 9", 1000, msg=21)]
        event, = p.act(blocks, 4400, ask, insert)
        self.assertEqual(event["blocks"], [10, 8, 9])                # the first summary, then the older step
        self.assertEqual([b.kind for b in blocks if not b.dropped], ["system", "task", "summary", "call", "result"])

    def test_make(self):
        self.assertEqual([make(c, 100).name for c in ("C1", "C2", "C3", "C4a", "C4b", "C5", "C7", "C8")],
                         ["C1", "C2", "C3", "C4a", "C4b", "C5", "C7", "C8"])
        for bad in (("C2",), ("C6", 100)):
            with self.assertRaises(ValueError):
                make(*bad)


class Tools(unittest.TestCase):
    def setUp(self):
        self.box = FakeBox({"/testbed/a.py": "x = 1\ny = 1\nz = 2\n"})

    def edit(self, old, new, path="a.py"):
        return self.box.run("edit", {"path": path, "old_str": old, "new_str": new})

    def test_edit_replaces_a_unique_string(self):
        self.assertTrue(self.edit("z = 2", "z = 3").startswith("Edited"))
        self.assertIn("z = 3", self.box.files["/testbed/a.py"])

    def test_edit_rejects_ambiguous_missing_and_invalid(self):
        before = dict(self.box.files)
        self.assertIn("2 times", self.edit("= 1", "= 5"))
        self.assertIn("0 times", self.edit("nope", "x"))
        self.assertIn("invalid Python", self.edit("z = 2", "z = ("))
        self.assertEqual(self.box.files, before)

    def test_paths_stay_in_the_repository(self):
        self.assertIn("must be inside", self.box.run("view", {"path": "../etc/passwd"}))
        self.assertIn("must be inside", self.edit("a", "b", "/etc/passwd"))

    def test_clip_keeps_both_ends(self):
        s = clip("a" * 50 + "b" * 50, 20)
        self.assertTrue(s.startswith("a" * 10) and s.endswith("b" * 10))


class BestOfN(unittest.TestCase):
    def test_same_change_same_key(self):
        a, b = "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a = 1\n+a = 2\n", "--- a/x\n+++ b/x\n@@ -9 +9 @@\n ctx\n-a = 1\n+a  =  2\n+\n"
        self.assertEqual(key(a), key(b))
        self.assertEqual(key(""), ())

    def test_choose(self):
        x, y = ("+x",), ("+y",)
        self.assertIsNone(choose([((), 0.9)], "both"))
        tries = [(x, 0.2), (y, 0.9), (x, 0.3), ((), 0.0)]
        self.assertEqual([choose(tries, r) for r in ("majority", "verifier", "both")], [0, 1, 2])


class Actions(unittest.TestCase):
    def test_edit_keeps_backslashes_and_indentation(self):
        tool, args = parse_action("Fix it.\nACTION: edit\nPATH: a.py\nOLD:\n```\n    r'^\\w+$'\n```\nNEW:\n```python\n"
                                  "    r'^\\w+\\Z'\n```\n")
        self.assertEqual((tool, args), ("edit", {"path": "a.py", "old_str": "    r'^\\w+$'",
                                                 "new_str": "    r'^\\w+\\Z'"}))

    def test_edit_can_delete_lines(self):
        _, args = parse_action("ACTION: edit\nPATH: a.py\nOLD:\n```\nx = 1\n```\nNEW:\n```python\n```")
        self.assertEqual(args["new_str"], "")

    def test_shell_view_submit(self):
        self.assertEqual(parse_action("ACTION: shell\n```bash\nls\npwd\n```\nACTION: submit"),
                         ("shell", {"command": "ls\npwd"}))
        self.assertEqual(parse_action("ACTION: shell\ngrep -rn x .\n\nThen I look."), ("shell", {"command": "grep -rn x ."}))
        self.assertEqual(parse_action("ACTION: view\nPATH: a.py\nLINE: 7"), ("view", {"path": "a.py", "start_line": 7}))
        self.assertEqual(parse_action("**ACTION: submit**"), ("submit", {}))

    def test_command_or_listing_written_as_the_action(self):
        self.assertEqual(parse_action('Look.\n\nACTION: grep -rn "x y" . | head -5\nmore'),
                         ("shell", {"command": 'grep -rn "x y" . | head -5'}))
        self.assertEqual(parse_action("ACTION: `ls -la /testbed`"), ("shell", {"command": "ls -la /testbed"}))
        self.assertEqual(parse_action("ACTION: list\nPATH: a b"), ("shell", {"command": "ls -la a"}))
        self.assertEqual(parse_action("ACTION: shell\nls")[1], {"command": "ls"})

    def test_openhands_format(self):
        call = "Look.\n<function={}>\n{}\n</function>".format
        par = "<parameter={}>{}</parameter>".format
        edit = "\n".join([par("command", "str_replace"), par("path", "/testbed/a.py"), par("old_str", "\n    x = 1\n"), par("new_str", "    x = 2")])
        self.assertEqual(parse_openhands(call("str_replace_editor", edit)),
                         ("edit", {"path": "/testbed/a.py", "old_str": "    x = 1", "new_str": "    x = 2"}))
        view = par("command", "view") + par("path", "/testbed/a.py") + par("view_range", "[11, 60]")
        self.assertEqual(parse_openhands(call("str_replace_editor", view)), ("view", {"path": "/testbed/a.py", "start_line": 11}))
        self.assertEqual(parse_openhands(call("str_replace_editor", par("command", "view") + par("path", "/testbed")))[0], "shell")
        self.assertEqual(parse_openhands(call("execute_bash", par("command", "ls"))), ("shell", {"command": "ls"}))
        self.assertEqual(parse_openhands("<function=finish>\n</function>"), ("submit", {}))
        for bad in ("no call", call("str_replace_editor", par("command", "view")), call("other", "")):
            self.assertRaises(ValueError, parse_openhands, bad)

    def test_glm_format(self):
        def call(name, **args):
            return f"Look.<tool_call>{name}" + "".join(f"<arg_key>{k}</arg_key><arg_value>{v}</arg_value>" for k, v in args.items()) + "</tool_call>"
        self.assertEqual(parse_glm(call("shell", command="ls\ncat a")), ("shell", {"command": "ls\ncat a"}))
        self.assertEqual(parse_glm(call("view", path="a.py", start_line=11)), ("view", {"path": "a.py", "start_line": 11}))
        self.assertEqual(parse_glm(call("edit", path="a.py", old_str="    x = 1", new_str="")),
                         ("edit", {"path": "a.py", "old_str": "    x = 1", "new_str": ""}))
        self.assertEqual(parse_glm(call("submit")), ("submit", {}))
        for bad in ("no call", call("view"), call("other", a=1), call("shell")):
            self.assertRaises(ValueError, parse_glm, bad)

    def test_edit_without_fences(self):
        _, args = parse_action("ACTION: edit\nPATH: a.py\nOLD:\n    x = 1\nNEW:\n    x = 2\n    y = 3\n")
        self.assertEqual((args["old_str"], args["new_str"]), ("    x = 1", "    x = 2\n    y = 3"))

    def test_invalid_actions(self):
        for text in ("I will look.", "ACTION: fix the bug", "ACTION: findings are below", "ACTION: shell\n", "ACTION: edit\nPATH: a.py\nx"):
            with self.assertRaises(ValueError):
                parse_action(text)


if __name__ == "__main__":
    unittest.main()
