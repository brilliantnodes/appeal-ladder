# Appeal Ladder: independent final audit

Auditor: a separate AI audit agent. Date: 6 Dec 2026, about 22:30–22:50 UTC on 5 Dec.
Audited: `main` at `518e5b5`. The repo changed while I worked (`54f57d9` → `c21c30b` → `518e5b5`); every
number below was re-read at `518e5b5`, where the README headline is **5 of 8 exact, 39 of 42 checks,
39 of 39 addresses, 7 successful appeals**.

What I did: read every file named in the brief. Re-ran the simulator (vendor/sim at `101c31e`, clean) on
the stored records with my own scripts in `/tmp`; these import `tools/compare.py` and write nothing to the
repo. Made read-only RPC calls to `rpc.testnet-chain.genlayer.com` (chain id, blocks, receipts, balances).
Read the GitHub push events. Scanned every git object for the secrets. I sent no transactions and changed
no file except this one.

## Verified (no action needed)

- **Chain and timing.** Chain id is `0x107d` (4221). GitHub records the push of `bfed576` at
  **21:44:03Z**. The first counted transaction (A1) is in block 832039 at **21:44:17 UTC**. So the
  registration was public 14 s before the first counted transaction. `DESIGN.md`, `tools/compare.py` and
  `tools/appeal.cjs` are byte-identical to `bfed576` at HEAD.
- **Keys.** No passphrase, Studio key or keystore ciphertext from `secrets/` appears in any git object
  (I checked every object, on all refs). `secrets/` and `vendor/` are git-ignored. No key was printed.
- **Sampled against the chain.**
  - A1, receipt `0x036c0f95…`, block 832636: `AppealBondResolved` (2300, success, 5750).
  - A2, receipt `0xc6cbd5db…`, log 4: round-2 `TransactionReceiptProposed` with **47** validators.
  - A2, receipt `0x9b094369…`: `AppealStarted` from `0x4675…78D4`, bond 1400, jury 7.
  - `0xb39cdfbe` = keccak("CanNotAppeal()"). I did not re-check the refusal itself on chain.
  - Balances confirm the net cost of about 0.0014 GEN.
  - 48 distinct validators. 77 s from activation to timeout (smoke_T2, A4). Bond ladders 1100/2300/4700/9500.
- **Rest of the data.** The per-address numbers (39 of 39), round types and returns of 2.5 × bond all
  re-derive from the stored events.
- **Credit and licences.** Mutu-s's MIT licence is kept in `tools/mutu/LICENSE`. The adapted files say
  so in their headers. The simulator is credited and not redistributed. The AI reviewers are disclosed.

## CRITICAL

### C1. The chain penalises the original leader to fund the appellant's profit. The simulator has no such penalty, and the README says these events were not fetched.

On **every successful leader-type appeal** (A1, A1b, A4, A4b, smoke_T2), the settlement block emits two
events, both indexed by the transaction id:

- `ValidatorPenaltyRecorded` on the round-0 leader;
- `LeaderCorrectionCharged`, whose `appellantBonus` equals the appellant's profit exactly.

| tx | penalised leader | penaltyAmount | appellantBonus | gainBound | appellant profit |
|---|---|---|---|---|---|
| A1 | 0x2fd8b3Ce… | 4025 | 3450 | 575 | 3450 |
| A1b | 0xDE5BBCfC… | 4025 | 3450 | 575 | 3450 |
| A4 | 0x47aE0f52… | 1975 | 1650 | 325 | 1650 |
| A4b | 0x6Eb53260… | 1975 | 1650 | 325 | 1650 |
| smoke_T2 | 0x860f65B8… | 1975 | 1650 | 325 | 1650 |

The validator-appeal paths (A2, A2b, A3) have no such event; their profit of 2100 comes from somewhere else.

I ran the simulator on the same records. It gives these leaders **slashed = 0 and burned = 0**, and it
charges the appellant's reward to the sender (A1: sender cost 8350, earned 2600).

`compare.py` reads only `ValidatorFeeDistributed`. So the penalised leader shows as "0 = 0, match".

Three things follow:

- The README limit "Burn and penalty events carry no transaction id and were not fetched" is false for
  these two events. They are in `data/bradbury/events/`, and I confirmed them in receipt `0x036c0f95…`
  (logs 1–2, txId in topic 1).
- Finding 1 says "the chain pays exactly what it says". That holds for fee credits only. In net terms,
  who funds the appellant's reward differs from the simulator on 5 of 5 successful leader-type appeals.
- Finding 2 says the "appealed round's validators were paid nothing". The leader was in fact penalised.

**Fix.** Make this the headline new finding, written as a bug report (see the template at the end):
tx hashes, block, log index, chain vs simulator `slashed`/`burned`/sender cost. Scope the parity claim to
"`ValidatorFeeDistributed` credits". Add `slashed`, `burned` and sender cost to `compare.json`. Say what
the `gainBound` part (575/325) appears to go to. It is probably a txId-less burn, so fetch
`ValidatorFeePenaltyBurned` by validator address and block window, as the design review suggested. Delete
the false sentence from the README, the page and DESIGN-derived text, and record the correction in
REVIEWS.md.

## HIGH

### H1. "The simulator could not run" on the 47-seat records comes from our harness, not the simulator.

`compare.py` sets `appealRounds = max(n_appeals, declared) = 1`. The "Fee pot overdrawn (14400 > 9750)"
error comes from that pot.

I re-ran with `appealRounds = 2` (and also 3, 4, 6). For A2, A2b and A3 the simulator then:

