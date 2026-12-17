# The guard

`.claude/hooks/guard.py` looks at each action before Claude Code runs it.

| It sees | What happens |
|---|---|
| a delete, in the terminal or through a connected tool | Claude Code asks you |
| throwing away saved work, or pushing it out | Claude Code asks you |
| sending, publishing, paying or refunding through a connected tool, and the common terminal commands for mail and publishing | Claude Code asks you |
| a file that holds secrets (`.env`, key files) | refused |
| anything else | your normal permission settings decide |

Two settings next to it matter as much. `deny` rules stop Claude Code's file tools from editing the `.claude` folder (a terminal command still could, which is why `fleet.py check` reports a changed guard), and `onFailure: "block"` (Claude Code 2.1.295 or newer) means a guard that can't start blocks the action instead of letting it through. A call the guard can't read is blocked too.

## What it is and isn't

It's a net for accidents. It knows common words and commands, so it will stop for some harmless things, and it can't recognise every harmful one. It isn't a security boundary. Three things do more for you than a longer word list:

1. **Backups you've restored at least once.**
2. **Accounts with less power.** An agent that only reads your mailbox shouldn't have an account that can send. A button that doesn't exist can't be pressed.
3. **A protected main branch** on your Git host, so nothing is final until a person merges it.

## Where it applies

Claude Code reads these settings from the folder a chat starts in. That's why `add-project` puts a copy in every project, and why `fleet.py check` reports a copy that differs from the template.

In a run with nobody there to answer (`claude -p`), an action that needs a yes isn't done.

## Changing it

Change the copy in `template/`, add a test to `tests/test_guard.py`, run the tests, then replace the copies yourself. The agents' file tools can't, on purpose. Then test it for real with a scratch file, as in [step 5](step-by-step.md).
