#!/usr/bin/env python3
"""Set up and look after a small fleet of AI agent chats.

  python fleet.py init <folder>                                  make the fleet folder
  python fleet.py add-project <folder> <name> --title --purpose  add one project
  python fleet.py check <folder>                                 is the setup complete and current?
  python fleet.py beat <folder> <job> [--failed]                 a scheduled job records its run
  python fleet.py health <folder>                                did every job run when it should?
  python fleet.py summary <folder>                               one daily message: approvals, jobs, setup

Nothing is ever overwritten or deleted. Standard library only (Python 3.11+).
Exit codes: 0 fine, 1 something needs attention, 2 the command could not run.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent / "template"
FLEET_FILES = ("CLAUDE.md", "HANDOVER.md", "LESSONS.md", "APPROVALS.md", "jobs.json")
PROJECT_FILES = ("CLAUDE.md", "HANDOVER.md", "APPROVALS.md", "RECORDS.md", "briefs/TEMPLATE.md")
CARD_FIELDS = ("A yes will", "Risk", "Needed by", "Asked on")
HANDOVER_MAX_DAYS, HANDOVER_MAX_LINES = 14, 60
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


class FleetError(Exception):
    """The command can't run; the message says why."""


def put(src: Path, dst: Path, values: dict[str, str]) -> None:
    """Copy one template file and fill in its values. Never overwrites."""
    if dst.exists():
        raise FleetError(f"{dst} already exists; nothing was overwritten")
    text = src.read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{{%s}}" % key, value)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text, encoding="utf-8", newline="\n")


def install(pairs: list[tuple[Path, Path]], values: dict[str, str]) -> None:
    taken = [str(dst) for _, dst in pairs if dst.exists()]
    if taken:  # look first, so a refusal leaves nothing half done
        raise FleetError("already there, so nothing was written: " + ", ".join(taken))
    for src, dst in pairs:
        put(src, dst, values)


def claude_files(target: Path) -> list[tuple[Path, Path]]:
    base = TEMPLATE / "claude"
    return [(f, target / ".claude" / f.relative_to(base)) for f in sorted(base.rglob("*"))
            if f.is_file() and "__pycache__" not in f.parts]


def need_fleet(root: Path) -> None:
    if not (root / "CLAUDE.md").is_file() or not (root / "LESSONS.md").is_file():
        raise FleetError(f"{root} is not a fleet folder; run 'init' first")


def init(root: Path, today: date) -> None:
    install([(TEMPLATE / "fleet" / f, root / f) for f in FLEET_FILES] + claude_files(root), {"TODAY": today.isoformat()})
    (root / "projects").mkdir(exist_ok=True)


def add_project(root: Path, name: str, title: str, purpose: str, today: date) -> Path:
    need_fleet(root)
    if not NAME.fullmatch(name):
        raise FleetError("use a short name with small letters, numbers and dashes, for example bike-shop")
    target = root / "projects" / name
    install([(TEMPLATE / "project" / f, target / f) for f in PROJECT_FILES] + claude_files(target),
            {"TODAY": today.isoformat(), "TITLE": title, "PURPOSE": purpose})
    return target


def projects(root: Path) -> list[Path]:
    base = root / "projects"
    return sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")) if base.is_dir() else []


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def to_date(text: str) -> date | None:
    try:
        return date.fromisoformat(text.strip())
    except ValueError:
        return None


def check_handover(path: Path, label: str, today: date) -> list[tuple[str, str]]:
    text = read(path)
    m = re.search(r"^Updated:\s*(\S+)", text, re.M)
    day = to_date(m.group(1)) if m else None
    out = []
    if day is None:
        out.append(("FIX", f"{label}/HANDOVER.md has no 'Updated: YYYY-MM-DD' line"))
    elif (today - day).days > HANDOVER_MAX_DAYS:
        out.append(("LOOK", f"{label}/HANDOVER.md was last updated {(today - day).days} days ago"))
    m = re.search(r"(?ms)^## Lessons for the fleet\s*\n(.*?)(?=^## |\Z)", text)
    waiting = [x for x in re.findall(r"(?m)^- (.+)$", m.group(1)) if not re.match(r"(?:none|nothing)\b", x.strip(), re.I)] if m else []
    if waiting:
        out.append(("LOOK", f"{label}/HANDOVER.md has {len(waiting)} lesson(s) for the fleet chat to collect"))
    if len(text.splitlines()) > HANDOVER_MAX_LINES:
        out.append(("LOOK", f"{label}/HANDOVER.md is over {HANDOVER_MAX_LINES} lines; keep only what's open"))
    return out


