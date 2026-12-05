# Draft issue (not opened): CanNotAppeal() on the UNDETERMINED outcome of the 47-seat re-execution round

**Network:** Bradbury, 5 Dec 2026 · **Severity guess:** low to medium (an appeal path that the specification allows is closed on chain, with no reason given).

## Observed

GenLayer txId 0x4200a7166c6df623fcfdab20ce29186551b86219b55bb724a37063615d7fb1de: after a successful validator appeal and a 47-seat re-execution that ended UNDETERMINED (DecisionMaterialized decisionId 2, status 6, appealDeadline 1796508916), `ConsensusData.estimateLatestAppealCharge` reverts with `CanNotAppeal()` (selector `0xb39cdfbe`) and genlayer-js `canAppeal` returned false by 22:05:41 UTC, about 9.5 minutes before the deadline (22:15:16 UTC).

## Expected (simulator)

`specification/state_machine/graph.py` `_GRAPH_DATA` has `LEADER_RECEIPT_UNDETERMINED → LEADER_APPEAL_SUCCESSFUL / LEADER_APPEAL_UNSUCCESSFUL`, so the specification allows a leader appeal here. A plausible reason for the refusal, not verified: the next round would need more validators than the active set (48 seen); the simulator's `consensus_graph.py` models "Appeal fails: no more validators → UNDETERMINED", which fits that reading. Repro: `node -e` with genlayer-js `canAppeal({ txId })` on Bradbury (any time before finalisation).
