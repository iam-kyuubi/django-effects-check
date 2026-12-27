# django-effects-check

**What did this change alter in behaviour, and which of it did nobody mention?**

A coding agent writes *probes* (tests that do things and assert nothing). The tool runs each one on the old code and on the new code and
compares responses, errors, database rows, emails and calls to mocks. The agent marks every difference as announced or not; you read the ones
it did not announce, and what was never checked.

Early version, under development. Not affiliated with any project mentioned here.

## Use

Needs Django with Python 3.12 or newer, and in the project's environment:

```
pip install pytest pytest-django time-machine
git clone https://github.com/iam-kyuubi/django-effects-check
```

In your project (the folder with `manage.py`):

```
python path/to/django-effects-check/effects.py init
```

That writes instructions for the agent in `.claude/skills/effects/`. Make a change, then ask the agent to check what it altered. It writes the
probes and runs:

```
python path/to/django-effects-check/effects.py check     # old = HEAD, new = your working tree
python path/to/django-effects-check/effects.py report    # exit code 1 if something was not mentioned
```

Your working tree, index and branches are not changed. Both versions are checked out in a temporary folder; `.env` and `local_settings.py`
are copied over. **Probes run your project's code**, against the test database of your settings: mock what reaches outside.

To check a **dependency upgrade**, make a second environment with the old packages and run `check` with the new one:

```
/path/to/new-env/bin/python effects.py check --old-python /path/to/old-env/bin/python
```

## What it does not do

- It sees only what the probes exercise. No difference is not proof of no change.
- "Not mentioned" is the agent's own judgement of its own summary.
- Async tests, settings variations and real queues are not covered.
- Both versions run with the same installed packages unless you give `--old-python`.

## Tested so far

- [RESULTS-V3.md](RESULTS-V3.md): 16 of 17 behaviour changes caught on 24 unseen commits.
- [RESULTS-BREAKS.md](RESULTS-BREAKS.md): 10 of 15 later-fixed breakages shown, 8 of them not mentioned by the commit message.
- `tests/e2e.py` runs the whole loop on a small project, on Linux and Windows.

The `PROTOCOL*.md` files and the JSON sets at the root are the records of those experiments.
