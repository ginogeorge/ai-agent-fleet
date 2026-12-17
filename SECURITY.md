# Security

This repository is a template. It contains no credentials, hosts, account numbers or real data. The bike shop and the bakery are made up.

- The guard is a net against accidents, not a security boundary. Read [docs/guard.md](docs/guard.md) before you rely on it.
- Keep secrets in a password manager or your system's secret store. The fleet's files say where a secret is kept, never what it is.
- Your own fleet folder holds private notes. Keep it out of public repositories.
- `fleet.py` never deletes or overwrites a file, makes no network calls and needs no packages.
- CI runs the tests, a privacy scan and gitleaks over the full history.
- Found something sensitive here? Open an issue without quoting the value, or use [ginojohn.com/contact](https://ginojohn.com/contact).
