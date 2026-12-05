# Draft issue (not opened): the simulator's main branch (101c31e) does not yet model the leader correction that Bradbury charges; open PR #37 adds it

**Repo:** genlayerlabs/genlayer-fee-distribution-simulator (at `101c31e`) · **Network:** Bradbury testnet, chain 4221, 5 Dec 2026
**Kind:** the main branch lags the deployed contracts. This is most likely GenLayer's own design, already modelled in open PR #37 (branch `codex/coalition-economic-invariants`, tip `2472e41`, 9 Oct 2026); the request is to merge or document it, and to say how `gainBound` is set. Value at testnet prices is negligible (GENPerTimeUnit = 1 wei).

## Observed

On every successful leader appeal and successful leader-timeout appeal we observed (A1, A4 and repeats A1b, A4b: 4 of 4; plus smoke_T2, sent before our design was registered), the settlement transaction emits, indexed by the GenLayer txId:

- `ValidatorPenaltyRecorded(txId, round=0, validator=<round-0 leader>, penaltyAmount)`
- `LeaderCorrectionCharged(txId, sourceRound=0, leader=<same>, sourceRotation=0, appellantBonus, gainBound)`

with `penaltyAmount = appellantBonus + gainBound`, and `appellantBonus` equal to the appellant's profit (`AppealerRewardsWithdrawn.profitAmount`, = 1.5 × bond). That the penalty funds the profit is our inference; we did not compute the sender's net cost on chain.

| Path | GenLayer txId | Settlement EVM tx (block, log index) | Penalised leader | penalty | appellantBonus | gainBound |
|---|---|---|---|---|---|---|
| leader appeal | 0x63756e9f…a0ac | 0x036c0f95…f944 (832636, logs 1–2) | 0x2fd8b3Ce…aD9 | 4025 | 3450 | 575 |
| leader appeal (repeat) | 0xffe6a967…bb54 | 0x8bc054f6…cba5 (832692, logs 1–2) | 0xDE5BBCfC…7e44 | 4025 | 3450 | 575 |
| leader-timeout appeal | 0x9b5d6770…18ac | 0x37fbde71…d82b (832646, logs 1–2) | 0x47aE0f52…49dA | 1975 | 1650 | 325 |
| leader-timeout appeal (repeat) | 0xab0d0fff…b542 | 0xd1842766…ec50 (832713, logs 1–2) | 0x6Eb53260…53ec | 1975 | 1650 | 325 |
| leader-timeout appeal | 0x6581aef7…ee75 | 0x164a764d…706d (832527, logs 1–2) | 0x860f65B8…B225 | 1975 | 1650 | 325 |

Budgets: leader 100 / validator 200 time units, rotations [0]; bonds 2300 (leader appeal) and 1100 (leader-timeout appeal).
Scanning blocks 832000–832934 for `ValidatorFeePenaltyBurned`, `ForfeitedRewardsBurned`, `SharelessFeesBurned` and `BurnAccrued` found none on these leaders (only two epoch-level `BurnAccrued` pairs, at 832370 and 832721), so where the `gainBound` part goes is not visible to us.

On successful **validator** appeals (txIds 0xc97ef274…dff, 0x264423f9…a773, 0x4200a716…1de) there is no such event, although the appellant's profit (2100) is also paid.

## Simulator main (101c31e) says

`process_transaction` on the exact same vote records gives those leaders `slashed = 0` and `burned = 0`, and charges the appellant's reward to the sender (leader appeal: sender cost 8350, earned back 2600). Labels: SKIP_ROUND, APPEAL_LEADER_SUCCESSFUL / APPEAL_LEADER_TIMEOUT_SUCCESSFUL, then NORMAL_ROUND / LEADER_TIMEOUT_150_PREVIOUS_NORMAL_ROUND. All `ValidatorFeeDistributed` credits match exactly; only the penalty side differs.

## Open PR #37 (post hoc)

PR #37 adds `simulate_owner_funded_fees` (`src/fee_simulator/core/owner_liability.py`), which charges the original leader `appellant bonus + other_gain_bound` on `APPEAL_LEADER_SUCCESSFUL` and `APPEAL_LEADER_TIMEOUT_SUCCESSFUL`. We ran it **after** seeing the results (not pre-registered), with `tools/compare_pr37.py` on the same records, supplying each chain `gainBound` as `other_gain_bound`:

| Run | Same leader charged | appellantBonus chain / PR #37 | total chain / PR #37 |
|---|---|---|---|
| A1 | yes | 3450 / 3450 | 4025 / 4025 |
| A1b | yes | 3450 / 3450 | 4025 / 4025 |
| A4 | yes | 1650 / 1650 | 1975 / 1975 |
| A4b | yes | 1650 / 1650 | 1975 / 1975 |
| smoke_T2 | yes | 1650 / 1650 | 1975 / 1975 |

So PR #37 explains who is charged and the bonus part. It does **not** explain the 575 / 325 part: in PR #37 `other_gain_bound` is a committed input, so the equal totals only show consistency. How the deployed contract derives `gainBound` (575 for bond 2300, 325 for bond 1100) is the open question. The values fit bond ÷ 4, plus half the leader allocation (50) in the timeout case (575 = 2300 / 4; 325 = 1100 / 4 + 50), but two data points cannot establish a rule.

## Reproduce

```bash
git clone https://github.com/brilliantnodes/appeal-ladder && cd appeal-ladder
npm install
git clone https://github.com/genlayerlabs/genlayer-fee-distribution-simulator vendor/sim && git -C vendor/sim checkout 101c31e
python3 -m venv .venv && .venv/bin/pip install -r vendor/sim/requirements.txt
(cd vendor/sim && NET=bradbury ../../.venv/bin/python ../../tools/compare.py A1 A4)   # see "penalties" in data/bradbury/compare.json
# post hoc, PR #37:
git clone https://github.com/genlayerlabs/genlayer-fee-distribution-simulator vendor/sim37 && git -C vendor/sim37 fetch origin pull/37/head && git -C vendor/sim37 checkout 2472e41
(cd vendor/sim37 && NET=bradbury ../../.venv/bin/python ../../tools/compare_pr37.py)   # writes data/bradbury/compare-pr37.json
```

## Note on how these appeals were produced

The appeals were induced with a public clock rule in the contract (the original committee rejected or timed out by design), so the penalised leaders did nothing wrong by their own clock. Whether the correction should apply when the original leader followed the rule correctly is worth stating in the specification.