- assigns SKIP / APPEAL_VALIDATOR_SUCCESSFUL / NORMAL;
- matches **47 of 47 validator addresses** and every validator (round, address) cell. The only
  differences are the appellant and the sender, which have no `ValidatorFeeDistributed` rows;
- passes the invariants;
- pays the appellant 3500.

The page's sentence "the simulator budgets the 11 its table gives" is wrong. The pot is set by our
budget, not by the table.

Also, 47 is `NORMAL_ROUND_SIZES[3]` (the round-6 size) in the simulator's own table. That is a sharper
clue for GenLayer than "almost the whole active set".

**Fix.** Keep the registered result (not exact under the declared budget). Add a clearly labelled
**post-hoc** analysis: "with appealRounds ≥ 2 the simulator reproduces every validator payout". Then
restate Finding 5 as two things: (a) the chain sized the round at 47 (= table index 3), not 11; (b) the
chain funded that round beyond the transaction's declared budget, presumably from the appeal charge. Say
that `checks.py`'s "per-seat rules" check is our own hand-coded rule, not the simulator.

### H2. Framing: the experiment imposed costs on third parties.

- The five penalties in C1 fell on uninvolved validators. In A1 and A1b the leader returned a valid
  result; our clock made the committee reject it. In A4, A4b and smoke_T2 our `slow()` made the leader
  time out on purpose.
- A5 (`slow_until = +24h`) was designed knowing that the keeper bot would appeal and lose. It forfeited
  1100 + 2300 + 4700 + 9500 bonds on A5 and 1030 + 2230 + 4630 + 9430 on smoke_T.

All of this is test GEN of negligible value, but a steward will raise it.

**Fix.** Add a short "Effects on others" paragraph to the README Limits and the page. List the penalised
addresses and the forfeited bonds, and say that it was test GEN on a testnet. Offer the list to GenLayer
in the same report.

## MEDIUM

- **M1. The headline mixes pre-registered and post-hoc transactions.** "Registered transactions exact
  5 of 8" counts A1b, A2b and A4b, which were not registered. The design allowed up to 3 attempts only
  for voided validator appeals; A4b is not covered at all.
  Fix: show "pre-registered: 3 of 5 exact (A1, A4, A5); repeats: 2 of 3". Replace "the design allowed
  repeats" with "unplanned repeats".
- **M2. The binary checks were written after the data.** `checks.py` was first committed with the data
  (`67faa8d`). Two checks, "per-seat rules" and "committee sizes", are not among DESIGN §5's six. Checks
  2, 4 and 6 compare against hand-coded constants (bond × 5 // 2; sizes 7/11/5; juror = V), not against
  simulator output.
  Fix: report the six registered checks separately from the extra ones. Where the simulator ran, compare
  with `sim_appellant_earned` (it agrees: 5750 and 2750).
- **M3. `compare.json` shows false mismatches.** It records "47 address and 54 round mismatches" for
  A2, A2b and A3, against simulator zeros after the error.
  Fix: write `null` / "not computed" when `sim_error` is set.
- **M4. `verify.cjs` decrypts the sender's private key for a read-only check.** It calls `owner()`, so
  nobody without the key can run the "Reproduce" step. It also checks with the same decoder that made
  the files, so it shows the logs are stable, not that they were decoded correctly.
  Fix: use a keyless genlayer-js client for `getTransaction`, and compare raw receipts (topics and data)
  as well.

## LOW

- **L1. First counted transaction.** It was at 21:44:17 UTC (block 832039), not 21:44:14 (that is the
  schedule's T). Cite the GitHub push event (21:44:03Z) rather than the commit time.
- **L2. Keeper appeal delay.** It was 3–11 s, not 3–8 s (A4: 11 s; A5's first appeal: 9 s).
- **L3. `appealDeadline` shift.** Single appeals moved it 9–38 s, not 8–27 s (A3 and A2b: 38 s). On A5
  each link moved it 75–78 s.
- **L4. Triple `UnifiedBudgetRefund`.** It also occurs on A2b.
- **L5. Wrong appeal hash.** `state.json` `appeals[].evmTx` stores the GenLayer txId, not the appeal
  transaction. The A2 appeal is actually `0x9b094369…`.
- **L6. Not every log is fetched.** The decoder fetches only logs with the txId in topic 1 or 2, so "every
  log carrying each transaction id" overstates it. 5–11 logs per transaction stay undecoded (`?`); list
  their topic0s.
- **L7. Fixed placeholder round.** The leader-appeal placeholder is always 7 NA seats. The simulator's
  `APPEAL_ROUND_SIZES` gives 13, 25 and 49 for A5's later links. Payouts are unaffected here, but use the
  table.
- **L8. Results table incomplete.** smoke_S0 and smoke_U are missing from it (they are only in DESIGN §8).
  Add them as "not appealed".
- **L9. Licence and hand-typed number.** There is no top-level LICENSE for our own code. The 0.0014 GEN
  is hand-typed in README.in.md; generate it.
- **L10. Explorer links.** The scan pages render client-side. Add the EVM receipt hash and log index for
  each key claim.

## Presenting the findings to GenLayer

Add a "For GenLayer" section with one item per issue:

1. Leader penalty and simulator divergence (C1).
2. The 47-seat round after a successful validator appeal, and its funding (H1).
3. `CanNotAppeal` after that round.
4. The triple `UnifiedBudgetRefund`.
5. Round types written twice.

Write each item as: *observed* (tx, block, log index, values) / *simulator says* / *repro command* /
*severity guess*. Open them as issues on genlayer-fee-distribution-simulator.
