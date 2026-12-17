#!/usr/bin/env python3
"""PreToolUse hook: stop and ask the person before the riskiest actions.

It reads one tool call as JSON on stdin and answers in one of three ways:
  deny   the call touches a file that holds secrets
  ask    the call looks like a delete, a payment, a message or a publish: Claude Code asks the person
  (none) anything else: the normal permission rules apply

It matches known words and commands. That catches accidents; it is not a security boundary.
Keep backups, and give agents accounts that cannot do the things you would never want done.
Standard library only (Python 3.11+).
"""
from __future__ import annotations

import json
import re
import sys

# A command word counts at the start of the line, after a separator, quote or bracket, or after a wrapper.
START = r"(?:^|[;&|(){}`'\"\n]|\b(?:sudo|xargs|env|exec|command|then|do|else|time|nohup)\s|-exec(?:dir)?\s)\s*(?:[^\s;&|'\"]*[/\\])?"

ASK_COMMANDS = [
    ("delete files", START + r"(?:rm|rmdir|unlink|shred|del|erase|rd|ri|remove-item|clear-content|truncate)(?:\.exe)?(?=\s|$)"),
    ("delete files", r"\bfind\b.*\s-delete\b"),
    ("delete files", r"\b(?:os\.(?:remove|unlink|rmdir|removedirs)|shutil\.rmtree|fs\.(?:rm|unlink|rmdir)(?:Sync)?)\b|\.unlink\("),
    ("throw away saved work", r"\bgit\b[^;&|\n]*\s(?:clean\b|reset\s+(?:\S+\s+)*--hard\b|branch\s+(?:\S+\s+)*-D\b|stash\s+(?:drop|clear)\b|checkout\s+(?:\S+\s+)*--(?:\s|$)|restore\b)"),
    ("publish", r"\bgit\b[^;&|\n]*\spush\b|\bgh\s+(?:release|repo|pr|issue|gist)\s+(?:create|edit|delete|merge|comment|close)\b|\b(?:npm|pnpm|yarn|cargo|twine|docker)\s+(?:publish|upload|push)\b"),
    ("delete data", r"\b(?:drop\s+(?:table|database|schema|view|index)|delete\s+from|truncate\s+table)\b"),
    ("send a message", START + r"(?:mail|mailx|sendmail|mutt|send-mailmessage)(?:\.exe)?(?=\s|$)"),
]
# Words in a connector tool's name, for example mcp__mail__send_message.
ASK_WORDS = {
    "delete": "delete something", "remove": "delete something", "trash": "delete something",
    "purge": "delete something", "destroy": "delete something", "drop": "delete something",
    "send": "send a message", "reply": "send a message", "forward": "send a message",
    "publish": "publish", "post": "publish", "share": "share something", "tweet": "publish",
    "pay": "move money", "payment": "move money", "payout": "move money", "transfer": "move money",
    "refund": "move money", "charge": "move money", "purchase": "move money", "buy": "move money",
    "checkout": "move money", "trade": "move money", "withdraw": "move money",
}
SECRET_NAME = re.compile(r"(?:^|[\s'\"=/\\<>:(])(?:\.env(?!\.(?:example|sample|template)\b)(?:\.[\w-]+)?|[\w.-]+\.(?:pem|key|p12|pfx)|id_(?:rsa|ed25519|ecdsa))(?=$|[\s'\";|&)<>])", re.I)
PATH_FIELDS = ("file_path", "path", "notebook_path", "pattern", "glob")


def name_words(tool: str) -> list[str]:
    """mcp__mail__sendMessage -> ['send', 'message'] (the server's own name is left out)."""
    action = tool.split("__", 2)[-1]
    action = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", action)
    return [w for w in re.split(r"[^A-Za-z0-9]+", action.lower()) if w]


def decide(call: dict) -> tuple[str, str] | None:
    tool = call.get("tool_name")
    data = call.get("tool_input")
    if not isinstance(tool, str) or not isinstance(data, dict):
        raise ValueError("not a tool call")
    if tool in ("Bash", "PowerShell"):
        command = data.get("command")
        if not isinstance(command, str):
            raise ValueError("no command")
        if SECRET_NAME.search(command):
            return "deny", "This command names a file that holds secrets. Say where the secret is kept; don't open it."
        for what, pattern in ASK_COMMANDS:
            if re.search(pattern, command, re.I | re.M):
                return "ask", f"This command looks like it would {what}. That needs a person's yes."
        return None
    if tool.startswith("mcp__"):
        for word in name_words(tool):
            if word in ASK_WORDS:
                return "ask", f"This tool looks like it would {ASK_WORDS[word]}. That needs a person's yes."
        return None
    for field in PATH_FIELDS:
        value = data.get(field)
        if isinstance(value, str) and SECRET_NAME.search(value):
            return "deny", "That file holds secrets. Say where the secret is kept; don't open it."
    return None


def main() -> int:
    try:
        verdict = decide(json.loads(sys.stdin.buffer.read().decode("utf-8")))
    except Exception as e:  # anything the guard can't read is blocked, not waved through
        print(f"guard: could not read this call ({type(e).__name__}), so it is blocked.", file=sys.stderr)
        return 2
    if verdict:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": verdict[0],
            "permissionDecisionReason": verdict[1],
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
