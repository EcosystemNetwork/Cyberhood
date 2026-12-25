import { timingSafeEqual } from "node:crypto";
import { serve } from "@hono/node-server";
import { serveStatic } from "@hono/node-server/serve-static";
import { Hono, type Context, type MiddlewareHandler } from "hono";
import { cors } from "hono/cors";
import { secureHeaders } from "hono/secure-headers";
import { bodyLimit } from "hono/body-limit";
import { streamSSE } from "hono/streaming";
import { AGENTS, agentCreds, env, hashscan, isProd, preflight, type AgentName } from "./config.js";
import { resourceServer, storefront, walletCheckout } from "./x402.js";
import { bus, emit, type BazaarEvent } from "./bus.js";
import { all, books, flushPending, loadLedger, record } from "./ledger.js";
import { snapshot } from "./agents/scout.js";
import { sentiment } from "./agents/herald.js";
import {
  execute, hbarUsd, loadState, ownAccounts, produceSignal, refreshBalances, refund, saveState, signalPriceFloor, state, treasuryCycle,
} from "./firm.js";
import { evmAddressOf, MIRROR } from "./hedera/mirror.js";
import { mountDirectory } from "./directory.js";
import { BadAsset, normalizeAsset } from "./assets.js";
import { errMsg, log } from "./log.js";

/* --------------------------------- boot ---------------------------------- */

const features = preflight(); // throws with a list of everything missing
loadState();
await loadLedger(MIRROR);
const evm: Partial<Record<AgentName, string | null>> = {};
await Promise.all(AGENTS.map(async (a) => (evm[a] = await evmAddressOf(agentCreds(a).id).catch(() => null))));

const app = new Hono();
const startedAt = Date.now();

/* ------------------------------- middleware ------------------------------- */

app.use(
  "*",
  secureHeaders({
    contentSecurityPolicy: {
      defaultSrc: ["'self'"],
      scriptSrc: ["'self'"],
      styleSrc: ["'self'"],
      imgSrc: ["'self'", "data:"],
      connectSrc: ["'self'"],
      frameAncestors: ["'none'"],
    },
    crossOriginResourcePolicy: "cross-origin", // agent cards and registration files are meant to be fetched from anywhere
  }),
);
app.use("*", bodyLimit({ maxSize: 64 * 1024 }));

// Machine-facing surfaces are open to any origin: other agents and directories must be able to reach them.
const openCors = cors({ origin: "*", allowHeaders: ["Content-Type", "X-PAYMENT", "PAYMENT-SIGNATURE"], exposeHeaders: ["PAYMENT-REQUIRED", "PAYMENT-RESPONSE", "X-PAYMENT-RESPONSE"] });
for (const p of ["/x402/*", "/agents/*", "/mcp", "/.well-known/*"]) app.use(p, openCors);

/** Fixed-window per-IP limiter for the free endpoints (paid ones are rate-limited by price). */
function rateLimit(perMinute: number): MiddlewareHandler {
  const hits = new Map<string, { n: number; reset: number }>();
  setInterval(() => {
    const now = Date.now();
    for (const [k, v] of hits) if (v.reset < now) hits.delete(k);
  }, 60_000).unref();
  return async (c, next) => {
    const ip = c.req.header("x-forwarded-for")?.split(",")[0].trim() || c.req.header("x-real-ip") || "local";
    const now = Date.now();
    const h = hits.get(ip) ?? { n: 0, reset: now + 60_000 };
    if (h.reset < now) Object.assign(h, { n: 0, reset: now + 60_000 });
    h.n++;
    hits.set(ip, h);
    if (h.n > perMinute) {
      c.header("Retry-After", String(Math.ceil((h.reset - now) / 1000)));
      return c.json({ error: "rate limited" }, 429);
    }
    await next();
  };
}
app.use("/api/*", rateLimit(120));
app.use("/mcp", rateLimit(60));

/** Reject unknown assets before any paywall: nobody pays for a request we would refuse. */
const assetGuard: MiddlewareHandler = async (c, next) => {
  const raw = c.req.path.split("/").pop();
  try {
    normalizeAsset(raw);
  } catch (e) {
    return c.json({ error: (e as Error).message }, 400);
  }
  await next();
};
app.use("/x402/*", assetGuard);
app.use("/buy/*", assetGuard);

app.onError((err, c) => {
  if (err instanceof BadAsset) return c.json({ error: err.message }, 400);
  log.error("request failed", { path: c.req.path, err: errMsg(err) });
  return c.json({ error: isProd ? "internal error" : errMsg(err) }, 500);
});

/* -------------------------------- revenue --------------------------------- */

const agentByAccount = (id: string) => AGENTS.find((a) => agentCreds(a).id === id);

async function earn(agent: AgentName, from: string, hbar: number, ref: string, memo: string) {
  const ext = !ownAccounts().has(from);
  await record({
    agent, kind: "revenue", category: "service", amount: hbar, asset: "HBAR", usd: hbar * (await hbarUsd()),
    counterparty: from, external: ext, txId: ref.startsWith("0x") ? undefined : ref, ref, memo,
  });
  if (ext) emit({ type: "courier", from, to: agent, hbar, ref, memo });
}

