// From Mutu-s/genlayer-fee-sim-testnet onchain/decode.cjs (MIT, see LICENSE in this folder). Unchanged except the require path.
// Read-only: fetch + decode every log carrying txId (topic1/topic2) from block `from`. Usage: node decode.cjs <txId> <from> [out.json]
const fs = require("fs");
const { decodeEventLog } = require("viem");
const { pub, sleep } = require("../common.cjs");
const topics = JSON.parse(fs.readFileSync(__dirname + "/topics.json", "utf8"));
const NAMES = { "0x0f4f0e05475723790e4a2ed0598370783c300926": "ConsensusMain", "0x8e8b6194020db1cbef9c6c9dcfee8fff1e5e33c3": "FeeManager", "0x2247b85b7ca7fb1fea990b4afab4328d9c597f28": "ConsensusData", "0xce16862eaf10b97a0619bebb662991fb4a52e346": "Staking", "0xa6bdb728b82c23786d6e3cafc0b97235490a64fb": "RoundsStorage", "0x10f2d70abb8f588f96beb1a02c99163eb75a2cf1": "Appeals" };
async function fetchDecoded(txId, from) {
  const latest = await pub.getBlockNumber();
  const raw = [];
  for (const pos of [1, 2]) for (let s = BigInt(from); s <= latest; s += 5000n) {
    await sleep(250);
    const e = s + 4999n > latest ? latest : s + 4999n;
    const t = pos === 1 ? [null, txId] : [null, null, txId];
    raw.push(...(await pub.request({ method: "eth_getLogs", params: [{ fromBlock: "0x" + s.toString(16), toBlock: "0x" + e.toString(16), topics: t }] })));
  }
  const seen = new Set();
  const out = [];
  for (const l of raw) {
    const k = l.transactionHash + l.logIndex; if (seen.has(k)) continue; seen.add(k);
    const item = topics[l.topics[0]];
    let name = "?", args = { data: l.data };
    if (item) { try { const d = decodeEventLog({ abi: [item], data: l.data, topics: l.topics }); name = d.eventName; args = d.args; } catch { name = item.name + "(undecoded)"; } }
    out.push({ block: parseInt(l.blockNumber), logIndex: parseInt(l.logIndex), evmTx: l.transactionHash, contract: NAMES[l.address.toLowerCase()] || l.address, event: name, args });
  }
  out.sort((a, b) => a.block - b.block || a.logIndex - b.logIndex);
  return { latest, logs: out };
}
module.exports = { fetchDecoded };
if (require.main === module) {
  const [txId, from, file] = process.argv.slice(2);
  fetchDecoded(txId, from).then((r) => {
    const j = JSON.stringify(r, (k, v) => (typeof v === "bigint" ? v.toString() : v), 1);
    if (file) fs.writeFileSync(file, j);
    for (const l of r.logs) console.log(l.block, l.contract.slice(0, 14).padEnd(14), l.event, JSON.stringify(l.args, (k, v) => (typeof v === "bigint" ? v.toString() : v)).replace(new RegExp(txId, "gi"), "<tx>").slice(0, 260));
  });
}
