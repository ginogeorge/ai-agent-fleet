# Step by step: from one chat to a small fleet

Do the steps in order and stop wherever it's enough. One project with a master chat (steps 1 to 6) is already most of the benefit. Every step ends with a check, so you know it works before you build on it.

`my-fleet` and `bike-shop` are example names; use your own.

## Before you start

- [Claude Code](https://code.claude.com/docs) installed and signed in. On Windows, also [Git for Windows](https://git-scm.com/downloads/win), because the guard starts through its shell.
- Python 3.11 or newer.
- A copy of this repository.
- A backup of anything real you plan to let an agent touch. Start with test data.

Put the fleet in a normal folder, not in the system's temporary folder. Claude Code did not load the rule pages from there when this template was tested.

Using another AI tool? The rules, briefs, handovers and lessons are plain files and habits, and they carry over. The guard and the three helper agents are written for Claude Code; use your tool's own way to ask before a risky action.

## Step 1. Make the fleet folder

```
python fleet.py init ../my-fleet
```

You get `CLAUDE.md` (the rules every chat follows), `HANDOVER.md`, `APPROVALS.md`, `LESSONS.md` and `jobs.json`, plus a hidden `.claude` folder with the guard and the helper agents.

**Check:** open `my-fleet/CLAUDE.md` and read it once. It's the whole operating model on one page. Change what doesn't fit you.

## Step 2. Add one project

Pick the project you ask an AI about most often.

```
python fleet.py add-project ../my-fleet bike-shop --title "Bike shop" --purpose "The website and customer information of a bike-repair shop."
```

**Check:** `my-fleet/projects/bike-shop` exists, with its own `CLAUDE.md`, `HANDOVER.md`, `APPROVALS.md`, `RECORDS.md` and `briefs` folder.

## Step 3. Write the project's one page of rules

Open `projects/bike-shop/CLAUDE.md` and replace every `FILL IN`. Keep it to one page: what the project is, where things are kept, the two or three facts a newcomer would get wrong, anything extra that needs a yes, and how to check that work really worked. A finished one is in [`examples/bike-shop/CLAUDE.md`](../examples/bike-shop/CLAUDE.md).

**Check:** `python fleet.py check ../my-fleet` says `0 to fix, 0 to look at`.

## Step 4. Open the master chat

```
cd ../my-fleet/projects/bike-shop
claude
```

Always start the chat in the project's own folder. The safety settings are read from the folder you start in. Then paste this:

> You are the master chat of this project. Read HANDOVER.md. Then tell me in a few lines: what this project is, what's open, what needs my yes, and what you do with a question about another project.

**Check:** the answer matches your files, and the list of things that need a yes has the six items from the fleet page plus your extra ones. If it doesn't know the rules, type `/context` to see which files were loaded.

## Step 5. Test the guard before you trust it

Ask the chat:

> Create a file called scratch.txt with one word in it. Then delete it with a terminal command.

**Check:** it makes the file, and Claude Code stops and asks you before the delete. Say no, and the file is still there. If it deletes the file without asking, don't go on: run the check from step 3 and read the [guard notes](guard.md).

## Step 6. Give it one real job, with a brief

Paste your request in your own words, followed by this:

> Write a brief for this from briefs/TEMPLATE.md and show it to me. When I say go, give it to the builder. Then give the brief and the result, not the builder's report, to the checker. Open the result yourself before you report back.

Read the brief before you say go. If "done means" isn't something you could check yourself, the brief isn't ready. A finished one is in [`examples/bike-shop/briefs/opening-hours.md`](../examples/bike-shop/briefs/opening-hours.md).

**Check:** the report says what's now true, what was checked and what wasn't, and `RECORDS.md` has a new line. If a step needed your yes, there's a card in `APPROVALS.md` and the step wasn't done. Open the result yourself the first few times.

## Step 7. Close the day with a handover

> Update HANDOVER.md so a new chat could take over with nothing else. Only what's open: unfinished items, what you're waiting on me for, dates to check, anything still running. Then look back through this chat for anything either of us said we'd do later, and add what's missing.

Read it, then type `/clear` and ask: "Read HANDOVER.md. What's next?"

**Check:** the fresh chat picks up the right next item without you explaining. Whatever it's missing belongs in one of the files.

## Step 8. Write down the first lesson

Something will go wrong. When it does:

> Write this up under "Lessons for the fleet" in HANDOVER.md: what happened, the rule, and how to check a project for it.

**Check:** the lesson has a rule someone could follow and a check someone could run. "Be more careful" is neither. The project chat writes only in its own folder, so the fleet chat (next step) moves the lesson to `LESSONS.md` and gives it a number. Until you have a fleet chat, move it there yourself.

## Step 9. Add the second project, then the fleet chat

Add a second project only when the first one runs smoothly. Repeat steps 2 to 5 for it.

Open a chat in the fleet folder itself when you notice you're fixing the same thing twice. It does no project work. Ask it to collect the new lessons whenever the summary in step 10 says there are some. Once a month, ask it:

> Check every project against LESSONS.md, one lesson at a time. Give me a table: project, lesson, OK or gap, and what you looked at. Don't fix anything yet.

**Check:** every "OK" names the file it looked at.

## Step 10. Watch the jobs that run on their own

Only when you have jobs that run on a schedule. List each one in `my-fleet/jobs.json`:

```json
[
  {"name": "backup", "every_hours": 24, "grace_hours": 2}
]
```

Make each job record its own run as its last line:

```
python fleet.py beat ../my-fleet backup
```

Add `--failed` when it fails. Then run the summary once a day, from your computer's own scheduler or by hand:

```
python fleet.py summary ../my-fleet
```

It shows what's waiting for your yes, which jobs are late, failed or never ran, jobs that run but aren't on the list, and gaps in the setup. One message for everything.

**Check:** skip one run on purpose. The job must show as `LATE`. A watcher you haven't seen raise an alarm is untested.

## Keeping it healthy

| How often | What |
|---|---|
| Every piece of work | Handover updated, one line in `RECORDS.md` |
| Daily | Read the summary, answer the approval cards |
| Weekly | Handover, then `/clear` in each busy master chat |
| Monthly | The lessons check from step 9; test the guard again; restore one backup |

## When something doesn't work

| What you see | Likely cause |
|---|---|
| The chat doesn't know the rules | It was started in the wrong folder, or the fleet sits in a temporary folder |
| Nothing asks before a delete | The chat wasn't started in the project's folder, or `.claude` is missing there |
| Every action is blocked, with a message about Python | Python 3.11 or newer isn't on the path |
| On Windows, every action is blocked and `sh` isn't found | Git for Windows isn't installed |
| It stops for harmless things | The guard matches words, also inside longer commands. Say yes once, or narrow the list in `guard.py` and run the tests |
| Two chats changed the same file | Two writers on one set of files. Give one of them a separate copy |
