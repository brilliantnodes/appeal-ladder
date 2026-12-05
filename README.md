# Appeal Ladder

**Successful appeals on GenLayer's Bradbury testnet, checked address by address against the official fee simulator.**

Brilliant Nodes · GenLayer portal: Validator → Gas Fees Simulator Tests · 5–6 December 2026

Results page: https://brilliantnodes.github.io/appeal-ladder/ · Design note (registered before the first counted transaction): [DESIGN.md](DESIGN.md) · Reviews: [REVIEWS.md](REVIEWS.md)

## The question

GenLayer's [fee distribution simulator](https://github.com/genlayerlabs/genlayer-fee-distribution-simulator) (commit `101c31e`) is the reference specification of how fees, appeal bonds and appellant rewards are split. The best on-chain check so far, [Mutu-s (0xHub)/genlayer-fee-sim-testnet](https://github.com/Mutu-s/genlayer-fee-sim-testnet) (3 Dec 2026), matched it exactly on Bradbury for normal rounds, failed appeals, a voided appeal and a leader timeout. It could not reach **successful appeals**: its contract could never change its own outcome.

So we asked: **when an appeal actually overturns a decision, do the deployed contracts pay what the simulator says?**

## How an appeal is made to succeed: a public clock

`contracts/appeal_ladder.py` has a method `gate(label, flips, start)`. Every validator reads the current UTC time from Cloudflare's public `/cdn-cgi/trace` and accepts only if the mode at its own clock is "accept". The mode starts as `start` and toggles at the unix times in `flips`, which are written into the transaction itself. The original committee votes before the flip; the appeal jury votes after it. Anyone can see on chain why each vote went the way it did, and no server of ours is involved.

A second method, `slow(label, slow_until, hold)`, makes only the first leader overrun its deadline, to reach the leader-timeout appeal paths.

These are **induced** successful appeals. They are successful in the protocol's own record (real Bradbury validators, real votes, `AppealBondResolved.success = true`), but the overturn follows a rule committed in advance and the appellant knew the outcome. They test **fee accounting on the successful paths**, not whether appeals correct a faulty majority.

## Results

**Headline:** registered transactions exact: **5 of 8**; binary checks passed: **39 of 42**; payouts equal (per address, where the simulator ran): **39 of 39**; successful appeals observed: **7**.

