# Appeal Ladder: verification of the final-audit fixes

Verifier: a separate AI agent. Date: 6 Dec 2026. Checked: `main` at `dbd6334` (= `origin/main`) against
`reviews/final-audit.md` (written at `518e5b5`).

What I did: read `git diff 518e5b5..dbd6334`. Cloned the repo into `/tmp` with no `secrets/` directory, using
the simulator at `101c31e` (clean). In that clone I re-ran the tests, `compare.py` (registered and post hoc),
`checks.py`, `verify.cjs`, `fill_readme.py` and `make_page.py`. I made read-only RPC calls to
`rpc.testnet-chain.genlayer.com` and scanned every git object for secrets. I sent no transactions. This file is
the only file I changed.

## Verdict

C1, H1, H2, M1 to M4 and L1 to L10 are fixed in substance. Everything the tools generate reproduces
byte-for-byte. Eleven smaller problems remain, almost all in the draft issues and in wording. None changes a
result. Fix items 1 to 4 before anything goes to GenLayer.

## What reproduces

- **Tests:** 53 passed.
- **`compare.py`:** regenerates `compare.json` exactly. It shows the leader penalties A1 4025, A1b 4025, A4 1975,
  A4b 1975 and smoke_T2 1975, where the simulator gives 0 for each. `appellantBonus + gainBound` equals the penalty
  in all five: 4025 = 3450 + 575 and 1975 = 1650 + 325. On A2, A2b and A3 the mismatches are `null`.
- **Post-hoc run:** with `POSTHOC_APPEAL_ROUNDS=2` it regenerates `compare-posthoc.json` exactly. A2, A2b and
  A3 each give 48 of 48 addresses, 59 of 59 cells and 3500 to the appellant.
- **`checks.py`:** regenerates the headline exactly:
  - pre-registered 3 of 5 exact;
  - registered checks 22 of 22 (A1 4, A2 5, A3 5, A4 5, A5 3);
  - repeats 2 of 3;
  - fee credits 39 of 39;
  - penalties 5 of 5;
  - 7 successful appeals.
- **README and page:** `fill_readme.py` and `make_page.py` regenerate `README.md` and `docs/index.html` with no
  diff. Net cost 0.0014 GEN comes from `cost.json` (0.001396).
- **`verify.cjs` needs no key:** it ran in the clone with no `secrets/`. All 12 of 12 are FINALIZED. Stored logs
  match the re-fetched logs, and every log was found in its raw receipt (0 bad). Per-transaction results are the
  same as the committed `verify.json`; only `_checkedAt` differs. Undecoded logs number 5 to 11 per transaction,
  as the README says.
- **Stale claims are gone** from the README and page: "could not run", "budgets the 11", "not fetched",
  "5 of 8", "3–8 s", "8–27 s", "21:44:14" and "the design allowed repeats". DESIGN §10 records the corrections and
  leaves the registered text as it was.

## Three claims checked against the chain (read-only)

Chain id: `0x107d`.

1. **A4 settlement.** Receipt `0x37fbde71…e27d82b`, block 832646:
   - log 1: `ValidatorPenaltyRecorded` on `0x47aE0f52…49dA`, 1975;
   - log 2: `LeaderCorrectionCharged` with `appellantBonus` 1650 and `gainBound` 325;
   - log 0: `AppealBondResolved` with bond 1100, success true, return 2750;
   - receipt `0x8f8ef626…`, log 10: `AppealerRewardsWithdrawn` with `profitAmount` 1650.

   All match.
2. **Issue 04, A2.** `UnifiedBudgetRefund` appears three times with identical arguments
   (`totalUnifiedRefund` 2995043250000000) at 832637 log 56, 832639 log 0 and 832642 log 0. Matches.
3. **A1 round types.** `RoundTypeAssigned` for round 1 is 11 at block 832139 (log 5, the appeal transaction
   `0xc5f75e6c…`) and 10 at block 832196 (log 16). This matches the README. Issue 05 gives different blocks
   (item 1 below).

Also confirmed: the A2 appeal transaction `0x9b094369…` holds `BondDeposited` / `AppealStarted` at block 832136
(fix L5).

## Secrets

`secrets/` and `vendor/` are git-ignored. I scanned all 124 blobs, on every ref, plus `git log --all -p` for:

