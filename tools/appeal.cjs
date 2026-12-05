// Appeal a recorded transaction, with guards. Adapted from Mutu-s (0xHub)/genlayer-fee-sim-testnet
// onchain/appeal.cjs (MIT, tools/mutu/LICENSE). One appeal per call, never retried.
// Usage: NET=... node tools/appeal.cjs <id> <expectedStatus> <flipUnix|0> [maxWaitSeconds]
//   Waits until the tx shows <expectedStatus> and now >= flip + 120 s. Refuses (logs "path not reached")
//   if the status is another open status, if the decision came less than 120 s before the flip, or if
//   fewer than 300 s remain before appealDeadline. Signs with the separate appellant key (APPELLANT=1,
//   default) or the sender key (APPELLANT=0). Caps the appeal value at 0.01 GEN.
const fs = require("fs");
const path = require("path");
const { pub, owner, guard, log, state, save, sleep, J, ROOT, chain, RPC } = require("./common.cjs");
const { fetchDecoded } = require("./mutu/decode.cjs");
const OPEN = new Set(["ACCEPTED", "UNDETERMINED", "LEADER_TIMEOUT", "VALIDATORS_TIMEOUT"]);
const CAP = 10n ** 16n;
async function appellant() {
  if (process.env.APPELLANT === "0") return owner();
  const { Wallet } = require("ethers");
  const { createClient, createAccount } = require("genlayer-js");
  const w = await Wallet.fromEncryptedJson(fs.readFileSync(path.join(ROOT, "secrets", "appellant.json"), "utf8"),
    fs.readFileSync(path.join(ROOT, "secrets", "appellant.pass"), "utf8").trim());
  const account = createAccount(w.privateKey);
  return { account, client: createClient({ chain, account, endpoint: RPC }) };
}
(async () => {
  const [id, expected, flipS, mw] = process.argv.slice(2);
  const flip = Number(flipS || 0), deadline = Date.now() + 1000 * Number(mw || 2400);
  const { account, client } = await appellant();
  let s = state();
  const t = s.tx[id];
  if (!t) throw new Error("unknown id " + id);
  const refuse = (why, extra = {}) => { log({ step: "path-not-reached", id, txId: t.txId, why, ...extra }); console.log(id, "NOT APPEALED:", why); process.exit(0); };
  let st;
  for (;;) {
    const r = await client.getTransaction({ hash: t.txId });
    st = r.statusName || r.status_name;
    const now = Math.floor(Date.now() / 1000);
    if (st === "FINALIZED") refuse("finalized before the appeal");
    if (now >= flip + 120) {
      if (st === expected) break;
      if (OPEN.has(st)) refuse("status " + st + ", expected " + expected);
    }
    if (Date.now() > deadline) refuse("timed out waiting, status " + st);
    await sleep(5000);
  }
  // decision time and appeal deadline from the chain
  const d = await fetchDecoded(t.txId, t.fromBlock);
  const dm = d.logs.filter((l) => l.event === "DecisionMaterialized").pop();
  if (!dm) refuse("no DecisionMaterialized yet");
  const blk = await pub.getBlock({ blockNumber: BigInt(dm.block) });
  const decidedAt = Number(blk.timestamp), appealDeadline = Number(dm.args.appealDeadline);
  const now = Math.floor(Date.now() / 1000);
  if (flip && flip - decidedAt < 120) refuse("decision too close to the flip", { decidedAt, flip });
  if (appealDeadline - now < 300) refuse("less than 5 min before appealDeadline", { appealDeadline, now });
  if (process.env.APPELLANT === "0") await guard(account.address);
  let charge, src = "getAppealCharge";
  try { charge = await client.getAppealCharge({ txId: t.txId }); } catch (e) { charge = await client.getMinAppealBond({ txId: t.txId }); src = "getMinAppealBond (bond only; may underfund)"; }
  if (charge > CAP) refuse("appeal charge above the 0.01 GEN cap", { charge: String(charge) });
  let bondQuote = null; try { bondQuote = String(await client.getMinAppealBond({ txId: t.txId })); } catch (e) {}
  const bal = await pub.getBalance({ address: account.address });
  const fromBlock = await pub.getBlockNumber();
  const at = Math.floor(Date.now() / 1000);
  const evm = await client.appealTransaction({ txId: t.txId, value: charge });
  s = state();
  s.tx[id].appeals.push({ appellant: account.address, statusAtAppeal: st, charge: String(charge), chargeSource: src, minBondQuote: bondQuote,
    decidedAt, appealDeadline, flip, fromBlock: String(fromBlock), atUnix: at, at: new Date(at * 1000).toISOString(),
    returnedByAppealTransaction: typeof evm === "string" ? evm : J(evm).slice(0, 200), appellantBalanceBefore: String(bal) });
  save(s);
  log({ step: "appeal", id, txId: t.txId, appellant: account.address, statusAtAppeal: st, value: charge, minBondQuote: bondQuote, decidedAt, appealDeadline });
  console.log(id, "appealed at", st, "value", String(charge), "bond quote", bondQuote, "deadline in", appealDeadline - at, "s");
})().catch((e) => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
