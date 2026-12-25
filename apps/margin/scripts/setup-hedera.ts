/**
 * One-time bootstrap. Needs only COORDINATOR_ACCOUNT_ID / _PRIVATE_KEY (a funded
 * ECDSA portal account). Idempotent: anything already in .env is kept.
 *
 *   npm run setup:hedera
 */
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { AccountCreateTransaction, Hbar, PrivateKey, TokenAssociateTransaction } from "@hiero-ledger/sdk";
import { createWalletClient, http, parseAbi, parseEventLogs, type Hex } from "viem";
import { privateKeyToAccount } from "viem/accounts";
import { clientFor, createTopic, parseKey } from "../src/hedera/client.js";
import { hederaEvm, pub, SAUCER } from "../src/hedera/saucerswap.js";

const ENV = new URL("../.env", import.meta.url);
const text = existsSync(ENV) ? readFileSync(ENV, "utf8") : "";
const vars = new Map(text.split("\n").filter((l) => l.includes("=") && !l.startsWith("#")).map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1)]));
const save = (k: string, v: string) => {
  vars.set(k, v);
  process.env[k] = v;
  const lines = text.split("\n").filter((l) => !vars.has(l.slice(0, l.indexOf("="))) || l.startsWith("#"));
  writeFileSync(ENV, [...lines.filter(Boolean), ...[...vars].map(([a, b]) => `${a}=${b}`)].join("\n") + "\n");
  console.log(`  .env ${k}=${k.includes("KEY") ? "<secret>" : v}`);
};

if (!process.env.COORDINATOR_ACCOUNT_ID || !process.env.COORDINATOR_PRIVATE_KEY) {
  console.error("Set COORDINATOR_ACCOUNT_ID and COORDINATOR_PRIVATE_KEY (ECDSA, from portal.hedera.com) in apps/margin/.env first.");
  process.exit(1);
}
const boss = clientFor("coordinator");

// 1. Sub-agent accounts, each with its own ECDSA key and EVM alias.
for (const agent of ["SCOUT", "HERALD"] as const) {
  if (process.env[`${agent}_ACCOUNT_ID`]) continue;
  const key = PrivateKey.generateECDSA();
  const tx = await new AccountCreateTransaction()
    .setECDSAKeyWithAlias(key)
    .setInitialBalance(new Hbar(40))
    .setMaxAutomaticTokenAssociations(-1)
    .setAccountMemo(`margin ${agent.toLowerCase()} agent`)
    .execute(boss);
  const id = (await tx.getReceipt(boss)).accountId!.toString();
  console.log(`created ${agent.toLowerCase()} ${id}`);
  save(`${agent}_ACCOUNT_ID`, id);
  save(`${agent}_PRIVATE_KEY`, "0x" + key.toStringRaw());
}

// 2. The treasury trades HBAR <-> USDC, so the coordinator must hold USDC.
try {
  const tx = await new TokenAssociateTransaction().setAccountId(process.env.COORDINATOR_ACCOUNT_ID).setTokenIds([SAUCER.usdcId]).execute(boss);
  await tx.getReceipt(boss);
  console.log("associated USDC with coordinator");
} catch (e) {
  console.log(`USDC association: ${(e as Error).message.includes("ALREADY") ? "already associated" : (e as Error).message}`);
}

// 3. Public books and decision audit trail on HCS.
if (!process.env.LEDGER_TOPIC_ID) save("LEDGER_TOPIC_ID", await createTopic("coordinator", "Margin: revenue & cost ledger (margin.ledger/1)"));
if (!process.env.AUDIT_TOPIC_ID) save("AUDIT_TOPIC_ID", await createTopic("coordinator", "Margin: treasury decision audit (margin.decision/1)"));

// 4. On-chain identity: ERC-8004 IdentityRegistry on Hedera testnet. Each agent registers itself.
const REGISTRY = "0x8004A818BFB912233c491871b3d84c89A494BD9e";
const abi = parseAbi([
  "function register(string agentURI) returns (uint256)",
  "function setAgentURI(uint256 agentId, string newURI)",
  "function tokenURI(uint256 tokenId) view returns (string)",
  "event Registered(uint256 indexed agentId, string agentURI, address indexed owner)",
]);
const base = (process.env.PUBLIC_URL ?? "http://localhost:8787").replace(/\/$/, "");
for (const agent of ["COORDINATOR", "SCOUT", "HERALD"] as const) {
  const uri = `${base}/agents/${agent.toLowerCase()}.json`;
  const raw = parseKey(process.env[`${agent}_PRIVATE_KEY`]!).toStringRaw();
  const wallet = createWalletClient({ account: privateKeyToAccount(`0x${raw}` as Hex), chain: hederaEvm, transport: http() });
  const existing = process.env[`${agent}_ERC8004_ID`];
  if (existing) {
    // Already registered: keep the on-chain agentURI pointing at the current deployment.
    const current = await pub.readContract({ address: REGISTRY, abi, functionName: "tokenURI", args: [BigInt(existing)] }).catch(() => "");
    if (current !== uri) {
      const hash = await wallet.writeContract({ address: REGISTRY, abi, functionName: "setAgentURI", args: [BigInt(existing), uri], gas: 400_000n });
      await pub.waitForTransactionReceipt({ hash });
      console.log(`  ERC-8004 #${existing} (${agent.toLowerCase()}) URI -> ${uri}`);
    }
    continue;
  }
  const hash = await wallet.writeContract({ address: REGISTRY, abi, functionName: "register", args: [uri], gas: 600_000n });
  const rcpt = await pub.waitForTransactionReceipt({ hash });
  const [ev] = parseEventLogs({ abi, logs: rcpt.logs, eventName: "Registered" });
  console.log(`  ERC-8004 registered ${agent.toLowerCase()} as #${ev.args.agentId}: https://hashscan.io/testnet/transaction/${hash}`);
  save(`${agent}_ERC8004_ID`, String(ev.args.agentId));
}
console.log("\nHedera side ready. Next: npm start.");
process.exit(0);
