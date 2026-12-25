import { z } from "zod";
import { env } from "../config.js";
import { decide } from "../llm.js";
import { books } from "../ledger.js";
import { submitToTopic } from "../hedera/client.js";
import type { MarketSnapshot } from "./scout.js";
import type { Sentiment } from "./herald.js";

/**
 * Coordinator ("Margin"): takes a research job, subcontracts market data to
 * Scout and news to Herald (paying each over x402), writes the signal with
 * Claude, sells it, and keeps the spread. It also runs the treasury.
 */

export const Signal = z.object({
  asset: z.string(),
  stance: z.enum(["buy", "sell", "hold"]),
  conviction: z.number().describe("0..1"),
  horizonHours: z.number(),
  thesis: z.string().describe("2-4 sentences, evidence-based"),
  risks: z.array(z.string()),
  entry: z.number().nullable(),
  invalidation: z.number().nullable().describe("price at which the thesis is wrong"),
});
export type Signal = z.infer<typeof Signal>;

export type Buyer = {
  scout(asset: string): Promise<{ data: MarketSnapshot; paidHbar: number; txId?: string }>;
  herald(asset: string): Promise<{ data: Sentiment; paidHbar: number; txId?: string }>;
};

export async function research(asset: string, buy: Buyer) {
  const [m, s] = await Promise.all([buy.scout(asset), buy.herald(asset)]);
  const { value: signal, usd } = await decide({
    agent: "coordinator",
    purpose: `signal ${asset}`,
    effort: "medium",
    schema: Signal,
    system:
      "You are Margin, a sell-side crypto research desk run by an AI agent. Combine the market snapshot and the news sentiment into one actionable, honest signal. Prefer 'hold' when evidence conflicts or conviction is under 0.55. Never invent numbers not present in the inputs.",
    prompt: `MARKET SNAPSHOT (bought from Scout):\n${JSON.stringify(m.data, null, 2)}\n\nNEWS SENTIMENT (bought from Herald):\n${JSON.stringify(s.data, null, 2)}`,
  });
  return { signal, inputs: { market: m.data, sentiment: s.data }, costs: { scoutHbar: m.paidHbar, heraldHbar: s.paidHbar, inferenceUsd: usd } };
}

/* ------------------------------ treasury ------------------------------ */

export const TradeDecision = z.object({
  action: z.enum(["swap_hbar_to_usdc", "swap_usdc_to_hbar", "none"]),
  sizeHbar: z.number().describe("HBAR notional; 0 for none"),
  reasoning: z.string(),
  pricingChange: z
    .object({ newPriceHbar: z.number(), why: z.string() })
    .nullable()
    .describe("adjust the price of the research product given the firm's books, or null"),
});
export type TradeDecision = z.infer<typeof TradeDecision>;

export type Guarded = TradeDecision & { blocked?: string; needsApproval?: boolean };

/** Hard guardrails the model cannot talk its way past. */
export function guard(d: TradeDecision, treasuryHbar: number): Guarded {
  if (d.action === "none") return d;
  if (d.sizeHbar <= 0) return { ...d, action: "none", blocked: "non-positive size" };
  if (d.sizeHbar > env.MAX_TRADE_HBAR) return { ...d, sizeHbar: env.MAX_TRADE_HBAR, blocked: `capped at ${env.MAX_TRADE_HBAR} HBAR` };
  if (d.action === "swap_hbar_to_usdc" && treasuryHbar - d.sizeHbar < env.MIN_RESERVE_HBAR)
    return { ...d, action: "none", blocked: `would breach ${env.MIN_RESERVE_HBAR} HBAR operating reserve` };
  if (d.sizeHbar > env.HUMAN_APPROVAL_ABOVE_HBAR) return { ...d, needsApproval: true };
  return d;
}

export async function treasuryDecision(signal: Signal, treasury: { hbar: number; usdc: number }, priceHbar: number) {
  const b = books("coordinator");
  const { value } = await decide({
    agent: "coordinator",
    purpose: "treasury decision",
    effort: "medium",
    schema: TradeDecision,
    system:
      "You manage the treasury of an AI agent business that must pay its own inference and data costs. Survival first: keep enough HBAR to pay for operations; only take market risk with surplus. Act on the signal only when conviction is high. You may also reprice the research product: raise it when demand is strong and margins thin, cut it when no one is buying.",
    prompt: JSON.stringify({ signal, treasury, currentPriceHbar: priceHbar, books: b, limits: { maxTradeHbar: env.MAX_TRADE_HBAR, minReserveHbar: env.MIN_RESERVE_HBAR } }, null, 2),
  });
  const guarded = guard(value, treasury.hbar);
  if (env.AUDIT_TOPIC_ID) {
    await submitToTopic("coordinator", env.AUDIT_TOPIC_ID, { t: "margin.decision/1", at: new Date().toISOString(), signal, treasury, decision: guarded }).catch(
      (e) => console.error("[audit] HCS failed:", e.message),
    );
  }
  return guarded;
}
