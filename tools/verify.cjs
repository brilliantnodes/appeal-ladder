// Chain re-check, read-only and keyless. For every recorded transaction:
//  1. re-fetch its logs (txId in topic 1 or 2) and confirm the stored decoded events are identical;
//  2. independently of the decoder, fetch every EVM receipt those logs sit in and confirm that each stored
//     event's (EVM tx, logIndex) exists there, carries the txId in topic 1 or 2, and has the topic0 of the
//     event name the file claims (from the ABI table); list the topic0 of every log we could not decode;
//  3. confirm the transaction is FINALIZED.
// Writes data/bradbury/verify.json. Usage: node tools/verify.cjs [ids...]
const fs = require("fs");
const path = require("path");
const { createClient } = require("genlayer-js");
const { fetchDecoded } = require("./mutu/decode.cjs");
const { pub, chain, RPC, state, DATA, J, sleep } = require("./common.cjs");
const topics = JSON.parse(fs.readFileSync(path.join(__dirname, "mutu", "topics.json"), "utf8"));
const byName = {};
for (const [t0, item] of Object.entries(topics)) (byName[item.name] = byName[item.name] || new Set()).add(t0.toLowerCase());
(async () => {
  const client = createClient({ chain, endpoint: RPC });
  const s = state();
  const ids = process.argv.length > 2 ? process.argv.slice(2) : Object.keys(s.tx).filter((k) => fs.existsSync(path.join(DATA, "events", k + ".json")));
  const out = {};
  const rc = {};
  for (const id of ids) {
    const t = s.tx[id];
    const stored = JSON.parse(fs.readFileSync(path.join(DATA, "events", id + ".json"), "utf8")).events;
    const fresh = (await fetchDecoded(t.txId, t.fromBlock)).logs;
    const key = (l) => `${l.evmTx}:${l.logIndex}:${l.event}:${J(l.args)}`;
    const a = new Set(stored.map(key)), b = new Set(fresh.map(key));
    const missing = [...a].filter((k) => !b.has(k)).length, extra = [...b].filter((k) => !a.has(k)).length;
    let rawOk = 0, rawBad = [];
    const undecoded = {};
    const txTopic = "0x" + t.txId.toLowerCase().slice(2).padStart(64, "0");
    for (const e of stored) {
      const h = e.evmTx.toLowerCase();
      if (!rc[h]) { await sleep(120); rc[h] = await pub.request({ method: "eth_getTransactionReceipt", params: [h] }); }
      const log = (rc[h].logs || []).find((l) => parseInt(l.logIndex) === e.logIndex);
      const t0 = log && log.topics[0].toLowerCase();
      const hasTx = log && (log.topics[1]?.toLowerCase() === txTopic || log.topics[2]?.toLowerCase() === txTopic);
      if (e.event === "?" || e.event.endsWith("(undecoded)")) { if (log) undecoded[t0] = (undecoded[t0] || 0) + 1; if (log && hasTx) rawOk++; else rawBad.push(e.logIndex); continue; }
      if (log && hasTx && byName[e.event] && byName[e.event].has(t0)) rawOk++; else rawBad.push(`${e.event}@${e.logIndex}`);
    }
    const r = await client.getTransaction({ hash: t.txId });
    out[id] = { txId: t.txId, status: r.statusName, stored: stored.length, chain: fresh.length, missing, extra,
      rawReceiptChecked: rawOk, rawReceiptMismatch: rawBad, undecodedTopic0: undecoded,
      match: missing === 0 && extra === 0 && rawBad.length === 0 && r.statusName === "FINALIZED" };
    console.log(id.padEnd(10), out[id].status, `stored ${stored.length} chain ${fresh.length} missing ${missing} extra ${extra} raw ok ${rawOk} raw bad ${rawBad.length}`, out[id].match ? "MATCH" : "DIFF");
  }
  const prev = fs.existsSync(path.join(DATA, "verify.json")) ? JSON.parse(fs.readFileSync(path.join(DATA, "verify.json"), "utf8")) : {};
  fs.writeFileSync(path.join(DATA, "verify.json"), J({ ...prev, ...out, _checkedAt: new Date().toISOString(), _method: "keyless; decoded logs re-fetched and compared; each log also checked in its raw EVM receipt (topic0 and txId topic)" }));
})().catch((e) => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
