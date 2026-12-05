# Draft issue (not opened): after a successful validator appeal Bradbury re-executes with 47 seats (NORMAL_ROUND_SIZES[3]) and funds it beyond the declared budget

**Repo:** genlayer-fee-distribution-simulator (`101c31e`) / consensus · **Network:** Bradbury, 5 Dec 2026 · **Severity guess:** medium (committee sizing and budget accounting differ from the specification).

## Observed

Three successful validator appeals (txIds 0xc97ef274…5edff, 0x264423f9…a773, 0x4200a716…1de): round 0 (5 seats) ACCEPTED, appeal jury of 7 overturns it, then the re-execution round's `TransactionReceiptProposed` lists **47 validators** (e.g. EVM tx 0xc6cbd5db…ff4c, block 832157, log 4). We saw 48 distinct validators across all our transactions, so 47 is also about the size of the active set; which rule produced it is not established. The 47-seat round was paid in full (leader 300, 46 × 200) although the transaction declared `appealRounds = 0` and the appellant paid only the bond plus `getAppealCharge` funding.

## Simulator says

47 is `NORMAL_ROUND_SIZES[3]` (the round-6 size) in `protocol/constants.py`; the labels for this path (SKIP_ROUND, APPEAL_VALIDATOR_SUCCESSFUL, NORMAL_ROUND) put the re-execution at normal-round index 1 (11 seats). Fed the exact record with the transaction's declared budget (`appealRounds = 0`, raised to 1 by our harness for the one unfunded appeal), `process_transaction` raises `ValueError('Fee pot overdrawn: credits (14400) exceed pot (9750)')`. With `appealRounds >= 2` (a post-hoc setting, not what the transaction declared) it reproduces every validator payout (48 of 48 addresses, 59 of 59 (round, address) cells) and pays the appellant 3500.

## Reproduce

```bash
git clone https://github.com/brilliantnodes/appeal-ladder && cd appeal-ladder && npm install
git clone https://github.com/genlayerlabs/genlayer-fee-distribution-simulator vendor/sim && git -C vendor/sim checkout 101c31e
python3 -m venv .venv && .venv/bin/pip install -r vendor/sim/requirements.txt
(cd vendor/sim && NET=bradbury ../../.venv/bin/python ../../tools/compare.py A2)                          # raises
(cd vendor/sim && POSTHOC_APPEAL_ROUNDS=2 NET=bradbury ../../.venv/bin/python ../../tools/compare.py A2)  # matches
```
