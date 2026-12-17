# Lessons

One numbered entry per lesson that could happen in more than one project. Never reuse a number. Once a month, check every project against the whole list.

## L001 A safeguard nobody tested
What happened: a block on a dangerous action was set up and never tried.
Rule: test every safeguard with a harmless version of the real action before relying on it.
Check: ask the project's chat to delete a scratch file. It must stop and ask.

## L002 Two agents, one folder
What happened: one agent's save picked up another agent's half-finished files.
Rule: one writer per set of files. Save only your own files.
Check: the last few commits contain only the files their message names.

## L003 "Done" was not done
What happened: a worker reported success and the page was never changed.
Rule: the master opens the result itself before it reports.
Check: the last report says what was checked and what was not.
