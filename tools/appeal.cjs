// Appeal a recorded transaction once its decision is in and (optionally) after a given unix time.
// Usage: NET=... node tools/appeal.cjs <id> [notBeforeUnix] [maxWaitSeconds]
// Adapted from Mutu-s/genlayer-fee-sim-testnet onchain/appeal.cjs (MIT). One appeal per call.
const { pub, owner, guard, log, state, save, sleep, J } = require("./common.cjs");
const OPEN = new Set(["ACCEPTED", "UNDETERMINED", "LEADER_TIMEOUT", "VALIDATORS_TIMEOUT"]);
(async () => {
  const [id, nb, mw] = process.argv.slice(2);
  const notBefore = Number(nb || 0), deadline = Date.now() + 1000 * Number(mw || 2400);
  const { account, client } = await owner();
  let s = state();
  const t = s.tx[id];
  if (!t) throw new Error("unknown id " + id);
  let st;
  for (;;) {
    const r = await client.getTransaction({ hash: t.txId });
    st = r.statusName || r.status_name;
    const now = Math.floor(Date.now() / 1000);
    if (OPEN.has(st) && now >= notBefore) break;
    if (st === "FINALIZED") throw new Error(id + " finalized before it could be appealed");
    if (Date.now() > deadline) throw new Error(id + " timed out waiting, status " + st);
    await sleep(4000);
  }
  const b = await guard(account.address);
  let charge;
  try { charge = await client.getAppealCharge({ txId: t.txId }); } catch (e) { charge = await client.getMinAppealBond({ txId: t.txId }); }
  let can = true;
  try { can = await client.canAppeal({ txId: t.txId }); } catch (e) { console.log("canAppeal check failed:", (e.shortMessage || e.message).slice(0, 120)); }
  if (!can) { console.log(id, "canAppeal=false at status", st); log({ step: "appeal-refused", id, txId: t.txId, status: st }); return; }
  const fromBlock = await pub.getBlockNumber();
  const at = Math.floor(Date.now() / 1000);
  const evm = await client.appealTransaction({ txId: t.txId, value: charge });
  s = state();
  s.tx[id].appeals.push({ statusAtAppeal: st, charge: String(charge), fromBlock: String(fromBlock), atUnix: at, at: new Date(at * 1000).toISOString(), evmTx: typeof evm === "string" ? evm : J(evm).slice(0, 200), balanceBefore: String(b) });
  save(s);
  log({ step: "appeal", id, txId: t.txId, statusAtAppeal: st, value: charge, balanceBefore: b });
  console.log(id, "appealed at status", st, "value", String(charge), "unix", at);
})().catch((e) => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
