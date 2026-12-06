"""Build docs/index.html (the results page) from data/bradbury/{state,compare,checks}.json and
data/predictions.json. Pure standard library; the page is one self-contained file.
Usage: python3 tools/make_page.py
"""
import html
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
D = os.path.join(ROOT, "data", "bradbury")
ST = json.load(open(os.path.join(D, "state.json")))
CMP = json.load(open(os.path.join(D, "compare.json")))
CHK = json.load(open(os.path.join(D, "checks.json"))) if os.path.exists(os.path.join(D, "checks.json")) else {}
PRED = json.load(open(os.path.join(ROOT, "data", "predictions.json")))
SCAN = "https://scan.bradbury.genlayer.com"
E = html.escape

RT = PRED.get("_round_type_hypothesis", {})
OURS = {a["appellant"].lower() for t in ST["tx"].values() for a in t.get("appeals", []) if a.get("appellant")}


def labels_of(c):
    if c.get("labels_final"):
        return c["labels_final"]
    labels = list(c.get("labels") or [])
    for i, l in enumerate(labels):
        if l in ("APPEAL_VALIDATOR_SUCCESSFUL", "APPEAL_LEADER_SUCCESSFUL") and i > 0 and labels[i - 1] == "NORMAL_ROUND":
            labels[i - 1] = "SKIP_ROUND"
    return labels
COLORS = {"SKIP": "#6b7280", "SUCCESSFUL": "#10b981", "UNSUCCESSFUL": "#f59e0b", "NORMAL": "#60a5fa", "LEADER_TIMEOUT": "#f472b6", "SPLIT": "#a78bfa"}


def color(label):
    if not label:
        return "#374151"
    if label.startswith("SKIP"):
        return COLORS["SKIP"]
    if "UNSUCCESSFUL" in label:
        return COLORS["UNSUCCESSFUL"]
    if "SUCCESSFUL" in label:
        return COLORS["SUCCESSFUL"]
    if label.startswith("LEADER_TIMEOUT"):
        return COLORS["LEADER_TIMEOUT"]
    if label.startswith("SPLIT"):
        return COLORS["SPLIT"]
    return COLORS["NORMAL"]


def short(label):
    return (label or "?").replace("APPEAL_", "A_").replace("LEADER_TIMEOUT", "LT").replace("_SUCCESSFUL", " ✓").replace("_UNSUCCESSFUL", " ✗").replace("_PREVIOUS_", " prev ").replace("_PERCENT", "%").replace("_ROUND", "").replace("_", " ")


def ribbon(sid):
    c = CMP.get(sid, {})
    labels = labels_of(c)
    sizes = c.get("committees") or []
    rts = c.get("chain_round_types") or []
    cells = []
    for i, lab in enumerate(labels):
        rt = rts[i] if i < len(rts) else None
        hyp = RT.get(str(rt)) if rt is not None else None
        ok = "✓" if hyp == lab else ("≠" if hyp else "")
        size = sizes[i] if i < len(sizes) else "?"
        kinds = [k for k in c.get("segments", [])]
        # map rounds to segment kinds: appeal segments are rounds of their own
        rk, cur = [], None
        for k in kinds:
            if k in ("rotation", "leader_timeout"):
                if cur != "normal":
                    rk.append("normal"); cur = "normal"
            else:
                rk.append(k); cur = k
        kind = rk[i] if i < len(rk) else "normal"
        size_txt = "no jury on chain" if kind == "leader_appeal" else (f"{size} seat" + ("s" if size != 1 else ""))
        cells.append(f'<div class="cell" style="--c:{color(lab)}"><div class="r">round {i}</div><div class="l">{E(short(lab))}</div>'
                     f'<div class="m">{size_txt} · chain type {rt} {ok}</div></div>')
    return '<div class="ribbon">' + '<div class="arrow">→</div>'.join(cells) + "</div>"