| ID | Path | Seats per round | Simulator labels (chain round types) | Payouts chain = simulator | Appellant | Checks passed | On chain |
|---|---|---|---|---|---|---|---|
| A1 | Successful leader appeal | 5 → – → 11 | SKIP (2), A·LEADER✓ (10), NORMAL (1) | 12 of 12 addresses; 16 of 16 round cells | ours | 4 of 4 | [0x63756e9f…](https://scan.bradbury.genlayer.com/tx/0x63756e9f2915be92ff3ac70a7170d5b790e79deb4f08fb49849d83586417a0ac) re-checked ✓ |
| A1b | Repeat of A1 | 5 → – → 11 | SKIP (2), A·LEADER✓ (10), NORMAL (1) | 12 of 12 addresses; 16 of 16 round cells | ours | 4 of 4 | [0xffe6a967…](https://scan.bradbury.genlayer.com/tx/0xffe6a967f84491d8ab616aaa17815f983dfac1c4f1b126ca515455f2232cbb54) re-checked ✓ |
| A2 | Successful validator appeal | 5 → 7 → 47 | SKIP (2), A·VALIDATOR✓ (8), NORMAL (1) | simulator could not run (committee 47 vs 11); per-seat rules match | ours | 6 of 7 | [0xc97ef274…](https://scan.bradbury.genlayer.com/tx/0xc97ef274e7e8db6e0e28a22657d0d6ce9bf6a0a72799476809f7e7f352b5edff) re-checked ✓ |
| A2b | Repeat of A2 | 5 → 7 → 47 | SKIP (2), A·VALIDATOR✓ (8), NORMAL (1) | simulator could not run (committee 47 vs 11); per-seat rules match | ours | 6 of 7 | [0x264423f9…](https://scan.bradbury.genlayer.com/tx/0x264423f9bf0a2886a0d223740a528591c427a551abdc5df81f0ee1404beda773) re-checked ✓ |
| A3 | Ladder: validator appeal, then leader appeal | 5 → 7 → 47 | SKIP (2), A·VALIDATOR✓ (8), NORMAL (1) | simulator could not run (committee 47 vs 11); per-seat rules match | ours; 2nd step refused (CanNotAppeal) | 6 of 7 | [0x4200a716…](https://scan.bradbury.genlayer.com/tx/0x4200a7166c6df623fcfdab20ce29186551b86219b55bb724a37063615d7fb1de) re-checked ✓ |
| A4 | Successful leader-timeout appeal (third-party appellant) | 1 → – → 4 | SKIP (2), A·LT✓ (12), LT 150 prev NORMAL (7) | 5 of 5 addresses; 5 of 5 round cells | third party | 5 of 5 | [0x9b5d6770…](https://scan.bradbury.genlayer.com/tx/0x9b5d67701cdfb47613b2434a1443766e51c90acbf5eadc2dbaa78099f19218ac) re-checked ✓ |
| A4b | Repeat of A4 | 1 → – → 4 | SKIP (2), A·LT✓ (12), LT 150 prev NORMAL (7) | 5 of 5 addresses; 5 of 5 round cells | third party | 5 of 5 | [0xab0d0fff…](https://scan.bradbury.genlayer.com/tx/0xab0d0fffd6af3a029beaf3b8e700ab78743dd761f358717ba3f9484637c4b542) re-checked ✓ |
| A5 | Chained unsuccessful leader-timeout appeals (third party) | 1, then 4 × [–, 1] | LT 50% (5), then 4 × [A·LT✗ (13), LT 50 prev A·BOND (6)] | 5 of 5 addresses; 5 of 5 round cells | third party | 3 of 3 | [0x7e7947db…](https://scan.bradbury.genlayer.com/tx/0x7e7947db95800b105199e683faf93d2a1fbfadfe425d9d745a520437bfc9e289) re-checked ✓ |
| smoke_T | Observed before registration: chained leader-timeout appeals | 1, then 4 × [–, 1] | LT 50% (5), then 4 × [A·LT✗ (13), LT 50 prev A·BOND (6)] | 5 of 5 addresses; 5 of 5 round cells | third party | 3 of 3 | [0x5244533a…](https://scan.bradbury.genlayer.com/tx/0x5244533ac5a31bf1bb8e6590d16562b2a83cef060bb9f6501493b43a1bacb9e5) re-checked ✓ |
| smoke_T2 | Observed before registration: successful leader-timeout appeal | 1 → – → 4 | SKIP (2), A·LT✓ (12), LT 150 prev NORMAL (7) | 5 of 5 addresses; 5 of 5 round cells | third party | 5 of 5 | [0x6581aef7…](https://scan.bradbury.genlayer.com/tx/0x6581aef7b554dec20ccb4751689caafe10ee42754d8fc48cde3456ca7babee75) re-checked ✓ |

"–" marks a leader or leader-timeout appeal: there is no jury on chain (the simulator uses an all-NA placeholder round). Round-type codes in brackets are the chain's last `RoundTypeAssigned`; every one matched the pre-registered hypothesis.

### Findings

1. **Where the simulator can read the record, the chain pays exactly what it says, including on successful appeals.** The successful leader appeal (A1, A1b), the successful leader-timeout appeal (A4, A4b) and four chained unsuccessful leader-timeout appeals (A5) match address by address and round by round, and all invariants pass. So do the two unplanned paths recorded before registration (smoke_T, nine rounds; smoke_T2).
2. **The appealed round is skipped, as the simulator predicts.** In every successful appeal the original round's validators were paid nothing for that round and the chain marked it round type 2 (SKIP): 5 seats in A1, A2 and A3, the timed-out leader in A4. This was the key falsifiable prediction (DESIGN §4).
3. **The appellant gets 2.5 × the bond back.** `AppealBondResolved.returnAmount` was exactly bond × 5 // 2 on every successful appeal: 5750 on a 2300 bond (A1), 3500 on 1400 (A2, A3), 2750 on 1100 (A4, paid to the third party). Failed bonds were forfeited and split as the simulator says (A5: the next leader gets half).
4. **The 150% leader fee after a successful leader-timeout appeal is real:** the new leader got 150 (1.5 × 100) plus 200 as a validator; the induced round was the same committee minus the timed-out leader (4 seats).
5. **New: after a successful validator appeal, Bradbury re-executes with 47 seats, not the 11 in the simulator's round-size table** (A2, A2b and A3). That is almost the whole active set: we saw 48 distinct validators across all our transactions. The simulator cannot process such a record (it raises "Fee pot overdrawn: credits (14400) exceed pot (9750)"), so these transactions are not counted as exact. The chain's per-seat payments still follow the simulator's per-seat rules on every seat (skipped round 0, jurors 200 each, leader 300 and members 200).
6. **New: the chain then refuses any further appeal.** A3's registered second step (a leader appeal on the 47-seat UNDETERMINED outcome) was refused with `CanNotAppeal()`; logged as "path not reached". A plausible reason, not verified: the next round would need more validators than the network has.
7. **New: round types are written twice.** At appeal start the chain assigns the *unsuccessful* type (9, 11, 13); on success it rewrites it to the successful one (8, 10, 12) and rewrites the appealed round to 2. Every code we saw (11 of the 12 in the hypothesis; code 3 did not occur) matched it.
8. **New: a third-party appellant** (section below) appeals every leader timeout within seconds and chains appeals.
9. **The appeal window is not reset by an appeal:** `appealDeadline` moved only by the appeal's processing time (8–27 s), confirming the design review's reading.
10. **Every stored log re-checked against the chain:** 12 of 12 transactions FINALIZED with identical logs (`tools/verify.cjs`, `data/bradbury/verify.json`). Net cost of everything, smoke tests included: 0.0014 test GEN (the funding parts of fees and appeals are refunded).
11. **Smaller notes.** `UnifiedBudgetRefund` was emitted three times with identical values on the validator-appeal paths (A2, A3), extending Mutu-s's F7 (twice on S3); indexers that sum it will triple-count. Only Mutu-s's SDK header (`# v0.4.0`, `py-genlayer:kzybg95x…`) deployed our contract on Bradbury; the Studio header and `py-genlayer:latest` ended FINISHED_WITH_ERROR. With leader 100, our slow leader was timed out 77 s after activation.


## The third-party appellant

`0xD20EA26E2A59e9b3be5d91AF7668DcaefE68De7d`, an account holding about 1,000,000 test GEN, appealed every leader timeout we produced within 3–8 seconds, depositing exactly the minimum bond, and chained appeals while the new leaders kept timing out (bonds 1030 → 2230 → 4630 → 9430 on smoke_T; 1100 → 2300 → 4700 → 9500 on A5). It did not appeal UNDETERMINED or ACCEPTED transactions (smoke_U, A1, A2). We do not know who runs it. Because of it, the leader-timeout paths were reached with someone else's appeals, which is also why its successful appeals are a clean test of the appellant reward (2.5 × bond, paid to a stranger).

## Method

- **Network:** Bradbury testnet (chain 4221) through `rpc.testnet-chain.genlayer.com`, genlayer-js 2.2.0. `GENPerTimeUnit` read on the day: 1 wei, so every amount below is in time units.
- **Fees:** leader 100 / validator 200 time units, rotations [0], one contract instance per scenario.
- **Appellant:** a separate fresh test key (`0x4675…78D4`, 0.05 GEN from the test wallet), so the appellant's return is visible and not a self-transfer.
- **Guards** (`tools/appeal.cjs`): appeal only from the expected status, at least 120 s after the flip, never with less than 5 minutes before `appealDeadline` (an appeal does not restart the 30-minute window); appeal value capped at 0.01 GEN.
- **Measurement:** every log carrying each transaction id, unfiltered, with block timestamps (`data/bradbury/events/`). The vote record is rebuilt from `TransactionReceiptProposed`, `AppealStarted`, `VoteRevealed`, `TransactionActivated`, `TransactionLeaderTimeout` and `BondDeposited` (encoding from Mutu-s), fed to the simulator's `process_transaction`, and compared per address and per (round, address) with `ValidatorFeeDistributed`, every committee member listed with zeros. Appellants are read from the chain. Round types are compared with the simulator's labels.
- **Pre-registration:** DESIGN.md was pushed publicly at 21:44:01 UTC on 5 Dec (commit `bfed576`), before the first counted transaction (21:44:14 UTC). Section 8 lists every change after the first version and every uncounted transaction.

## Limits

- Bradbury on one day; one or two transactions per path. Nothing about mainnet or Clarke.
- Induced appeals (see above). The original committee was right by its own clock.
- The simulator models time-unit fees only; execution budget, receipt and storage fees are reported, not compared. Burn and penalty events carry no transaction id and were not fetched.
- At 1 wei per time unit every amount is economically negligible; the parity is about the rules, not the money.
- A1b, A2b and A4b are repeats added after the first runs succeeded, to get n = 2; the design allowed repeats but did not name them.

## Reproduce

```bash
git clone https://github.com/brilliantnodes/appeal-ladder && cd appeal-ladder
npm install                      # genlayer-js 2.2.0, viem, ethers
git clone https://github.com/genlayerlabs/genlayer-fee-distribution-simulator vendor/sim && git -C vendor/sim checkout 101c31e
python3 -m venv .venv && .venv/bin/pip install -r vendor/sim/requirements.txt pytest
.venv/bin/python -m pytest -q tests                         # contract logic
(cd vendor/sim && ../../.venv/bin/python ../../tools/predict.py)  # predictions
node tools/analyze.cjs           # re-fetch every log from Bradbury (read-only)
(cd vendor/sim && NET=bradbury ../../.venv/bin/python ../../tools/compare.py)
python3 tools/checks.py && python3 tools/make_page.py
node tools/verify.cjs            # re-check every recorded transaction against the chain
```

Sending your own transactions needs a funded Bradbury key in `secrets/key.json` (encrypted JSON keystore, git-ignored) and `secrets/appellant.json` for the appellant.

## Files

- `contracts/appeal_ladder.py`: the clock-switch contract (`gate`, `slow`, `det`).
- `tools/`: deploy, send, appeal (with guards), analyze (all logs), compare (simulator), checks, predict, verify, make_page; `tools/mutu/`: Mutu-s's decoder and event table (MIT).
- `data/predictions.json`: simulator predictions on idealised records, registered before the runs.
- `data/bradbury/`: `state.json` (every transaction, appeal and contract), `ledger.jsonl`, `events/` (raw decoded logs), `compare.json`, `checks.json`, `verify.json`.
- `data/studio/`: the Studio dry run of the clock switch, with consensus histories.
- `reviews/design-review.md`: the independent design review; `REVIEWS.md`: what changed.
- `docs/`: the results page.

## Credit

Method, event decoding and the vote-record encoding: Mutu-s (0xHub)/genlayer-fee-sim-testnet (MIT), whose "Not covered" list (3 Dec 2026) defined this gap. Simulator: GenLayer Labs (MIT). Reviews by separate AI review agents. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Test GEN only. A fresh test key used for nothing else.