- both passphrases;
- both keystore ciphertexts, IVs and salts;
- the Studio key, with and without `0x`;
- the two decrypted private keys (decrypted in memory only, then shredded).

None was found, in git or in the working tree outside `secrets/`. No file under `secrets/` was ever committed.

## Still wrong, ranked, with exact fixes

1. **`issues/05` gives the wrong blocks.** It says "11 at block 832136, 10 at 832149". The chain and the README say
   832139 and 832196, and 832136 is A2's appeal block. Replace the line with: "A1 (0x63756e9f…) round 1: 11 at
   block 832139 (log 5, EVM tx 0xc5f75e6c…, the appeal transaction), 10 at block 832196 (log 16, EVM tx
   0xc4019a97…)".
2. **`issues/03` cites a symbol that does not exist.** It refers to `TRANSITIONS_GRAPH`, which is not defined at
   `101c31e`; it appears only in docstrings. Write instead: "`specification/state_machine/graph.py` `_GRAPH_DATA`
   has `LEADER_RECEIPT_UNDETERMINED → LEADER_APPEAL_SUCCESSFUL / _UNSUCCESSFUL`". Add that
   `consensus_graph.py` models "Appeal fails: no more validators → UNDETERMINED", which supports the plausible
   reason the issue gives.
3. **The claim "no burn events up to block 832790" is not what the committed tool does.** `tools/burns.cjs` scans
   only the settlement blocks and keeps only logs in the same EVM transaction; `burns.json` records nothing about
   block 832790. The substance is true. I searched blocks 832000 to 832862 for the three burn events indexed by
   validator and found none at all. The only `BurnAccrued` events, at 832370 and 832721, are epoch-level amounts
   unrelated to the penalties.

   Fix one of two ways:
   - make `burns.cjs` query those topics over 832000 to the chain head and write the window into `burns.json`; or
   - reword to "no burn event in the settlement transactions".

   The wording appears in `README.in.md` lines 28 and 79, `tools/make_page.py` line 201, `issues/01` line 24
   and `REVIEWS.md` line 34.
4. **The headline penalty count.** `checks.py` writes `len(pens) of len(pens)`, which cannot be anything but N of N.
   It counts smoke_T2, while the "7 successful appeals" beside it leaves smoke_T2 out. The penalty comparison was
   also added after the data, and the headline does not say so. Change the headline item to: "leader penalty not
   modelled by the simulator (post hoc): 4 of 4 successful leader-type appeals (A1, A4 registered; A1b, A4b
   repeats), and smoke_T2". Apply the same text in the page's hero.
5. **"To fund the appellant's profit" is an inference.** What was observed is only that `appellantBonus` equals the
   profit. `compare.json` has the simulator's sender cost but not the chain's, which the audit's C1 asked for. Either
   add the sender's net cost on chain, or write "the penalty's `appellantBonus` part equals the appellant's profit".
   The sentence appears in README Finding 2, the page and the title of `issues/01`.
6. **`issues/02` disagrees with the README in two places.**
   - It says "47 of 47". The README and the data say 48 of 48 addresses and 59 of 59 (round, address) cells; use
     those.
   - It calls `appealRounds = 1` "the transaction's own budget". The README says the declared value was 0. Write
     "declared `appealRounds = 0`, raised to 1 by our harness for the one appeal". The page's "under the
     transaction's declared budget" needs the same note.
7. **Fairness about the 47 seats.** README Finding 6 and `issues/02` tie 47 to `NORMAL_ROUND_SIZES[3]`. It is
   also about the size of the active set (48 validators seen). Add: "which rule produced 47 is not established".
8. **"Fee credits equal per address 39 of 39" pools two groups.** It combines the registered runs (22) and the
   repeats (17). Show it as "22 of 22 registered, 17 of 17 repeats".
9. **Old wording in the jury-pay check.** Its detail still says "(simulator could not run)" (`checks.py`, and
   through it the page tooltips). Change it to "simulator raised under the declared budget; post hoc it agrees".
10. **The time of the A3 refusal.** README row 3 and `issues/03` say 22:04 UTC, but the ledger (line 45) records
    it at 22:05:41Z. The deadline 1796508916 is 22:15:16Z. Write "by 22:05:41 UTC, about 9.5 minutes before
    the deadline".
11. **The reproduce steps in the issues are incomplete.** In `issues/01` and `02` they skip `npm install` and the
    creation of `.venv`. Copy those two lines in from the README.
