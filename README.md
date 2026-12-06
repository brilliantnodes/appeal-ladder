# Appeal Ladder

**Successful appeals on GenLayer's Bradbury testnet, checked address by address against the official fee simulator.**

Brilliant Nodes · GenLayer portal: Validator → Gas Fees Simulator Tests · runs on 5 December 2026 (UTC)

Results page: https://brilliantnodes.github.io/appeal-ladder/ · Design note (registered before the first counted transaction): [DESIGN.md](DESIGN.md) · Reviews: [REVIEWS.md](REVIEWS.md) · Draft issues for GenLayer (not opened): [issues/](issues/)

## In plain words

- We made appeals win on GenLayer's Bradbury testnet on purpose, using a public clock, and checked who got paid against GenLayer's official fee simulator.
- Wherever the simulator could process a run, every account received exactly the fees it predicts, the leader fine below aside (22 of 22 accounts in the planned runs, 17 of 17 in the repeats).
- When an appeal against the leader wins, the testnet also fines the original leader; most of that fine matches the appellant's reward. The simulator's current version has no such fine yet; a pending update to the simulator adds it. We found this afterwards, in the final audit.
- After an appeal against the validators' vote won, the testnet re-ran the transaction with a jury of 47 instead of the 11 the simulator expects, and paid beyond the transaction's budget. Why 47 is not known.
- Our tests cost others something: five validators were fined and an outside account lost eight bonds, all in test tokens. Every case is listed below.
- These are appeals made to win by a rule we set in advance: they test the fee accounting, not whether appeals fix a wrong majority.

## The question

GenLayer's [fee distribution simulator](https://github.com/genlayerlabs/genlayer-fee-distribution-simulator) (commit `101c31e`) is the reference specification of how fees, appeal bonds and appellant rewards are split. The best on-chain check so far, [Mutu-s (0xHub)/genlayer-fee-sim-testnet](https://github.com/Mutu-s/genlayer-fee-sim-testnet) (3 Dec 2026), matched it on Bradbury for normal rounds, failed appeals, a voided appeal and a leader timeout. It could not reach **successful appeals**: its contract could never change its own outcome.

So we asked: **when an appeal actually overturns a decision, do the deployed contracts pay what the simulator says?**

## How an appeal is made to succeed: a public clock

`contracts/appeal_ladder.py` has a method `gate(label, flips, start)`. Every validator reads the current UTC time from Cloudflare's public `/cdn-cgi/trace` and accepts only if the mode at its own clock is "accept". The mode starts as `start` (reject for A1, accept for A2 and A3) and toggles at the unix times in `flips`, which are written into the transaction itself; the validators' own clock readings are not recorded on chain. The original committee votes before the flip; the appeal jury votes after it. A second method, `slow(label, slow_until, hold)`, makes only the first leader overrun its deadline, to reach the leader-timeout appeal paths.

These are **induced** successful appeals. They are successful in the protocol's own record (real Bradbury validators, real votes, `AppealBondResolved.success = true`), but the overturn follows a rule committed in advance and the appellant knew the outcome. They test **fee accounting on the successful paths**, not whether appeals correct a faulty majority.

## Results

