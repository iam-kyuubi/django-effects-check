# Version three, unseen changes

Written before any of these changes was selected or read. The engine is frozen at the commit that adds this file.

**Selection.** Same rule as before (newest non-merge commits whose non-test application code changed after ignoring
comments and docstrings). Per app, the four commits that come right before the oldest one we already used:
healthchecks, babybuddy, django-helpdesk, linkding, wger, mealie. 24 changes. None is swapped out for being hard.

**Probes.** Written by the agent from the title and the non-test diff. The authors' tests are not opened until the first score
is recorded. After a run the agent may use only: broken probes, changed lines not reached, and "no difference". Three runs at most.
The first run is scored too and reported next to the last.

**Truth.** After the last run, each change is labelled by reading the diff and the authors' tests: `changes behaviour`
(something a user, caller or operator can observe) or `quiet`. Whether we found a difference plays no part in the label.

**Score.**
- Caught: of the changes that alter behaviour, those with a finding that shows that alteration. Pass: 70% or more.
- False findings: findings not caused by the change (noise, clock, shared files). Pass: on no more than 2 of 24 changes.
- Not run: the runner could not set the app up or the probes stayed broken. Counted as not caught. Pass: 3 or fewer.

If it falls short, the misses join the development set and the design changes again.
