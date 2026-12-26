# Harder trial: the tool did not beat reading

Plan and bar: [PROTOCOL-TRIAL2.md](PROTOCOL-TRIAL2.md). Ten fresh agents, five breaks the projects' own tests miss, one blind judge.
Findings, the arm of each, and the marks are in [trial2/](trial2).

## Result

| Case | Reading | Tool | Break |
|---|---|---|---|
| django-helpdesk-5 | found | found | URLs fail to import when the knowledge base is off |
| healthchecks-8 | no | no | mail server errors not recorded on the notification |
| paperless-ngx-16 | found | found | templates print a dict where they printed a name |
| paperless-ngx-17 | no | no | restore callback attached to the task group the wrong way |
| pretix-1 | no | no | dependency upgrade, reverted without a stated reason |
| **Total** | **2 of 5** | **2 of 5** | |

The bar was two cases more than reading and at least three of five. **Not met.**

I agree with the judge's marks. Counting every borderline mark as a find gives 5 and 5, so the reading of the result does not change.

| Cost, five agents | Reading | Tool |
|---|---|---|
| Tokens | about 514,000 | about 607,000 |
| Time per case | about 1.5 minutes | about 11 minutes |

## What the tool arm reports it added

Not counted by the bar, and not checked by me:

- healthchecks: reproduced the crash on non-ASCII mail that both arms suspected from the code.
- paperless-ngx-16: a template fallback that now silently takes the default.
- pretix: measured the new timeout and connection cap. `check` itself showed no difference, because both sides had the same installed packages.

## Why, as far as I can tell (inference)

- Where the break can be seen in the diff, a careful reading already finds it.
- The three nobody named depend on conditions no probe set up: a mail server that fails, a real task queue, an old server behind a new client.
  The tool compares normal runs.
- Both versions run with one set of packages, so an upgrade cannot show as a difference.

## Next attempt

1. **Test the tool as a checker of claims, not a finder.** This trial produced about 60 findings. Run each reading-arm claim and count how many are
   false. If reading is often wrong and running shows it, that is the value; if not, it is not.
2. Probes that make things fail: mail, cache and queue errors.
3. An option to install each version's own packages.

## Limits

- Five cases. One judge, the same model family as the agents and the builder.
- Old public commits; the model may remember them.
- Cleaning the findings of words that would reveal the arm damaged two sentences. Neither was close to a break.
- One change from the plan, made before any agent ran: the filter admitted a project that is not Django, and it was dropped.
