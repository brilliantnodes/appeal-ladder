// Shared client setup for Appeal Ladder (Studio dry runs and Bradbury).
// Adapted from Mutu-s/genlayer-fee-sim-testnet onchain/common.cjs (MIT): the Bradbury RPC
// needs a User-Agent and fewer than 8 requests per second.
// NET=studio | bradbury (default bradbury). The Bradbury key is a fresh test-only key in
// ../secrets (git-ignored), encrypted; it is never printed.
const fs = require("fs");
const path = require("path");
const { createPublicClient, http } = require("viem");
const chains = require("genlayer-js/chains");
const { createClient, createAccount } = require("genlayer-js");

const NET = process.env.NET || "bradbury";
const ROOT = path.join(__dirname, "..");
const DATA = path.join(ROOT, "data", NET);
fs.mkdirSync(DATA, { recursive: true });
const RPC = NET === "studio" ? "https://studio.genlayer.com/api" : "https://rpc.testnet-chain.genlayer.com";
const base = NET === "studio" ? chains.studionet : chains.testnetBradbury;
const chain = { ...base, rpcUrls: { default: { http: [RPC] } } };
const transport = http(RPC, { batch: false, fetchOptions: { headers: { "User-Agent": "appeal-ladder/1.0 (brilliantnodes)" } }, retryCount: 6, retryDelay: 1500 });
const pub = createPublicClient({ chain, transport });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const J = (o) => JSON.stringify(o, (k, v) => (typeof v === "bigint" ? v.toString() : v));
const LEDGER = path.join(DATA, "ledger.jsonl");
const log = (o) => fs.appendFileSync(LEDGER, J({ t: new Date().toISOString(), net: NET, ...o }) + "\n");
const BUDGET_WEI = BigInt(process.env.BUDGET_WEI || String(45n * 10n ** 17n)); // stop if more than this is spent

async function owner() {
  let pk;
  if (NET === "studio") {
    const f = path.join(ROOT, "secrets", "studio-key.txt");
    if (!fs.existsSync(f)) {
      const { Wallet } = require("ethers");
      fs.writeFileSync(f, Wallet.createRandom().privateKey, { mode: 0o600 });
    }
    pk = fs.readFileSync(f, "utf8").trim();
  } else {
    const { Wallet } = require("ethers");
    const w = await Wallet.fromEncryptedJson(fs.readFileSync(path.join(ROOT, "secrets", "key.json"), "utf8"),
      fs.readFileSync(path.join(ROOT, "secrets", "key.pass"), "utf8").trim());
    pk = w.privateKey;
  }
  const account = createAccount(pk);
  const client = createClient({ chain, account, endpoint: RPC });
  return { account, client };
}

function state() {
  const f = path.join(DATA, "state.json");
  return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : {};
}
function save(s) {
  fs.writeFileSync(path.join(DATA, "state.json"), JSON.stringify(s, (k, v) => (typeof v === "bigint" ? v.toString() : v), 1));
}
async function guard(addr) {
  const s = state();
  const b = await pub.getBalance({ address: addr });
  if (!s.startBalance) { s.startBalance = String(b); save(s); }
  if (BigInt(s.startBalance) - b > BUDGET_WEI) throw new Error(`budget guard: spent more than ${BUDGET_WEI} wei`);
  return b;
}
module.exports = { NET, RPC, chain, pub, sleep, J, log, owner, state, save, guard, DATA, ROOT };