TITLES = {
    "A1b": ("A1b · Repeat of A1", "Same path, separate contract, a few minutes later."),
    "A2b": ("A2b · Repeat of A2", "Same path, separate contract, a few minutes later."),
    "A4b": ("A4b · Repeat of A4", "Same path, separate contract; again appealed by the third party."),
    "A1": ("A1 · Successful leader appeal", "Clock says reject → UNDETERMINED. After the flip our appellant appeals; a new round of 11 accepts."),
    "A2": ("A2 · Successful validator appeal", "Clock says accept → ACCEPTED. After the flip our appellant appeals; the jury of 7 overturns it."),
    "A3": ("A3 · The ladder: validator appeal, then leader appeal", "Two flips inside one appeal window. The validator appeal succeeded; the chain then refused the second step (CanNotAppeal, by 22:05:41 UTC) on the 47-seat UNDETERMINED outcome, recorded as \"path not reached\"."),
    "A4": ("A4 · Successful leader-timeout appeal", "Only the first leader is slow. The third-party appellant appeals; the same committee minus that leader accepts."),
    "A5": ("A5 · Unsuccessful leader-timeout appeals", "Every leader is slow. The third-party appellant keeps appealing; each new leader times out too."),
    "smoke_T": ("Observed before registration · smoke_T", "Unplanned: four chained leader-timeout appeals by the third party (bonds 1030 → 9430)."),
    "smoke_T2": ("Observed before registration · smoke_T2", "Unplanned: the calibration run for A4."),
}


def tx_link(h):
    return f'<a href="{SCAN}/tx/{E(h)}" target="_blank" rel="noopener">{E(h[:10])}…{E(h[-6:])}</a>'


