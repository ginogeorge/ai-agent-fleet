import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import fleet  # noqa: E402

NOW = datetime(2026, 3, 2, 8, 0, tzinfo=timezone.utc)
TODAY = NOW.date()
CARD = "\n### Put it online?\nA yes will: publish once\nRisk: low\nNeeded by: 2026-03-05\nAsked on: 2026-03-01\n"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "my-fleet"
        fleet.init(self.root, TODAY)
        self.shop = fleet.add_project(self.root, "bike-shop", "Bike shop", "A made-up shop.", TODAY)
        shutil.copytree(REPO / "examples" / "bike-shop", self.shop, dirs_exist_ok=True)

    def edit(self, path, old, new):
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def found(self):
        return fleet.check(self.root, TODAY)

    def assertFound(self, level, words):
        self.assertTrue(any(lv == level and words in t for lv, t in self.found()), self.found())

    def jobs(self, *jobs):
        (self.root / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")

    def states(self):
        return {job: state for state, job, _ in fleet.health(self.root, NOW)}


class Setup(Base):
    def test_the_filled_in_example_passes(self):
        self.assertEqual(self.found(), [])

    def test_no_placeholder_is_left_behind(self):
        for p in self.root.rglob("*.md"):
            self.assertNotIn("{{", p.read_text(encoding="utf-8"), p)

    def test_every_project_gets_its_own_guard(self):
        for folder in (self.root, self.shop):
            self.assertIn("run_guard.sh", (folder / ".claude" / "settings.json").read_text(encoding="utf-8"))
            self.assertTrue((folder / ".claude" / "hooks" / "guard.py").is_file())

    def test_nothing_is_overwritten(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with self.assertRaises(fleet.FleetError):
            fleet.init(self.root, TODAY)
        with self.assertRaises(fleet.FleetError):
            fleet.add_project(self.root, "bike-shop", "x", "x", TODAY)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_odd_names_are_refused(self):
        for name in ("../x", "Bike Shop", "a/b", "", "-x", "x\n"):
            with self.assertRaises(fleet.FleetError):
                fleet.add_project(self.root, name, "x", "x", TODAY)

    def test_a_project_needs_a_fleet(self):
        with self.assertRaises(fleet.FleetError):
            fleet.add_project(self.root / "elsewhere", "x", "x", "x", TODAY)


class Check(Base):
    def test_unfilled_project_is_reported(self):
        fleet.add_project(self.root, "bakery", "Bakery", "A made-up bakery.", TODAY)
        self.assertFound("LOOK", "bakery/CLAUDE.md still has")

    def test_missing_files_and_changed_guard(self):
        (self.shop / "HANDOVER.md").rename(self.shop / "old.md")
        self.edit(self.shop / ".claude" / "hooks" / "guard.py", '"delete files"', '"nothing"')
        (self.shop / ".claude" / "settings.json").write_text("{}", encoding="utf-8")
        self.assertFound("FIX", "bike-shop/HANDOVER.md is missing")
        self.assertFound("FIX", "guard.py differs")
        self.assertFound("FIX", "no longer starts the guard")

    def test_stale_long_or_undated_handover(self):
        h = self.shop / "HANDOVER.md"
        self.edit(h, "Updated: 2026-03-01", "Updated: 2026-02-01")
        self.assertFound("LOOK", "29 days ago")
        self.edit(h, "Updated: 2026-02-01", "Updated: soon" + "\n- item" * 60)
        self.assertFound("FIX", "no 'Updated")
        self.assertFound("LOOK", "over 60 lines")

    def test_a_project_may_not_replace_the_approval_list(self):
        self.edit(self.shop / "CLAUDE.md", "## Extra items that need a yes here", "## Needs a person's yes")
        self.assertFound("FIX", "its own approval list")

    def test_lessons(self):
        path = self.root / "LESSONS.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text + "\n## L002 Again\nRule: x\nCheck: y\n\n## No number\n\n## L009 Thin\nRule: x\n", encoding="utf-8")
        self.assertFound("FIX", "L002 is used twice")
        self.assertFound("FIX", "'No number'")
        self.assertFound("FIX", "L009 has no 'Check:'")

    def test_a_lesson_waiting_for_the_fleet_is_reported(self):
        self.edit(self.shop / "HANDOVER.md", "## Lessons for the fleet\n- None.", "## Lessons for the fleet\n- Test it first.")
        self.assertFound("LOOK", "1 lesson(s) for the fleet chat")
        self.edit(self.shop / "HANDOVER.md", "- Test it first.", "- Nothing new. (L004 was collected.)")
        self.assertEqual(self.found(), [])

    def test_cards(self):
        path = self.shop / "APPROVALS.md"
        self.assertEqual(fleet.cards(self.shop), [])  # the sample card above the line is not a request
        path.write_text(path.read_text(encoding="utf-8") + CARD, encoding="utf-8")
        self.assertEqual(self.found(), [])
        self.edit(path, "\nRisk: low\nNeeded by: 2026-03-05", "\nRisk:\nNeeded by: 2026-03-01")
        self.assertFound("FIX", "no Risk")
        self.assertFound("LOOK", "was needed by 2026-03-01")


class Health(Base):
    def test_states(self):
        self.jobs(*({"name": n, "every_hours": 24, "grace_hours": 2} for n in ("good", "late", "broken", "silent")))
        fleet.beat(self.root, "good", False, NOW - timedelta(hours=25))
        fleet.beat(self.root, "late", False, NOW - timedelta(hours=27))
        fleet.beat(self.root, "broken", False, NOW - timedelta(hours=9))
        fleet.beat(self.root, "broken", True, NOW - timedelta(hours=1))
        fleet.beat(self.root, "unknown", False, NOW)
        self.assertEqual(self.states(), {"good": "OK", "late": "LATE", "broken": "FAILED",
                                         "silent": "NEVER RAN", "unknown": "NOT LISTED"})

    def test_bad_input_is_loud(self):
        for text in ("", "{}", '[{"name": "x"}]', '[{"name": "x", "every_hours": 0}]',
                     '[{"name": "x", "every_hours": 1}, {"name": "x", "every_hours": 2}]'):
            (self.root / "jobs.json").write_text(text, encoding="utf-8")
            with self.assertRaises(fleet.FleetError, msg=text):
                fleet.health(self.root, NOW)
        self.jobs()
        (self.root / "runs.csv").write_text("yesterday,backup,ok\n", encoding="utf-8")
        with self.assertRaises(fleet.FleetError):
            fleet.health(self.root, NOW)


class CommandLine(Base):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = fleet.main(["--now", NOW.isoformat(), *map(str, args)])
        return code, out.getvalue() + err.getvalue()

    def test_exit_codes(self):
        self.assertEqual(self.run_cli("check", self.root)[0], 0)
        self.assertEqual(self.run_cli("summary", self.root)[0], 0)
        self.jobs({"name": "backup", "every_hours": 24})
        code, text = self.run_cli("health", self.root)
        self.assertEqual(code, 1)
        self.assertIn("NEVER RAN", text)
        self.run_cli("beat", self.root, "backup")
        self.assertEqual(self.run_cli("health", self.root)[0], 0)
        self.assertEqual(self.run_cli("init", self.root)[0], 2)

    def test_summary_is_one_message(self):
        path = self.shop / "APPROVALS.md"
        path.write_text(path.read_text(encoding="utf-8") + CARD, encoding="utf-8")
        code, text = self.run_cli("summary", self.root)
        self.assertEqual(code, 1)
        for words in ("Waiting for your yes: 1", "bike-shop: Put it online?", "none are being watched", "Setup: nothing"):
            self.assertIn(words, text)


class Repo(unittest.TestCase):
    def test_links_in_the_docs_exist(self):
        for doc in [REPO / "README.md", REPO / "SECURITY.md", *sorted((REPO / "docs").glob("*.md"))]:
            for link in re.findall(r"\]\(([^)#\s]+)", doc.read_text(encoding="utf-8")):
                if not link.startswith("http"):
                    self.assertTrue((doc.parent / link).exists(), f"{doc.name}: {link}")

    def test_the_approval_list_has_six_items(self):
        rules = (REPO / "template" / "fleet" / "CLAUDE.md").read_text(encoding="utf-8")
        section = rules.split("## Needs a person's yes")[1].split("Everything else")[0]
        self.assertEqual(len(re.findall(r"(?m)^\d\. ", section)), 6)

    def test_reading_agents_cannot_write(self):
        for name in ("scout", "checker"):
            head = (REPO / "template" / "claude" / "agents" / f"{name}.md").read_text(encoding="utf-8").split("---")[1]
            self.assertIn("tools: Read, Grep, Glob\n", head)


if __name__ == "__main__":
    unittest.main()
