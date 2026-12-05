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

## 2. Independent final audit (5 Dec 2026, ~22:30–22:50 UTC), `reviews/final-audit.md`

A separate AI audit agent audited `518e5b5`, re-ran the simulator on our records, made read-only RPC calls
and scanned every git object for secrets (none found). Every item and what we did; all of it after the data:

| # | Finding | What changed |
|---|---|---|
| C1 | On all 5 successful leader-type appeals the chain penalises the round-0 leader (`ValidatorPenaltyRecorded`, `LeaderCorrectionCharged`, penalty = appellantBonus + gainBound); the simulator has none and charges the sender. `compare.py` read only fee credits, so these showed as "0 = 0". The README line "penalty events not fetched" was false. | `compare.py` reads both events and compares them with the simulator's `slashed + burned`; headline adds "leader penalties the simulator does not model: 5 of 5"; Finding 1 restricted to fee credits; Finding 2 is the penalty; draft issue 01; `tools/burns.cjs` searched the txId-less burn events for those leaders (none up to block 832790); DESIGN §10 records the correction without editing the registered text. |
| H1 | "Simulator could not run" on A2/A2b/A3 came from our budget (`appealRounds = 1`), not the simulator's table; with ≥ 2 it matches every validator; 47 is `NORMAL_ROUND_SIZES[3]`. | Registered result kept (not exact under the declared budget); post-hoc run via `POSTHOC_APPEAL_ROUNDS` written to `compare-posthoc.json` and labelled post hoc; finding rewritten as (a) 47 seats = table index 3, (b) funded beyond the declared budget; draft issue 02; the wrong "simulator budgets the 11" sentence removed. |
| H2 | Costs to third parties not disclosed. | "Effects on others" in README and page: the five penalised leaders and the eight forfeited third-party bonds. |
| M1 | Headline mixed registered runs and repeats. | Headline separates pre-registered (3 of 5) from unplanned repeats (2 of 3); "the design allowed repeats" replaced by "unplanned repeats". |
| M2 | Checks written after the data; extras and hand-coded constants. | `checks.py` header says so; the six DESIGN §5 checks are marked `registered`, the others "·added"; appellant return compared with the simulator's appellant earnings where it ran. |
| M3 | False "47 / 54 mismatches" against simulator zeros. | Mismatches are `null` when the simulator raised. |
| M4 | `verify.cjs` unlocked the key and used the same decoder. | Keyless client; every stored log also checked in its raw EVM receipt (topic0 matches the claimed event, txId in topic 1 or 2); undecoded topic0s listed. |
| L1 | Timing. | First counted tx 21:44:17 UTC (block 832039); registration = GitHub push event 21:44:03 UTC. |
| L2 | Keeper delay 3–11 s. | Corrected. |
| L3 | Deadline shift 9–38 s; 75–78 s per link on A5. | Corrected. |
| L4 | Triple refund also on A2b. | Stated. |
| L5 | `appeals[].evmTx` held the GenLayer txId. | `appealEvmTx` added from the chain (`BondDeposited`), the old field annotated; `appeal.cjs` renamed the field. |
| L6 | "Every log" overstated. | Wording: logs with the txId in topic 1 or 2; undecoded logs listed by topic0 in `verify.json`. |
| L7 | Fixed 7-seat placeholder. | Uses `APPEAL_ROUND_SIZES`; results unchanged. |
| L8 | smoke_S0 / smoke_U missing from the table. | Added as "not appealed". |
| L9 | No LICENSE; hand-typed cost. | MIT `LICENSE` added; cost generated by `tools/cost.cjs` into `cost.json`. |
| L10 | Explorer links render client-side. | Key claims give the EVM tx hash, block and log index (README "For GenLayer", issues/). |
| — | Present to GenLayer as bug reports. | "For GenLayer" section and five drafts in `issues/`; **not opened** (Brilliant Nodes decides). |

## 3. Independent verification of the audit fixes, `reviews/fix-verification.md`

A separate AI agent re-ran everything in a clean clone without `secrets/` (tests, compare registered and post hoc,
checks, keyless verify, README and page builds: all reproduce byte for byte), checked three claims against the
chain and scanned every git object for secrets (none). Eleven smaller items, all fixed:

| # | Item | Fix |
|---|---|---|
| 1 | issues/05 had the wrong blocks | 832139 (log 5, appeal tx 0xc5f75e6c…) and 832196 (log 16, 0xc4019a97…) |
| 2 | issues/03 cited `TRANSITIONS_GRAPH`, not defined at 101c31e | cites `graph.py` `_GRAPH_DATA` and `consensus_graph.py` ("Appeal fails: no more validators") |
| 3 | "no burns up to block 832790" was not what `burns.cjs` did | `burns.cjs` now scans 832000 → head (832934); none on the penalised leaders; wording states the window |
| 4 | penalty headline computed as N of N, mixing smoke_T2 | "leader penalty not modelled by the simulator (post hoc): 4 of 4 successful leader-type appeals (A1, A4, A1b, A4b), and smoke_T2", computed from mismatches |
| 5 | "to fund the appellant's profit" was an inference | stated as inference; observed fact is appellantBonus = profit |
| 6 | issues/02: "47 of 47"; budget wording | 48 of 48 addresses, 59 of 59 cells; "declared appealRounds = 0, raised to 1 by our harness" (also on the page) |
| 7 | 47 tied only to `NORMAL_ROUND_SIZES[3]` | adds the active-set size (48) and "which rule produced 47 is not established" |
| 8 | 39 of 39 pooled two groups | "22 of 22 registered, 17 of 17 repeats" |
| 9 | stale "(simulator could not run)" in the jury check | "simulator raised under the declared budget; post hoc it agrees" |
| 10 | A3 refusal time | by 22:05:41 UTC, about 9.5 minutes before the 22:15:16 deadline |
| 11 | repro steps in issues incomplete | `npm install` and the `.venv` lines added |

## 4. Pre-submission check (6 Dec 2026), `research/precheck-appeal-ladder-2026-12-06.md`

| Sev | Item | Fix |
|---|---|---|
| H1 | The leader correction was framed as a simulator bug and a new finding; simulator PR #37 already models it. | We checked PR #37 (branch `codex/coalition-economic-invariants`, tip `2472e41`, open, not in main). The wording everywhere (README finding 2 and For GenLayer row 1, docs page card, issue 01, checks headline) is now: main (101c31e) does not yet model the leader correction that Bradbury charges; open PR #37 adds it. "Bug", "new" and "severity: high" are removed. A post-hoc run (`tools/compare_pr37.py` → `data/bradbury/compare-pr37.json`, test added) shows PR #37 charges the same leader with the same bonus (3450 / 1650) on all 5 records. It does **not** explain 575 / 325, because `other_gain_bound` is an input there; that question stays open. |
| H2 | "3 of 5 registered transactions exact" overstated parity. | Headline now reads "exact on fee credits (A1 and A4 also carry the leader correction main does not model)". Repeats are qualified the same way (A1b, A4b). |
| M | Undecoded logs not quantified. | README Measurement: 5–11 per transaction (A1 7/135, A4 6/92, A2/A3 11/276, A5 5/166). The cause is a topic0 missing from Mutu-s's `topics.json`; 8 distinct, kept raw and receipt-checked. |
| M | Pre-registration line hid that A4/A5 paths were seen first. | Line now names smoke_T / smoke_T2 and DESIGN §8; the page Limits says the same. |
| M | Issue 05 read as a bug report. | Titled and marked as documentation; README says the drafts are not bug reports. |
| M | "refused any further appeal". | Now "refused a further appeal in the one case tried (A3)". |
| M | Successful-appeal count inconsistent. | Headline: 7 in registered runs and repeats (8 with smoke_T2), used the same way everywhere. |
| L | Clock diagram scope. | Text says the picture is the A2/A3 case (A1 starts at reject), and that validators' clock readings are not on chain. |
| L | "3500 on 1400" not marked post hoc. | Marked in finding 4 and in the after-the-data list. |
| L | Date range. | All runs on 5 Dec 2026 (UTC): header, kicker and Limits. |

Tests 54 passed; checks, README and page rebuilt; verify re-run.
