"""Unit tests that need neither Docker nor Ollama: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from agent import parse_action
from container import Container, clip
from policies import Block, DropOldest, FullHistory, remove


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
        blocks.append(Block(len(blocks), i + 1, "action", "assistant", "a", tokens=20))
        blocks.append(Block(len(blocks), i + 1, "result", "user", "r" * 4000, f"view {i}", 1000))
    return blocks


class Policies(unittest.TestCase):
    def test_full_history_removes_nothing(self):
        self.assertEqual(FullHistory().select(context(9), 10**6), [])

    def test_drop_oldest_acts_only_above_budget_and_keeps_recent(self):
        blocks = context(6)
        p = DropOldest(budget=5000, kappa=0.8, keep_recent=2)
        self.assertEqual(p.select(blocks, 5000), [])
        self.assertEqual(p.select(blocks, 6320), [3, 5, 7])     # 6320 - 3*970 <= 4000
        self.assertEqual(p.select(blocks, 10**6), [3, 5, 7, 9])  # the two latest results stay

    def test_removal_leaves_placeholder_and_logs_x_and_s(self):
        blocks = context(3)
        e = remove(blocks, [3])
        self.assertIn("view 0", blocks[3].render())
        self.assertNotIn("rrr", blocks[3].render())
        self.assertEqual((e["position"], e["X"]), (3, 1000))
        self.assertGreaterEqual(e["S"], 2000)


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

    def test_invalid_actions(self):
        for text in ("I will look.", "ACTION: shell\n", "ACTION: edit\nPATH: a.py\nx"):
            with self.assertRaises(ValueError):
                parse_action(text)


if __name__ == "__main__":
    unittest.main()
