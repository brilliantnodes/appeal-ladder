"""Rebuild each recorded transaction's vote record from its decoded Bradbury events, run the fee
simulator (genlayer-fee-distribution-simulator at 101c31e) on exactly that record, and compare with
the chain. Writes data/<net>/compare.json.

Adapted from Mutu-s (0xHub)/genlayer-fee-sim-testnet onchain/compare.py (MIT, tools/mutu/LICENSE):
the event-to-vote-record encoding (segments, leader receipt vote, all-NA leader-appeal round) is
theirs. Changes after the Appeal Ladder design review (reviews/design-review.md, H3/H4/H5/C2):
  * appellants are read from BondDeposited / AppealStarted, never assumed to be the sender;
  * vote type 2 (FINISHED_WITH_ERROR) counts as agreement only if the leader's own vote is also 2;
  * payouts are compared per (round, address) and per address, every committee member listed,
    zeros included; a per-round difference whose per-address totals agree is an "attribution
    difference", not a payout mismatch;
  * the chain's round types (last RoundTypeAssigned per round) are reported next to the labels;
  * appeal bond outcomes (AppealBondResolved, AppealerRewardsCredited) are compared with the
    simulator's appellant return (bond * 5 // 2 on success).
Run from vendor/sim:  NET=bradbury ../../.venv/bin/python ../../tools/compare.py [ids...]
"""
import contextlib, io, json, os, sys
from collections import defaultdict

sys.path.insert(0, ".")
from src.fee_simulator.protocol.models import Rotation, Round, TransactionRoundResults, TransactionBudget, Appeal
from src.fee_simulator.core.transaction_processing import process_transaction
from src.fee_simulator.core.round_labeling import label_rounds
from src.fee_simulator.specification.invariants.checker import check_all_invariants

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
NET = os.environ.get("NET", "bradbury")
HERE = os.path.join(ROOT, "data", NET)
SC = json.load(open(os.path.join(HERE, "state.json")))["tx"]
lc = str.lower
DUMMY = ["0x%040x" % (0xd000 + i) for i in range(64)]
BASE_VOTE = {1: "AGREE", 3: "TIMEOUT", 4: "DISAGREE"}


def vote_of(vt, leader_vt):
    if vt == 2:
        return "AGREE" if leader_vt == 2 else "DISAGREE"
    return BASE_VOTE.get(vt, "TIMEOUT")


def segments(ev):
    segs, leader = [], None
    for e in ev:
        n, a = e["event"], e["args"]
        if n == "TransactionActivated":
            leader = lc(a["leader"])
        elif n == "TransactionLeaderRotated":
            leader = lc(a["newLeader"])
        elif n == "TransactionReceiptProposed":
            segs.append({"kind": "rotation", "leader": leader, "committee": [lc(x) for x in a["validators"]], "raw": {}})
        elif n == "AppealStarted":
            segs.append({"kind": "validator_appeal", "committee": [lc(x) for x in a["validators"]], "raw": {}, "appellant": lc(a["appellant"])})
        elif n == "BondDeposited" and not any(x["event"] == "AppealStarted" and x["block"] == e["block"] for x in ev):
            segs.append({"kind": "leader_appeal", "appellant": lc(a["appealer"]), "bond": int(a["amount"])})
        elif n == "TransactionLeaderTimeout":
            segs.append({"kind": "leader_timeout", "leader": leader})
        elif n == "VoteRevealed" and segs and "raw" in segs[-1]:
            segs[-1]["raw"][lc(a["validator"])] = int(a["voteType"])
    for s in segs:
        if s["kind"] == "rotation":
            lv = s["raw"].get(s["leader"])
            s["votes"] = {v: vote_of(t, lv) for v, t in s["raw"].items()}
        elif s["kind"] == "validator_appeal":
            s["votes"] = {v: vote_of(t, None) for v, t in s["raw"].items()}
    return segs


def build(segs):
    rounds, cur = [], []
    for s in segs:
        if s["kind"] == "rotation":
            votes = {s["leader"]: ["LEADER_RECEIPT", s["votes"].get(s["leader"], "AGREE")]}
            for v in s["committee"]:
                if v != s["leader"]:
                    votes[v] = s["votes"].get(v, "TIMEOUT")
            cur.append(Rotation(votes=votes))
        elif s["kind"] == "leader_timeout":
            cur.append(Rotation(votes={s["leader"]: ["LEADER_TIMEOUT", "NA"]}))
        else:
            if cur:
                rounds.append(Round(rotations=cur)); cur = []
            if s["kind"] == "validator_appeal":
                votes = {v: s["votes"].get(v, "TIMEOUT") for v in s["committee"]}
            else:  # leader / leader-timeout appeal: no jury on chain; the simulator expects an all-NA round
                votes = {d: "NA" for d in DUMMY[:7]}
            rounds.append(Round(rotations=[Rotation(votes=votes)]))
    if cur:
        rounds.append(Round(rotations=cur))
    return rounds


