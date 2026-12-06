"""Write README.md from README.in.md, filling RESULTS_TABLE from data/bradbury/{compare,checks}.json."""
import json, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
D = os.path.join(ROOT, "data", "bradbury")
CMP = json.load(open(os.path.join(D, "compare.json")))
CHK = json.load(open(os.path.join(D, "checks.json")))
VER = json.load(open(os.path.join(D, "verify.json"))) if os.path.exists(os.path.join(D, "verify.json")) else {}
ST = json.load(open(os.path.join(D, "state.json")))
NAMES = {"A1": "Successful leader appeal", "A1b": "Repeat of A1", "A2": "Successful validator appeal", "A2b": "Repeat of A2",
         "A3": "Ladder: validator appeal, then leader appeal", "A4": "Successful leader-timeout appeal (third-party appellant)",
         "A4b": "Repeat of A4", "A5": "Chained unsuccessful leader-timeout appeals (third party)",
         "smoke_T": "Observed before registration: chained leader-timeout appeals", "smoke_T2": "Observed before registration: successful leader-timeout appeal"}
SCAN = "https://scan.bradbury.genlayer.com/tx/"


def labels_of(c):
    if c.get("labels_final"):
        return c["labels_final"]
    labels = list(c.get("labels") or [])
    for i, l in enumerate(labels):
        if l in ("APPEAL_VALIDATOR_SUCCESSFUL", "APPEAL_LEADER_SUCCESSFUL") and i > 0 and labels[i - 1] == "NORMAL_ROUND":
            labels[i - 1] = "SKIP_ROUND"
    return labels


GROUPS = [("Registered runs (DESIGN.md §3)", ["A1", "A2", "A3", "A4", "A5"]), ("Unplanned repeats", ["A1b", "A2b", "A4b"]),
          ("Observed before registration (smoke tests; not counted)", ["smoke_T", "smoke_T2", "smoke_S0", "smoke_U"])]
NAMES.update({"smoke_S0": "Smoke: gate(start=accept), not appealed", "smoke_U": "Smoke: gate(start=reject), not appealed (third party did not appeal)"})
h = CHK["_headline"]
lines = ["**Headline:** " + "; ".join(f"{k}: **{v}**" for k, v in h.items()) + ".", ""]
HDR = ["| ID | Path | Seats per round | Simulator labels (chain round types) | Fee credits chain = simulator | Leader penalty (chain / simulator) | Appellant | Registered checks | On chain |",
       "|---|---|---|---|---|---|---|---|---|"]
order = []
for title, ids in GROUPS:
    ids = [i for i in ids if i in CMP]
    if not ids:
        continue
    lines += [f"**{title}**", ""] + HDR
    for sid in ids:
        order.append(sid)
        lines.append(None)  # placeholder, filled below
    lines.append("")
rows = {}
for sid in order:
    c, k = CMP[sid], CHK.get(sid, {})
    labs = labels_of(c)
    rts = c.get("chain_round_types") or []
    def sh(l):
        return (l.replace("APPEAL_", "A·").replace("LEADER_TIMEOUT", "LT").replace("_SUCCESSFUL", "✓").replace("_UNSUCCESSFUL", "✗")
                 .replace("_PREVIOUS_", " prev ").replace("_PERCENT", "%").replace("_ROUND", "").replace("APPEAL_BOND", "bond").replace("_", " "))
    items = [f"{sh(l)} ({rts[i] if i < len(rts) else '?'})" for i, l in enumerate(labs)]
    if len(items) > 5 and len(set(items[1:])) == 2:
        lt = f"{items[0]}, then {(len(items) - 1) // 2} × [{items[1]}, {items[2]}]"
    else:
        lt = ", ".join(items)
    kinds, cur = [], None
    for kd in c["segments"]:
        if kd in ("rotation", "leader_timeout"):
            if cur != "n":
                kinds.append("n"); cur = "n"
        else:
            kinds.append(kd); cur = kd
    seat_list = ["–" if (i < len(kinds) and kinds[i] == "leader_appeal") else str(n) for i, n in enumerate(c["committees"])]
    seats = " → ".join(seat_list) if len(seat_list) <= 5 else f"{seat_list[0]}, then {(len(seat_list) - 1) // 2} × [–, {seat_list[2]}]"
    if c.get("sim_error"):
        ph = json.load(open(os.path.join(D, "compare-posthoc.json"))).get(sid) if os.path.exists(os.path.join(D, "compare-posthoc.json")) else None
        pay = "not computed: simulator raised under the declared budget (47-seat round)" + (f"; post hoc (appealRounds 2): {ph['addresses_compared'] - ph['address_mismatches']} of {ph['addresses_compared']}" if ph and ph.get("address_mismatches") is not None else "")
    else:
        pay = f'{c["addresses_compared"] - c["address_mismatches"]} of {c["addresses_compared"]} addresses; {len(c["per_round"]) - c["round_mismatches"]} of {len(c["per_round"])} round cells'
    ours = {a["appellant"].lower() for a in ST["tx"][sid].get("appeals", [])}
    who = "ours" if c["appellants"] and all(a in ours for a in c["appellants"]) else ("third party" if c["appellants"] else "none")
    if sid == "A3":
        who += "; 2nd step refused (CanNotAppeal)"
    passed = [v["pass"] for kk, v in k.items() if v.get("registered") and v["pass"] is not None and kk != "exact on fee credits"]
    v = VER.get(sid, {})
    onchain = ("re-checked " + ("✓" if v.get("match") else "✗")) if v else ""
    pen = "; ".join(f'{p["chain_penalty"]} / {p["sim_slashed_plus_burned"]}' for p in c.get("penalties", [])) or "none"
    chk = f"{sum(passed)} of {len(passed)}" if passed else "–"
    rows[sid] = f'| {sid} | {NAMES.get(sid, sid)} | {seats} | {lt} | {pay} | {pen} | {who} | {chk} | [{ST["tx"][sid]["txId"][:10]}…]({SCAN}{ST["tx"][sid]["txId"]}) {onchain} |'
it = iter(order)
lines = [rows[next(it)] if x is None else x for x in lines]
lines.append("\"Registered checks\" counts the six checks named in DESIGN.md §5 that apply to the path. \"–\" in the seats column marks a leader or leader-timeout appeal: there is no jury on chain (the simulator uses an all-NA placeholder round). Round-type codes in brackets are the chain's last `RoundTypeAssigned`; every one matched the pre-registered hypothesis.")
src = open(os.path.join(ROOT, "README.in.md")).read()
cost = json.load(open(os.path.join(D, "cost.json")))
open(os.path.join(ROOT, "README.md"), "w").write(src.replace("RESULTS_TABLE", "\n".join(lines)).replace("NET_COST", f'{cost["net_cost_gen"]:.4f}'))
print("README.md written")
