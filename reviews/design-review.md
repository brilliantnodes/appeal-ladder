# Appeal Ladder: independent design review

Reviewed 6 Dec 2026, Dubai time. The review covered `DESIGN.md` at commits 6d644f5 and 07d3f3c, `contracts/appeal_ladder.py`, `tools/*.cjs`, `tools/predict.py`, `tools/compare.py`, `data/predictions.json`, `data/studio/`, `data/bradbury/` (the deploys plus `smoke_S0` and `smoke_T`), `vendor/mutu` (Mutu-s, MIT, © 0xHub) and `vendor/sim` (at 101c31e). It also took in the 5 Dec plan and its review.

What I did, beyond reading:
- **Simulator probes.** I re-ran `tools/predict.py`. It rewrote `data/predictions.json` byte-for-byte identical, so nothing changed. I also ran the simulator on realistic committee records (scripts in `/tmp/al_probe*.py`, not in the repo).
- **Read-only Bradbury RPC calls.** I used `eth_getBlockByNumber` and `eth_getLogs` to get block timestamps for Mutu-s's S2, S3, S4 and S7 and for our smoke transactions.
- **Nothing else.** I sent no transactions and edited no other file.

## Verdict

**Proceed, but only after the CRITICAL and HIGH fixes below.** No counted transaction has been sent yet, so every fix can still go in before registration.

The basic mechanism works on Bradbury. `smoke_S0` (`gate`, no flips) ended ACCEPTED with 5 of 5 voteType 1. But two facts on chain break parts of the plan as written:
1. **The appeal window is not reset after an appeal** (C1).
2. **A third-party bot appeals leader timeouts within about 8 seconds** (C2).

There is also good news. The chained leader-timeout bonds seen in `smoke_T` (1030, 2230, 4630, 9430) already match `compute_appeal_bond` 4 of 4.

---

## CRITICAL

### C1. A3's second flip falls after the appeal deadline

**Evidence.** `DecisionMaterialized.appealDeadline` shows how the window behaves:
- It is first decision + 1800 s.
- Each appeal only *extends* it, by the time that appeal took to process. It is not reset.

| Case | First decision | First deadline | After the appeal |
|---|---|---|---|
| Mutu-s S2 | t=…6307 | …8107 | appeal at …6463, decided …6471, new deadline …8115 (+8 s) |
| Mutu-s S3 | — | …8174 | new deadline …8196 (+22 s; the appeal took 22 s) |
| Our `smoke_T` | — | — | +5 s per chained appeal |

**Impact.** A3 has flips at T+15m and T+40m. The first decision lands around T+1 to T+3m, so the deadline is around T+31 to T+34m. The second appeal at T+42m will be refused, and A3 collapses into A2.

**Fix.**
- Put the whole ladder inside one window: flips at about [T+8m, T+18m], with appeals at T+10m and T+20m.
- Write an abort rule: do not appeal if `appealDeadline − now < 5 min`.
- Read `appealDeadline` after each decision and log it.
- A1 and A2 (flip at T+15m, appeal at T+17m) are fine: they keep about 14 minutes of margin.

### C2. A third-party appellant pre-empts the leader-timeout scenarios

**Evidence (`smoke_T`, `slow`, leader 30).**
- The leader timed out 6 s after activation (block 831813 to 831814).
- Address `0xD20EA26E…De7d`, which is not ours (our sender is `0x1F84…c27f`), then deposited a leader-timeout appeal about 8 s later.
- It did this four times in roughly one minute, with bonds of 1030, 2230, 4630 and 9430. Every replacement leader was still inside `slow_until`, so each appeal failed.
- The committee shrank from 5 to 1. The chain round types were 5, 13, 6, 13, 6, …

**Impact.**
- **A4 as designed cannot happen.** The committee is used up long before `slow_until = T+15m`, so our appeal would get `CanNotAppeal`.
- **A5 happens, but differently.** It is chained, and the appellant is a stranger.
- **The compare scripts misattribute bonds.** `tools/compare.py` and `predict.py` hard-code appellant = sender, so bonds and refunds go to the wrong address.
- **A1 may be pre-empted too**, if the bot also appeals UNDETERMINED. That is unknown: it did not touch the ACCEPTED `smoke_S0`.

