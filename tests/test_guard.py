"""The guard only ever receives these commands as text. Nothing in this file runs them."""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "template" / "claude" / "hooks" / "guard.py"
sys.path.insert(0, str(HOOK.parent))
import guard  # noqa: E402


def bash(command, tool="Bash"):
    verdict = guard.decide({"tool_name": tool, "tool_input": {"command": command}})
    return verdict[0] if verdict else None


def tool(name, **data):
    verdict = guard.decide({"tool_name": name, "tool_input": data})
    return verdict[0] if verdict else None


class Commands(unittest.TestCase):
    def test_asks_before_risky_commands(self):
        for c in ["rm a.txt", "rm -rf build", "sudo rm a", "cd x && rm a", "ls; rm a", "/bin/rm a", "bash -c 'rm a'",
                  "find . -name '*.tmp' -delete", "find . -exec rm {} ;", "ls | xargs rm", "echo hi\nrm a",
                  "python -c \"import shutil; shutil.rmtree('x')\"", "python -c \"import os; os.remove('x')\"",
                  "git clean -fd", "git reset --hard HEAD~1", "git branch -D old", "git checkout -- .", "git -C x push",
                  "git push origin main", "gh release create v1", "gh repo delete x", "npm publish",
                  "sqlite3 x.db 'DELETE FROM orders'", "psql -c 'drop table orders'", "mail -s hi member"]:
            self.assertEqual(bash(c), "ask", c)
        for c in ["Remove-Item a.txt", "Get-ChildItem | Remove-Item", "del a.txt", "ri a",
                  "powershell -Command \"Remove-Item a\""]:
            self.assertEqual(bash(c, "PowerShell"), "ask", c)

    def test_leaves_ordinary_commands_alone(self):
        for c in ["ls", "git status", "git add a.txt", "git commit -m 'remove old text'", "git diff", "git checkout main",
                  "grep -rn word docs", "python fleet.py check .", "cat form.txt", "npm test", "npm run build",
                  "git log --oneline", "echo warm", "cat .env.example", "python report.py --format pdf"]:
            self.assertIsNone(bash(c), c)

    def test_refuses_secret_files(self):
        for c in ["cat .env", "cat ./.env", "type .env.local", "cat keys/server.pem", "cp ~/.ssh/id_ed25519 x"]:
            self.assertEqual(bash(c), "deny", c)
        self.assertEqual(tool("Read", file_path="C:\\work\\.env"), "deny")
        self.assertEqual(tool("Edit", file_path="/work/server.key"), "deny")
        self.assertIsNone(tool("Read", file_path="/work/.env.example"))
        self.assertIsNone(tool("Read", file_path="/work/environment.md"))


class ConnectedTools(unittest.TestCase):
    def test_asks_by_the_words_in_the_name(self):
        for n in ["mcp__mail__send_message", "mcp__mail__sendMessage", "mcp__files__delete-file", "mcp__shop__refund",
                  "mcp__blog__publish_post", "mcp__bank__create_transfer", "mcp__x__trash_thread"]:
            self.assertEqual(tool(n), "ask", n)

    def test_reading_is_left_alone(self):
        for n in ["mcp__mail__search_threads", "mcp__files__read_file", "mcp__blog__list_posts", "mcp__bank__list_payments",
                  "mcp__send_service__get_status"]:
            self.assertIsNone(tool(n), n)


class Process(unittest.TestCase):
    def run_hook(self, data: bytes):
        return subprocess.run([sys.executable, str(HOOK)], input=data, capture_output=True)

    def test_answer_has_the_shape_claude_code_reads(self):
        r = self.run_hook(json.dumps({"tool_name": "Bash", "tool_input": {"command": "rm a"}}).encode())
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual((r.returncode, out["hookEventName"], out["permissionDecision"]), (0, "PreToolUse", "ask"))
        self.assertIn("person's yes", out["permissionDecisionReason"])

    def test_no_objection_prints_nothing(self):
        r = self.run_hook(json.dumps({"tool_name": "Read", "tool_input": {"file_path": "a.md"}}).encode())
        self.assertEqual((r.returncode, r.stdout), (0, b""))

    @unittest.skipUnless(shutil.which("sh"), "needs a POSIX shell")
    def test_the_launcher_passes_the_answer_on(self):
        # settings.json always joins the project folder and the script with a forward slash
        launcher = f"{HOOK.parent.parent.parent}/claude/hooks/run_guard.sh"
        call = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push"}}).encode()
        r = subprocess.run(["sh", launcher], input=call, capture_output=True)
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"], "ask", r.stderr)
        self.assertEqual(subprocess.run(["sh", launcher], input=b"", capture_output=True).returncode, 2)

    def test_an_unreadable_call_is_blocked(self):
        for bad in [b"", b"not json", b"[]", b"{}", b'{"tool_name": "Bash", "tool_input": {}}', b"\xff\xfe"]:
            self.assertEqual(self.run_hook(bad).returncode, 2, bad)


if __name__ == "__main__":
    unittest.main()
