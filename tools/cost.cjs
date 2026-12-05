// Net cost: 5 GEN funded to the test wallet minus what the test wallet and the appellant hold now. Writes data/bradbury/cost.json.
const fs = require("fs");
const path = require("path");
const { pub, DATA } = require("./common.cjs");
(async () => {
  const a = await pub.getBalance({ address: "0x1F84ff56F47b142A167d24026662DF615948c27f" });
  const b = await pub.getBalance({ address: "0x4675b79b47fDF2F0F4bac6438fef68b9c9D078D4" });
  const spent = 5n * 10n ** 18n - a - b;
  const o = { funded_wei: (5n * 10n ** 18n).toString(), wallet_wei: a.toString(), appellant_wei: b.toString(), net_cost_wei: spent.toString(), net_cost_gen: Number(spent) / 1e18, at: new Date().toISOString() };
  fs.writeFileSync(path.join(DATA, "cost.json"), JSON.stringify(o, null, 1));
  console.log(o);
})();
