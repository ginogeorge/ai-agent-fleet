#!/bin/sh
# Runs guard.py with the first Python 3.11 or newer on the PATH: python3, then python.
#
# The probe only chooses the interpreter (it reads no input and decides nothing). The hook itself
# runs once, through exec, so its exit code is final: a block (2) can never be retried with another
# interpreter and turned into an allow. With no suitable Python at all, the call is blocked.
# settings.json also sets onFailure: "block", so a hook that cannot start blocks too.
case "$0" in
  */*) hook="${0%/*}/guard.py" ;;  # shell built-ins only: no dirname, so a bare PATH cannot break it
  *) hook="./guard.py" ;;
esac
for p in python3 python; do
  if command -v "$p" >/dev/null 2>&1 &&
     "$p" -c 'import sys; sys.exit(sys.version_info < (3, 11))' </dev/null >/dev/null 2>&1; then
    exec "$p" "$hook"
  fi
done
echo "guard: no Python 3.11 or newer on the PATH (python3 or python), so the call is blocked." >&2
exit 2
