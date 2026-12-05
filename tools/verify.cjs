// Chain re-check: for every recorded transaction, re-fetch its logs from Bradbury and confirm the stored
// events (data/bradbury/events/<id>.json) are exactly what the chain returns (same EVM tx, log index,
// event name and decoded arguments), and that the transaction is FINALIZED. Writes data/bradbury/verify.json.
// Usage: node tools/verify.cjs [ids...]
const fs = require("fs");
const path = require("path");
const { fetchDecoded } = require("./mutu/decode.cjs");
const { owner, state, DATA, J } = require("./common.cjs");
(async () => {
  const { client } = await owner();
  const s = state();
  const ids = process.argv.length > 2 ? process.argv.slice(2) : Object.keys(s.tx).filter((k) => fs.existsSync(path.join(DATA, "events", k + ".json")));
  const out = {};
  for (const id of ids) {
    const t = s.tx[id];
    const stored = JSON.parse(fs.readFileSync(path.join(DATA, "events", id + ".json"), "utf8")).events;
    const fresh = (await fetchDecoded(t.txId, t.fromBlock)).logs;
    const key = (l) => `${l.evmTx}:${l.logIndex}:${l.event}:${J(l.args)}`;
    const a = new Set(stored.map(key)), b = new Set(fresh.map(key));
    const missing = [...a].filter((k) => !b.has(k)).length, extra = [...b].filter((k) => !a.has(k)).length;
    const r = await client.getTransaction({ hash: t.txId });
    out[id] = { txId: t.txId, status: r.statusName, stored: stored.length, chain: fresh.length, missing, extra, match: missing === 0 && extra === 0 && r.statusName === "FINALIZED" };
    console.log(id.padEnd(10), out[id].status, `stored ${stored.length} chain ${fresh.length} missing ${missing} extra ${extra}`, out[id].match ? "MATCH" : "DIFF");
  }
  const prev = fs.existsSync(path.join(DATA, "verify.json")) ? JSON.parse(fs.readFileSync(path.join(DATA, "verify.json"), "utf8")) : {};
  fs.writeFileSync(path.join(DATA, "verify.json"), J({ ...prev, ...out, _checkedAt: new Date().toISOString() }));
})().catch((e) => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