def scenario(sid):
    if sid not in CMP:
        return ""
    c = CMP[sid]
    t = ST["tx"][sid]
    title, sub = TITLES.get(sid, (sid, ""))
    exact = c["address_mismatches"] == 0 and c["round_mismatches"] == 0 and c.get("invariants") == "pass"
    penm = c.get("penalty_mismatches")
    if exact:
        badge = '<span class="badge warn">fee credits exact · leader correction not in simulator main (PR #37 models it)</span>' if penm else '<span class="badge ok">exact</span>'
    elif c.get("sim_error"):
        badge = '<span class="badge warn">not exact under the declared budget</span>'
    else:
        badge = '<span class="badge warn">attribution only</span>' if c.get("attribution_only") else '<span class="badge bad">differs</span>'
    from collections import Counter
    simok = not c.get("sim_error")
    labels = labels_of(c)
    rows = []
    rounds = sorted({x["round"] for x in c["per_round"]})
    for r in rounds:
        cells = [x for x in c["per_round"] if x["round"] == r]
        ch = Counter(x["chain"] for x in cells)
        si = Counter(x["sim"] for x in cells)
        fmt = lambda cn: ", ".join(f"{v}×{k}" if v > 1 else f"{k}" for k, v in sorted(cn.items(), key=lambda kv: -kv[0]))
        same = all(x["chain"] == x["sim"] for x in cells) if simok else None
        mark = "✓" if same else ("—" if same is None else "≠")
        cls = "" if same in (True, None) else ' class="diff"'
        lab = labels[r] if r < len(labels) else ""
        rows.append(f'<tr{cls}><td>{r}</td><td>{E(short(lab))}</td><td class="num">{len(cells)}</td><td class="num">{E(fmt(ch))}</td><td class="num">{E(fmt(si)) if simok else "—"}</td><td>{mark}</td></tr>')
    detail = "".join(f'<tr{"" if (x["chain"] == x["sim"] or not simok) else " class=diff"}><td>{x["round"]}</td><td class="mono">{E(x["address"])}</td><td class="num">{x["chain"]}</td><td class="num">{x["sim"] if simok else "—"}</td></tr>' for x in c["per_round"])
    note = (f'{c["addresses_compared"]} addresses, {c["address_mismatches"]} differ by total; {len(c["per_round"])} (round, address) cells, {c["round_mismatches"]} differ. Invariants: {E(str(c.get("invariants")))}.'
            if simok else f'Under the transaction\'s declared budget (appealRounds 0, raised to 1 by our harness for the appeal) the simulator raises <span class="mono">{E(c["sim_error"][:110])}</span>: the chain re-executed with {max(c["committees"])} seats (the simulator table\'s round-6 size, and about the active set of 48; which rule produced 47 is not established) and funded it beyond that budget. Post hoc, with appealRounds ≥ 2, the simulator reproduces every validator credit (compare-posthoc.json).')
    bonds = []
    for b in c["bonds"]:
        who = b.get("appealer") or b.get("appellant") or ""
        tag = "our appellant" if who.lower() in OURS else ("third party 0xD20E…" if who else "")
        amt = b.get("amount") or b.get("bondAmount") or ""
        extra = ""
        if b["event"] == "AppealBondResolved":
            extra = f' success={b.get("success")} return={b.get("returnAmount")}'
        if b["event"] == "AppealerRewardsCredited":
            extra = " " + " ".join(f"{k}={v}" for k, v in b.items() if k not in ("event", "block"))
        bonds.append(f'<li><b>{E(b["event"])}</b> {E(str(amt))} <span class="dim">{E(tag)}{E(extra)}</span></li>')
    pens = "".join(f'<li><b>ValidatorPenaltyRecorded</b> {p["chain_penalty"]} on round-{p["round"]} leader <span class="mono">{E(p["address"][:10])}…</span> <span class="dim">simulator: {p["sim_slashed_plus_burned"]}; EVM tx {E(p["evmTx"][:10])}… block {p["block"]} log {p["logIndex"]}</span></li>' for p in c.get("penalties", []))
    pens += "".join(f'<li><b>LeaderCorrectionCharged</b> appellantBonus {q["appellantBonus"]} + gainBound {q["gainBound"]}</li>' for q in c.get("leader_corrections", []))
    if pens:
        bonds.append(pens)
    checks = CHK.get(sid, {})
    chk_html = "".join(f'<span class="chk {"ok" if v.get("pass") else ("na" if v.get("pass") is None else "bad")}{"" if v.get("registered") else " extra"}" title="{E(v.get("detail", ""))}">{E(k)}{"" if v.get("registered") else " ·added"}</span>' for k, v in checks.items())
    if c.get("penalties"):
        chk_html += '<span class="chk warn" title="Chain charged the round-0 leader (ValidatorPenaltyRecorded + LeaderCorrectionCharged); simulator main 101c31e does not model it, open PR #37 does (post-hoc run: same leader, same bonus).">leader correction (PR #37)</span>'
    return f'''
<section class="card" id="{E(sid)}">
  <div class="head"><h3>{E(title)}</h3>{badge}</div>
  <p class="sub">{E(sub)}</p>
  {ribbon(sid)}
  <div class="chks">{chk_html}</div>
  <div class="grid2">
    <div><h4>Payout per round (time units; GENPerTimeUnit = 1 wei)</h4>
      <table><thead><tr><th>round</th><th>label</th><th>seats</th><th>chain paid</th><th>simulator</th><th></th></tr></thead><tbody>{"".join(rows)}</tbody></table>
      <p class="dim">{note}</p>
      <details><summary>Every address</summary><table><thead><tr><th>round</th><th>validator</th><th>chain</th><th>simulator</th></tr></thead><tbody>{detail}</tbody></table></details>
    </div>
    <div><h4>Bond events</h4><ul class="bonds">{"".join(bonds) or "<li class=dim>none</li>"}</ul>
      <h4>Transaction</h4><p>{tx_link(t["txId"])} · sent {E(t["sentAt"][:19])} UTC · args <span class="mono">{E(json.dumps(t["args"]))}</span></p>
      <p class="dim">Simulator labels: {E(", ".join(labels_of(c)))}</p>
    </div>
  </div>
</section>'''


