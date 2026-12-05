"""The pre-registered binary checks (DESIGN.md section 5) per transaction, from data/bradbury/compare.json
and the stored events. Writes data/bradbury/checks.json with a _headline block.
Usage: python3 tools/checks.py
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
D = os.path.join(ROOT, "data", "bradbury")
CMP = json.load(open(os.path.join(D, "compare.json")))
PRED = json.load(open(os.path.join(ROOT, "data", "predictions.json")))
ST = json.load(open(os.path.join(D, "state.json")))
RT = PRED["_round_type_hypothesis"]
COUNTED = [k for k in ST["tx"] if not k.startswith("smoke")]


def ev(sid):
    return json.load(open(os.path.join(D, "events", f"{sid}.json")))["events"]


def bond_formula(kind, L, V, size):
    if kind == "validator":
        return size * V
    return L + size * V  # leader / leader-timeout appeal with 0 funded rotations


def seat_rule_check(c, L, V):
    """When the simulator cannot process a record (sim_error), check the chain's per-seat payouts
    against the simulator's own per-seat rules for the labels it assigns (label_rounds plus the
    SKIP rewrite): skipped round 0; successful-validator-appeal juror V; normal round leader L + V,
    other members V. Reported separately from 'transaction exact'."""
    labels = list(c.get("labels") or [])
    for i, l in enumerate(labels):
        if l in ("APPEAL_VALIDATOR_SUCCESSFUL", "APPEAL_LEADER_SUCCESSFUL") and i > 0 and labels[i - 1] == "NORMAL_ROUND":
            labels[i - 1] = "SKIP_ROUND"
    bad = []
    n = 0
    leaders = {}
    for x in c["per_round"]:
        leaders.setdefault(x["round"], x["address"])  # first member listed is the round's leader (build() order)
    for x in c["per_round"]:
        lab = labels[x["round"]] if x["round"] < len(labels) else "?"
        if lab == "SKIP_ROUND":
            want = 0
        elif lab == "APPEAL_VALIDATOR_SUCCESSFUL":
            want = V
        elif lab == "NORMAL_ROUND":
            want = L + V if leaders[x["round"]] == x["address"] else V
        else:
            continue
        n += 1
        if x["chain"] != want:
            bad.append((x["round"], x["address"][:10], x["chain"], want))
    return labels, n, bad


def checks_for(sid):
    c = CMP[sid]
    t = ST["tx"][sid]
    L, V = int(t["distribution"]["leaderTimeunitsAllocation"]), int(t["distribution"]["validatorTimeunitsAllocation"])
    labels = c.get("labels_final") or []
    if c.get("sim_error"):
        labels, n, bad = seat_rule_check(c, L, V)
    rts = c.get("chain_round_types") or []
    out = {}
    # 1 round-level SKIP
    skip_rounds = [i for i, l in enumerate(labels) if l == "SKIP_ROUND"]
    if skip_rounds:
        paid = {i: sum(x["chain"] for x in c["per_round"] if x["round"] == i) for i in skip_rounds}
        ok = all(paid[i] == 0 and (i < len(rts) and rts[i] == 2) for i in skip_rounds)
        out["SKIP round unpaid"] = {"pass": ok, "detail": f"rounds {skip_rounds}: chain pay {paid}, chain types {[rts[i] if i < len(rts) else None for i in skip_rounds]}"}
    else:
        out["SKIP round unpaid"] = {"pass": None, "detail": "no skipped round on this path"}
    # 2 appellant return
    res = [b for b in c["bonds"] if b["event"] == "AppealBondResolved"]
    if res:
        good = []
        for b in res:
            bond = int(b["bondAmount"]); ret = int(b["returnAmount"]); succ = b["success"] in (True, "True", "true")
            good.append(ret == (bond * 5 // 2 if succ else 0) or (not succ and ret == 0))
        out["appellant return = bond × 2.5"] = {"pass": all(good), "detail": "; ".join(f'bond {b["bondAmount"]} success {b["success"]} return {b["returnAmount"]}' for b in res)}
    else:
        dep = [b for b in c["bonds"] if b["event"] == "BondDeposited"]
        out["appellant return = bond × 2.5"] = {"pass": None, "detail": "no AppealBondResolved event" + (" (bond deposited)" if dep else "")}
    # 3 LT150
    if "LEADER_TIMEOUT_150_PREVIOUS_NORMAL_ROUND" in labels:
        i = labels.index("LEADER_TIMEOUT_150_PREVIOUS_NORMAL_ROUND")
        fees = [x for x in ev(sid) if x["event"] == "ValidatorFeeDistributed" and int(x["args"]["round"]) == i and x["args"]["isLeader"] in (True, "true")]
        leader_fee = sum(int(x["args"]["feeAmount"]) for x in fees)
        want = L * 3 // 2
        out["150% leader fee"] = {"pass": leader_fee == want, "detail": f"leader part of round {i} (isLeader events): chain {leader_fee}, expected 1.5 × {L} = {want}; the leader also gets {V} as a validator"}
    else:
        out["150% leader fee"] = {"pass": None, "detail": "not on this path"}
    # 4 bond amounts
    deps = [b for b in c["bonds"] if b["event"] == "BondDeposited"]
    if deps:
        segs, sizes = c["segments"], c["committees"]
        rows, ok = [], True
        appeal_idx = [i for i, s in enumerate(segs) if s.endswith("appeal")]
        # bond basis: next normal round size for a leader appeal, appeal jury size for a validator appeal,
        # the source round's configured size (5 at round 0) for a leader-timeout appeal; chained bonds use the
        # simulator's own quote, so here we only check the first bond against the formula and report the rest.
        first = deps[0]
        kind = segs[appeal_idx[0]] if appeal_idx else "?"
        size = {"validator_appeal": 7, "leader_appeal": 11}.get(kind, 0)
        if kind == "leader_appeal" and segs[0] == "leader_timeout":
            size, k2 = 5, "leader_timeout"
        else:
            k2 = "validator" if kind == "validator_appeal" else "leader"
        want = bond_formula(k2, L, V, size)
        ok = int(first["amount"]) == want
        out["bond = formula"] = {"pass": ok, "detail": f"first bond {first['amount']} vs {k2} formula {want}; all bonds {[b['amount'] for b in deps]}"}
    else:
        out["bond = formula"] = {"pass": None, "detail": "no appeal"}
    # 5 round types
    pairs = [(i, labels[i], rts[i] if i < len(rts) else None) for i in range(len(labels))]
    ok = all(RT.get(str(rt)) == lab for i, lab, rt in pairs)
    out["chain round types = labels"] = {"pass": ok, "detail": "; ".join(f"{i}:{lab}/{rt}" for i, lab, rt in pairs)}
    # 6 jury pay
    jury = [i for i, l in enumerate(labels) if l.startswith("APPEAL_VALIDATOR")]
    if jury:
        cells = [x for x in c["per_round"] if x["round"] in jury]
        if c.get("sim_error"):
            out["jury pay"] = {"pass": all(x["chain"] == V for x in cells), "detail": f"{len(cells)} jurors: chain {[x['chain'] for x in cells]} vs the simulator's rule {V} each (simulator could not run)"}
        else:
            out["jury pay"] = {"pass": all(x["chain"] == x["sim"] for x in cells), "detail": f"{len(cells)} jurors: chain {[x['chain'] for x in cells]}, simulator {[x['sim'] for x in cells]}"}
    else:
        out["jury pay"] = {"pass": None, "detail": "no validator jury on this path"}
    if c.get("sim_error"):
        out["per-seat rules (simulator could not run)"] = {"pass": not bad, "detail": f"{n} seats checked against the simulator's per-seat rules; differing: {bad[:5]}; simulator error: {c['sim_error'][:120]}"}
        out["committee sizes = simulator table"] = {"pass": False, "detail": f"chain committees {c['committees']}; the simulator's table gives 5, 7, 11 for this path"}
    out["transaction exact"] = {"pass": c["address_mismatches"] == 0 and c["round_mismatches"] == 0 and c.get("invariants") == "pass",
                                "detail": f'{c["address_mismatches"]} address and {c["round_mismatches"]} round mismatches'}
    return out


out = {sid: checks_for(sid) for sid in CMP if sid in ST["tx"] and not sid.startswith("smoke_S") and not sid.startswith("smoke_U")}
counted = [s for s in out if s in COUNTED]
exact = sum(1 for s in counted if out[s]["transaction exact"]["pass"])
addr = sum(CMP[s]["addresses_compared"] for s in counted if not CMP[s].get("sim_error"))
addr_ok = addr - sum(CMP[s]["address_mismatches"] for s in counted if not CMP[s].get("sim_error"))
binary = [(s, k, v["pass"]) for s in counted for k, v in out[s].items() if k != "transaction exact" and v["pass"] is not None]
out["_headline"] = {
    "registered transactions exact": f"{exact} of {len(counted)}",
    "binary checks passed": f"{sum(1 for b in binary if b[2])} of {len(binary)}",
    "payouts equal (per address, where the simulator ran)": f"{addr_ok} of {addr}",
    "successful appeals observed": str(sum(1 for s in counted for l in (CMP[s].get("labels_final") or CMP[s].get("labels") or []) if l.endswith("_SUCCESSFUL") and "UNSUCCESSFUL" not in l)),
}
json.dump(out, open(os.path.join(D, "checks.json"), "w"), indent=1)
for s in out:
    if s.startswith("_"):
        continue
    print(s, {k: v["pass"] for k, v in out[s].items()})
print(out["_headline"])
