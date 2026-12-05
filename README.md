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

RESULTS_TABLE

### Findings

FINDINGS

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