**Fix.**
1. Read the appellant of every appeal from `BondDeposited` / `AppealStarted`.
2. Redesign A4 so that only the first leader is slow: `slow_until ≈ submit + 10 s`, calibrated from `smoke_T` (activation +0 s, timeout +6 s, bot appeal and new leader +14 s). The bot's own appeal then succeeds, which gives APPEAL_LEADER_TIMEOUT_SUCCESSFUL with a third-party appellant. Otherwise, drop A4 and say why.
3. Report `smoke_T` as an *observed, unplanned* chained leader-timeout path. Run the simulator comparison on it, and label it as recorded before this path was registered.
4. Before A1, send one uncounted `gate(start=reject, flips="")` and watch it for 5 minutes. If the bot appeals UNDETERMINED, pre-register the chained branch: N → LA_unsuccessful (bot) → N(11) → LA_successful (ours) → N(23).

---

## HIGH

### H1. Pre-registration is broken but repairable

**What changed after the "fixed" commit 6d644f5:**
- The contract moved to the v0.4.0 header, `gl.contract.Contract`, and `run_nondet` instead of `run_nondet_unsafe`.
- Five Bradbury deploys went out, three of them failed.
- Two smoke transactions were sent.
- `compare.py` and `analyze.cjs` were added.

**Fix.** Before the first counted transaction:
- add a dated "Changes before first counted tx" section;
- list every uncounted transaction;
- commit the corrected predictions;
- **push publicly**, so the commit timestamp can be checked.

A local commit proves nothing to a steward.

### H2. Some predictions are wrong

- **A4 committee is wrong.** The induced round after a leader-timeout appeal is the *same committee minus the timed-out leader* (N−1 = 4, no new validators). That is the simulator's own rule: `docs/ADDRESS_ALLOCATION_ALGORITHM.md` §3, `RoundsCreation.createNewLeaderTimeoutAppealRound`. `predict.py` uses 11 fresh addresses.
  - Validators total: predicted 2245, correct 845 (245 + 3×200).
- **A5 prose is wrong.** The simulator pays the second leader `bond // 2` = 515 and the sender the other 515. It is not "15 + the forfeited bond". `predictions.json` already has 515.
- **A3 description.** A leader appeal has no jury on chain. The path is 5 → 7 → 11 → (no jury) → 23, with bonds 1400 and then 4700.
- **Pre-register these bonds:** A1 2300, A2 1400, A3 1400 and 4700, A4/A5 1030 at leader 30 (1100 at leader 100).

### H3. The SKIP test cannot be read from per-address sums

**Why.** The next round's committee carries over N−1 members of the appealed round. In S3, four of round 0's final members sit in round 2. Their per-address totals will be 200 or 300, not 0.

On top of that, Mutu-s's comparison loop drops address rows where chain and simulator are both 0. So the skipped round's members never enter "N of M" at all.

**Fix.**
- Compare per (round, address), using `ValidatorFeeDistributed.round` against `FeeEvent.round_index`.
- List every committee member, zeros included.
- Compare the chain's last `RoundTypeAssigned` per round with the simulator labels.

**State the prediction exactly.** Checked in `round_labeling.py` (the "Skip round before successful appeal" pattern, citing FeesRecorder) and in `skip_round.py`, the simulator at 101c31e says:
- No fee is attributed to the appealed round.
- **Except** that `appeal_validator_successful.py` pays 200 to original-round voters who sided with the new majority, booked to the appeal round. One clock failure in A2's round 0 would create such a voter.
- Classify a per-round mismatch whose per-address totals agree as an "attribution difference", not as a payout mismatch.

### H4. The appellant's payout, the core of a successful appeal, is not tested