def check_lessons(text: str) -> list[tuple[str, str]]:
    out, seen, last = [], set(), 0
    for block in re.split(r"(?m)^## ", text)[1:]:
        head = block.splitlines()[0]
        m = re.match(r"L(\d+)\s+\S", head)
        if not m:
            out.append(("FIX", f"LESSONS.md: '{head}' needs a number and a name, like 'L004 Name'"))
            continue
        n = int(m.group(1))
        if n in seen:
            out.append(("FIX", f"LESSONS.md: number L{n:03d} is used twice"))
        elif n < last:
            out.append(("FIX", f"LESSONS.md: L{n:03d} comes after L{last:03d}; keep the numbers in order"))
        seen.add(n)
        last = max(last, n)
        for field in ("Rule:", "Check:"):
            if not re.search(rf"(?m)^{field}\s*\S", block):
                out.append(("FIX", f"LESSONS.md: L{n:03d} has no '{field}' line"))
    return out


def cards(folder: Path) -> list[dict[str, str]]:
    """The open approval cards of one folder."""
    path = folder / "APPROVALS.md"
    if not path.is_file():
        return []
    parts = re.split(r"(?m)^---\s*$", read(path), maxsplit=1)
    out = []
    for block in re.split(r"(?m)^### ", parts[1] if len(parts) == 2 else "")[1:]:
        card = {"question": block.splitlines()[0].strip()}
        for field in CARD_FIELDS:
            m = re.search(rf"(?m)^{field}:[ \t]*(\S.*)$", block)
            card[field] = m.group(1).strip() if m else ""
        out.append(card)
    return out


def check_cards(folder: Path, label: str, today: date) -> list[tuple[str, str]]:
    out = []
    path = folder / "APPROVALS.md"
    if path.is_file() and not re.search(r"(?m)^---\s*$", read(path)):
        out.append(("FIX", f"{label}/APPROVALS.md has lost its '---' line, so its cards can't be read"))
    for card in cards(folder):
        missing = [f for f in CARD_FIELDS if not card[f]]
        if missing:
            out.append(("FIX", f"{label}: approval '{card['question']}' can't be answered yet: no {', '.join(missing)}"))
        due = to_date(card["Needed by"])
        if due and due < today:
            out.append(("LOOK", f"{label}: approval '{card['question']}' was needed by {due}"))
    return out


def check(root: Path, today: date) -> list[tuple[str, str]]:
    """(level, message): FIX is broken, LOOK needs a person's eye."""
    need_fleet(root)
    out: list[tuple[str, str]] = []
    places = [(root, "fleet", FLEET_FILES)] + [(p, p.name, PROJECT_FILES) for p in projects(root)]
    if len(places) == 1:
        out.append(("LOOK", "no projects yet; add one with 'add-project'"))
    for folder, label, files in places:
        for f in files:
            if not (folder / f).is_file():
                out.append(("FIX", f"{label}/{f} is missing"))
        for src, dst in claude_files(folder):
            rel = dst.relative_to(folder).as_posix()
            if not dst.is_file():
                out.append(("FIX", f"{label}/{rel} is missing"))
            elif "/hooks/" in rel and read(dst) != read(src):
                out.append(("FIX", f"{label}/{rel} differs from the template; test it, then update every copy"))
        settings = folder / ".claude" / "settings.json"
        if settings.is_file() and "run_guard.sh" not in read(settings):
            out.append(("FIX", f"{label}/.claude/settings.json no longer starts the guard"))
        rules = folder / "CLAUDE.md"
        if rules.is_file():
            left = len(re.findall(r"FILL IN|\{\{", read(rules)))
            if left:
                out.append(("LOOK", f"{label}/CLAUDE.md still has {left} place(s) to fill in"))
            if label != "fleet" and re.search(r"(?mi)^## Needs a person's yes", read(rules)):
                out.append(("FIX", f"{label}/CLAUDE.md has its own approval list; a project may only add extra items"))
        if (folder / "HANDOVER.md").is_file():
            out += check_handover(folder / "HANDOVER.md", label, today)
        out += check_cards(folder, label, today)
    out += check_lessons(read(root / "LESSONS.md"))
    return out


def load_jobs(root: Path) -> list[dict]:
    path = root / "jobs.json"
    try:
        jobs = json.loads(read(path))
    except (OSError, ValueError) as e:
        raise FleetError(f"can't read {path}: {e}") from e
    good = isinstance(jobs, list) and all(
        isinstance(j, dict) and isinstance(j.get("name"), str) and j["name"]
        and isinstance(j.get("every_hours"), (int, float)) and j["every_hours"] > 0
        and isinstance(j.get("grace_hours", 1), (int, float)) for j in jobs)
    if not good:
        raise FleetError('each job needs a name and every_hours, like {"name": "backup", "every_hours": 24, "grace_hours": 2}')
    if len({j["name"] for j in jobs}) != len(jobs):
        raise FleetError("jobs.json lists the same job twice")
    return jobs


