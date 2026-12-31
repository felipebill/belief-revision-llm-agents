"""Isolated task container and the tools the agent can use in it."""
import ast
import posixpath
import subprocess
import uuid

ROOT = "/testbed"
MAX_CHARS = 6000      # cap on one tool result, about 1,500 tokens
VIEW_LINES = 100
SHELL_TIMEOUT = 60


def clip(text, limit=MAX_CHARS):
    if len(text) <= limit:
        return text
    half = limit // 2
    return f"{text[:half]}\n[... {len(text) - limit} characters omitted ...]\n{text[-half:]}"


class Container:
    """A SWE-bench evaluation image, started without network."""

    def __init__(self, image):
        self.name = "s1-" + uuid.uuid4().hex[:12]
        subprocess.run(["docker", "run", "-d", "--rm", "--network", "none", "--memory", "4g", "--cpus", "4",
                        "--pids-limit", "512", "--name", self.name, image, "sleep", "infinity"],
                       check=True, capture_output=True)
        self.base = self._exec(["git", "-C", ROOT, "rev-parse", "HEAD"])[1].strip()

    def close(self):
        subprocess.run(["docker", "rm", "-f", self.name], capture_output=True)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _exec(self, argv, stdin=None, timeout=120):
        p = subprocess.run(["docker", "exec", "-i", "-w", ROOT, self.name, *argv],
                           input=b"" if stdin is None else stdin, capture_output=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")

    @staticmethod
    def _path(path):
        full = posixpath.normpath(posixpath.join(ROOT, path))
        if full != ROOT and not full.startswith(ROOT + "/"):
            raise ValueError(f"path must be inside {ROOT}")
        return full

    # --- tools -----------------------------------------------------------------
    def shell(self, command):
        script = f"source /opt/miniconda3/bin/activate testbed; {command}"
        code, out = self._exec(["timeout", "-k", "5", str(SHELL_TIMEOUT), "bash", "-c", script])
        note = " (timed out)" if code == 124 else ""
        return f"exit code {code}{note}\n{clip(out)}"

    def view(self, path, start_line=1):
        code, text = self._exec(["cat", self._path(path)])
        if code:
            return "Error: " + clip(text, 500)
        lines = text.split("\n")
        start = max(1, int(start_line))
        end = min(len(lines), start + VIEW_LINES - 1)
        # no line numbers: small models copy them into the edits
        return f"{path}, lines {start}-{end} of {len(lines)}\n" + clip("\n".join(lines[start - 1:end]))

    def edit(self, path, old_str, new_str):
        full = self._path(path)
        code, text = self._exec(["cat", full])
        if code:
            return "Error: " + clip(text, 500)
        n = text.count(old_str) if old_str else 0
        if n != 1:
            hint = "Copy the current lines from a view." if n == 0 else "Include the lines around it so that it is unique."
            return f"Error: OLD occurs {n} times in {path}; it must occur exactly once. {hint} No change was made."
        if old_str == new_str:
            return "Error: OLD and NEW are equal. No change was made."
        new = text.replace(old_str, new_str)
        if full.endswith(".py"):
            try:
                ast.parse(new)
            except SyntaxError as e:
                try:
                    ast.parse(text)
                except SyntaxError:
                    pass  # the file did not parse on the host's Python before the edit either
                else:
                    return f"Error: the edit makes {path} invalid Python (line {e.lineno}: {e.msg}). No change was made."
        code, err = self._exec(["sh", "-c", 'cat > "$1"', "sh", full], stdin=new.encode("utf-8"))
        if code:
            return "Error: " + clip(err, 500)
        line = text[:text.index(old_str)].count("\n") + 1
        return "Edited. " + self.view(path, max(1, line - 5))[:1500]

    def create(self, path, text):
        full = self._path(path)
        if self._exec(["test", "-e", full])[0] == 0:
            return f"Error: {path} already exists. No change was made."
        code, err = self._exec(["sh", "-c", 'mkdir -p "$(dirname "$1")" && cat > "$1"', "sh", full],
                               stdin=text.encode("utf-8"))
        return "Error: " + clip(err, 500) if code else f"Created {path}."

    def patch(self):
        """Everything the agent changed, as a diff against the starting commit."""
        self._exec(["git", "add", "-A"])
        p = subprocess.run(["docker", "exec", "-w", ROOT, self.name, "git", "diff", "--cached", "--binary",
                            self.base], capture_output=True, timeout=120)
        return p.stdout.decode("utf-8", "replace")

    def changes(self):
        """Hash of every file that differs from the starting commit, to find what a tool call changed."""
        script = ('{ git diff --name-only -z "$1"; git ls-files -o --exclude-standard -z; } | sort -zu | '
                  'while IFS= read -r -d "" f; do [ -f "$f" ] && sha1sum "$f" || echo "gone  $f"; done')
        out = self._exec(["bash", "-c", script, "bash", self.base])[1]
        return {l.split("  ", 1)[1]: l.split("  ", 1)[0] for l in out.splitlines() if "  " in l}

    def run(self, tool, args):
        try:
            return {"shell": self.shell, "view": self.view, "edit": self.edit, "create": self.create}[tool](**args)
        except (ValueError, TypeError) as e:
            return f"Error: {e}"
        except subprocess.TimeoutExpired:
            return "Error: the tool timed out."
