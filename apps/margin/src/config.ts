import { z } from "zod";

/**
 * Every secret and address comes from the environment. Nothing in the agent
 * economy is hard-coded.
 */
const Env = z.object({
  NODE_ENV: z.enum(["development", "production", "test"]).default("development"),
  PORT: z.coerce.number().default(8787),
  PUBLIC_URL: z.string().url().default("http://localhost:8787").transform((u) => u.replace(/\/$/, "")),
  DATA_DIR: z.string().default("./data"), // mount a volume here in production
  LOG_LEVEL: z.enum(["debug", "info", "warn", "error"]).default("info"),

  // What the desk covers. Anything else is rejected before it reaches a model or a data provider.
  ASSETS: z.string().default("HBAR,ETH,SAUCE").transform((s) => s.split(",").map((a) => a.trim().toUpperCase()).filter(Boolean)),
  MAX_CONCURRENT_JOBS: z.coerce.number().int().min(1).default(3),
  TREASURY_MIN_INTERVAL_MIN: z.coerce.number().default(30), // re-think the treasury at most this often without a new signal
  BALANCE_REFRESH_SEC: z.coerce.number().default(60),
  SENTIMENT_TTL_MIN: z.coerce.number().default(10), // Herald resells one news scan for this long
  SNAPSHOT_TTL_SEC: z.coerce.number().default(60),

  HEDERA_NETWORK: z.enum(["testnet", "mainnet"]).default("testnet"),
  X402_FACILITATOR_URL: z.string().default("https://api.testnet.blocky402.com"),
  // One Hedera account per agent: id + ECDSA private key (hex, 0x-prefixed or raw DER).
  COORDINATOR_ACCOUNT_ID: z.string().optional(),
  COORDINATOR_PRIVATE_KEY: z.string().optional(),
  COORDINATOR_ERC8004_ID: z.string().optional(),
  SCOUT_ACCOUNT_ID: z.string().optional(),
  SCOUT_PRIVATE_KEY: z.string().optional(),
  SCOUT_ERC8004_ID: z.string().optional(),
  HERALD_ACCOUNT_ID: z.string().optional(),
  HERALD_PRIVATE_KEY: z.string().optional(),
  HERALD_ERC8004_ID: z.string().optional(),
  LEDGER_TOPIC_ID: z.string().optional(),
  AUDIT_TOPIC_ID: z.string().optional(),

  ANTHROPIC_MODEL: z.string().default("claude-opus-5-5"),

  SEPOLIA_RPC_URL: z.string().default("https://ethereum-sepolia-rpc.publicnode.com"),

  UNISWAP_API_KEY: z.string().optional(),
  UNISWAP_HEDGE_ETH: z.coerce.number().default(0.001),
  ADMIN_TOKEN: z.string().optional(),

  // Guardrails for the treasury trader.
  MAX_TRADE_HBAR: z.coerce.number().default(25),
  MIN_RESERVE_HBAR: z.coerce.number().default(50),
  HUMAN_APPROVAL_ABOVE_HBAR: z.coerce.number().default(15),
});

export const env = Env.parse(process.env);
export type AgentName = "coordinator" | "scout" | "herald";
export const AGENTS: AgentName[] = ["coordinator", "scout", "herald"];

export function agentCreds(name: AgentName) {
  const id = env[`${name.toUpperCase()}_ACCOUNT_ID` as const as keyof typeof env] as string | undefined;
  const key = env[`${name.toUpperCase()}_PRIVATE_KEY` as const as keyof typeof env] as string | undefined;
  if (!id || !key) throw new Error(`Missing Hedera credentials for agent "${name}" (${name.toUpperCase()}_ACCOUNT_ID / _PRIVATE_KEY)`);
  return { id, key };
}

export const isProd = env.NODE_ENV === "production";

/** Fail fast at boot with one clear message instead of failing on the first request. */
export function preflight() {
  const missing: string[] = [];
  for (const a of AGENTS) {
    if (!env[`${a.toUpperCase()}_ACCOUNT_ID` as keyof typeof env]) missing.push(`${a.toUpperCase()}_ACCOUNT_ID`);
    if (!env[`${a.toUpperCase()}_PRIVATE_KEY` as keyof typeof env]) missing.push(`${a.toUpperCase()}_PRIVATE_KEY`);
  }
  if (isProd) {
    if (!env.LEDGER_TOPIC_ID) missing.push("LEDGER_TOPIC_ID (run npm run setup:hedera)");
    if (!env.AUDIT_TOPIC_ID) missing.push("AUDIT_TOPIC_ID (run npm run setup:hedera)");
    if (!env.ADMIN_TOKEN || env.ADMIN_TOKEN.length < 24) missing.push("ADMIN_TOKEN (24+ chars)");
    if (env.PUBLIC_URL.startsWith("http://localhost")) missing.push("PUBLIC_URL (the deployed https URL)");
  }
  if (missing.length) throw new Error(`Margin cannot start. Missing or invalid config:\n  - ${missing.join("\n  - ")}`);
  return {
    // Without Claude the firm runs degraded: Scout trades, Margin and Herald stay shut (and charge nobody).
    claude: Boolean(process.env.ANTHROPIC_API_KEY || process.env.ANTHROPIC_AUTH_TOKEN),
    uniswapApi: Boolean(env.UNISWAP_API_KEY),
    hcs: Boolean(env.LEDGER_TOPIC_ID && env.AUDIT_TOPIC_ID),
  };
}

export const hashscan = (path: string) =>
  `https://hashscan.io/${env.HEDERA_NETWORK}/${path}`;

/** ERC-8004 identity registry on Hedera, where each agent registered. */
export const HEDERA_CHAIN_ID = env.HEDERA_NETWORK === "mainnet" ? 295 : 296;
export const ERC8004_REGISTRY = "0x8004A818BFB912233c491871b3d84c89A494BD9e";
