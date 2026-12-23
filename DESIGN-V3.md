# Version three: probes instead of replayed tests

Rounds one and two replayed the project's existing tests. Of 27 changes whose title says fix, only 7 showed anything
related to the fix. For 17 of the 20 missed ones the authors added tests, so a difference could be reached. Our inputs did not reach it.

1. **Probe.** The coding agent reads the diff and writes a few short scenarios aimed at the changed lines. A probe
   only acts (send a request, call a function, run a command). It has no assertions.
2. **Reach.** The runner lists the changed lines no probe executed. The agent gets that list and writes more, three turns at most.
   What stays unreached is reported as not checked.
3. **Compare.** Each probe runs twice on each version, with time, randomness and file names fixed. Response, exception,
   return value, database rows, mail and outgoing requests are compared.
4. **Group.** One probe with a difference is one finding, however many tables or fields it touches.
5. **Claim.** Findings are split into those the agent's own summary mentions and those it does not. Only the second kind interrupts.

## How we work now
- `dev_set.json`: 17 missed changes and 8 that should be quiet. Tune on it as often as needed.
- Probes are written from the non-test diff only. The authors' tests are opened afterwards.
- Targets to leave development: at least 12 of 17 caught, at most 1 of 8 quiet changes raising a finding.
- Then one run on new changes nobody tuned on. If that falls short, its misses join the development set and we go again.
