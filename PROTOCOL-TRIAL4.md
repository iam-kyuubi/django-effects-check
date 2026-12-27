# Trial 4: dependency upgrades (designed, not yet run)

**Question.** For a library upgrade, does running decide claims about its effect on a project differently from reading the libraries' own code?

This repeats trial 3 where it showed something, and removes its weakness: **both checkers get the old and the new library sources.**

## Cases

Upgrades that the project later reverted, fixed now so they are not picked by outcome:

| Case | Upgrade | Revert |
|---|---|---|
| pretix | django-countries 8.2 to 9.0 | `79c5160b57` |
| pretix | pyjwt 2.9 to 2.10 | `1efd952a19` |
| pretix | pypdf 3.9 to 4.2 | `aff6a6f022` |
| paperless-ngx | the small-changes group of #9921 | `0b079f57ed` |
| saleor | the dependency bump of #17852 | `505a8e79c8` |

`redis` 8 is left out: it is where trial 3 found its result. A case whose two environments cannot be installed on CI, or that moves no library
the project runs, is dropped and counted. Fewer than three cases left: report that and stop.

A revert often states no reason, so there is no "known break" to find. The measure is the claims.

## Steps per case

1. One reading agent gets the version change, the project and both library sources, and lists up to eight claims about what the upgrade changes
   for this project.
2. **Re-reading checker:** same material, runs nothing.
3. **Running checker:** same material, plus the tool with `--old-python`.
4. Verdicts as in trial 3. I check every disagreement that rests on execution, against the recorded output and the code.

## Bar, fixed now

Running is worth keeping for upgrades if my review agrees with it on at least **one claim in seven**, resting on execution, **in at least three
different cases**. The second condition is there because trial 3's whole result came from one case.

## Limits

- Three pretix cases out of five.
- One model writes and checks the claims. The reviewer built the tool.
- Sample projects only; no production services (no real database server, broker or mail server unless the runner provides one).
