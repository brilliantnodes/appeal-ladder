# Appeal Ladder: design note (fixed before the first counted transaction)

> First version committed 5 Dec 2026 21:18 UTC (6d644f5). Revised after the independent design
> review (`reviews/design-review.md`) and pushed publicly **before the first counted transaction**;
> that push is the pre-registration. Section 8 lists every change and every uncounted transaction.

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

## 3. Scenarios (Bradbury testnet, chain 4221), registered after the review

These are **induced** successful appeals (review M4): real Bradbury validators, real votes, and the
protocol's own success record, but the overturn comes from a public time rule committed in advance,
so the original committee was right by its own clock and our appellant took no risk. What this tests
is fee accounting on the successful paths, not whether appeals correct a faulty majority.

One contract instance per scenario (review M2). Fees: leader 100 / validator 200 time units,
rotations [0]. T = send time. Our appeals come from a **separate fresh appellant key** funded with
0.05 GEN from the test wallet (review H4), so the appellant's return is visible. The whole ladder
fits in one appeal window: the window is first decision + 1800 s and an appeal only extends it by its
own processing time (review C1). We never appeal with less than 5 minutes left, never when the
decision came less than 120 s before the flip, and only from the expected status; otherwise the
attempt is logged as "path not reached".

| ID | Call | Appeal(s) | Expected path |
|---|---|---|---|
| A1 | `gate(start=reject, flips=[T+8m])` | ours, leader appeal at ≥ T+10m from UNDETERMINED | NORMAL(5) undetermined → APPEAL_LEADER_SUCCESSFUL → NORMAL(11) accepted |
| A2 | `gate(start=accept, flips=[T+8m])` | ours, validator appeal at ≥ T+10m from ACCEPTED | NORMAL(5) accepted → APPEAL_VALIDATOR_SUCCESSFUL(7) → NORMAL(11) undetermined |
| A3 | `gate(start=accept, flips=[T+8m, T+18m])` | ours: validator appeal ≥ T+10m (ACCEPTED), leader appeal ≥ T+20m (UNDETERMINED) | 5 → jury 7 → 11 → (leader appeal, no jury on chain) → 23 |
| A4 | `slow(slow_until=T+12s, hold=150)` | **the third-party appellant** (section 9); ours only if none appears within 5 min | LEADER_TIMEOUT → APPEAL_LEADER_TIMEOUT_SUCCESSFUL → induced round of the same committee minus the timed-out leader (4) |
| A5 | `slow(slow_until=T+24h, hold=150)` | the third-party appellant, as many times as it chooses; none of ours | LEADER_TIMEOUT → chain of APPEAL_LEADER_TIMEOUT_UNSUCCESSFUL |

Only A4's first leader is slow (slow_until 12 s after sending, calibrated from smoke_T and smoke_T2),
so the replacement leader answers at once. Up to 3 attempts per path with a validator appeal (a jury
short of quorum voids it, Mutu-s F1); every attempt is reported in one table.

## 4. Predictions (simulator on idealised records; `tools/predict.py`, `data/predictions.json`)

| Path | Simulator labels | Rounds and pay (idealised) | Bonds → appellant return if successful |
|---|---|---|---|
| A1 | SKIP_ROUND, APPEAL_LEADER_SUCCESSFUL, NORMAL_ROUND | round 0 (5): nothing; new round (11): 300 / 200 | 2300 → 5750 |
| A2 | SKIP_ROUND, APPEAL_VALIDATOR_SUCCESSFUL, NORMAL_ROUND | round 0: nothing; jury of 7: 200 each; next 11: 300 / 200 | 1400 → 3500 |
| A3 | SKIP, APPEAL_VALIDATOR_SUCCESSFUL, SKIP, APPEAL_LEADER_SUCCESSFUL, NORMAL | committees 5, 7, 11, (none), 23; both appealed rounds unpaid | 1400 → 3500; 4700 → 11750 |
| A4 | SKIP_ROUND, APPEAL_LEADER_TIMEOUT_SUCCESSFUL, LEADER_TIMEOUT_150_PREVIOUS_NORMAL_ROUND | timed-out leader nothing; induced round of 4: new leader 150 + 200 = 350, others 200 (validators 950) | 1100 → 2750 |
| A5 | LEADER_TIMEOUT_50_PERCENT, APPEAL_LEADER_TIMEOUT_UNSUCCESSFUL, LEADER_TIMEOUT_50_PREVIOUS_APPEAL_BOND (one link) | first leader 50; next leader 50 + half the forfeited bond (550); sender the other half | 1100 per link, escalating |

