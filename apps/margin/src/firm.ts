import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { AGENTS, agentCreds, env, type AgentName } from "./config.js";
import { balanceHbar } from "./hedera/mirror.js";
import { payHbar, submitToTopic } from "./hedera/client.js";
import { payingFetch } from "./x402.js";
import { emit } from "./bus.js";
import { onEntry, record, unitCostUsd } from "./ledger.js";
import { research, treasuryDecision, type Buyer, type Guarded, type Signal } from "./agents/coordinator.js";
import { hbarToUsdc, usdcBalance, usdcToHbar, quoteUsdcInHbar } from "./hedera/saucerswap.js";
import { hedgeRiskOff, hedgeRiskOn, sepoliaBalances, type HedgeResult } from "./uniswap/hedge.js";
import { errMsg, fetchT, limiter, log } from "./log.js";

/* --------------------------------- state --------------------------------- */

type Shop = { status: "open" | "closed"; generation: number; since: string };

/** Live state of the agent firm. Persisted so a redeploy keeps prices, shops and the last call. */
export const state = {
  prices: { scout: 0.5, herald: 1, signal: 5 } as Record<"scout" | "herald" | "signal", number>,
  shops: Object.fromEntries(AGENTS.map((a) => [a, { status: "open", generation: 1, since: new Date().toISOString() }])) as Record<AgentName, Shop>,
  lastSignal: null as null | { asset: string; signal: Signal; at: string },
  lastDecision: null as unknown,
  lastDecisionAt: null as null | string,
  pending: null as null | Guarded,
  treasury: { hbar: 0, usdc: 0 },
  balances: {} as Partial<Record<AgentName, number>>,
  health: { lastBalanceRefresh: null as null | string, lastTreasuryCycle: null as null | string, lastError: null as null | string },
};

const STATE_FILE = join(env.DATA_DIR, "state.json");
const PERSISTED = ["prices", "shops", "lastSignal", "lastDecision", "lastDecisionAt", "pending"] as const;

export function loadState() {
  if (!existsSync(STATE_FILE)) return;
  try {
    const saved = JSON.parse(readFileSync(STATE_FILE, "utf8"));
    for (const k of PERSISTED) if (saved[k] !== undefined) (state as any)[k] = saved[k];
    log.info("state: restored", { prices: state.prices });
  } catch (e) {
    log.warn("state: could not restore, starting fresh", { err: errMsg(e) });
  }
}

export function saveState() {
  mkdirSync(env.DATA_DIR, { recursive: true });
  const tmp = STATE_FILE + ".tmp";
  writeFileSync(tmp, JSON.stringify(Object.fromEntries(PERSISTED.map((k) => [k, state[k]]))));
  renameSync(tmp, STATE_FILE);
}

onEntry((entry) => emit({ type: "ledger", entry }));

export const ownAccounts = () => new Set(AGENTS.map((a) => agentCreds(a).id));
export const nameOf = (account: string) => AGENTS.find((a) => agentCreds(a).id === account);

/* --------------------------------- prices -------------------------------- */

let usdCache = { at: 0, px: 0.2 };
export async function hbarUsd() {
  if (Date.now() - usdCache.at < 60_000) return usdCache.px;
  try {
    const r = await fetchT("https://api.coingecko.com/api/v3/simple/price?ids=hedera-hashgraph&vs_currencies=usd", { timeoutMs: 5000 });
    const j = (await r.json()) as any;
    if (typeof j?.["hedera-hashgraph"]?.usd === "number") usdCache = { at: Date.now(), px: j["hedera-hashgraph"].usd };
  } catch {}
  return usdCache.px;
}

/**
 * The signal is never sold below what it costs to make: both subcontracts plus
 * the average inference cost from the books, with a 25% minimum margin.
 */
export async function signalPriceFloor() {
  const inferenceUsd = unitCostUsd("coordinator") ?? 0.05;
  const inputsHbar = state.prices.scout + state.prices.herald;
  const inferenceHbar = Math.max(0, inferenceUsd - inputsHbar * (await hbarUsd())) / (await hbarUsd());
  return Math.ceil((inputsHbar + inferenceHbar) * 1.25 * 10) / 10;
}

/* ------------------------------ subcontracting ----------------------------- */

/** The coordinator buys from its subcontractors with a stock x402 client, paying from its own account. */
const pay = payingFetch("coordinator", 5);

async function buyVia402<T>(seller: "scout" | "herald", asset: string): Promise<{ data: T; paidHbar: number; txId: string }> {
  // the subcontractors' storefronts run in this process: no hairpin through the public proxy
  const url = `http://127.0.0.1:${env.PORT}/x402/${seller}/${asset}`;
  emit({ type: "say", agent: "coordinator", text: `Hiring ${seller} for ${state.prices[seller]} ℏ` });
  const { res, settlement } = await pay(url);
  if (!res.ok) throw new Error(`${seller} purchase failed (${res.status}): ${(await res.text()).slice(0, 200)}`);
  const hbar = settlement?.amount ? Number(settlement.amount) / 1e8 : state.prices[seller];
  const txId = settlement?.transaction ?? "";
  emit({ type: "courier", from: "coordinator", to: seller, hbar, ref: txId, memo: `${seller}/${asset}` });
  await record({
    agent: "coordinator", kind: "cost", category: "subcontract", amount: hbar, asset: "HBAR",
    usd: hbar * (await hbarUsd()), counterparty: agentCreds(seller).id, external: false, txId, ref: txId || undefined,
    memo: `bought ${seller}/${asset} (x402)`,
  });
  return { data: (await res.json()) as T, paidHbar: hbar, txId };
}

