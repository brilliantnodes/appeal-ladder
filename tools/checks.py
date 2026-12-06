"""Binary checks per transaction, from data/bradbury/compare.json and the stored events. Writes
data/bradbury/checks.json with a _headline block. Usage: python3 tools/checks.py

Written after the data were seen (first committed with the data, 67faa8d). The six checks named in
DESIGN.md section 5 are marked registered=True; the others were added afterwards and are reported apart.
Where the simulator ran, the appellant return and jury pay are compared with the simulator's own output;
otherwise with the rule the design names (bond x 5 // 2; juror = V), and the detail says which.
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
D = os.path.join(ROOT, "data", "bradbury")
CMP = json.load(open(os.path.join(D, "compare.json")))
PRED = json.load(open(os.path.join(ROOT, "data", "predictions.json")))
ST = json.load(open(os.path.join(D, "state.json")))
RT = PRED["_round_type_hypothesis"]
REGISTERED = ["A1", "A2", "A3", "A4", "A5"]
REPEATS = ["A1b", "A2b", "A4b"]
SIX = ["SKIP round unpaid", "appellant return = bond × 2.5", "150% leader fee", "bond = formula", "chain round types = labels", "jury pay"]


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
    other members V. Reported separately from 'exact on fee credits'."""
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
        detail = "; ".join(f'bond {b["bondAmount"]} success {b["success"]} return {b["returnAmount"]}' for b in res)
        if not c.get("sim_error") and c.get("sim_appellant_earned"):
            succ_ret = sum(int(b["returnAmount"]) for b in res)
            sim_ret = sum(c["sim_appellant_earned"].values())
            good.append(succ_ret == sim_ret)
            detail += f"; simulator's appellant earnings {sim_ret}"
        else:
            detail += "; compared with bond × 5 // 2 (simulator did not run or no appellant earnings)"
        out["appellant return = bond × 2.5"] = {"pass": all(good), "detail": detail}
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
            out["jury pay"] = {"pass": all(x["chain"] == V for x in cells), "detail": f"{len(cells)} jurors: chain {[x['chain'] for x in cells]} vs {V} each; the simulator raised under the declared budget; post hoc it agrees (compare-posthoc.json)"}
        else:
            out["jury pay"] = {"pass": all(x["chain"] == x["sim"] for x in cells), "detail": f"{len(cells)} jurors: chain {[x['chain'] for x in cells]}, simulator {[x['sim'] for x in cells]}"}
    else:
        out["jury pay"] = {"pass": None, "detail": "no validator jury on this path"}
    if c.get("sim_error"):
        out["per-seat rules (our hand-coded rule; simulator did not run)"] = {"pass": not bad, "detail": f"{n} seats checked against OUR coding of the simulator's per-seat rules (skip 0, juror V, leader L+V, member V), not simulator output; differing: {bad[:5]}; simulator error under the declared budget: {c['sim_error'][:100]}. Post-hoc, with appealRounds >= 2 the simulator itself matches every validator (compare-posthoc.json)."}
        out["re-execution seats = 11 (simulator's round index 1)"] = {"pass": False, "detail": f"chain committees {c['committees']}; 47 is NORMAL_ROUND_SIZES[3] in the simulator's own table, whereas its labels for this path imply index 1 (11)"}
    # extra (after the final audit, C1): leader penalties vs the simulator
    if c.get("penalties"):
        pm = c.get("penalty_mismatches")
        out["leader penalty = simulator"] = {"pass": (pm == 0) if pm is not None else None,
            "detail": "; ".join(f'round {p["round"]} {p["address"][:10]}: chain penalty {p["chain_penalty"]}, simulator slashed+burned {p["sim_slashed_plus_burned"]}' for p in c["penalties"])}
    for k, v in out.items():
        v["registered"] = k in SIX
    out["exact on fee credits"] = {"pass": (c["address_mismatches"] == 0 and c["round_mismatches"] == 0 and c.get("invariants") == "pass") if not c.get("sim_error") else False,
                                "detail": (f'{c["address_mismatches"]} address and {c["round_mismatches"]} round mismatches in ValidatorFeeDistributed credits'
                                           if not c.get("sim_error") else "not computed: the simulator raised under the declared budget"), "registered": True}
    return out


out = {sid: checks_for(sid) for sid in CMP if sid in ST["tx"] and sid not in ("smoke_S0", "smoke_U")}


def tally(ids):
    ids = [s for s in ids if s in out]
    exact = sum(1 for s in ids if out[s]["exact on fee credits"]["pass"])
    six = [(s, k, v["pass"]) for s in ids for k, v in out[s].items() if v.get("registered") and k != "exact on fee credits" and v["pass"] is not None]
    return exact, len(ids), sum(1 for b in six if b[2]), len(six)


re_, rn, rp, rt = tally(REGISTERED)
pe, pn, pp, pt = tally(REPEATS)
pens = [p for s in REGISTERED + REPEATS + ["smoke_T2"] if s in CMP for p in CMP[s].get("penalties", [])]
def addr_pool(ids):
    n = sum(CMP[s]["addresses_compared"] for s in ids if s in CMP and not CMP[s].get("sim_error"))
    return n - sum(CMP[s]["address_mismatches"] for s in ids if s in CMP and not CMP[s].get("sim_error")), n


ra_ok, ra_n = addr_pool(REGISTERED)
pa_ok, pa_n = addr_pool(REPEATS)
pen_runs = [s for s in REGISTERED + REPEATS if s in CMP and CMP[s].get("penalties")]
pen_diff = [s for s in pen_runs if CMP[s].get("penalty_mismatches")]
lt_appeals = [s for s in REGISTERED + REPEATS if s in CMP and any(l in ("APPEAL_LEADER_SUCCESSFUL", "APPEAL_LEADER_TIMEOUT_SUCCESSFUL") for l in (CMP[s].get("labels_final") or []))]
out["_headline"] = {
    "pre-registered transactions exact on fee credits (A1 and A4 also carry the leader correction main does not model)": f"{re_} of {rn}",
    "registered checks passed (pre-registered runs)": f"{rp} of {rt}",
    "unplanned repeats exact on fee credits (A1b and A4b also carry the leader correction)": f"{pe} of {pn}",
    "fee credits equal per address, where the simulator ran": f"{ra_ok} of {ra_n} registered, {pa_ok} of {pa_n} repeats",
    f"leader correction charged on chain, not in simulator main 101c31e (open PR #37 models it; post hoc): successful leader-type appeals {', '.join(lt_appeals)}, plus smoke_T2": f"{len(pen_diff)} of {len(lt_appeals)}",
    "successful appeals in registered runs and repeats (8 with smoke_T2)": str(sum(1 for s in REGISTERED + REPEATS if s in CMP for l in (CMP[s].get("labels_final") or CMP[s].get("labels") or []) if l.endswith("_SUCCESSFUL") and "UNSUCCESSFUL" not in l)),
}
json.dump(out, open(os.path.join(D, "checks.json"), "w"), indent=1)
for s in out:
    if s.startswith("_"):
        continue
    print(s, {k: v["pass"] for k, v in out[s].items()})
print(out["_headline"])
