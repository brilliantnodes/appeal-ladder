// Print the status of recorded transactions. Usage: NET=... node tools/status.cjs [id...]
const { owner, state, J } = require("./common.cjs");
(async () => {
  const { client } = await owner();
  const s = state();
  const ids = process.argv.length > 2 ? process.argv.slice(2) : Object.keys(s.tx || {});
  for (const id of ids) {
    const t = s.tx[id];
    try {
      const r = await client.getTransaction({ hash: t.txId });
      const st = r.statusName || r.status_name || r.status;
      const res = r.resultName || r.result_name || r.result;
      const extra = { round: r.numOfRounds ?? r.num_of_rounds, appealed: r.appealed, appealUndetermined: r.appealUndetermined, lastVoteTimestamp: r.lastVoteTimestamp, timestamps: r.timestamps ? Object.fromEntries(Object.entries(r.timestamps).filter(([k, v]) => v && String(v) !== "0")) : undefined };
      console.log(id.padEnd(22), String(st).padEnd(14), String(res ?? "").padEnd(18), J(extra).slice(0, 300));
    } catch (e) { console.log(id, "ERR", (e.shortMessage || e.message).slice(0, 160)); }
  }
})().catch((e) => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