**What the simulator says.** In `appeal_economics.py`, the return is `bond×5//2` (principal plus 150% profit). Predictions:

| Scenario | Bond | Predicted return |
|---|---|---|
| A1 | 2300 | 5750 |
| A2 | 1400 | 3500 |
| A3 | 1400, then 4700 | 3500, then 11750 |
| A4 | 1030 | 2575 |

**Why it is invisible now.** The appellant is the sender, so profit paid out of the sender's pot is a self-transfer and cannot be seen. In addition, the chain *credits* the reward (`AppealerRewardsCredited(bondAmount, profitAmount)`, `AppealBondResolved(success, returnAmount)`) rather than paying it out, and `AppealerProfitPayoutFailed` exists.

**Fix.**
- Use a separate fresh test appellant key.
- Compare `returnAmount` and `profitAmount`, and record any payout-failure event.
- Treat sender-refund parity as model-dependent: the simulator pre-funds the appeal rounds, while the chain uses the appellant's funding. Report it, but keep it out of the headline.

### H5. The measurement tooling cannot do what the design promises

- **Stored logs are filtered.** `analyze.cjs` keeps only some events. It drops `VoteCommitted`, which is needed to spot void quorums and to flag "votes within 60 s of a flip". It also drops `TransactionLeaderReplaced/Changed`, and it fetches no block timestamps.
  - Fix: store all raw logs plus block timestamps. Flag a vote whose [activation, commit] interval contains a flip.
- **Burns and penalties are never fetched.** `ValidatorFeePenaltyBurned`, `ForfeitedRewardsBurned` and `BurnAccrued` carry no txId, so the decoder never sees them.
  - Fix: declare burns out of scope, or fetch them by validator address and block window, clearly labelled.
- **One vote type is mis-mapped.** `VOTE[2]` (FINISHED_WITH_ERROR) is mapped to AGREE. A clock failure inside `validator_fn` would then be encoded as agreement.
  - Fix: map type 2 against the leader's result.
- **`appeal.cjs` appeals whatever open status it finds.**
  - Fix: add an expected-status guard (A1 UNDETERMINED, A2 ACCEPTED, A4 LEADER_TIMEOUT).
  - Also require the decision's `effectiveAt` to be at least 120 s before the flip.
  - Otherwise log "path not reached" and do not appeal.

---

## MEDIUM

### M1. Robustness of the clock mechanism

- **Wrap the clock reads.**
  - `validator_fn`: wrap `_now()` in try/except and return False, so a failure is a clean NONDET_DISAGREE.
  - `slow`: keep looping on exceptions. As written, one failed fetch makes the leader return an error fast: UNDETERMINED, not a timeout.
- **Leader timeouts come early.** They fire about 6 to 7 s after activation (S7: …6530 to …6537; `smoke_T`: 942 to 948), not at 30 s. The "75 s overruns 30 s" rationale is therefore unverified.
- **Spurious timeouts.** S7 shows a trivial `det()` timing out at leader 30, so the induced-round leader in A4 may time out spuriously.
  - Fix: use leader 100 for `slow`. Keep it even, because the simulator multiplies by 1.5 as a float. Smoke-test the fast path first.
- **Clock skew is negligible**, since every node reads Cloudflare. The real spread is execution time. Juries revealed 8 to 22 s after the appeal (S2/S3), so a 120 s margin is ample.
- **The fallback may be refused.** The `1.1.1.1` IP-literal fallback may be blocked by the GenVM web policy. This is harmless.

### M2. One contract for all scenarios

Per-contract queueing, and state re-execution after an overturned decision, could couple scenarios. Deploy one instance per scenario (cheap), or never overlap runs, and record which.

### M3. Sample size and headline

- n = 1 to 2 per path. "N of M payouts" is inflated by many identical 200s that are correlated within a transaction.
- Headline: **K of L transactions exact**, plus a pre-registered list of binary checks:
  1. round-level SKIP;
  2. appellant return;
  3. 150% leader fee;
  4. bond quotes;
  5. chain round types;
  6. jury pay.
