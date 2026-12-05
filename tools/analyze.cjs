// Read-only: decode each recorded transaction's full log history; keep fee, vote and round events.
// Adapted from Mutu-s/genlayer-fee-sim-testnet onchain/analyze.cjs (MIT). Usage: node tools/analyze.cjs [ids...]
const fs = require("fs");
const path = require("path");
const { fetchDecoded } = require("./mutu/decode.cjs");
const { state, DATA, J } = require("./common.cjs");
const KEEP = /Fee|Refund|Bond|Appeal|Deepthought|Developer|Penalt|Withheld|Receipt|VoteRevealed|Activated|Rotated|LeaderTimeout|Accepted|Undetermined|Finalized|DecisionMaterialized|RoundTypeAssigned|RoundNumber|Burn|Timeout|Idle|Slash|Void/;
(async () => {
  const s = state();
  const ids = process.argv.length > 2 ? process.argv.slice(2) : Object.keys(s.tx || {});
  fs.mkdirSync(path.join(DATA, "events"), { recursive: true });
  for (const id of ids) {
    const t = s.tx[id];
    const r = await fetchDecoded(t.txId, t.fromBlock);
    const ev = r.logs.filter((l) => KEEP.test(l.event) && !/PhaseTimeoutsPopulated|VoteCommitted/.test(l.event));
    fs.writeFileSync(path.join(DATA, "events", `${id}.json`), J({ id, txId: t.txId, latest: String(r.latest), all: r.logs.length, events: ev }));
    console.log("==", id, ev.length, "kept of", r.logs.length);
    for (const l of ev) {
      const a = { ...l.args }; delete a.txId; delete a.fromTxId;
      if (l.event === "DecisionMaterialized") for (const k of Object.keys(a)) if (!["decisionId", "status", "result", "appealDeadline"].includes(k)) delete a[k];
      console.log(" ", l.block, l.event, J(a).slice(0, 200));
    }
  }
})().catch((e) => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