export const buyer: Buyer = {
  scout: (asset) => buyVia402("scout", asset),
  herald: (asset) => buyVia402("herald", asset),
};

/* --------------------------------- signals -------------------------------- */

const jobs = limiter(env.MAX_CONCURRENT_JOBS);
const SIGNAL_TTL_MS = () => Number(process.env.SIGNAL_TTL_MIN ?? 5) * 60_000;
const inflight = new Map<string, Promise<{ signal: Signal; issuedAt: string; resold: boolean }>>();

/**
 * One signal per asset per SIGNAL_TTL_MIN, resold to every buyer in that window:
 * research is paid for once, and buyers in the same window get the same call.
 */
export async function produceSignal(asset: string, buyerLabel: string) {
  const last = state.lastSignal;
  if (last && last.asset === asset && Date.now() - Date.parse(last.at) < SIGNAL_TTL_MS()) {
    emit({ type: "say", agent: "coordinator", text: `Fresh ${asset} call on the shelf. Sold again to ${short(buyerLabel)}` });
    return { signal: last.signal, issuedAt: last.at, resold: true };
  }
  const running = inflight.get(asset);
  if (running) return running;
  const job = jobs(async () => {
    emit({ type: "say", agent: "coordinator", text: `New order: ${asset} signal for ${short(buyerLabel)}` });
    const out = await research(asset, buyer);
    const at = new Date().toISOString();
    state.lastSignal = { asset, signal: out.signal, at };
    saveState();
    emit({ type: "signal", asset, signal: out.signal, buyer: buyerLabel });
    emit({ type: "say", agent: "coordinator", text: `${out.signal.stance.toUpperCase()} ${asset} @ ${Math.round(out.signal.conviction * 100)}%` });
    void treasuryCycle("new signal");
    return { signal: out.signal, issuedAt: at, resold: false };
  }).finally(() => inflight.delete(asset));
  inflight.set(asset, job);
  return job;
}

const short = (s: string) => (s.length > 14 ? s.slice(0, 8) + "…" : s);

/* --------------------------------- refunds -------------------------------- */

/** A buyer paid but we could not deliver: send the money back on-chain and book it. */
export async function refund(agent: AgentName, to: string, hbar: number, ref: string, why: string) {
  try {
    const txId = await payHbar(agent, to, hbar, `margin refund ${ref.slice(0, 20)}`);
    await record({
      agent, kind: "refund", category: "refund", amount: hbar, asset: "HBAR", usd: hbar * (await hbarUsd()),
      counterparty: to, external: !ownAccounts().has(to), txId, ref: `refund:${ref}`, memo: `refund: ${why.slice(0, 80)}`,
    });
    emit({ type: "courier", from: agent, to: "player", hbar, ref: txId, memo: "refund" });
    emit({ type: "say", agent, text: `Couldn't deliver. Refunded ${hbar} ℏ.` });
    return txId;
  } catch (e) {
    log.error("refund failed: needs manual action", { agent, to, hbar, ref, err: errMsg(e) });
    return null;
  }
}

/* ------------------------------ background loop ---------------------------- */

const SHOP_FLOOR_HBAR = 2;
const SHOP_REOPEN_HBAR = 5;

export async function refreshBalances() {
  for (const a of AGENTS) {
    try {
      state.balances[a] = await balanceHbar(agentCreds(a).id);
    } catch (e) {
      log.warn("balance refresh failed", { agent: a, err: errMsg(e) });
      continue;
    }
    const shop = state.shops[a];
    const bal = state.balances[a]!;
    if (shop.status === "open" && bal < SHOP_FLOOR_HBAR) {
      state.shops[a] = { ...shop, status: "closed", since: new Date().toISOString() };
      emit({ type: "shop", agent: a, status: "closed", reason: `ran out of HBAR (${bal.toFixed(2)} ℏ)`, generation: shop.generation });
      log.warn("shop closed", { agent: a, balance: bal });
    } else if (shop.status === "closed" && bal >= SHOP_REOPEN_HBAR) {
      state.shops[a] = { status: "open", generation: shop.generation + 1, since: new Date().toISOString() };
      emit({ type: "shop", agent: a, status: "open", reason: `back in funds (${bal.toFixed(2)} ℏ)`, generation: shop.generation + 1 });
    }
  }
  state.health.lastBalanceRefresh = new Date().toISOString();
  saveState();
}

let thinking = false;