- Plan up to 3 attempts for paths with a validator appeal: S4 voided with 3 of 7 commits.
- Report every attempt in one table: smoke, void, path not reached.

### M4. Framing

Call them **"induced successful appeals"**:
- They are successful in the protocol's own record: real Bradbury validators, real votes, and `AppealBondResolved.success`.
- But the overturn comes from a public time rule that was committed in advance.
- The original committee was right by its own clock.
- The appellant knew the outcome, so the appeal carried no risk.

What this tests: fee accounting on the successful paths. What it does not test: whether appeals correct a faulty majority.

One sentence worth adding, as an observation and not a vulnerability: honest validators on time-dependent contracts can end up unpaid (SKIP). Also, anyone who can predict a flip can collect 1.5× bond out of the sender's pot, which is a matter of wei at testnet prices.

### M5. The Studio claim has no evidence in the repo

`data/studio/` holds no statuses after the appeals, and `slow` was never dry-run. Add the consensus histories, or soften the wording.

---

## LOW

- **L1. Credit and licences.**
  - The MIT holder is "0xHub". Credit "Mutu-s (0xHub)".
  - Point `common.cjs`, `appeal.cjs`, `analyze.cjs` and `compare.py` to `tools/mutu/LICENSE`.
  - Add a project LICENSE and THIRD_PARTY_NOTICES: Mutu-s MIT, and the simulator MIT © GenLayer Labs Corp at 101c31e. `vendor/` is git-ignored, which is good.
  - Cite Mutu-s's "Not covered" list with its date, and re-run the prior-art search on submission day.
  - The overlap is acceptable: successful appeals, leader-timeout appeals, the chained ladder, round-level SKIP and the appellant return are all new.
- **L2. Keys.**
  - Good: `secrets/` is git-ignored and absent from history, and the key is never printed.
  - `key.pass` sits next to `key.json`, so the encryption is cosmetic. That is acceptable for a test key, but do not call it protection.
  - Keep `secrets/` out of any archive, and give the new appellant key the same handling.
- **L3. Budget.**
  - The code guard is 4.5 GEN, while DESIGN says 5. Faucet top-ups loosen a balance-based guard, and the real spend is under 0.05 GEN.
  - Set it to 0.25 GEN and cap each appeal's value at 0.01 GEN (`appeal.cjs` sends the `getAppealCharge` value blindly).
  - Log when it falls back to `getMinAppealBond`, because bond-only would underfund the appeal.
- **L4. Units.** Re-read GENPerTimeUnit (1 wei on 3 Dec) on the day. A match means exact integer equality.
- **L5. Round-type enum (inferred, falsifiable).** Observed so far: 1 NORMAL, 3 SPLIT_APPEAL_BOND, 5 LT50, 6 LT50_APPEAL_BOND, 9 VA_unsuccessful, 11 LA_unsuccessful, 13 LTA_unsuccessful. The pattern suggests 8, 10 and 12 for the successful counterparts, and probably 2 SKIP and 7 LT150. Pre-register this as a hypothesis.
- **L6. User-Agent.** It names the organisation. That is fine; just be aware of it.

## Feasibility (about 20 h)

- The RPC is reachable now.
- Each scenario takes about 35 minutes from submission to finalisation. Scenarios can run in parallel on separate contracts, so all of them fit in about 1 hour, with repeats in another hour.
- The fixes take about 3 to 4 hours, and analysis plus the write-up about 4 hours.
- **Feasible.** The risks are bot behaviour (C2) and voids, not the appeal windows.

## What a steward will attack

1. "Staged appeals." Answer with M4.
2. n = 1. Answer with M3.
3. "The matches are trivial 200s." Answer with H3 and H4.
4. "This is Mutu-s plus a clock." Answer with L1, H4 and the new paths.
5. "The predictions moved." Answer with H1.
6. A4 was never achieved, or was done by someone else. Answer with C2.
7. Unsupported Studio claims. Answer with M5.
