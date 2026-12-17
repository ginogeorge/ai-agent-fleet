#!/usr/bin/env python3
"""A two-second offline tour: builds a made-up fleet in a temporary folder and shows each part working."""
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import fleet  # noqa: E402

NOW = datetime(2026, 3, 2, 8, 0, tzinfo=timezone.utc)
CARD = """
### Publish the new opening-hours page?
A yes will: put the two changed pages online, once
Risk: low; the old pages are kept and can go back
Needed by: 2026-03-05
Asked on: 2026-03-01
"""


def title(text: str) -> None:
    print(f"\n== {text}")


def guard(call: dict) -> str:
    hook = HERE.parent / "template" / "claude" / "hooks" / "guard.py"
    out = subprocess.run([sys.executable, str(hook)], input=json.dumps(call).encode(), capture_output=True, check=True).stdout
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "no objection"


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "my-fleet"
        title("1. A fleet folder and two projects")
        fleet.init(root, NOW.date())
        shop = fleet.add_project(root, "bike-shop", "Bike shop", "A made-up bike-repair shop.", NOW.date())
        fleet.add_project(root, "bakery", "Bakery", "A made-up bakery.", NOW.date())
        shutil.copytree(HERE / "bike-shop", shop, dirs_exist_ok=True)
        print("\n".join(f"  {p.relative_to(root).as_posix()}" for p in sorted(root.rglob("*.md")) if ".claude" not in p.parts))

        title("2. The setup check: the bakery isn't filled in yet")
        for level, text in fleet.check(root, NOW.date()):
            print(f"  {level}: {text}")

        title("3. The guard: what it says to five actions")
        for label, call in [
            ("read a page", {"tool_name": "Read", "tool_input": {"file_path": "website/index.html"}}),
            ("list files", {"tool_name": "Bash", "tool_input": {"command": "ls website"}}),
            ("delete a page", {"tool_name": "Bash", "tool_input": {"command": "rm website/index.html"}}),
            ("send an email", {"tool_name": "mcp__mail__send_message", "tool_input": {"to": "members"}}),
            ("open the secrets file", {"tool_name": "Read", "tool_input": {"file_path": ".env"}}),
        ]:
            print(f"  {label}: {guard(call)}")

        title("4. One daily summary: approvals, jobs, setup")
        with (shop / "APPROVALS.md").open("a", encoding="utf-8") as f:
            f.write(CARD)
        (root / "jobs.json").write_text(json.dumps([
            {"name": "backup", "every_hours": 24, "grace_hours": 2},
            {"name": "stock-count", "every_hours": 24, "grace_hours": 2}]), encoding="utf-8")
        fleet.beat(root, "backup", False, NOW - timedelta(hours=6))
        fleet.beat(root, "stock-count", False, NOW - timedelta(hours=53))
        fleet.beat(root, "newsletter-draft", False, NOW - timedelta(hours=3))
        print("  " + fleet.summary(root, NOW)[0].replace("\n", "\n  "))
    print("\nDone. The temporary folder is gone.")


if __name__ == "__main__":
    main()