/**
 * The treasury thinks when there is something new to think about (a fresh
 * signal), never more often than TREASURY_MIN_INTERVAL_MIN: every Claude call
 * is a cost on the books, and the books are the point.
 */
export async function treasuryCycle(reason: string) {
  if (thinking || !state.lastSignal || state.balances.coordinator == null) return;
  const sinceLast = state.lastDecisionAt ? Date.now() - Date.parse(state.lastDecisionAt) : Infinity;
  const newSignal = !state.lastDecisionAt || state.lastSignal.at > state.lastDecisionAt;
  if (!newSignal || sinceLast < env.TREASURY_MIN_INTERVAL_MIN * 60_000) return;
  thinking = true;
  try {
    state.treasury = { hbar: state.balances.coordinator, usdc: await usdcBalance().catch(() => state.treasury.usdc) };
    const d = await treasuryDecision(state.lastSignal.signal, state.treasury, state.prices.signal);
    state.lastDecision = d;
    state.lastDecisionAt = new Date().toISOString();
    log.info("treasury decision", { reason, action: d.action, size: d.sizeHbar, blocked: d.blocked, needsApproval: d.needsApproval });
    if (d.pricingChange && d.pricingChange.newPriceHbar > 0) await reprice(d.pricingChange.newPriceHbar, d.pricingChange.why);
    emit({ type: "decision", decision: d });
    if (d.action !== "none") {
      if (d.needsApproval) {
        state.pending = d;
        emit({ type: "say", agent: "coordinator", text: `Want to ${d.action.replaceAll("_", " ")} ${d.sizeHbar} ℏ. Needs a human OK.` });
      } else await execute(d);
    }
    state.health.lastTreasuryCycle = state.lastDecisionAt;
  } catch (e) {
    state.health.lastError = errMsg(e);
    log.error("treasury cycle failed", { err: errMsg(e) });
  } finally {
    thinking = false;
    saveState();
  }
}

async function reprice(proposed: number, why: string) {
  const floor = await signalPriceFloor();
  const p = Math.min(50, Math.max(floor, Math.round(proposed * 10) / 10));
  if (p === state.prices.signal) return;
  emit({ type: "say", agent: "coordinator", text: `Repricing signals ${state.prices.signal} → ${p} ℏ${p > proposed ? " (cost floor)" : ""}: ${why}` });
  state.prices.signal = p;
}

/* -------------------------------- execution -------------------------------- */

/** Execute a guarded treasury decision on SaucerSwap, hedge on Uniswap, log to the HCS audit trail. */
export async function execute(d: Guarded) {
  let result: { hash: string; detail: string; uniswap?: HedgeResult };
  if (d.action === "swap_hbar_to_usdc") {
    const r = await hbarToUsdc(d.sizeHbar);
    result = { hash: r.hash, detail: `${d.sizeHbar} ℏ → ${r.outUsdc.toFixed(4)} USDC` };
  } else if (d.action === "swap_usdc_to_hbar") {
    const usdcPerHbar = 1 / Math.max(1e-9, await quoteUsdcInHbar(1));
    const usdc = Math.min(state.treasury.usdc, d.sizeHbar * usdcPerHbar);
    if (usdc <= 0) {
      state.pending = null;
      return emit({ type: "say", agent: "coordinator", text: "No USDC to buy back with." });
    }
    const r = await usdcToHbar(usdc);
    result = { hash: r.hash, detail: `${usdc.toFixed(4)} USDC → ${r.outHbar.toFixed(2)} ℏ` };
  } else return;
  state.pending = null;
  emit({ type: "courier", from: "coordinator", to: "saucerswap", hbar: d.sizeHbar, ref: result.hash, memo: result.detail });
  emit({ type: "say", agent: "coordinator", text: `Executed on SaucerSwap: ${result.detail}` });

  // Mirror the move on Ethereum through Uniswap (best effort: never blocks the Hedera leg).
  try {
    if (d.action === "swap_hbar_to_usdc") result.uniswap = await hedgeRiskOff();
    else {
      const h = await hedgeRiskOn(Math.min(25, (await sepoliaBalances()).usdc));
      if (h) result.uniswap = h;
    }
  } catch (e) {
    log.warn("uniswap hedge failed", { err: errMsg(e) });
  }
  if (result.uniswap) {
    emit({ type: "courier", from: "coordinator", to: "uniswap", hbar: 0, ref: result.uniswap.hash, memo: `Uniswap ${result.uniswap.route}` });
    emit({ type: "say", agent: "coordinator", text: `Hedged on Uniswap (${result.uniswap.route}) on Sepolia` });
  }
  state.lastDecision = { ...d, executed: result };
  emit({ type: "decision", decision: state.lastDecision });
  if (env.AUDIT_TOPIC_ID)
    await submitToTopic("coordinator", env.AUDIT_TOPIC_ID, { t: "margin.execution/1", at: new Date().toISOString(), action: d.action, ...result }).catch((e) =>
      log.warn("audit submit failed", { err: errMsg(e) }),
    );
  saveState();
  log.info("executed", { action: d.action, detail: result.detail, hedge: result.uniswap?.route });
}