def compare_one(sid, ev):
    t = SC[sid]
    dist = t["distribution"]
    sender = lc(next(e["args"]["depositor"] for e in ev if e["event"] == "FeesDeposited"))
    segs = segments(ev)
    rounds = build(segs)
    apps = [s for s in segs if s["kind"].endswith("appeal")]
    appeals = [Appeal(appealantAddress=s["appellant"]) for s in apps]
    n_app = len(apps)
    rot = [int(r) for r in dist["rotations"]] + [0] * max(0, n_app + 1 - len(dist["rotations"]))
    budget = TransactionBudget(leaderTimeout=int(dist["leaderTimeunitsAllocation"]), validatorsTimeout=int(dist["validatorTimeunitsAllocation"]),
                               appealRounds=max(n_app, int(dist["appealRounds"])), rotations=rot, senderAddress=sender, appeals=appeals)
    tr = TransactionRoundResults(rounds=rounds)
    members = sorted({a for r in rounds for ro in r.rotations for a in ro.votes} | {sender} | {s["appellant"] for s in apps})
    res = {"segments": [s["kind"] for s in segs], "sender": sender, "appellants": [s["appellant"] for s in apps],
           "committees": [len(r.rotations[-1].votes) for r in rounds]}
    sim_ra, sim_a, sim_cost = defaultdict(int), defaultdict(int), defaultdict(int)
    try:
        res["labels"] = label_rounds(tr)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            fe, final_labels = process_transaction(members, tr, budget)
            try:
                check_all_invariants(fe, budget, tr, final_labels); inv = "pass"
            except Exception as e:
                inv = repr(e)[:300]
        for e in fe:
            sim_a[e.address] += e.earned
            sim_cost[e.address] += e.cost
            if e.earned:
                sim_ra[(e.round_index, e.address)] += e.earned
        res.update(labels_final=final_labels, invariants=inv)
    except Exception as e:
        res["sim_error"] = repr(e)[:300]
    chain_ra, chain_a = defaultdict(int), defaultdict(int)
    for e in ev:
        if e["event"] == "ValidatorFeeDistributed":
            k = (int(e["args"]["round"]), lc(e["args"]["validator"]))
            chain_ra[k] += int(e["args"]["feeAmount"]); chain_a[k[1]] += int(e["args"]["feeAmount"])
    # round types: last assignment per round
    rtype = {}
    for e in ev:
        if e["event"] == "RoundTypeAssigned":
            rtype[int(e["args"]["round"])] = int(e["args"]["roundType"])
    res["chain_round_types"] = [rtype.get(i) for i in range(max(rtype) + 1)] if rtype else []
    appellant_set = set(res["appellants"])
    validators = sorted({a for r in rounds for ro in r.rotations for a in ro.votes if not a.startswith("0x000000000000000000000000000000000000d")} | set(chain_a))
    per_addr, mism = [], 0
    for a in validators:
        c, s_ = chain_a.get(a, 0), (sim_a.get(a, 0) if a not in appellant_set and a != sender else None)
        if s_ is None:
            continue
        per_addr.append({"address": a, "chain": c, "sim": s_}); mism += c != s_
    per_round = []
    for i, r in enumerate(rounds):
        for a in r.rotations[-1].votes:
            if a.startswith("0x000000000000000000000000000000000000d"):
                continue
            per_round.append({"round": i, "address": a, "chain": chain_ra.get((i, a), 0), "sim": sim_ra.get((i, a), 0)})
    round_mism = sum(1 for x in per_round if x["chain"] != x["sim"])
    bonds = []
    for e in ev:
        n, a = e["event"], e["args"]
        if n in ("BondDeposited", "BondForfeited", "BondRefunded", "AppealBondResolved", "AppealerRewardsCredited", "AppealerProfitPayoutFailed"):
            bonds.append({"event": n, "block": e["block"], **{k: (str(v) if isinstance(v, int) else v) for k, v in a.items() if k != "txId"}})
    sim_appellant = {a: sim_a.get(a, 0) for a in appellant_set}
    res.update(per_address=per_addr, address_mismatches=mism, addresses_compared=len(per_addr),
               per_round=per_round, round_mismatches=round_mism,
               attribution_only=(mism == 0 and round_mism > 0),
               chain_total=sum(chain_a.values()), sim_total_validators=sum(x["sim"] for x in per_addr),
               bonds=bonds, sim_appellant_earned=sim_appellant, sim_sender_earned=sim_a.get(sender, 0), sim_sender_cost=sim_cost.get(sender, 0),
               dao=sum(int(e["args"]["amount"]) for e in ev if e["event"] == "DeepthoughtFeePaid"),
               developer=sum(int(e["args"]["amount"]) for e in ev if e["event"] == "DeveloperRewardsFunded"))
    return res


if __name__ == "__main__":
    import glob
    out_path = os.path.join(HERE, "compare.json")
    out = json.load(open(out_path)) if os.path.exists(out_path) else {}
    want = set(sys.argv[1:])
    for path in sorted(glob.glob(os.path.join(HERE, "events", "*.json"))):
        d = json.load(open(path)); sid = d["id"]
        if want and sid not in want:
            continue
        if sid not in SC:
            continue
        out[sid] = compare_one(sid, d["events"])
        r = out[sid]
        print(sid, r.get("labels_final"), "addr mism", r["address_mismatches"], "of", r["addresses_compared"], "round mism", r["round_mismatches"], r.get("invariants", r.get("sim_error")))
    json.dump(out, open(out_path, "w"), indent=1)
