# AI Agent Fleet

[![tests](https://github.com/ginogeorge/ai-agent-fleet/actions/workflows/tests.yml/badge.svg)](https://github.com/ginogeorge/ai-agent-fleet/actions/workflows/tests.yml) ![license](https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-blue) ![commercial license](https://img.shields.io/badge/commercial%20license-available-green)

A starter kit for running several AI agent chats like a well-run operation: one master chat per project, written briefs, a separate checker, a short list of what needs a person's yes, handover notes, and lessons that become rules for every project. It's plain text files, three small helper agents, one safety hook for Claude Code and one Python script with no dependencies.

The write-up that goes with it, with what broke and what's still weak: **[ginojohn.com/ai-agent-fleet](https://ginojohn.com/ai-agent-fleet)**.

> For general information only. The sample projects are made up. See [Use at your own risk](#use-at-your-own-risk).

```mermaid
flowchart TD
    P[A person<br/>direction and the big decisions] <--> F[Fleet chat<br/>shared rules, lessons, job health]
    F <--> A[Master: bike shop]
    F <--> B[Master: bakery]
    P <-.-> A
    P <-.-> B
    A <--> A1[scout, builder, checker]
    B <--> B1[scout, builder, checker]
```

## See it in two seconds

```bash
python examples/demo.py
```

Offline, no keys. It builds a made-up fleet in a temporary folder and shows the setup check, the guard's answer to five actions, and the daily summary catching a late job and a job nobody listed.

## Set up your own

```bash
python fleet.py init ../my-fleet
python fleet.py add-project ../my-fleet bike-shop --title "Bike shop" --purpose "The website of a bike-repair shop."
python fleet.py check ../my-fleet
```

Then follow **[the step-by-step guide](docs/step-by-step.md)**: ten steps, most with words to paste, and each with a check that tells you it works. You can stop after step 6 and already have most of the benefit.

You need [Claude Code](https://code.claude.com/docs), Python 3.11 or newer and, on Windows, Git for Windows. The files and habits work with other AI tools too; the guard and the helper agents are written for Claude Code.

## What's in the box

| Path | What it is |
|---|---|
| [`template/fleet/`](template/fleet/) | The shared page of rules, the numbered lessons, the job list, the fleet's own handover and approvals |
| [`template/project/`](template/project/) | One project's rules, handover, approvals, records and the [brief template](template/project/briefs/TEMPLATE.md) |
| [`template/claude/agents/`](template/claude/agents/) | `scout` (reads only), `builder` (one job from one brief), `checker` (judges work it didn't do) |
| [`template/claude/hooks/guard.py`](template/claude/hooks/guard.py) | Asks you before a delete or a push, and before a connected tool sends, publishes or pays. Notes in [docs/guard.md](docs/guard.md) |
| [`fleet.py`](fleet.py) | Sets up folders, checks the setup, watches scheduled jobs, writes one daily summary. Never overwrites or deletes |
| [`examples/bike-shop/`](examples/bike-shop/) | A filled-in sample: rules page, brief, handover, approvals, records |
| [`docs/step-by-step.md`](docs/step-by-step.md) | The guide |

## The ideas behind it

- **One owner per project.** A question about the bakery goes to the bakery's master.
- **A brief before work.** If "done means" can't be checked, the brief isn't ready.
- **The checker isn't the builder.** It gets the brief and the result, not the builder's reasoning.
- **Few approvals, real ones.** Six kinds of action need a yes. The rest is done, checked and logged.
- **A yes can't be passed along.** A note that says "approved" isn't an approval.
- **The handover holds only what's open.** With it up to date, a chat can be cleared without losing the thread.
- **A lesson has a rule and a check.** Otherwise it's only a regret.
- **Test the watcher.** The job check also reports jobs nobody listed.

## Status

A starter template, not a product. The guard and one complete job (brief, builder, checker, records) were tried with real Claude Code chats on Windows; the automated tests run on Linux, Windows and macOS. Approval cards and handovers are plain text: they work because people and agents keep them up, and `fleet.py check` points out the gaps it can see.

## Use at your own risk

- Sample code for learning and as a starting point, with no warranty of any kind; see [LICENSE](LICENSE).
- Agents that can change files and systems can also damage them. Start with test data and keep your own backups.
- Not professional advice. These are my own views, not those of any employer or client.

## About

More write-ups and contact: [ginojohn.com](https://ginojohn.com) · [Get in touch](https://ginojohn.com/contact)

## License

Source-available, dual licensed:

- **Free** for personal use, study, research, hobby projects and noncommercial organizations, under the [PolyForm Noncommercial License 1.0.0](LICENSE).
- **Commercial use** (inside a business, as a paid or hosted service, in client work, or resold) needs a commercial license from me. See [COMMERCIAL-LICENSE.md](COMMERCIAL-LICENSE.md) or [get in touch](https://ginojohn.com/contact).
