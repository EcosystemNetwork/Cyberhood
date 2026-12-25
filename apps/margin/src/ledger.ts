import { randomUUID } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { env, type AgentName } from "./config.js";
import { submitToTopic } from "./hedera/client.js";
import { errMsg, fetchT, log } from "./log.js";

/**
 * The agent firm's books. The HCS topic is the source of truth: every line is
 * submitted there, anyone can audit it on HashScan, and on boot we rebuild
 * from the mirror node. The local file is only a cache plus a retry queue for
 * lines that have not reached HCS yet.
 */
export type LedgerEntry = {
  id: string;
  ts: string;
  agent: AgentName;
  kind: "revenue" | "cost" | "refund";
  category: "service" | "subcontract" | "inference" | "data" | "trade" | "gas" | "refund";
  amount: number; // in `asset` units
  asset: string; // "HBAR", "USDC", "USD" (off-chain inference)
  usd: number; // valued at time of entry
  counterparty: string; // account id or provider
  external: boolean; // counterparty is not one of our own wallets
  txId?: string; // Hedera transaction id when on-chain
  ref?: string; // payment reference (tx id or EVM hash) for idempotency
  memo: string;
  hcsSeq?: number;
};

const TOPIC_TAG = "margin.ledger/1";
const FILE = join(env.DATA_DIR, "ledger.json");
let entries: LedgerEntry[] = [];
const listeners = new Set<(e: LedgerEntry) => void>();

export function onEntry(fn: (e: LedgerEntry) => void) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function persist() {
  mkdirSync(env.DATA_DIR, { recursive: true });
  const tmp = FILE + ".tmp";
  writeFileSync(tmp, JSON.stringify(entries));
  renameSync(tmp, FILE); // atomic swap: a crash never leaves a half-written ledger
}

async function mirror(e: LedgerEntry) {
  if (!env.LEDGER_TOPIC_ID || e.hcsSeq) return;
  try {
    const { seq } = await submitToTopic("coordinator", env.LEDGER_TOPIC_ID, { t: TOPIC_TAG, ...e, hcsSeq: undefined });
    e.hcsSeq = seq;
  } catch (err) {
    log.warn("ledger: HCS submit failed, will retry", { id: e.id, err: errMsg(err) });
  }
}

export async function record(e: Omit<LedgerEntry, "ts" | "id">): Promise<LedgerEntry> {
  const entry: LedgerEntry = { id: randomUUID(), ts: new Date().toISOString(), ...e };
  entries.push(entry);
  persist(); // local first: never lose a line because HCS was slow
  await mirror(entry);
  persist();
  for (const l of listeners) l(entry);
  return entry;
}

/** Retry lines that have not reached HCS yet. Called from the background loop. */
export async function flushPending() {
  const pending = entries.filter((e) => !e.hcsSeq);
  for (const e of pending) await mirror(e);
  if (pending.length) persist();
  return pending.filter((e) => !e.hcsSeq).length;
}

/** Read every ledger line back from the mirror node (paginated, oldest first). */
export async function readFromHcs(topicId: string, mirrorBase: string): Promise<LedgerEntry[]> {
  const out: LedgerEntry[] = [];
  let next: string | null = `/api/v1/topics/${topicId}/messages?limit=100&order=asc`;
  while (next) {
    const r = await fetchT(mirrorBase + next, { timeoutMs: 15_000 });
    if (!r.ok) throw new Error(`mirror ${r.status} reading ${topicId}`);
    const page = (await r.json()) as { messages: { message: string; sequence_number: number }[]; links: { next: string | null } };
    for (const m of page.messages) {
      const parsed = parseLedgerMessage(m.message, m.sequence_number);
      if (parsed) out.push(parsed);
    }
    next = page.links.next;
  }
  return out;
}

export function parseLedgerMessage(base64: string, seq: number): LedgerEntry | null {
  try {
    const j = JSON.parse(Buffer.from(base64, "base64").toString("utf8"));
    if (j.t !== TOPIC_TAG || !j.id || !j.agent || !j.kind) return null;
    const { t: _t, ...rest } = j;
    return { ...rest, hcsSeq: seq } as LedgerEntry;
  } catch {
    return null;
  }
}

/** Boot: HCS is canonical; local-only lines (not yet mirrored) are kept and queued for retry. */
export async function loadLedger(mirrorBase: string) {
  const local: LedgerEntry[] = existsSync(FILE) ? JSON.parse(readFileSync(FILE, "utf8")) : [];
  if (!env.LEDGER_TOPIC_ID) {
    entries = local;
    log.info("ledger: loaded from local cache (no HCS topic configured)", { lines: entries.length });
    return;
  }
  try {
    const canonical = await readFromHcs(env.LEDGER_TOPIC_ID, mirrorBase);
    const seen = new Set(canonical.map((e) => e.id));
    const unsynced = local.filter((e) => !seen.has(e.id) && !e.hcsSeq);
    entries = [...canonical, ...unsynced].sort((a, b) => a.ts.localeCompare(b.ts));
    persist();
    log.info("ledger: rebuilt from HCS", { topic: env.LEDGER_TOPIC_ID, lines: canonical.length, unsynced: unsynced.length });
  } catch (err) {
    entries = local;
    log.warn("ledger: HCS rebuild failed, using local cache", { err: errMsg(err), lines: local.length });
  }
}

/** Payment references already honoured: survives restarts because it is derived from the books. */
export function seenRef(ref: string) {
  return entries.some((e) => e.ref === ref);
}

export function all() {
  return entries;
}

export function books(agent?: AgentName) {
  const rows = agent ? entries.filter((e) => e.agent === agent) : entries;
  const sum = (f: (e: LedgerEntry) => boolean) => rows.filter(f).reduce((s, e) => s + e.usd, 0);
  const revenue = sum((e) => e.kind === "revenue") - sum((e) => e.kind === "refund");
  const cost = sum((e) => e.kind === "cost");
  const externalRevenue = sum((e) => e.kind === "revenue" && e.external) - sum((e) => e.kind === "refund" && e.external);
  const sales = rows.filter((e) => e.kind === "revenue" && e.category === "service").length;
  return { revenue, cost, profit: revenue - cost, externalRevenue, sales, count: rows.length };
}

/** Average fully-loaded cost of producing one signal, from the books (USD). */
export function unitCostUsd(agent: AgentName, sinceMs = 24 * 3600_000) {
  const since = new Date(Date.now() - sinceMs).toISOString();
  const rows = entries.filter((e) => e.agent === agent && e.ts >= since);
  const cost = rows.filter((e) => e.kind === "cost").reduce((s, e) => s + e.usd, 0);
  const sales = rows.filter((e) => e.kind === "revenue" && e.category === "service").length;
  return sales ? cost / sales : null;
}
