import Anthropic from "@anthropic-ai/sdk";
import { z } from "zod";
import { zodOutputFormat } from "@anthropic-ai/sdk/helpers/zod";
import { env } from "../config.js";
import { record } from "../ledger.js";
import { ttlCache } from "../log.js";

/**
 * Herald: sells news sentiment. It reads live headlines with Claude's web
 * search and scores them. Search and tokens are its cost of goods.
 */
export const Sentiment = z.object({
  asset: z.string(),
  score: z.number().describe("-1 very bearish .. +1 very bullish"),
  confidence: z.number().describe("0..1"),
  headlines: z.array(z.object({ title: z.string(), url: z.string(), impact: z.enum(["bullish", "bearish", "neutral"]) })),
  summary: z.string(),
});
export type Sentiment = z.infer<typeof Sentiment>;

const client = new Anthropic({ timeout: 120_000 });
const cache = ttlCache<Sentiment>(() => env.SENTIMENT_TTL_MIN * 60_000);

/** One news scan is resold to every buyer for SENTIMENT_TTL_MIN: the cost is paid once. */
export function sentiment(asset = "HBAR"): Promise<Sentiment> {
  return cache(asset.toUpperCase(), () => scan(asset.toUpperCase())).value;
}

async function scan(asset: string): Promise<Sentiment> {
  const res = await client.messages.parse({
    model: env.ANTHROPIC_MODEL,
    max_tokens: 16000,
    system:
      "You are Herald, a news-sentiment analyst. Search for the most recent news (last 48h) that could move the asset's price. Score only on evidence you found; cite real URLs from your searches.",
    messages: [{ role: "user", content: `Asset: ${asset}. Find and score the latest market-moving headlines.` }],
    tools: [{ type: "web_search_20260209", name: "web_search", max_uses: 3 }],
    output_config: { effort: "low", format: zodOutputFormat(Sentiment) },
  });
  if (res.stop_reason === "refusal" || !res.parsed_output) throw new Error("herald produced no sentiment");

  const searches = res.usage.server_tool_use?.web_search_requests ?? 0;
  const usd = (res.usage.input_tokens * 4 + res.usage.output_tokens * 20) / 1e6 + searches * 0.01;
  await record({
    agent: "herald",
    kind: "cost",
    category: "data",
    amount: usd,
    asset: "USD",
    usd,
    counterparty: `anthropic:web_search`,
    external: true,
    memo: `news scan ${asset}: ${searches} searches`,
  });
  return res.parsed_output;
}