/* Every facilitator-settled x402 payment, from any agent anywhere, lands in the books here. */
resourceServer.onAfterSettle(async ({ requirements, result, paymentPayload }) => {
  const agent = agentByAccount(requirements.payTo);
  if (!agent || !result.success) return;
  const hbar = Number(result.amount ?? requirements.amount) / 1e8;
  const path = new URL((paymentPayload as any).resource?.url ?? "http://x/").pathname;
  await earn(agent, result.payer ?? "unknown", hbar, result.transaction, `x402 sale ${path}`).catch((e) =>
    log.error("could not book x402 sale", { tx: result.transaction, err: errMsg(e) }),
  );
});

/* ---------------- x402 storefronts for agents (settled by Blocky402) ---------------- */

const NEEDS_CLAUDE = new Set<AgentName>(["coordinator", "herald"]);
const offline = (a: AgentName) => !features.claude && NEEDS_CLAUDE.has(a);
const closed = (a: AgentName) => state.shops[a].status === "closed" || offline(a);
const shopOpen = (a: AgentName): MiddlewareHandler => async (c, next) =>
  closed(a) ? c.json({ error: offline(a) ? `${a} is offline: its model is not configured` : `${a} is closed: out of funds` }, 503) : next();

app.use("/x402/scout/*", shopOpen("scout"));
app.use("/x402/herald/*", shopOpen("herald"));
app.use("/x402/margin/*", shopOpen("coordinator"));
app.use(
  storefront({
    "GET /x402/scout/[asset]": { agent: "scout", hbar: () => state.prices.scout, description: "Scout market snapshot: price, 24h move, realised vol" },
    "GET /x402/herald/[asset]": { agent: "herald", hbar: () => state.prices.herald, description: "Herald news sentiment with cited headlines" },
    "GET /x402/margin/signal/[asset]": { agent: "coordinator", hbar: () => state.prices.signal, description: "Margin trade signal: stance, conviction, thesis, invalidation" },
  }),
);
// A thrown error here returns >= 400, and the x402 middleware then cancels instead of settling: no delivery, no charge.
app.get("/x402/scout/:asset", async (c) => c.json(await snapshot(normalizeAsset(c.req.param("asset")))));
app.get("/x402/herald/:asset", async (c) => c.json(await sentiment(normalizeAsset(c.req.param("asset")))));
app.get("/x402/margin/signal/:asset", async (c) => {
  const out = await produceSignal(normalizeAsset(c.req.param("asset")), "x402 agent");
  return c.json({ ...out.signal, issuedAt: out.issuedAt });
});

/* ---------------- player checkout (MetaMask via Hedera EVM relay) ---------------- */

const checkout = (agent: AgentName, price: () => number, description: string) =>
  walletCheckout(() => ({ payTo: agentCreds(agent).id, hbar: price(), description }));

/** Players pay before we work, so a failed delivery is refunded on-chain. */
async function deliver(c: Context<any>, agent: AgentName, memo: string, work: () => Promise<unknown>) {
  const p = c.get("payment");
  const hbar = p.tinybars / 1e8;
  await earn(agent, p.from, hbar, p.ref, memo);
  try {
    return c.json(await work());
  } catch (e) {
    log.error("delivery failed, refunding", { agent, payer: p.from, ref: p.ref, err: errMsg(e) });
    const tx = await refund(agent, p.from, hbar, p.ref, errMsg(e));
    return c.json({ error: "delivery failed", refunded: Boolean(tx), refundTx: tx }, 502);
  }
}

app.get("/buy/scout/:asset", shopOpen("scout"), checkout("scout", () => state.prices.scout, "Scout market snapshot"), (c) =>
  deliver(c, "scout", "player bought snapshot", () => snapshot(normalizeAsset(c.req.param("asset")))),
);
app.get("/buy/herald/:asset", shopOpen("herald"), checkout("herald", () => state.prices.herald, "Herald news sentiment"), (c) =>
  deliver(c, "herald", "player bought sentiment", () => sentiment(normalizeAsset(c.req.param("asset")))),
);
app.get("/buy/margin/signal/:asset", shopOpen("coordinator"), checkout("coordinator", () => state.prices.signal, "Margin trade signal"), (c) =>
  deliver(c, "coordinator", "player bought signal", async () => {
    const out = await produceSignal(normalizeAsset(c.req.param("asset")), c.get("payment").from);
    return { ...out.signal, issuedAt: out.issuedAt, resold: out.resold };
  }),
);

/* ---------------------------------- API ----------------------------------- */

