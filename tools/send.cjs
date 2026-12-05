// Submit one write to the deployed AppealLadder and record it.
// Usage: NET=... node tools/send.cjs <id> <fn> '<json args>' '<json fee options>' [contractName]
//   fee options (bigints as strings): leaderTimeunitsAllocation, validatorTimeunitsAllocation,
//   rotations (array), appealRounds, executionBudgetPerRound
// One send only; never retried automatically (a retry after the node took it would be a second tx).
const { pub, owner, guard, log, state, save } = require("./common.cjs");
const big = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, Array.isArray(v) ? v.map(BigInt) : BigInt(v)]));
(async () => {
  const [id, fn, argsJ, optJ, cname] = process.argv.slice(2);
  const s = state();
  const contract = cname ? (s.contracts || {})[cname]?.contract : s.contract;
  if (!contract) throw new Error("deploy first");
  s.tx = s.tx || {};
  if (s.tx[id]) { console.log("already sent", id, s.tx[id].txId); return; }
  const { account, client } = await owner();
  const b = await guard(account.address);
  const args = JSON.parse(argsJ || "[]");
  const opt = big(JSON.parse(optJ || "{}"));
  const est = await client.estimateTransactionFees({ leaderTimeunitsAllocation: 100n, validatorTimeunitsAllocation: 200n, ...opt });
  const fromBlock = await pub.getBlockNumber();
  const txId = await client.writeContract({ address: contract, functionName: fn, args, value: 0n, leaderOnly: false, fees: { distribution: est.distribution, feeValue: est.feeValue } });
  s.tx[id] = { txId, contract, contractName: cname || null, fn, args, fromBlock: String(fromBlock), sentAt: new Date().toISOString(), sentUnix: Math.floor(Date.now() / 1000),
    feeValue: String(est.feeValue), distribution: JSON.parse(JSON.stringify(est.distribution, (k, v) => (typeof v === "bigint" ? v.toString() : v))), balanceBefore: String(b), appeals: [] };
  save(s);
  log({ step: "submit", id, txId, fn, args, feeValue: est.feeValue, balanceBefore: b });
  console.log(id, txId, "feeValue", String(est.feeValue));
})().catch((e) => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
