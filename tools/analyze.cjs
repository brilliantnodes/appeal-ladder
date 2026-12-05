// Read-only: fetch and decode EVERY log carrying each recorded txId (unfiltered), with block timestamps.
// Adapted from Mutu-s (0xHub)/genlayer-fee-sim-testnet onchain/analyze.cjs (MIT, tools/mutu/LICENSE).
// Note: burn/penalty events that carry no txId (ValidatorFeePenaltyBurned, ForfeitedRewardsBurned,
// BurnAccrued) are not fetched; burns are out of scope (DESIGN.md section 6).
// Usage: NET=... node tools/analyze.cjs [ids...]
const fs = require("fs");
const path = require("path");
const { fetchDecoded } = require("./mutu/decode.cjs");
const { pub, state, DATA, J, sleep } = require("./common.cjs");
(async () => {
  const s = state();
  const ids = process.argv.length > 2 ? process.argv.slice(2) : Object.keys(s.tx || {});
  fs.mkdirSync(path.join(DATA, "events"), { recursive: true });
  const tsCache = {};
  for (const id of ids) {
    const t = s.tx[id];
    const r = await fetchDecoded(t.txId, t.fromBlock);
    for (const l of r.logs) {
      if (!(l.block in tsCache)) { await sleep(150); tsCache[l.block] = Number((await pub.getBlock({ blockNumber: BigInt(l.block) })).timestamp); }
      l.ts = tsCache[l.block];
    }
    fs.writeFileSync(path.join(DATA, "events", `${id}.json`), J({ id, txId: t.txId, latest: String(r.latest), events: r.logs }));
    console.log("==", id, r.logs.length, "logs");
  }
})().catch((e) => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
