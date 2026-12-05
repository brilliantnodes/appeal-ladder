# Draft issue (not opened): CanNotAppeal() on the UNDETERMINED outcome of the 47-seat re-execution round

**Network:** Bradbury, 5 Dec 2026 · **Severity guess:** low to medium (an appeal path that the specification allows is closed on chain, with no reason given).

## Observed

GenLayer txId 0x4200a7166c6df623fcfdab20ce29186551b86219b55bb724a37063615d7fb1de: after a successful validator appeal and a 47-seat re-execution that ended UNDETERMINED (DecisionMaterialized decisionId 2, status 6, appealDeadline 1796508916), `ConsensusData.estimateLatestAppealCharge` reverts with `CanNotAppeal()` (selector `0xb39cdfbe`) and genlayer-js `canAppeal` returns false at 22:04 UTC, about 10 minutes before the deadline.

## Expected (simulator)

`TRANSITIONS_GRAPH` allows a leader appeal from an UNDETERMINED normal round; the simulator would price it with the next normal round size. A plausible reason for the refusal, not verified: the next round would need more validators than the active set (48 seen).
