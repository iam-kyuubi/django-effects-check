# Trial 3: running as a checker of claims — bar met, narrowly, on one case only

Rules fixed before the run: [PROTOCOL-TRIAL3.md](PROTOCOL-TRIAL3.md). 29 claims from trial 2's reading arm, ten fresh checkers.

## Result

| Case | Claims | Re-reading | Running | Decided by something run | Disagreements |
|---|---|---|---|---|---|
| django-helpdesk-5 | 4 | 4 true | 4 true | 4 | 0 |
| pretix-1 | 5 | 1 true, 4 undecided | 4 true, **1 false** | 4 | **4** |
| healthchecks-8 | 6 | 6 true | 6 true | 6 | 0 |
| paperless-ngx-16 | 6 | 6 true | 6 true | 5 | 0 |
| paperless-ngx-17 | 8 | 6 true, 2 partly | 7 true, 1 partly | **0** | 1, not resting on a run |
| **Total** | 29 | | | 19 | 4 that count |

The bar was 4 disagreements that rest on execution, with my review agreeing. I checked the four against the recorded output and agree. **Met, exactly.**

## What it does not show

- **All four are in one case, a dependency upgrade.** On the other 24 claims running changed nothing.
- The re-reader could not decide them because the upgraded library's source is not in the repository. It was not given that source. A re-reader
  with the source might decide them without running anything. One of the four only needed package metadata.
- Reading was mostly right: **one claim of 29 was false** (that the upgrade raised the retry count; the project's connections retry zero times).
- On paperless-ngx-17 the running checker never got a result: sample files missing on the runner, then a timeout, then a lost connection.

| Cost, five checkers | Re-reading | Running |
|---|---|---|
| Tokens | about 480,000 | about 600,000 |
| Time per case | about 4.5 minutes | about 22 minutes |

## Where this leaves the idea

Over trials 2 and 3, running did not find more than reading, and rarely overturned it. The one place it clearly added something is behaviour that
lives in an installed library, which the diff does not show.

So the next version to test is narrow: **"what does this dependency upgrade change for this project?"** It needs each side installed with its own
packages (the tool does not do that yet), and the comparison must give the reader the libraries' sources.
