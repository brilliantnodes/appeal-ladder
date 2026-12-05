"""Adapted from Mutu-s/genlayer-fee-sim-testnet onchain/compare.py (MIT, tools/mutu/LICENSE).
Changes: reads data/<net>/state.json and events/, records labels after SKIP rewriting (process_transaction's
second return value), keeps per-round committees, and does not abort on a simulator error.

Rebuild each Bradbury scenario's vote record from its decoded events, run the simulator on
exactly that record, and compare per-address time-unit payouts with ValidatorFeeDistributed.
Run from sim/: ../.venv/bin/python ../onchain/compare.py > ../onchain/compare.json"""
import json, sys, glob, os, io, contextlib
sys.path.insert(0, ".")
from collections import defaultdict
from src.fee_simulator.protocol.models import Rotation, Round, TransactionRoundResults, TransactionBudget, Appeal
from src.fee_simulator.core.transaction_processing import process_transaction
from src.fee_simulator.core.round_labeling import label_rounds
from src.fee_simulator.specification.invariants.checker import check_all_invariants

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HERE = os.path.join(ROOT, "data", os.environ.get("NET", "bradbury"))
SC = json.load(open(os.path.join(HERE, "state.json")))["tx"]
# 1 FINISHED_WITH_RETURN, 2 FINISHED_WITH_ERROR (both = same result as leader in our runs), 3 TIMEOUT, 4 NONDET_DISAGREE
VOTE = {1: "AGREE", 2: "AGREE", 3: "TIMEOUT", 4: "DISAGREE"}
lc = str.lower
DUMMY = ["0x%040x" % (0xd000 + i) for i in range(64)]


def segments(ev):
    """Split events into committees: normal rotations and appeal juries, with votes."""
    segs, leader = [], None
    for e in ev:
        n, a = e["event"], e["args"]
        if n == "TransactionActivated":
            leader = lc(a["leader"])
        elif n == "TransactionLeaderRotated":
            leader = lc(a["newLeader"])
        elif n == "TransactionReceiptProposed":
            segs.append({"kind": "rotation", "leader": leader, "committee": [lc(x) for x in a["validators"]], "votes": {}})
        elif n == "AppealStarted":
            segs.append({"kind": "validator_appeal", "committee": [lc(x) for x in a["validators"]], "votes": {}})
        elif n == "BondDeposited" and not any(x["event"] == "AppealStarted" and x["block"] == e["block"] for x in ev):
            segs.append({"kind": "leader_appeal"})
        elif n == "TransactionLeaderTimeout":
            segs.append({"kind": "leader_timeout", "leader": leader})
        elif n == "VoteRevealed" and segs:
            segs[-1].setdefault("votes", {})[lc(a["validator"])] = VOTE.get(a["voteType"], "TIMEOUT")
    return segs


def build(segs):
    rounds, cur = [], []
    for s in segs:
        if s["kind"] == "rotation":
            # the leader also reveals a validator vote on its own receipt; use it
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
            else:  # leader appeal: no jury on chain; the simulator expects an all-NA round
                votes = {d: "NA" for d in DUMMY[:7]}
            rounds.append(Round(rotations=[Rotation(votes=votes)]))
    if cur:
        rounds.append(Round(rotations=cur))
    return rounds


out = {}
for path in sorted(glob.glob(os.path.join(HERE, "events", "*.json"))):
    d = json.load(open(path)); sid = d["id"]; ev = d["events"]
    dist = SC[sid]["distribution"]
    sender = lc(next(e["args"]["depositor"] for e in ev if e["event"] == "FeesDeposited"))
    segs = segments(ev)
    rounds = build(segs)
    n_app = sum(s["kind"].endswith("appeal") for s in segs)
    appeals = [Appeal(appealantAddress=sender)] * n_app
    # unfunded appeals are topped up on chain (bond + funding), so the budget gains appeal rounds
    rot = [int(r) for r in dist["rotations"]] + [0] * max(0, n_app - int(dist["appealRounds"]))
    budget = TransactionBudget(leaderTimeout=int(dist["leaderTimeunitsAllocation"]), validatorsTimeout=int(dist["validatorTimeunitsAllocation"]),
                               appealRounds=max(n_app, int(dist["appealRounds"])), rotations=rot, senderAddress=sender, appeals=appeals)
    tr = TransactionRoundResults(rounds=rounds)
    addrs = sorted({a for r in rounds for rot in r.rotations for a in rot.votes} | {sender})
    res = {"segments": [s["kind"] for s in segs]}
    try:
        labels = label_rounds(tr)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            fe, final_labels = process_transaction(addrs, tr, budget)
            try:
                check_all_invariants(fe, budget, tr, labels); inv = "pass"
            except Exception as e:
                inv = repr(e)[:300]
        sim = defaultdict(int); sim_burn = defaultdict(int); sim_cost = defaultdict(int)
        for e in fe:
            sim[e.address] += e.earned; sim_burn[e.address] += e.burned; sim_cost[e.address] += e.cost
        res.update(labels=labels, labels_final=final_labels, invariants=inv, committees=[len(r.rotations[-1].votes) for r in rounds])
    except Exception as e:
        res["sim_error"] = repr(e)[:300]; sim = {}; sim_burn = {}; sim_cost = {}
    chain = defaultdict(int)
    for e in ev:
        if e["event"] == "ValidatorFeeDistributed":
            chain[lc(e["args"]["validator"])] += int(e["args"]["feeAmount"])
    rows, mism = [], 0
    for a in sorted(set(chain) | {k for k, v in sim.items() if v and k != sender}):
        c, s_ = chain.get(a, 0), sim.get(a, 0)
        rows.append({"address": a, "chain": c, "sim": s_, "sim_burned": sim_burn.get(a, 0)})
        mism += c != s_
    bond = {e["event"]: int(e["args"]["amount"]) for e in ev if e["event"] in ("BondDeposited", "BondForfeited", "BondRefunded")}
    res.update(validators=rows, mismatches=mism, chain_total=sum(chain.values()), sim_total_validators=sum(v for k, v in sim.items() if k != sender),
               sim_sender_earned=sim.get(sender, 0), sim_sender_cost=sim_cost.get(sender, 0), bond=bond,
               dao=sum(int(e["args"]["amount"]) for e in ev if e["event"] == "DeepthoughtFeePaid"),
               developer=sum(int(e["args"]["amount"]) for e in ev if e["event"] == "DeveloperRewardsFunded"))
    out[sid] = res
json.dump(out, open(os.path.join(HERE, "compare.json"), "w"), indent=1)
