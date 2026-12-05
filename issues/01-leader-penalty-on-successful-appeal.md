# Draft issue (not opened): successful leader / leader-timeout appeals penalise the original leader on chain; the simulator has no such penalty

**Repo:** genlayerlabs/genlayer-fee-distribution-simulator (at `101c31e`) · **Network:** Bradbury testnet, chain 4221, 5 Dec 2026
**Severity guess:** high for the specification (who funds the appellant's reward differs on every successful leader-type appeal); negligible value at testnet prices (GENPerTimeUnit = 1 wei).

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

## Simulator says

`process_transaction` on the exact same vote records gives those leaders `slashed = 0` and `burned = 0`, and charges the appellant's reward to the sender (leader appeal: sender cost 8350, earned back 2600). Labels: SKIP_ROUND, APPEAL_LEADER_SUCCESSFUL / APPEAL_LEADER_TIMEOUT_SUCCESSFUL, then NORMAL_ROUND / LEADER_TIMEOUT_150_PREVIOUS_NORMAL_ROUND. All `ValidatorFeeDistributed` credits match exactly; only the penalty side differs.

## Reproduce

```bash
git clone https://github.com/brilliantnodes/appeal-ladder && cd appeal-ladder
npm install
git clone https://github.com/genlayerlabs/genlayer-fee-distribution-simulator vendor/sim && git -C vendor/sim checkout 101c31e
python3 -m venv .venv && .venv/bin/pip install -r vendor/sim/requirements.txt
(cd vendor/sim && NET=bradbury ../../.venv/bin/python ../../tools/compare.py A1 A4)   # see "penalties" in data/bradbury/compare.json
```

## Note on how these appeals were produced

The appeals were induced with a public clock rule in the contract (the original committee rejected or timed out by design), so the penalised leaders did nothing wrong by their own clock. This is exactly the case where a penalty on the original leader is questionable, which is worth deciding explicitly in the specification.