# Plain-English headlines for the top tiles (the technical label stays underneath as the subtitle).
PLAIN_TILES = [
    ("pre-registered transactions exact", "planned runs where every fee payment matched the simulator"),
    ("registered checks passed", "planned checks that passed"),
    ("unplanned repeats exact", "extra repeat runs where every fee payment matched"),
    ("fee credits equal per address", "accounts whose fees matched the simulator, wherever it could run"),
    ("leader correction charged on chain", "winning appeals against a leader where the testnet fined that leader; the simulator has no such fine yet"),
    ("successful appeals in registered runs", "appeals that won on the testnet"),
]
PLAIN_WORDS = [
    "We made appeals win on GenLayer's Bradbury testnet on purpose, using a public clock, and checked who got paid against GenLayer's official fee simulator.",
    "Wherever the simulator could process a run, every account received exactly the fees it predicts, the leader fine below aside.",
    "When an appeal against the leader wins, the testnet also fines the original leader; most of that fine matches the appellant's reward. The simulator's current version has no such fine yet; a pending update to the simulator adds it. We found this afterwards, in the final audit.",
    "After an appeal against the validators' vote won, the testnet re-ran the transaction with a jury of 47 instead of the 11 the simulator expects, and paid beyond the transaction's budget. Why 47 is not known.",
    "Our tests cost others something: five validators were fined and an outside account lost eight bonds, all in test tokens. Everything is listed below.",
    "These are appeals made to win by a rule we set in advance: they test the fee accounting, not whether appeals fix a wrong majority.",
]


def plain_tile(k):
    for key, txt in PLAIN_TILES:
        if k.startswith(key):
            return txt
    return ""


def main():
    order = [k for k in ["A1", "A2", "A3", "A4", "A5"] + sorted(k for k in CMP if k.startswith("A") and k not in ("A1", "A2", "A3", "A4", "A5")) if k in CMP]
    observed = [k for k in ["smoke_T", "smoke_T2"] if k in CMP]
    head = CHK.get("_headline", {})
    css = open(os.path.join(ROOT, "web", "style.css")).read()
    body = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Appeal Ladder · successful appeals on GenLayer Bradbury, checked against the fee simulator</title><style>{css}</style></head><body>
