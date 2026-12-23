# Version three on the unseen set

Runs: first 51452864870, second 51453560404, third 51454522544 (mealie only). Between the first and the second, linkding was
moved to Python 3.13 because its older lock file does not install on 3.15. The comparison engine was not touched.
Labels are one reader's judgement (the agent that also wrote the probes), made after the last run from the diff and the authors' tests.

| | First run | Last run | Pass mark |
|---|---|---|---|
| Caught, of 17 changes that alter behaviour | 11 (65%) | 16 (94%) | 70% |
| Findings not caused by the change, of 24 | 1 (mealie-0, the probe's own bad ids) | 0 | at most 2 |
| Not run or broken | 5 (linkding x4, mealie-2) | 0 | at most 3 |

- Not counted as caught: healthchecks-3. The probe shows that the setting was renamed, not what gunicorn does with it (gunicorn is not installed there).
- Quiet changes: healthchecks-0, 1, 2, linkding-3, wger-0, wger-3, mealie-3. Four stayed silent. Three raised a finding that is
  true but would not interest most reviewers: healthchecks-2 (an assert on a value that is not expected to be empty),
  wger-3 (only in the CI settings), mealie-3 (an internal option; proxies stay disabled). mealie-3 also ran both sides on one library version, while the change upgrades it.
- wger-0 dropped a duplicated `print`. Nothing here captures `print`, so it was missed. It is a harmless change and is labelled quiet.
- babybuddy-2 needs PostgreSQL to show by itself. The probe imitates the aborted transaction.

## What this does not show
The probes were written by an agent that saw the title and the diff, so they confirm changes the author meant to make. No change here
was known to break something unnoticed. Whether the tool tells a developer something the agent did not say is the next test.
The findings are not yet compared with the agent's summary, so every intended change is reported as well.

## Fixed after the runs
A probe whose calls all raise the same error on both versions is now reported as "nothing worked", not as "same". End-to-end helper files no longer count as changed code.
