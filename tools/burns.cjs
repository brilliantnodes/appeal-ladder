// Read-only: fetch the txId-less burn/penalty events (ValidatorFeePenaltyBurned, BurnAccrued,
// ForfeitedRewardsBurned, SharelessFeesBurned) in the settlement blocks of each recorded transaction,
// i.e. the blocks where its LeaderCorrectionCharged / ValidatorPenaltyRecorded / TransactionFeesFinalized
// events sit, and keep those whose validator (when indexed) is the penalised leader or that sit in the
// same EVM transaction. Writes data/bradbury/burns.json. Usage: node tools/burns.cjs
const fs = require("fs");
const path = require("path");
const { decodeEventLog } = require("viem");
const { pub, state, DATA, J, sleep } = require("./common.cjs");
const topics = JSON.parse(fs.readFileSync(path.join(__dirname, "mutu", "topics.json"), "utf8"));
const WANT = Object.entries(topics).filter(([k, v]) => ["ValidatorFeePenaltyBurned", "BurnAccrued", "ForfeitedRewardsBurned", "SharelessFeesBurned"].includes(v.name));
(async () => {
  const s = state();
  const out = {};
  for (const id of Object.keys(s.tx)) {
    const f = path.join(DATA, "events", id + ".json");
    if (!fs.existsSync(f)) continue;
    const ev = JSON.parse(fs.readFileSync(f, "utf8")).events;
    const settle = ev.filter((e) => ["LeaderCorrectionCharged", "ValidatorPenaltyRecorded", "TransactionFeesFinalized"].includes(e.event));
    if (!settle.length) continue;
    const evmTxs = new Set(settle.map((e) => e.evmTx.toLowerCase()));
    const blocks = [...new Set(settle.map((e) => e.block))];
    const found = [];
    for (const b of blocks) {
      await sleep(250);
      const raw = await pub.request({ method: "eth_getLogs", params: [{ fromBlock: "0x" + b.toString(16), toBlock: "0x" + b.toString(16), topics: [WANT.map(([k]) => k)] }] });
      for (const l of raw) {
        if (!evmTxs.has(l.transactionHash.toLowerCase())) continue;
        const item = topics[l.topics[0]];
        const d = decodeEventLog({ abi: [item], data: l.data, topics: l.topics });
        found.push({ block: parseInt(l.blockNumber), logIndex: parseInt(l.logIndex), evmTx: l.transactionHash, event: d.eventName, args: d.args });
      }
    }
    out[id] = { penalties: ev.filter((e) => ["ValidatorPenaltyRecorded", "LeaderCorrectionCharged"].includes(e.event)).map((e) => ({ event: e.event, block: e.block, logIndex: e.logIndex, evmTx: e.evmTx, args: e.args })), burnsInSameEvmTx: found };
    console.log(id, out[id].penalties.length, "penalty events;", found.length, "burn events in the same EVM tx:", J(found.map((x) => [x.event, x.args.amount, x.args.validator])).slice(0, 200));
  }
  // Window scan: every burn event of these four kinds from block 832000 to the chain head; validator-indexed ones
  // are matched against the penalised leaders.
  const leaders = new Set(Object.values(out).flatMap((o) => o.penalties.filter((p) => p.event === "ValidatorPenaltyRecorded").map((p) => p.args.validator.toLowerCase())));
  const head = await pub.getBlockNumber();
  const all = [];
  for (let b = 832000n; b <= head; b += 2000n) {
    await sleep(250);
    const e = b + 1999n > head ? head : b + 1999n;
    const raw = await pub.request({ method: "eth_getLogs", params: [{ fromBlock: "0x" + b.toString(16), toBlock: "0x" + e.toString(16), topics: [WANT.map(([k]) => k)] }] });
    for (const l of raw) {
      const d = decodeEventLog({ abi: [topics[l.topics[0]]], data: l.data, topics: l.topics });
      all.push({ block: parseInt(l.blockNumber), logIndex: parseInt(l.logIndex), evmTx: l.transactionHash, event: d.eventName, args: d.args, penalisedLeader: d.args.validator ? leaders.has(String(d.args.validator).toLowerCase()) : null });
    }
  }
  out._window = { fromBlock: 832000, toBlock: Number(head), burnEvents: all.length, onPenalisedLeaders: all.filter((x) => x.penalisedLeader).length, events: all };
  console.log("window 832000 ..", String(head), ":", all.length, "burn events,", out._window.onPenalisedLeaders, "on penalised leaders");
  fs.writeFileSync(path.join(DATA, "burns.json"), J(out));
})().catch((e) => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
