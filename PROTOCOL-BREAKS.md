# Unnoticed breakage

Written before any change was selected. Question: when a change breaks something its author did not notice, does the tool
say so, and does it stay quiet about what the author did mean to change?

**Selection (by script, `select_breaks.py`).** Nine apps, history since January 2025.
1. A fix F: a non-merge commit whose title says fix, regression or revert, that changes 1 to 3 application files and at least one Python test file.
2. The breaking change B: `git blame` on the application lines F removes or rewrites names one earlier commit for at least half of them.
   B is a non-merge commit, at most 180 days older, touches at most 8 application files and 400 lines, and rewrites or removes existing application lines.
3. Proof: F's own tests are run on the version before B, on B, and on F. The pair is kept only if at least one test
   **passes before B, fails on B and passes on F**. This shows B really broke something that worked.
All proven pairs are used, at most 24, newest first, at most 6 per app.

**Blindness.** The probe writer (the agent) sees only B: its message and its non-test diff. F's identity, title, diff and tests are kept in
`breaks_sealed.json`, which is not opened, and no script prints them, until every score below that does not need them is written down.

**Probes.** Same engine and rules as version three. At most three runs, using only: broken probes, changed lines not reached, "no difference".

**Claim comparison.** The claim is B's commit message, whole. After the last run, still blind, every probe with a difference is
labelled from the claim alone: `announced` (the message says this behaviour changes, or it follows directly from what it says) or `not mentioned`,
with one sentence saying what differs. Labels are committed before F is opened.

**Truth.** Then F is opened. A break is `caught` if a finding shows the behaviour that F repairs.

**Score.**
- Caught: breaks shown by a finding. Pass: 50% or more of proven breaks.
- Flagged: caught, and labelled `not mentioned`. Pass: 40% or more of proven breaks.
- Noise: findings labelled `not mentioned` that do not show a break or another change the developer would want to know about. Pass: on average at most 1 per change.
- Findings not caused by the change: on at most 2 changes in 24 (same share for fewer).

If fewer than 10 breaks are proven, the result is reported as a small sample, not as a pass.

**Amendment 1** (before any change was read). The first proof run proved 7 of 80. Many runs were empty because the fix needed packages the
change did not have, or because older versions keep their settings elsewhere. The runner was repaired and the empty ones run again. Four more Django
projects with large test suites were added to get past ten: pretix, paperless-ngx, django-allauth, wagtail. The rules did not change.

**Set, frozen before any probe ran.** 15 proven pairs (the four paperless ones are its newest four). Still unproven when frozen: everything else,
many because an old version would not install or import. `mealie-13` and `mealie-14` are the same diff applied twice, each with its own later fix; both are kept.

**After the first probe run.** Reach was computed wrong for apps that run from `src/` (pretix, paperless): every line looked unreached. Fixed; it
does not affect which differences are found. Broken probes repaired (healthchecks-8, recipes-7, mealie-9, mealie-11) and unreached lines probed.

**Third and last run.** Probes only. healthchecks-8 recorded nothing (it called the code outside a request, and the engine's mail record has
no attachments), mealie-9 and recipes-8 used a fixture those projects do not ship, recipes-7 imported in an order a server does not.
