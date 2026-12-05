// Deploy contracts/appeal_ladder.py. Usage: NET=studio|bradbury node tools/deploy.cjs [name]
// With a name, the address is kept as state.contracts[name] (one instance per scenario).
const fs = require("fs");
const path = require("path");
const { NET, pub, owner, guard, log, state, save, J, ROOT } = require("./common.cjs");
(async () => {
  const { account, client } = await owner();
  if (NET === "studio") {
    try { await client.fundAccount({ address: account.address, amount: 100n * 10n ** 18n }); } catch (e) { console.log("fund:", e.shortMessage || e.message); }
  }
  const b0 = await guard(account.address);
  console.log(NET, "owner", account.address, "balance", String(b0));
  const est = await client.estimateTransactionFees({ leaderTimeunitsAllocation: 100n, validatorTimeunitsAllocation: 200n, rotations: [0n], executionBudgetPerRound: BigInt(process.env.EXEC_BUDGET || "1000000000000000") });
  const code = fs.readFileSync(path.join(ROOT, "contracts", "appeal_ladder.py"), "utf8");
  const sha = require("crypto").createHash("sha256").update(code).digest("hex");
  const t0 = Date.now();
  const hash = await client.deployContract({ code, args: [], leaderOnly: false, fees: { distribution: est.distribution, feeValue: est.feeValue } });
  console.log("deploy txId", hash);
  log({ step: "deploy-submit", txId: hash, feeValue: est.feeValue, codeSha256: sha, balanceBefore: b0 });
  const r = await client.waitForTransactionReceipt({ hash, status: "ACCEPTED", retries: 240, interval: 5000 });
  const addr = r?.txDataDecoded?.contractAddress || r?.data?.contract_address || r?.recipient || r?.to_address;
  const b1 = await pub.getBalance({ address: account.address });
  console.log("status", r?.statusName || r?.status_name, "contract", addr, "secs", (Date.now() - t0) / 1000);
  log({ step: "deploy-accepted", txId: hash, contract: addr, status: r?.statusName || r?.status_name, balanceAfter: b1 });
  const s = state(); const name = process.argv[2];
  if (name) { s.contracts = s.contracts || {}; s.contracts[name] = { contract: addr, deployTx: hash, codeSha256: sha, status: r?.txExecutionResultName || null }; }
  else { s.contract = addr; s.deployTx = hash; s.codeSha256 = sha; }
  save(s);
})().catch((e) => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
