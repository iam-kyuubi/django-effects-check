# One trial with a fresh agent

A new agent, given a feature request on `healthchecks` ("accept `timeout` and `grace` as strings like 5m, and tidy the validation") and only the
instructions `init` writes. It was not told what the tool was built to find. It could not run the project on this machine; `check` ran on CI.

## What happened

- Its first version returned 500 for **every** create or update request with `timeout` or `grace`, plain numbers included. The check showed it,
  the agent fixed it, and the second run showed only intended changes. Two runs of `check`.
- **The project's own tests would have caught this too** (17 errors on the first version; all 1806 passed on the final one). So this trial does
  not show the tool finding something the tests miss.
- My reading of the final diff found no unannounced behaviour change, and neither did the report. So there was nothing left to flag, and the
  "not mentioned" path was not exercised.

## The worst fault it found in the tool

A probe whose endpoint went from 400 to 500 was listed as **same**. The object's random id was in the URL, so every line had a different name
in each run and all of them were discarded as noise, without a warning. The agent noticed only because it expected a difference.

## Fixed

- Ids and long tokens are removed from line names, so they read the same in every run.
- A probe whose lines were mostly discarded is now listed under `NOT CHECKED`.
- Each line shows what the request sent; errors and statuses of both versions come first; the report says when nothing was left unchecked.

`tests/e2e.py` now has a change behind a random id in a URL. It passes on Linux and Windows.

## Still open

- The output is long: a successful new request prints every field of the response.
- A shortened list does not say which inputs it left out.
- One trial, one project, one task, and the agent is the same model family as the builder.