def load_runs(root: Path) -> dict[str, tuple[datetime, str]]:
    """The latest run of each job."""
    path, last = root / "runs.csv", {}
    if not path.is_file():
        return last
    with path.open(encoding="utf-8", newline="") as f:
        for n, row in enumerate(csv.reader(f), 1):
            try:
                when, job, status = datetime.fromisoformat(row[0]), row[1], row[2]
                if when.tzinfo is None:
                    raise ValueError("no time zone")
            except (IndexError, ValueError) as e:
                raise FleetError(f"runs.csv line {n} can't be read ({e})") from e
            if job not in last or when >= last[job][0]:
                last[job] = (when, status)
    return last


def beat(root: Path, job: str, failed: bool, now: datetime) -> None:
    need_fleet(root)
    with (root / "runs.csv").open("a", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerow([now.isoformat(timespec="seconds"), job, "failed" if failed else "ok"])


def health(root: Path, now: datetime) -> list[tuple[str, str, str]]:
    """(state, job, detail). Includes what a simple check would not see: jobs nobody listed."""
    need_fleet(root)
    jobs, runs, out = load_jobs(root), load_runs(root), []
    for j in jobs:
        name, limit = j["name"], timedelta(hours=j["every_hours"] + j.get("grace_hours", 1))
        if name not in runs:
            out.append(("NEVER RAN", name, "no run on record"))
            continue
        when, status = runs[name]
        hours = (now - when).total_seconds() / 3600
        if status != "ok":
            out.append(("FAILED", name, f"last run {hours:.0f} h ago"))
        elif now - when > limit:
            out.append(("LATE", name, f"last run {hours:.0f} h ago, expected every {j['every_hours']:g} h"))
        else:
            out.append(("OK", name, f"last run {hours:.0f} h ago"))
    for name in sorted(set(runs) - {j["name"] for j in jobs}):
        out.append(("NOT LISTED", name, "it runs, but nobody would notice if it stopped; add it to jobs.json"))
    return out


def summary(root: Path, now: datetime) -> tuple[str, bool]:
    today, lines = now.date(), []
    waiting = [(label, c) for label, folder in [("fleet", root)] + [(p.name, p) for p in projects(root)] for c in cards(folder)]
    lines.append(f"Fleet summary {today}")
    lines.append(f"\nWaiting for your yes: {len(waiting) or 'nothing'}")
    lines += [f"- {label}: {c['question']} (needed by: {c['Needed by'] or 'not said'})" for label, c in waiting]
    rows = health(root, now)
    bad = [r for r in rows if r[0] != "OK"]
    lines.append(f"\nJobs: {len(rows) - len(bad)} of {len(rows)} fine" if rows else "\nJobs: none listed, so none are being watched")
    lines += [f"- {state}: {job}, {detail}" for state, job, detail in bad]
    found = check(root, today)
    lines.append(f"\nSetup: {len(found) or 'nothing'} to look at")
    lines += [f"- {level}: {text}" for level, text in found]
    return "\n".join(lines), bool(waiting or bad or found)


def parse_now(text: str | None) -> datetime:
    if not text:
        return datetime.now(timezone.utc)
    try:
        when = datetime.fromisoformat(text)
    except ValueError as e:
        raise FleetError(f"--now needs a date and time like 2026-03-01T08:00+00:00: {e}") from e
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--now", help=argparse.SUPPRESS)  # for tests and the demo
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("init", "add-project", "check", "beat", "health", "summary"):
        p = sub.add_parser(name)
        p.add_argument("folder", type=Path)
        if name == "add-project":
            p.add_argument("name")
            p.add_argument("--title", required=True)
            p.add_argument("--purpose", required=True, help="one or two sentences")
        if name == "beat":
            p.add_argument("job")
            p.add_argument("--failed", action="store_true")
    a = ap.parse_args(argv)
    try:
        now = parse_now(a.now)
        if a.cmd == "init":
            init(a.folder, now.date())
            print(f"Fleet folder ready: {a.folder}\nNext: python fleet.py add-project {a.folder} <name> --title ... --purpose ...")
        elif a.cmd == "add-project":
            target = add_project(a.folder, a.name, a.title, a.purpose, now.date())
            print(f"Project ready: {target}\nNext: fill in the FILL IN places in {target / 'CLAUDE.md'}")
        elif a.cmd == "check":
            found = check(a.folder, now.date())
            for level, text in found:
                print(f"{level:5} {text}")
            print(f"check: {sum(f[0] == 'FIX' for f in found)} to fix, {sum(f[0] == 'LOOK' for f in found)} to look at")
            return 1 if any(f[0] == "FIX" for f in found) else 0
        elif a.cmd == "beat":
            beat(a.folder, a.job, a.failed, now)
        elif a.cmd == "health":
            rows = health(a.folder, now)
            for state, job, detail in rows:
                print(f"{state:10} {job}: {detail}")
            if not rows:
                print("No jobs listed in jobs.json, so none are being watched.")
            return 1 if any(r[0] != "OK" for r in rows) else 0
        elif a.cmd == "summary":
            text, attention = summary(a.folder, now)
            print(text)
            return 1 if attention else 0
    except FleetError as e:
        print(f"fleet: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
