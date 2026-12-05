"""Pre-registered predictions: run the fee simulator (genlayerlabs/genlayer-fee-distribution-simulator
at 101c31e) on IDEALISED vote records of each planned Appeal Ladder path, before any counted
Bradbury transaction. Writes data/predictions.json.

Run from vendor/sim:  ../../.venv/bin/python ../../tools/predict.py
Idealised = every committee member votes as the clock rule says, nobody idle, budgets
leader 100 / validator 200 time units (leader 30 for the leader-timeout paths), rotations 0.
"""
import io, json, os, sys, contextlib
from collections import defaultdict
sys.path.insert(0, ".")
from src.fee_simulator.protocol.models import Rotation, Round, TransactionRoundResults, TransactionBudget, Appeal
from src.fee_simulator.core.transaction_processing import process_transaction
from src.fee_simulator.core.round_labeling import label_rounds
from src.fee_simulator.specification.invariants.checker import check_all_invariants
from src.fee_simulator.core.bond_computing import compute_appeal_bond

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SENDER = "0x" + "5e" * 20
_n = [0]


def addrs(k):
    out = []
    for _ in range(k):
        _n[0] += 1
        out.append("0x%040x" % (0xa000 + _n[0]))
    return out


def normal(size, vote, leader_vote=None):
    a = addrs(size)
    v = {a[0]: ["LEADER_RECEIPT", leader_vote or vote]}
    v.update({x: vote for x in a[1:]})
    return Round(rotations=[Rotation(votes=v)])


def timeout_round(committee=None):
    a = committee[:1] if committee else addrs(1)
    return Round(rotations=[Rotation(votes={a[0]: ["LEADER_TIMEOUT", "NA"]})])


def induced_round(committee, vote):
    """Round after a leader-timeout appeal: the same committee minus the timed-out leader
    (simulator docs/ADDRESS_ALLOCATION_ALGORITHM.md section 3; observed on Bradbury in smoke_T2)."""
    rest = committee[1:]
    v = {rest[0]: ["LEADER_RECEIPT", vote]}
    v.update({x: vote for x in rest[1:]})
    return Round(rotations=[Rotation(votes=v)])


def validator_appeal(size, vote):
    return Round(rotations=[Rotation(votes={x: vote for x in addrs(size)})])


def leader_appeal():
    return Round(rotations=[Rotation(votes={x: "NA" for x in addrs(7)})])


C4 = addrs(5)
PATHS = {
    "A1_leader_appeal_successful": ([normal(5, "DISAGREE"), leader_appeal(), normal(11, "AGREE")], 100),
    "A2_validator_appeal_successful": ([normal(5, "AGREE"), validator_appeal(7, "DISAGREE"), normal(11, "DISAGREE")], 100),
    "A3_chain_validator_then_leader": ([normal(5, "AGREE"), validator_appeal(7, "DISAGREE"), normal(11, "DISAGREE"), leader_appeal(), normal(23, "AGREE")], 100),
    "A4_leader_timeout_appeal_successful": ([timeout_round(C4), leader_appeal(), induced_round(C4, "AGREE")], 100),
    "A5_leader_timeout_appeal_unsuccessful": ([timeout_round(), leader_appeal(), timeout_round()], 100),
}

out = {}
for name, (rounds, lt) in PATHS.items():
    tr = TransactionRoundResults(rounds=rounds)
    n_app = len(rounds) // 2  # appeal rounds sit at odd indexes in every planned path
    budget = TransactionBudget(leaderTimeout=lt, validatorsTimeout=200, appealRounds=n_app, rotations=[0] * (n_app + 1),
                               senderAddress=SENDER, appeals=[Appeal(appealantAddress=SENDER)] * n_app)
    all_addrs = sorted({a for r in rounds for rot in r.rotations for a in rot.votes} | {SENDER})
    labels = label_rounds(tr)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fe, final_labels = process_transaction(all_addrs, tr, budget)
        try:
            check_all_invariants(fe, budget, tr, final_labels); inv = "pass"
        except Exception as e:
            inv = repr(e)[:200]
    earned = defaultdict(int)
    for e in fe:
        earned[e.address] += e.earned
    per_round = []
    for i, r in enumerate(rounds):
        members = list(r.rotations[0].votes)
        per_round.append({"round": i, "size": len(members), "label": final_labels[i], "earned": [earned[m] for m in members]})
    out[name] = {"labels_raw": labels, "labels_final": final_labels, "invariants": inv, "appeal_rounds": n_app,
                 "validators_total": sum(v for k, v in earned.items() if k != SENDER), "sender_earned": earned[SENDER], "rounds": per_round}
    print(name, final_labels, "validators", out[name]["validators_total"], "sender back", earned[SENDER], inv)

# Appeal bonds (FeeManager.calculateMinAppealBond as the simulator mirrors it, bond_computing.py) and the
# appellant's return on a successful appeal (appeal_economics.py: bond * 5 // 2), leader 100 / validator 200.
L, V = 100, 200
BONDS = {
    "A1_leader_appeal_successful": [("leader", (0 + 1) * (L + 11 * V))],
    "A2_validator_appeal_successful": [("validator", 7 * V)],
    "A3_chain_validator_then_leader": [("validator", 7 * V), ("leader", (0 + 1) * (L + 23 * V))],
    "A4_leader_timeout_appeal_successful": [("leader_timeout", (0 + 1) * (L + 5 * V))],
    "A5_leader_timeout_appeal_unsuccessful": [("leader_timeout", (0 + 1) * (L + 5 * V))],
}
for k, b in BONDS.items():
    out[k]["bonds"] = [{"kind": kind, "bond": v, "return_if_successful": v * 5 // 2} for kind, v in b]
# Chain round-type codes, a hypothesis from smoke and Mutu-s data (design review L5), to be tested:
out["_round_type_hypothesis"] = {"1": "NORMAL_ROUND", "2": "SKIP_ROUND", "3": "SPLIT_PREVIOUS_APPEAL_BOND", "5": "LEADER_TIMEOUT_50_PERCENT",
    "6": "LEADER_TIMEOUT_50_PREVIOUS_APPEAL_BOND", "7": "LEADER_TIMEOUT_150_PREVIOUS_NORMAL_ROUND", "8": "APPEAL_VALIDATOR_SUCCESSFUL",
    "9": "APPEAL_VALIDATOR_UNSUCCESSFUL", "10": "APPEAL_LEADER_SUCCESSFUL", "11": "APPEAL_LEADER_UNSUCCESSFUL",
    "12": "APPEAL_LEADER_TIMEOUT_SUCCESSFUL", "13": "APPEAL_LEADER_TIMEOUT_UNSUCCESSFUL"}
os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
json.dump(out, open(os.path.join(ROOT, "data", "predictions.json"), "w"), indent=1)
