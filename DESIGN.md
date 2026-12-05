# Appeal Ladder: design note (fixed before the first counted transaction)

Brilliant Nodes, 5–6 December 2026. GenLayer portal type: Validator → Gas Fees Simulator Tests.

## 1. Question

GenLayer's fee distribution simulator (genlayerlabs/genlayer-fee-distribution-simulator, commit
`101c31e`) is the reference specification of how time-unit fees, appeal bonds and rewards are
split. The best on-chain check so far (Mutu-s/genlayer-fee-sim-testnet, 3 Dec 2026) matched it
exactly on Bradbury for normal rounds, unsuccessful appeals, a voided appeal and a leader timeout,
and listed what it could not reach: **successful appeals** (its contract could never change its
own outcome), larger committees, and chained paths.

Appeal Ladder asks: **when an appeal on Bradbury actually overturns a decision, do the deployed
contracts pay what the simulator says, address by address?**

## 2. How an appeal is made to succeed (the clock switch)

`contracts/appeal_ladder.py` method `gate(label, flips, start)`:

- the leader returns `label|ts`;
- each validator reads the current UTC time from Cloudflare's public `/cdn-cgi/trace` (field `ts`,
  with `1.1.1.1` as a second host) and accepts only if the label matches and the **mode at its own
  clock** is `accept`;
- the mode starts as `start` and toggles at each unix time in `flips`.

The flip times are in the transaction's own calldata, so anyone can see on chain why each vote went
as it did. There is no server of ours and nothing to cache (a GitHub-hosted switch would be cached
for 5–10 minutes). Every appeal is sent at least 120 seconds after the flip it relies on, and
every decision is expected well before its flip; votes within 60 s of a flip are flagged.

`slow(label, slow_until)`: while the leader's clock is before `slow_until` it keeps re-reading the
clock for 75 s, overrunning a 30 s propose deadline (on Bradbury the leader allocation in time
units is also the propose deadline in seconds, Mutu-s F2). After `slow_until` it returns at once.

Dry run on GenLayer Studio, 5 Dec (Studio has no fee contracts; this tested only the switch):
`gate(…, start=reject)` + leader appeal after the flip → UNDETERMINED then ACCEPTED (MAJORITY_AGREE);
`gate(…, start=accept)` + validator appeal after the flip → ACCEPTED then UNDETERMINED. Records in
`data/studio/`.

## 3. Scenarios (Bradbury testnet, chain 4221), in order of reliability

Fees for every write: leader 100 / validator 200 time units, rotations [0] (leader 30 for `slow`).
Each appeal is unfunded at submission and paid with genlayer-js `getAppealCharge` (bond + funding).

| ID | Call | Appeal(s) | Path the simulator should label |
|---|---|---|---|
| A1 | `gate(start=reject, flips=[T+15m])` | leader appeal after the flip | NORMAL(5) undetermined → APPEAL_LEADER_SUCCESSFUL → NORMAL(11) accepted |
| A2 | `gate(start=accept, flips=[T+15m])` | validator appeal after the flip | NORMAL(5) accepted → APPEAL_VALIDATOR_SUCCESSFUL(7) → NORMAL(11) undetermined |
| A3 | `gate(start=accept, flips=[T+15m, T+40m])` | validator appeal after flip 1, leader appeal after flip 2 | the ladder: 5 → 7 → 11 → leader appeal → 23 |
| A4 | `slow(slow_until=T+15m)`, leader 30 | leader-timeout appeal after slow_until | LEADER_TIMEOUT → APPEAL_LEADER_TIMEOUT_SUCCESSFUL → NORMAL accepted |
| A5 | `slow(slow_until=T+24h)`, leader 30 | leader-timeout appeal | LEADER_TIMEOUT → APPEAL_LEADER_TIMEOUT_UNSUCCESSFUL → LEADER_TIMEOUT |

Repeats: each of A1, A2, A4 a second time if time allows (A1b, A2b, A4b). A voided appeal (jury
short of quorum, Mutu-s F1) is recorded as such and the scenario is repeated once. Dropped:
a repeat of Mutu-s's voided-appeal and unsuccessful-appeal cases (already on chain).

## 4. Predictions (from the simulator on idealised records; `tools/predict.py`, `data/predictions.json`)

Computed before any counted transaction:

| Path | Simulator labels | Prediction we will test |
|---|---|---|
| A1 | SKIP_ROUND, APPEAL_LEADER_SUCCESSFUL, NORMAL_ROUND | the 5 validators of the appealed round are paid **nothing** (skip); the new round of 11 is paid 300 (leader) / 200 |
| A2 | SKIP_ROUND, APPEAL_VALIDATOR_SUCCESSFUL, NORMAL_ROUND | original 5 paid nothing; each of the 7 jurors 200; the next 11 paid normally |
| A3 | SKIP, APPEAL_VALIDATOR_SUCCESSFUL, SKIP, APPEAL_LEADER_SUCCESSFUL, NORMAL | committees 5, 7, 11, 23; both appealed rounds unpaid |
| A4 | SKIP_ROUND, APPEAL_LEADER_TIMEOUT_SUCCESSFUL, LEADER_TIMEOUT_150_PREVIOUS_NORMAL_ROUND | timed-out leader unpaid; the new leader gets 150% of the leader timeout (45 of 30) plus 200 |
| A5 | LEADER_TIMEOUT_50_PERCENT, APPEAL_LEADER_TIMEOUT_UNSUCCESSFUL, LEADER_TIMEOUT_50_PREVIOUS_APPEAL_BOND | first leader 15; second leader 15 + the forfeited bond |

The idealised record is only the prediction of *shape*. The counted comparison runs the simulator
on the **exact vote record each transaction left on chain** (committees from
`TransactionReceiptProposed` / `AppealStarted`, votes from `VoteRevealed`, leaders from
`TransactionActivated` / `TransactionLeaderRotated`, timeouts from `TransactionLeaderTimeout`),
then compares each address's `earned` with the sum of its `ValidatorFeeDistributed` events, as
Mutu-s did. Bond quotes (`getAppealCharge`, `getMinAppealBond`) are compared with
`compute_appeal_bond`.

## 5. What counts, and what we will report

- A scenario counts once its transaction is FINALIZED and its events are decoded.
- The headline is **N of M per-address payouts equal** and **K of L transactions exact**, per path.
  Any mismatch is reported with the address, both values and our best explanation; we do not tune
  the encoding after seeing a mismatch without saying so (any encoding change is listed in
  REVIEWS.md with its reason and both results).
- A path the chain did not take (for example a void, or a vote near a flip) is reported as what it
  was, not dropped.
- Budget guard: the scripts stop if more than 5 GEN has been spent. Test GEN only; a fresh key used
  for nothing else.

## 6. Claims we will not make

- Nothing about mainnet or Clarke parameters; this is Bradbury on one day.
- No claim that a payout is "correct", only that chain and simulator agree or differ.
- Execution-budget, receipt and storage fees are outside the simulator; we report them, we do not
  compare them.

## 7. Credit

Method, event decoding (`onchain/decode.cjs`, embedded ABI table) and the vote-record encoding are
reused from Mutu-s/genlayer-fee-sim-testnet (MIT), with thanks. The simulator is GenLayer Labs'.
