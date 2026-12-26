# Unnoticed breakage: results

Rules: [PROTOCOL-BREAKS.md](PROTOCOL-BREAKS.md), written before the runs. Fifteen changes that broke something and were fixed later. Each break is
proven by the fix's own tests (pass before the change, fail on it, pass on the fix). Probes were written from the breaking change and its
message alone; the labels were committed before the fixes were opened.

## Score (third and last probe round)

| Measure | Result | Bar |
|---|---|---|
| Break shown | 10 of 15 (67%) | 50% |
| Break shown and not mentioned by the commit message | 8 of 15 (53%) | 40% |
| Changes with a false finding | 1 of 15 | at most 2 of 24 (same share) |
| Not-mentioned findings that are no use, per change | about 0.1 (own judgement) | at most 1 |

`mealie-13` and `mealie-14` are the same breaking diff with two fixes. Counted once: 9 of 14 shown, 8 of 14 flagged.

**First round:** 8 of 15 shown, 6 flagged by the same labels (worked out afterwards from the first round's output). The rest came from repairing
broken probes and probing unreached lines.

## Per change

| Change | The break | Shown |
|---|---|---|
| healthchecks-8 | non-ASCII or long 8-bit mail bodies fail after attaching the ping | yes, flagged |
| lnbits-9 | login without `user_id` refused | yes, flagged |
| paperless-ngx-16 | storage path templates print dictionaries instead of names | yes, flagged |
| paperless-ngx-21 | workflow email during consumption no longer sent | yes, flagged |
| paperless-ngx-24 | ordinary SVG logos refused | yes, flagged |
| recipes-0 | adding a recipe to the shopping list: 500 | yes, flagged |
| recipes-7 | editing a space without a name: 500 | yes, flagged |
| recipes-8 | updating a sync: 500 | yes, flagged |
| mealie-13, mealie-14 | new seed data, later reverted | yes, announced |
| django-helpdesk-5 | import fails when the knowledge base is disabled | no: settings were never varied |
| mealie-9 | missing `await` on the AI import path | no: the two probes for it never ran (async tests unsupported there) |
| mealie-11 | the same sub-recipe twice reported as recursion | no: no probe built that shape |
| paperless-ngx-17 | the error callback attached to a Celery chord the wrong way | no: Celery is mocked, the changed call shows but not that it fails |
| pretix-1 | redis upgrade, reverted | no. The proving test uses a fake redis without the new call, so the break may only exist in the test (inference) |

## What went wrong in the tool

- A finding showed the first 40 lines a side. On `recipes-8` this cut off the 500 itself; I labelled that finding from the visible lines and
  described it wrongly.
- The checkout path was not masked. On `recipes-8` an error quoting `/tmp/gate/old/...` differed from `.../new/...` for that reason only. That
  is the false finding.
- Big data changes (`mealie-13`) gave hundreds of alike lines.
- Many first-round probes did not run at all (missing fixtures, import order, mail settings). An agent in a real loop would see that and retry;
  here there were three rounds at most.

## Fixed afterwards

The first three: errors and statuses come first, the checkout path is masked, and a run of alike lines is shown three times and then counted.
The same probes were run again on GitHub. The score above is from before the fixes and was not recomputed as a new attempt: the same probes
gave findings in the same places, except one more on `paperless-ngx-17`, which led to the next item. On `recipes-8` the 500 is now the first
thing listed, and the lines that differed only by path are gone.

**The same probe could miss a difference in one run and show it in the next.** Cause: a temporary file name with an `_` in it changed how many
pieces a line split into, and the masking then hid the whole line, a renamed field included. Fixed: temporary names and password salts are
replaced by name, and masking hides only the parts that differ. Recovering those lines also showed whitespace-only differences in mail HTML,
which are now ignored. On the recorded results of the reruns, the same probes now give findings in the same places (checked on three runs).
Randomness of a shape not seen yet could still hide or invent a line.

## Limits

- The probe writer saw the breaking diff, so this is not the same as finding a bug from nothing.
- Claude wrote the probes, labelled the findings and judged "shown". No second judge.
- One label (`test_svg_style`) called a legitimate refusal "announced"; the change is flagged through another finding either way.
- Old and new code ran in the same environment.
- 15 of 144 candidates could be proven, many of the others because old versions would not install. The set is small and not random.
- "Not mentioned" means not in the commit message; an agent's own summary may say more.