**Headline:** pre-registered transactions exact on fee credits (A1 and A4 also carry the leader correction main does not model): **3 of 5**; registered checks passed (pre-registered runs): **22 of 22**; unplanned repeats exact on fee credits (A1b and A4b also carry the leader correction): **2 of 3**; fee credits equal per address, where the simulator ran: **22 of 22 registered, 17 of 17 repeats**; leader correction charged on chain, not in simulator main 101c31e (open PR #37 models it; post hoc): successful leader-type appeals A1, A4, A1b, A4b, plus smoke_T2: **4 of 4**; successful appeals in registered runs and repeats (8 with smoke_T2): **7**.

**Registered runs (DESIGN.md §3)**

| ID | Path | Seats per round | Simulator labels (chain round types) | Fee credits chain = simulator | Leader penalty (chain / simulator) | Appellant | Registered checks | On chain |
|---|---|---|---|---|---|---|---|---|
| A1 | Successful leader appeal | 5 → – → 11 | SKIP (2), A·LEADER✓ (10), NORMAL (1) | 12 of 12 addresses; 16 of 16 round cells | 4025 / 0 | ours | 4 of 4 | [0x63756e9f…](https://scan.bradbury.genlayer.com/tx/0x63756e9f2915be92ff3ac70a7170d5b790e79deb4f08fb49849d83586417a0ac) re-checked ✓ |
| A2 | Successful validator appeal | 5 → 7 → 47 | SKIP (2), A·VALIDATOR✓ (8), NORMAL (1) | not computed: simulator raised under the declared budget (47-seat round); post hoc (appealRounds 2): 48 of 48 | none | ours | 5 of 5 | [0xc97ef274…](https://scan.bradbury.genlayer.com/tx/0xc97ef274e7e8db6e0e28a22657d0d6ce9bf6a0a72799476809f7e7f352b5edff) re-checked ✓ |
| A3 | Ladder: validator appeal, then leader appeal | 5 → 7 → 47 | SKIP (2), A·VALIDATOR✓ (8), NORMAL (1) | not computed: simulator raised under the declared budget (47-seat round); post hoc (appealRounds 2): 48 of 48 | none | ours; 2nd step refused (CanNotAppeal) | 5 of 5 | [0x4200a716…](https://scan.bradbury.genlayer.com/tx/0x4200a7166c6df623fcfdab20ce29186551b86219b55bb724a37063615d7fb1de) re-checked ✓ |
| A4 | Successful leader-timeout appeal (third-party appellant) | 1 → – → 4 | SKIP (2), A·LT✓ (12), LT 150 prev NORMAL (7) | 5 of 5 addresses; 5 of 5 round cells | 1975 / 0 | third party | 5 of 5 | [0x9b5d6770…](https://scan.bradbury.genlayer.com/tx/0x9b5d67701cdfb47613b2434a1443766e51c90acbf5eadc2dbaa78099f19218ac) re-checked ✓ |
| A5 | Chained unsuccessful leader-timeout appeals (third party) | 1, then 4 × [–, 1] | LT 50% (5), then 4 × [A·LT✗ (13), LT 50 prev A·BOND (6)] | 5 of 5 addresses; 5 of 5 round cells | none | third party | 3 of 3 | [0x7e7947db…](https://scan.bradbury.genlayer.com/tx/0x7e7947db95800b105199e683faf93d2a1fbfadfe425d9d745a520437bfc9e289) re-checked ✓ |

**Unplanned repeats**

| ID | Path | Seats per round | Simulator labels (chain round types) | Fee credits chain = simulator | Leader penalty (chain / simulator) | Appellant | Registered checks | On chain |
|---|---|---|---|---|---|---|---|---|
| A1b | Repeat of A1 | 5 → – → 11 | SKIP (2), A·LEADER✓ (10), NORMAL (1) | 12 of 12 addresses; 16 of 16 round cells | 4025 / 0 | ours | 4 of 4 | [0xffe6a967…](https://scan.bradbury.genlayer.com/tx/0xffe6a967f84491d8ab616aaa17815f983dfac1c4f1b126ca515455f2232cbb54) re-checked ✓ |
| A2b | Repeat of A2 | 5 → 7 → 47 | SKIP (2), A·VALIDATOR✓ (8), NORMAL (1) | not computed: simulator raised under the declared budget (47-seat round); post hoc (appealRounds 2): 48 of 48 | none | ours | 5 of 5 | [0x264423f9…](https://scan.bradbury.genlayer.com/tx/0x264423f9bf0a2886a0d223740a528591c427a551abdc5df81f0ee1404beda773) re-checked ✓ |
| A4b | Repeat of A4 | 1 → – → 4 | SKIP (2), A·LT✓ (12), LT 150 prev NORMAL (7) | 5 of 5 addresses; 5 of 5 round cells | 1975 / 0 | third party | 5 of 5 | [0xab0d0fff…](https://scan.bradbury.genlayer.com/tx/0xab0d0fffd6af3a029beaf3b8e700ab78743dd761f358717ba3f9484637c4b542) re-checked ✓ |

**Observed before registration (smoke tests; not counted)**

| ID | Path | Seats per round | Simulator labels (chain round types) | Fee credits chain = simulator | Leader penalty (chain / simulator) | Appellant | Registered checks | On chain |
|---|---|---|---|---|---|---|---|---|
| smoke_T | Observed before registration: chained leader-timeout appeals | 1, then 4 × [–, 1] | LT 50% (5), then 4 × [A·LT✗ (13), LT 50 prev A·BOND (6)] | 5 of 5 addresses; 5 of 5 round cells | none | third party | 3 of 3 | [0x5244533a…](https://scan.bradbury.genlayer.com/tx/0x5244533ac5a31bf1bb8e6590d16562b2a83cef060bb9f6501493b43a1bacb9e5) re-checked ✓ |
| smoke_T2 | Observed before registration: successful leader-timeout appeal | 1 → – → 4 | SKIP (2), A·LT✓ (12), LT 150 prev NORMAL (7) | 5 of 5 addresses; 5 of 5 round cells | 1975 / 0 | third party | 5 of 5 | [0x6581aef7…](https://scan.bradbury.genlayer.com/tx/0x6581aef7b554dec20ccb4751689caafe10ee42754d8fc48cde3456ca7babee75) re-checked ✓ |
| smoke_S0 | Smoke: gate(start=accept), not appealed | 5 | NORMAL (1) | 5 of 5 addresses; 5 of 5 round cells | none | none | – | [0x400720a2…](https://scan.bradbury.genlayer.com/tx/0x400720a23825939af735a397322006dfc5ff15ca18c87941f2868dbf25240821) re-checked ✓ |
| smoke_U | Smoke: gate(start=reject), not appealed (third party did not appeal) | 5 | NORMAL (1) | 5 of 5 addresses; 5 of 5 round cells | none | none | – | [0x47610e54…](https://scan.bradbury.genlayer.com/tx/0x47610e54e545bb6308e5ff79a44f03e2a7d049a4369e87a78b34695ef3fb8967) re-checked ✓ |

"Registered checks" counts the six checks named in DESIGN.md §5 that apply to the path. "–" in the seats column marks a leader or leader-timeout appeal: there is no jury on chain (the simulator uses an all-NA placeholder round). Round-type codes in brackets are the chain's last `RoundTypeAssigned`; every one matched the pre-registered hypothesis.

### Findings

1. **Fee credits match the simulator exactly where it can read the record, including on successful appeals** (the penalty side differs, finding 2). `ValidatorFeeDistributed` credits equal the simulator's per address and per round on the successful leader appeal (A1, repeat A1b), the successful leader-timeout appeal (A4, repeat A4b) and four chained unsuccessful leader-timeout appeals (A5), with all invariants passing; so do the unplanned paths recorded before registration (smoke_T, nine rounds; smoke_T2).
2. **Bradbury charges a leader correction that the simulator's main branch (101c31e) does not yet model; open PR #37 adds it.** On every successful leader-type appeal (A1 and A4 registered, A1b and A4b repeats: 4 of 4, and smoke_T2 before registration) the settlement emits `ValidatorPenaltyRecorded` on the round-0 leader and `LeaderCorrectionCharged(appellantBonus, gainBound)`: 4025 = 3450 + 575 on a 2300-bond leader appeal, 1975 = 1650 + 325 on an 1100-bond leader-timeout appeal; `appellantBonus` equals the appellant's profit. Main gives those leaders `slashed = 0, burned = 0` and charges the reward to the sender. Simulator PR #37 (branch `codex/coalition-economic-invariants`, tip `2472e41`, 9 Oct 2026; not in main, with an open-PR merge ref) adds an opt-in "owner-funded negative fees" settlement with `LEADER_CORRECTIONS = {APPEAL_LEADER_SUCCESSFUL, APPEAL_LEADER_TIMEOUT_SUCCESSFUL}` and a charge of correction bonus + `other_gain_bound`, which matches the chain's event one for one. **Post hoc** (decided after the data), we ran our five records through PR #37 ([compare-pr37.json](data/bradbury/compare-pr37.json)): it charges the same leader every time, and the correction bonus it computes itself (3450, 1650) equals the chain's `appellantBonus`. PR #37 takes `other_gain_bound` as a committed input, so it does not explain the 575 / 325 part; with the chain's value supplied the total equals the chain's penalty (a consistency check only). The two values fit bond ÷ 4, plus half the leader allocation (50) for the timeout case (575 = 2300 / 4; 325 = 1100 / 4 + 50), but two data points do not establish a rule: this stays an open question, and so does where that part goes (`tools/burns.cjs` found no burn event on those leaders in blocks 832000–832934). Successful **validator** appeals carry no correction, matching PR #37's note that no original committee is penalised solely because a validator appeal succeeded; their appellant profit (2100) is paid from a source we did not identify. Our first comparison read only fee credits and showed these leaders as "0 = 0"; the final audit caught it (REVIEWS.md §2). [Draft issue 01](issues/01-leader-penalty-on-successful-appeal.md).
3. **The appealed round's fee credits are skipped, as the simulator predicts.** In every successful appeal the original round got no fee credits and the chain marked it round type 2 (SKIP): 5 seats in A1, A2, A3 and repeats; the timed-out leader in A4 (who was, in addition, penalised as in finding 2).
4. **The appellant gets 2.5 × the bond back,** equal to the simulator's appellant earnings where it ran: 5750 on 2300 (A1, A1b), 2750 on 1100 (A4, A4b, paid to the third party), and 3500 on 1400 (A2, A2b, A3; checked against the simulator only post hoc). Failed bonds were forfeited and split as the simulator says (A5).
5. **The 150% leader fee after a successful leader-timeout appeal is real:** the new leader got 150 (1.5 × 100) plus 200 as a validator; the induced round was the same committee minus the timed-out leader (4 seats).
6. **After a successful validator appeal Bradbury re-executes with 47 seats** (A2, A2b, A3). 47 is `NORMAL_ROUND_SIZES[3]` (the round-6 size) in the simulator's own table, whereas its labels for this path put the re-execution at normal-round index 1 (11 seats); it is also about the size of the active set (48 validators seen). Which rule produced 47 is not established. The chain also paid that round beyond the transaction's declared budget (declared `appealRounds = 0`, raised to 1 by our harness for the one unfunded appeal). Under that budget the simulator raises "Fee pot overdrawn: credits (14400) exceed pot (9750)", so these registered transactions are **not exact**. *Post hoc* (we changed the setting after seeing the result), with `appealRounds ≥ 2` the simulator reproduces every validator credit (48 of 48 addresses and 59 of 59 (round, address) cells per transaction) ([compare-posthoc.json](data/bradbury/compare-posthoc.json)). [Draft issue 02](issues/02-47-seat-round-after-successful-validator-appeal.md).
7. **The chain then refused a further appeal in the one case tried (A3).** A3's registered second step, a leader appeal on the 47-seat UNDETERMINED outcome, was refused: `estimateLatestAppealCharge` reverted with `CanNotAppeal()` and `canAppeal` was false by 22:05:41 UTC, about 9.5 minutes before the deadline (22:15:16 UTC). Logged as "path not reached". A plausible reason, not verified: the next round would need more validators than the network has (48 distinct seen). [Draft issue 03](issues/03-cannotappeal-after-47-seat-round.md).
8. **Round types are written twice** (documentation). At appeal start the chain assigns the unsuccessful code (9, 11, 13) and on success rewrites it (8, 10, 12) and the appealed round to 2. Every code we saw (11 of the 12 in the pre-registered hypothesis; code 3 did not occur) matched on the final assignment. [Draft issue 05](issues/05-round-types-written-twice.md).
9. **A third-party appellant** appeals every leader timeout within seconds and chains appeals (section below).
10. **The appeal window is not reset by an appeal:** `appealDeadline` moved only by the appeal's processing time, 9–38 s for a single appeal and 75–78 s per link on A5.
11. **Every stored log re-checked against the chain, keyless:** 12 of 12 transactions FINALIZED, every decoded log identical on re-fetch and present in its raw EVM receipt with the right topic0 and txId topic (`tools/verify.cjs`, `data/bradbury/verify.json`). Net cost of everything, smoke tests included: 0.0014 test GEN (the funding parts of fees and appeals are refunded).
12. **Smaller notes.** `UnifiedBudgetRefund` was emitted three times with identical values on every validator-appeal path (A2, A2b, A3), extending Mutu-s's F7 (twice on S3); indexers that sum it will triple-count ([draft issue 04](issues/04-triple-unifiedbudgetrefund.md)). Only Mutu-s's SDK header (`# v0.4.0`, `py-genlayer:kzybg95x…`) deployed our contract on Bradbury; the Studio header and `py-genlayer:latest` ended FINISHED_WITH_ERROR. With leader 100, our slow leader was timed out 77 s after activation.

## For GenLayer (draft issues)

| # | Observed on Bradbury | Simulator (101c31e) says | Evidence | Severity guess |
|---|---|---|---|---|
| 1 | Leader correction charged on successful leader / leader-timeout appeals: `ValidatorPenaltyRecorded` + `LeaderCorrectionCharged`, penalty = appellantBonus + gainBound (4025 = 3450 + 575; 1975 = 1650 + 325); appellantBonus = the appellant's profit | main 101c31e: no penalty (`slashed = burned = 0`), reward charged to the sender; open PR #37: the same leader charged, same bonus (post hoc) | A1 settlement EVM tx `0x036c0f95…f944`, block 832636, logs 1–2; A4 `0x37fbde71…d82b`, block 832646, logs 1–2; 3 more in issue 01 | main lags the deployed contracts; open PR #37 models it (post-hoc run in issue 01) |
| 2 | Re-execution after a successful validator appeal has 47 seats (rule not established) and is funded beyond the declared budget | labels imply 11 seats; raises "Fee pot overdrawn" under the declared budget (appealRounds 0, raised to 1 for the appeal) | A2 `TransactionReceiptProposed` EVM tx `0xc6cbd5db…ff4c`, block 832157, log 4 | medium |
| 3 | `CanNotAppeal()` on that round's UNDETERMINED outcome | leader appeal allowed from UNDETERMINED | A3 txId `0x4200a716…1de`, refused by 22:05:41 UTC, deadline 1796508916 (22:15:16 UTC) | low–medium |
| 4 | `UnifiedBudgetRefund` emitted 3× with identical values on validator-appeal paths | (not modelled) | A2 EVM txs `0x1fc509b4…` log 56, `0xcd186e1a…` log 0, `0xee848eb6…` log 0 | low |
| 5 | Round types written provisionally as unsuccessful, then rewritten | final labels match | A1 round 1: 11 at block 832139, 10 at 832196 | documentation |

Each row has a full draft in [issues/](issues/) (draft issues, not bug reports: row 1 is most likely GenLayer's own design, still unmerged in the simulator; row 5 is documentation), with repro commands. **None has been opened.**

## The third-party appellant

`0xD20EA26E2A59e9b3be5d91AF7668DcaefE68De7d`, an account holding about 1,000,000 test GEN, appealed every leader timeout we produced within 3–11 seconds, depositing exactly the minimum bond, and chained appeals while the new leaders kept timing out (bonds 1030 → 2230 → 4630 → 9430 on smoke_T; 1100 → 2300 → 4700 → 9500 on A5). It did not appeal UNDETERMINED or ACCEPTED transactions (smoke_U, smoke_S0, A1, A2). We do not know who runs it.

## Effects on others

All of this used test GEN on a testnet, but it did touch other parties:

- **Five validators were charged the leader correction** although they followed the rule by their own clock: the round-0 leaders of A1 (`0x2fd8b3Ce…aD9`, 4025) and A1b (`0xDE5BBCfC…7e44`, 4025), whose valid results our clock made the committee reject, and of A4 (`0x47aE0f52…49dA`, 1975), A4b (`0x6Eb53260…53ec`, 1975) and smoke_T2 (`0x860f65B8…B225`, 1975), whom our `slow()` made time out on purpose. The original-round validators of every successful appeal also received no fee credits for that round.
- **The third-party appellant lost eight bonds**: 1100 + 2300 + 4700 + 9500 on A5, which we designed knowing it would appeal and lose, and 1030 + 2230 + 4630 + 9430 on smoke_T.

We offer this list to GenLayer with the report above.

## Method

- **Network:** Bradbury testnet through `rpc.testnet-chain.genlayer.com` (chain 4221, which Clarke shares; Bradbury is identified by genlayer-js `testnetBradbury` and its consensus contracts, e.g. ConsensusMain `0x0f4F…0926`), genlayer-js 2.2.0. `GENPerTimeUnit` read on the day: 1 wei, so every amount is in time units.
- **Fees:** leader 100 / validator 200 time units, rotations [0], one contract instance per scenario.
- **Appellant:** a separate fresh test key (`0x4675…78D4`, 0.05 GEN from the test wallet), so the appellant's return is visible and not a self-transfer.
- **Guards** (`tools/appeal.cjs`): appeal only from the expected status, at least 120 s after the flip, never with less than 5 minutes before `appealDeadline`; appeal value capped at 0.01 GEN.
- **Measurement:** every log that carries the transaction id in topic 1 or 2, unfiltered, with block timestamps (`data/bradbury/events/`); 5–11 logs per transaction were not decoded (A1 7 of 135, A4 6 of 92, A2/A3 11 of 276, A5 5 of 166), because their topic0 is not in the event-ABI table reused from Mutu-s (`tools/mutu/topics.json`); 8 distinct topic0s, with per-transaction counts in `verify.json`. They are kept raw and checked against the receipts, and none of them is needed for the vote record or the fee comparison. The vote record is rebuilt from `TransactionReceiptProposed`, `AppealStarted`, `VoteRevealed`, `TransactionActivated`, `TransactionLeaderTimeout` and `BondDeposited` (encoding from Mutu-s), fed to `process_transaction`, and compared per address and per (round, address) with `ValidatorFeeDistributed`, every committee member listed with zeros; penalties (`ValidatorPenaltyRecorded`, `LeaderCorrectionCharged`) are compared with the simulator's `slashed + burned`. Appellants are read from the chain.
- **Pre-registration:** DESIGN.md was pushed publicly at 21:44:03 UTC on 5 Dec (GitHub push event for commit `bfed576`), before the first counted transaction (A1, block 832039, 21:44:17 UTC). The A4 and A5 paths had already been seen in smoke tests (smoke_T at 21:25 and smoke_T2 at 21:39 UTC, which calibrated A4's timing); DESIGN §8 lists them, every change after the first version (6d644f5, 21:18 UTC) and every uncounted transaction.
- **What was decided after the data:** the binary checks script (`tools/checks.py`, first committed with the data; its two extra checks are marked as not registered), the penalty comparison, the leader-appeal placeholder size (now the simulator's `APPEAL_ROUND_SIZES`; payouts unchanged), the post-hoc budget run, the PR #37 run (`tools/compare_pr37.py`), the appellant check on A2/A3 (3500 on 1400), and the repeats A1b, A2b, A4b.

## Limits

- Bradbury on one day (all 12 transactions sent 21:23–21:57 UTC on 5 Dec 2026); one to three transactions per path, smoke tests included. Nothing about mainnet or Clarke.
- Induced appeals (see above). The original committee was right by its own clock.
- The simulator models time-unit fees only; execution budget, receipt and storage fees are reported, not compared. Burn events that carry no transaction id (`ValidatorFeePenaltyBurned`, `BurnAccrued`, …) were scanned over blocks 832000–832934; none concerns the penalised leaders.
- At 1 wei per time unit every amount is economically negligible; the parity is about the rules, not the money.
- A1b, A2b and A4b are unplanned repeats added after the first runs succeeded, reported apart from the five registered runs.

## Reproduce

```bash
git clone https://github.com/brilliantnodes/appeal-ladder && cd appeal-ladder
npm install                      # genlayer-js 2.2.0, viem, ethers
git clone https://github.com/genlayerlabs/genlayer-fee-distribution-simulator vendor/sim && git -C vendor/sim checkout 101c31e
python3 -m venv .venv && .venv/bin/pip install -r vendor/sim/requirements.txt pytest
.venv/bin/python -m pytest -q tests                               # contract logic and comparison regressions
(cd vendor/sim && ../../.venv/bin/python ../../tools/predict.py)  # predictions
node tools/verify.cjs            # keyless re-check of every stored log against the chain
node tools/analyze.cjs           # re-fetch every log (read-only)
(cd vendor/sim && NET=bradbury ../../.venv/bin/python ../../tools/compare.py)
(cd vendor/sim && POSTHOC_APPEAL_ROUNDS=2 NET=bradbury ../../.venv/bin/python ../../tools/compare.py A2 A2b A3)   # post hoc
git clone https://github.com/genlayerlabs/genlayer-fee-distribution-simulator vendor/sim37 && git -C vendor/sim37 fetch origin pull/37/head && git -C vendor/sim37 checkout 2472e41
(cd vendor/sim37 && NET=bradbury ../../.venv/bin/python ../../tools/compare_pr37.py)   # post hoc: simulator PR #37 (leader correction)
node tools/burns.cjs             # search for burn events in the settlement transactions
python3 tools/checks.py && python3 tools/fill_readme.py && python3 tools/make_page.py
```

Sending your own transactions needs a funded Bradbury key in `secrets/key.json` (encrypted JSON keystore, git-ignored) and `secrets/appellant.json` for the appellant.

## Files

- `contracts/appeal_ladder.py`: the clock-switch contract (`gate`, `slow`, `det`).
- `tools/`: deploy, send, appeal (with guards), analyze, compare, checks, predict, verify, burns, fill_readme, make_page; `tools/mutu/`: Mutu-s's decoder and event table (MIT).
- `data/predictions.json`: simulator predictions on idealised records, registered before the runs.
- `data/bradbury/`: `state.json` (every transaction, appeal and contract), `ledger.jsonl`, `events/` (decoded logs with timestamps), `compare.json`, `compare-posthoc.json`, `compare-pr37.json` (post hoc, simulator PR #37 at 2472e41), `checks.json`, `verify.json`, `burns.json`.
- `data/studio/`: the Studio dry run of the clock switch, with consensus histories. `data/mutu-replay/`: our comparison re-run on Mutu-s's events (reproduces his 6 of 7).
- `reviews/`: the independent design review and final audit; `REVIEWS.md`: what changed. `issues/`: draft reports for GenLayer.
- `docs/`: the results page.

## Credit

Method, event decoding and the vote-record encoding: Mutu-s (0xHub)/genlayer-fee-sim-testnet (MIT), whose "Not covered" list (3 Dec 2026) defined this gap. Simulator: GenLayer Labs (MIT). Reviews by separate AI review agents. Our code: MIT ([LICENSE](LICENSE)); see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Test GEN only. A fresh test key used for nothing else.
