# Reviews and what changed

## 1. Independent design review (5–6 Dec 2026), `reviews/design-review.md`

A separate AI review agent reviewed the first design (6d644f5), the contract, tools, predictions and
the smoke records. Verdict: proceed only after the critical and high fixes. Every item and what we did:

| # | Finding | What changed |
|---|---|---|
| C1 | The appeal window is first decision + 1800 s; an appeal only extends it by its processing time. A3's second flip (T+40m) fell after the deadline. | A3 flips at T+8m and T+18m; appeals at ≥ flip + 120 s; `appeal.cjs` refuses with < 5 min left and logs appealDeadline. |
| C2 | A third-party appellant (0xD20EA26E…) appeals leader timeouts within seconds; A4 as designed impossible; compare hard-coded appellant = sender. | Appellants read from BondDeposited/AppealStarted; A4 redesigned (only the first leader slow, slow_until = send + 12 s; the third party's appeal is expected); A5 records its chain; checked first that it does not appeal UNDETERMINED (smoke_U); reported as a finding (DESIGN §9). |
| H1 | Changes after the "fixed" commit not documented; local commit proves nothing. | DESIGN §8 lists every change and every uncounted transaction; pushed publicly before the first counted transaction. |
| H2 | A4 committee wrong (same committee minus the timed-out leader, not 11 fresh); A5 wording; A3 leader appeal has no jury; bonds not pre-registered. | `predict.py` fixed (A4 validators 950 at leader 100); bonds and appellant returns in `data/predictions.json`. |
| H3 | SKIP cannot be read from per-address sums (members carry over); zero rows dropped. | `compare.py` compares per (round, address) and per address, lists every member with zeros, reports chain round types, and separates attribution differences. |
| H4 | The appellant's return is not tested (appellant = sender). | Separate fresh appellant key (0.05 GEN from the test wallet); AppealBondResolved / AppealerRewardsCredited compared with bond × 5 // 2. |
| H5 | Filtered logs, no timestamps, burns not fetched, vote type 2 = agree, appeal script has no status guard. | All logs stored with block timestamps; burns declared out of scope; type 2 agrees only if the leader's vote is 2; expected-status, flip-margin and deadline guards. |
| M1 | Clock failures, early timeouts, leader 30 risks spurious timeouts. | Validator returns False on a clock failure; `slow` holds through failed reads; leader 100; fast path smoke-tested (smoke_T2). |
| M2 | One contract couples scenarios. | One instance per scenario. |
| M3 | n = 1–2; correlated 200s inflate "N of M". | Headline is K of L transactions plus six binary checks; up to 3 attempts; every attempt reported. |
| M4 | Framing. | "Induced successful appeals", with what it does and does not test (DESIGN §3, §6). |
| M5 | Studio claim without evidence. | Studio consensus histories exported to `data/studio/` (see README). |
| L1 | Credit Mutu-s (0xHub); licences. | Credits and notices updated; THIRD_PARTY_NOTICES added. |
| L3 | Budget guard 4.5 GEN too loose. | 0.25 GEN guard; 0.01 GEN cap per appeal; fallback to bond-only logged. |
| L4 | Re-read GENPerTimeUnit on the day. | Done in the analysis (README). |
| L5 | Round-type codes. | Pre-registered as a hypothesis (DESIGN §4). |