app.get("/api/state", async (c) => {
  const agents = AGENTS.map((a) => {
    const id = agentCreds(a).id;
    return { name: a, accountId: id, evm: evm[a] ?? null, hashscan: hashscan(`account/${id}`), balance: state.balances[a] ?? null, shop: offline(a) ? { ...state.shops[a], status: "closed" } : state.shops[a], books: books(a) };
  });
  c.header("Cache-Control", "no-store");
  return c.json({
    network: env.HEDERA_NETWORK, prices: state.prices, priceFloor: await signalPriceFloor(), assets: env.ASSETS, agents, firm: books(),
    lastSignal: state.lastSignal, lastDecision: state.lastDecision, pending: state.pending, treasury: state.treasury,
    ledger: all().slice(-60), topics: { ledger: env.LEDGER_TOPIC_ID ?? null, audit: env.AUDIT_TOPIC_ID ?? null },
    identity: Object.fromEntries(AGENTS.map((a) => [a, process.env[`${a.toUpperCase()}_ERC8004_ID`] ?? null])),
    features,
  });
});

let sseClients = 0;
app.get("/api/stream", (c) => {
  if (sseClients >= 500) return c.json({ error: "too many listeners" }, 503);
  return streamSSE(c, async (stream) => {
    sseClients++;
    const fwd = (e: BazaarEvent) => void stream.writeSSE({ data: JSON.stringify(e) }).catch(() => {});
    bus.on("event", fwd);
    stream.onAbort(() => {
      bus.off("event", fwd);
      sseClients--;
    });
    while (!stream.aborted) await stream.sleep(20_000).then(() => stream.writeSSE({ event: "ping", data: "" }));
  });
});

function isAdmin(c: Context) {
  const got = Buffer.from(c.req.header("Authorization") ?? "");
  const want = Buffer.from(`Bearer ${env.ADMIN_TOKEN ?? ""}`);
  return Boolean(env.ADMIN_TOKEN) && got.length === want.length && timingSafeEqual(got, want);
}

app.post("/api/approve", async (c) => {
  if (!isAdmin(c)) return c.json({ error: "unauthorized" }, 401);
  if (!state.pending) return c.json({ error: "nothing pending" }, 404);
  log.info("treasury move approved by admin", { action: state.pending.action, size: state.pending.sizeHbar });
  await execute(state.pending);
  return c.json({ ok: true, decision: state.lastDecision });
});

app.post("/api/reject", async (c) => {
  if (!isAdmin(c)) return c.json({ error: "unauthorized" }, 401);
  state.pending = null;
  saveState();
  emit({ type: "say", agent: "coordinator", text: "Human said no. Standing down." });
  return c.json({ ok: true });
});

mountDirectory(app);

/** Liveness + readiness. 503 when the agent has stopped observing its own balances. */
app.get("/health", (c) => {
  const lastBal = state.health.lastBalanceRefresh ? Date.parse(state.health.lastBalanceRefresh) : 0;
  const stale = Date.now() - startedAt > 3 * 60_000 && Date.now() - lastBal > 5 * env.BALANCE_REFRESH_SEC * 1000;
  const body = {
    ok: !stale, uptimeSec: Math.round((Date.now() - startedAt) / 1000), features,
    lastBalanceRefresh: state.health.lastBalanceRefresh, lastTreasuryCycle: state.health.lastTreasuryCycle,
    lastError: state.health.lastError, ledgerLines: all().length, unsyncedLines: all().filter((e) => !e.hcsSeq).length,
    shops: Object.fromEntries(AGENTS.map((a) => [a, closed(a) ? "closed" : "open"])),
  };
  return c.json(body, stale ? 503 : 200);
});

app.use("/*", serveStatic({ root: "./src/web" }));

/* --------------------------------- loops ---------------------------------- */

const loops: NodeJS.Timeout[] = [];
const every = (ms: number, fn: () => Promise<unknown>) => {
  let running = false;
  const run = async () => {
    if (running) return; // never overlap a slow run with the next one
    running = true;
    try {
      await fn();
    } catch (e) {
      state.health.lastError = errMsg(e);
      log.error("loop failed", { err: errMsg(e) });
    } finally {
      running = false;
    }
  };
  setTimeout(run, 2_000);
  loops.push(setInterval(run, ms));
};

every(env.BALANCE_REFRESH_SEC * 1000, refreshBalances);
if (features.claude) every(60_000, () => treasuryCycle("scheduled"));
else log.warn("ANTHROPIC_API_KEY not set: running degraded (Scout only, treasury idle)");
every(2 * 60_000, flushPending);

/* ------------------------------- serve/stop ------------------------------- */

const server = serve({ fetch: app.fetch, port: env.PORT }, () => {
  log.info("Margin Bazaar listening", { url: env.PUBLIC_URL, port: env.PORT, network: env.HEDERA_NETWORK, features, agents: Object.fromEntries(AGENTS.map((a) => [a, agentCreds(a).id])) });
});

let stopping = false;
async function shutdown(signal: string) {
  if (stopping) return;
  stopping = true;
  log.info("shutting down", { signal });
  loops.forEach(clearInterval);
  server.close();
  saveState();
  const left = await Promise.race([flushPending(), new Promise<number>((r) => setTimeout(() => r(-1), 10_000))]);
  log.info("bye", { unsyncedLedgerLines: left });
  process.exit(0);
}
process.on("SIGTERM", () => void shutdown("SIGTERM"));
process.on("SIGINT", () => void shutdown("SIGINT"));
process.on("unhandledRejection", (e) => log.error("unhandled rejection", { err: errMsg(e) }));
