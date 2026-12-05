"""POST-HOC analysis, decided after the data: run the successful leader-type appeals through the opt-in
"owner-funded negative fees" settlement of simulator PR #37 (genlayerlabs/genlayer-fee-distribution-simulator,
branch codex/coalition-economic-invariants, tip 2472e41, 9 Oct 2026, not merged into main 101c31e), which adds
leader corrections for APPEAL_LEADER_SUCCESSFUL and APPEAL_LEADER_TIMEOUT_SUCCESSFUL.

The PR computes the correction bonus itself (the appellant's profit, from its own appeal economics) but takes
`other_gain_bound` as a committed input. So this run can check the bonus independently, and can only check the
gainBound part for consistency: we supply the chain's gainBound and confirm the total charge equals the chain's
ValidatorPenaltyRecorded. Writes data/bradbury/compare-pr37.json.

Run from vendor/sim37 (a clone checked out at 2472e41):
  NET=bradbury ../../.venv/bin/python ../../tools/compare_pr37.py
"""
import importlib.util
import json
import os
import sys

sys.path.insert(0, ".")
from src.fee_simulator.core.owner_liability import (  # noqa: E402
    OwnerCapital, TransactionCase, WorkCommitment, _work_keys, simulate_owner_funded_fees,
)
from src.fee_simulator.core.transaction_processing import process_transaction_with_provenance  # noqa: E402
from src.fee_simulator.protocol.models import Appeal, TransactionBudget, TransactionRoundResults  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
spec = importlib.util.spec_from_file_location("cmp", os.path.join(ROOT, "tools", "compare.py"))
cmp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cmp)
D = os.path.join(ROOT, "data", "bradbury")
BIG = 10 ** 15

out = {}
for sid in ["A1", "A1b", "A4", "A4b", "smoke_T2"]:
    ev = json.load(open(os.path.join(D, "events", f"{sid}.json")))["events"]
    t = cmp.SC[sid]
    dist = t["distribution"]
    sender = next(e["args"]["depositor"] for e in ev if e["event"] == "FeesDeposited").lower()
    segs = cmp.segments(ev)
    rounds = cmp.build(segs)
    apps = [s for s in segs if s["kind"].endswith("appeal")]
    n_app = len(apps)
    rot = [int(r) for r in dist["rotations"]] + [0] * max(0, n_app + 1 - len(dist["rotations"]))
    budget = TransactionBudget(leaderTimeout=int(dist["leaderTimeunitsAllocation"]), validatorsTimeout=int(dist["validatorTimeunitsAllocation"]),
                               appealRounds=max(n_app, int(dist["appealRounds"])), rotations=rot, senderAddress=sender,
                               appeals=[Appeal(appealantAddress=s["appellant"]) for s in apps])
    tr = TransactionRoundResults(rounds=rounds)
    members = sorted({a for r in rounds for ro in r.rotations for a in ro.votes} | {sender} | {s["appellant"] for s in apps})
    corr = [e for e in ev if e["event"] == "LeaderCorrectionCharged"][0]["args"]
    pen = [e for e in ev if e["event"] == "ValidatorPenaltyRecorded"][0]["args"]
    leader = corr["leader"].lower()
    ordinary = process_transaction_with_provenance(members, tr, budget)
    work = _work_keys(sid, ordinary)
    commitments = [WorkCommitment(k, k.validator, BIG, BIG, int(corr["gainBound"]) if k.validator == leader else 0) for k in sorted(work)]
    capital = [OwnerCapital(v, 10 ** 18) for v in sorted({k.validator for k in work})]
    res = simulate_owner_funded_fees([TransactionCase(sid, tuple(members), tr, budget)], capital=capital, commitments=commitments)
    charges = [c for c in res.charges if c.correction_bonus or c.other_gains]
    ch = charges[0] if charges else None
    row = {
        "labels": list(ordinary.generations[-1].labels),
        "penalised_on_chain": leader,
        "pr37_charged": ch.key.validator if ch else None,
        "chain_appellantBonus": int(corr["appellantBonus"]), "pr37_correction_bonus": ch.correction_bonus if ch else None,
        "chain_gainBound": int(corr["gainBound"]), "pr37_other_gain_supplied": ch.other_gains if ch else None,
        "chain_penalty": int(pen["penaltyAmount"]), "pr37_total_charge": ch.collected if ch else None,
    }
    row["bonus_matches"] = row["chain_appellantBonus"] == row["pr37_correction_bonus"]
    row["same_leader"] = row["penalised_on_chain"] == row["pr37_charged"]
    row["total_matches"] = row["chain_penalty"] == row["pr37_total_charge"]
    out[sid] = row
    print(sid, row["labels"], "bonus chain", row["chain_appellantBonus"], "PR37", row["pr37_correction_bonus"],
          "| leader same", row["same_leader"], "| total chain", row["chain_penalty"], "PR37", row["pr37_total_charge"])
json.dump(out, open(os.path.join(D, "compare-pr37.json"), "w"), indent=1)
