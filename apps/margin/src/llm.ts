import Anthropic from "@anthropic-ai/sdk";
import { zodOutputFormat } from "@anthropic-ai/sdk/helpers/zod";
import type { z } from "zod";
import { env, type AgentName } from "./config.js";
import { record } from "./ledger.js";

const client = new Anthropic({ timeout: 120_000 });

// USD per million tokens, for the books. Override when the model changes.
const PRICE: Record<string, { in: number; out: number }> = {
  "claude-opus-5-5": { in: 4, out: 20 },
  "claude-sonnet-5-5": { in: 2, out: 10 },
  "claude-haiku-5-5": { in: 0.1, out: 0.5 },
};

export type Effort = "low" | "medium" | "high";

/**
 * One structured Claude call. The agent pays for its own thinking: the
 * token cost lands in the ledger as an inference cost line.
 */
export async function decide<T extends z.ZodType>(opts: {
  agent: AgentName;
  purpose: string;
  system: string;
  prompt: string;
  schema: T;
  effort?: Effort;
}): Promise<{ value: z.infer<T>; usd: number }> {
  const model = env.ANTHROPIC_MODEL;
  const res = await client.messages.parse({
    model,
    max_tokens: 16000,
    system: opts.system,
    messages: [{ role: "user", content: opts.prompt }],
    output_config: { effort: opts.effort ?? "low", format: zodOutputFormat(opts.schema) },
  });
  if (res.stop_reason === "refusal") throw new Error(`model declined: ${opts.purpose}`);
  if (res.parsed_output == null) throw new Error(`unparseable model output for ${opts.purpose}`);

  const p = PRICE[model] ?? PRICE["claude-opus-5-5"];
  const usd = (res.usage.input_tokens * p.in + res.usage.output_tokens * p.out) / 1e6;
  await record({
    agent: opts.agent,
    kind: "cost",
    category: "inference",
    amount: usd,
    asset: "USD",
    usd,
    counterparty: `anthropic:${model}`,
    external: true,
    memo: `${opts.purpose} (${res.usage.input_tokens} in / ${res.usage.output_tokens} out)`,
  });
  return { value: res.parsed_output as z.infer<T>, usd };
}