Exception the simulator itself makes (review H3): on a successful validator appeal, original-round
voters who sided with the new majority are paid 200, booked to the appeal round.

Round-type hypothesis (review L5, from Mutu-s's data and our smoke txs), tested per round:
1 NORMAL, 2 SKIP, 3 SPLIT_PREVIOUS_APPEAL_BOND, 5 LT50, 6 LT50_PREVIOUS_APPEAL_BOND, 7 LT150,
8 APPEAL_VALIDATOR_SUCCESSFUL, 9 …_UNSUCCESSFUL, 10 APPEAL_LEADER_SUCCESSFUL, 11 …_UNSUCCESSFUL,
12 APPEAL_LEADER_TIMEOUT_SUCCESSFUL, 13 …_UNSUCCESSFUL.

The idealised record predicts only the *shape*. The counted comparison runs the simulator on the exact
vote record each transaction left on chain (encoding from Mutu-s), with appellants read from the chain.

## 5. What counts, and the headline (review M3)

- A scenario counts once its transaction is FINALIZED and its logs (all of them, with block
  timestamps) are stored.
- Headline: **K of L transactions exact**, plus these binary checks per path:
  1. round-level SKIP (per round, by the chain's round type and by `ValidatorFeeDistributed.round`);
  2. appellant return (`AppealBondResolved.returnAmount`, `AppealerRewardsCredited`) vs bond × 5 // 2;
  3. the 150% leader fee after a successful leader-timeout appeal;
  4. bond quotes (`getMinAppealBond`, deposited bond) vs the formula;
  5. chain round types vs simulator labels;
  6. jury pay.
- Per-address and per-(round, address) payouts are both reported, every committee member listed,
  zeros included. A per-round difference whose per-address totals agree is an attribution difference.
- Vote type 2 (FINISHED_WITH_ERROR) counts as agreement only if the leader's own vote is also 2.
- Every attempt is reported, including smoke tests, voids and paths not reached. No encoding is
  changed after seeing a result without saying so in REVIEWS.md.
- Budget guard: the scripts stop if more than 0.25 GEN has been spent; each appeal is capped at
  0.01 GEN. Test GEN only.

## 6. Claims we will not make

- Nothing about mainnet or Clarke parameters; this is Bradbury on one day.
- No claim that a payout is "correct", only that chain and simulator agree or differ.
- Execution-budget, receipt and storage fees are outside the simulator; we report them, we do not
  compare them. Burn and penalty events carry no transaction id and are not fetched.
- "Successful" means successful in the protocol's record; these appeals were induced (section 3).

## 7. Credit

Method, event decoding (`onchain/decode.cjs`, embedded ABI table) and the vote-record encoding are
reused from Mutu-s (0xHub)/genlayer-fee-sim-testnet (MIT, `tools/mutu/LICENSE`), with thanks; its
"Not covered" list (3 Dec 2026) defined our gap. The simulator is GenLayer Labs' (MIT, at 101c31e).

## 8. Changes after the first version, before the first counted transaction (5 Dec 2026, UTC)

1. **SDK header.** The Studio header (`py-genlayer:1jb45aa8…`) and `py-genlayer:latest` deploy on
   Bradbury but end FINISHED_WITH_ERROR; Mutu-s's header (`# v0.4.0`, `py-genlayer:kzybg95x…`) works.
   The contract moved to it: `import genlayer as gl`, `gl.contract.Contract`, `gl.vm.run_nondet`.
2. **Clock robustness (review M1).** A validator that cannot read the clock returns a clean
   disagreement; `slow` keeps holding through failed reads and takes the hold time as an argument.
3. **Scenarios** rewritten (section 3) for the appeal window (C1) and the third-party appellant (C2).
4. **Predictions** corrected (H2): A4 induced round = same committee minus the timed-out leader;
   A5 = half the bond to the next leader; bonds and appellant returns pre-registered; leader 100 for `slow`.
5. **Tooling** (H5, L3): all logs stored with block timestamps; per-(round, address) comparison;
   appellants from chain events; vote type 2 mapped against the leader's vote; appeal guards; budget
   guard 0.25 GEN; a separate appellant key.

Uncounted Bradbury transactions, all before registration (records in `data/bradbury/state.json`):

| What | Tx / contract | Result |
|---|---|---|
| deploy, Studio header | 0x0a7c…5ab7 / 0x6B44…B3ee | FINISHED_WITH_ERROR |
| deploy, `py-genlayer:latest` | 0x10fd…cb48 / 0xbF5C…1Ac6 | FINISHED_WITH_ERROR |
| deploy, same with 0.02 GEN execution budget | 0xaa2f…6039 / 0xD2F9…970a | FINISHED_WITH_ERROR |
| deploy, Mutu-s's `fee_probe.py` verbatim (pipeline check) | 0x1b26…9f30 / 0xe9e5…672b | FINISHED_WITH_RETURN |
| deploy, AppealLadder with the v0.4.0 header | 0x4551…a923 / 0x90Eb…d2e6 | FINISHED_WITH_RETURN |
| smoke_S0 `gate(start=accept)` | 0x4007…0821 | ACCEPTED, 5 of 5 agree: the clock works on Bradbury |
| smoke_T `slow` (old 75 s hold), leader 30 | 0x5244…b9e5 | LEADER_TIMEOUT; **four appeals by 0xD20EA26E…** (section 9) |
| smoke_U `gate(start=reject)` | 0x4761…8967 | UNDETERMINED; **not** appealed by anyone in 5+ minutes |
| deploy, revised contract (smoke2) | 0xf764…15a1 / 0x97B1…cdb2 | FINISHED_WITH_RETURN |
| deploys of the scenario contracts A1–A5 (revised code, sha256 in state.json) | see `contracts` in state.json | FINISHED_WITH_RETURN |
| smoke_T2 `slow(slow_until=+12 s, hold 150)`, leader 100 | 0x6581…ee75 | timeout +77 s, appealed by 0xD20EA26E… 3 s later (bond 1100), induced round of 4 ACCEPTED; round types 2, 12, 7 |
| fund appellant key 0x4675…78D4 with 0.05 GEN | 0x0212…028e | success |

smoke_T and smoke_T2 will be reported as **observed, unplanned** paths (recorded before registration)
and compared with the simulator like the counted ones, clearly labelled.

## 9. The third-party appellant

`0xD20EA26E2A59e9b3be5d91AF7668DcaefE68De7d` (an EOA holding about 1,000,000 GEN, nonce 69 on 5 Dec)
appealed both of our leader-timeout transactions within 3–8 seconds of the timeout, depositing fees
and the exact minimum bond, and chained four appeals on smoke_T (bonds 1030, 2230, 4630, 9430). It did
not appeal an UNDETERMINED transaction (smoke_U) or an ACCEPTED one (smoke_S0). We report it as a
finding; we do not know who runs it.

## 10. Corrections after registration (final audit, 5 Dec 2026 ~22:50 UTC)

The text above is kept as registered. Two statements in it turned out wrong or incomplete; the README and
results page carry the corrected versions, and REVIEWS.md §2 records each change:
- §6 "Burn and penalty events carry no transaction id and are not fetched": two penalty events,
  `ValidatorPenaltyRecorded` and `LeaderCorrectionCharged`, do carry the txId and were in our stored logs;
  they are now compared with the simulator. Txid-less burn events were searched separately (`tools/burns.cjs`).
- §8 timing: the first counted transaction is A1 at 21:44:17 UTC (block 832039); 21:44:14 was the schedule's T.
  The registration push is GitHub's push event at 21:44:03 UTC.