<header class="hero"><div class="wrap">
<div class="kicker">Brilliant Nodes · GenLayer Gas Fees Simulator Tests · Bradbury testnet, runs on 5 Dec 2026 (UTC)</div>
<h1>Appeal Ladder</h1>
<p class="lede">When an appeal on GenLayer actually overturns a decision, do the deployed contracts pay what the official fee simulator says? Earlier on-chain checks could only test appeals that failed. We made appeals succeed, on purpose and in public, with a clock.</p>
<div class="plainbox"><h2>In plain words</h2><ul>{"".join(f"<li>{E(x)}</li>" for x in PLAIN_WORDS)}</ul></div>
<div class="stats">{"".join(f'<div class="stat"><div class="n">{E(str(v))}</div><div class="p">{E(plain_tile(k))}</div><div class="t">{E(k)}</div></div>' for k, v in head.items())}</div>
</div></header>
<main class="wrap">
<section class="explain"><h2>How an appeal is made to succeed</h2>
<div class="clock"><div class="lane"><div class="seg a">accept</div><div class="flip">flip</div><div class="seg r">reject</div></div>
<p>Every validator reads the current time from Cloudflare's public <span class="mono">/cdn-cgi/trace</span>. The rule toggles at flip times written into the transaction itself (A1 starts at reject, A2 and A3 at accept; the picture shows the A2/A3 case), so anyone can check on chain which rule applied; the validators' own clock readings are not recorded. The original committee votes before the flip; the appeal jury votes after it. These are <b>induced</b> successful appeals: real Bradbury validators and the protocol's own success record, but the appellant knew the outcome. They test fee accounting on the successful paths, not whether appeals correct a faulty majority.</p></div>
</section>
<section class="card alert"><h2>The leader fine: charged on Bradbury, not yet in the simulator's current version</h2>
<p>On every successful leader-type appeal (4 of 4 registered and repeat runs, plus smoke_T2) the chain charged the <b>original round's leader</b>: <span class="mono">ValidatorPenaltyRecorded</span> 4025 = <span class="mono">LeaderCorrectionCharged</span> appellantBonus 3450 + gainBound 575 on a leader appeal, 1975 = 1650 + 325 on a leader-timeout appeal; appellantBonus equals the appellant's profit. The simulator's main branch (101c31e) does not model this; open simulator PR #37 ("owner-funded negative fees") does. Post hoc, PR #37 charges the same leader with the same bonus on all five records; it takes the 575 / 325 part as an input, so that part remains an open question. Fee credits match main exactly. Draft issues in <a href="https://github.com/brilliantnodes/appeal-ladder/tree/main/issues">issues/</a> (not opened).</p></section>
<h2>Registered scenarios</h2>
{"".join(scenario(s) for s in order if s in ("A1","A2","A3","A4","A5"))}
<h2>Unplanned repeats</h2>
<p class="dim">Added after the first runs succeeded, to get n = 2; reported apart.</p>
{"".join(scenario(s) for s in order if s not in ("A1","A2","A3","A4","A5"))}
<h2>Observed before registration</h2>
<p class="dim">Smoke transactions sent before the design was registered (DESIGN.md §8). Compared the same way, kept apart.</p>
{"".join(scenario(s) for s in observed)}
<section class="card"><h2>The third-party appellant</h2>
<p>Address <a class="mono" href="{SCAN}/address/0xD20EA26E2A59e9b3be5d91AF7668DcaefE68De7d" target="_blank" rel="noopener">0xD20EA26E…De7d</a> (about 1,000,000 test GEN) appealed every leader timeout we produced within seconds, depositing exactly the minimum bond, and chained appeals while leaders kept timing out. It did not appeal UNDETERMINED or ACCEPTED transactions. We do not know who runs it.</p></section>
<section class="card"><h2>Effects on others</h2><p>Test GEN on a testnet, but it touched other parties. Five validators were charged the leader correction although they followed the rule by their own clock (round-0 leaders of A1 and A1b: 4025 each; of A4, A4b and smoke_T2: 1975 each). The third-party appellant lost eight bonds (1100 + 2300 + 4700 + 9500 on A5, which we designed knowing it would appeal and lose; 1030 + 2230 + 4630 + 9430 on smoke_T). We offer this list to GenLayer with the report.</p></section>
<section class="card"><h2>Limits</h2><ul>
<li>Bradbury testnet, all runs on 5 Dec 2026 (UTC); one to three transactions per path, smoke tests included. Nothing about mainnet or Clarke.</li>
<li>Induced appeals: the overturn follows a public clock rule, not a faulty majority.</li>
<li>The simulator models time-unit fees only. Execution budget, receipt and storage fees are outside the comparison. Txid-less burn events were scanned over blocks 832000–832934; none concerns the penalised leaders.</li>
<li>The binary checks script, the penalty comparison, the post-hoc budget run, the PR #37 run, the A2/A3 appellant check (3500 on 1400) and the repeats were decided after the data were seen. The A4 and A5 paths were first seen in smoke tests (DESIGN.md §8).</li>
<li>GENPerTimeUnit is 1 wei on Bradbury, so every amount here is in time units and economically negligible.</li>
</ul></section>
<section class="card"><h2>Credit and reproduce</h2>
<p>Method and event decoding from <a href="https://github.com/Mutu-s/genlayer-fee-sim-testnet">Mutu-s (0xHub)/genlayer-fee-sim-testnet</a> (MIT); its "Not covered" list defined this gap. Simulator: <a href="https://github.com/genlayerlabs/genlayer-fee-distribution-simulator">genlayerlabs/genlayer-fee-distribution-simulator</a> at 101c31e. Code, design note, reviews and every raw log: <a href="https://github.com/brilliantnodes/appeal-ladder">github.com/brilliantnodes/appeal-ladder</a>.</p></section>
</main><footer class="wrap dim">Fictional labels; test GEN only. Built from data/bradbury by tools/make_page.py.</footer></body></html>'''
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    open(os.path.join(ROOT, "docs", "index.html"), "w").write(body)
    print("docs/index.html", len(body))


if __name__ == "__main__":
    main()
