import type { Context, MiddlewareHandler } from "hono";
import { paymentMiddleware, x402ResourceServer } from "@x402/hono";
import { HTTPFacilitatorClient } from "@x402/core/server";
import { x402Client } from "@x402/core/client";
import { wrapFetchWithPayment, decodePaymentResponseHeader } from "@x402/fetch";
import { ExactHederaScheme as ServerScheme } from "@x402/hedera/exact/server";
import { ExactHederaScheme as ClientScheme } from "@x402/hedera/exact/client";
import { createClientHederaSigner } from "@x402/hedera";
import { agentCreds, env, type AgentName } from "./config.js";
import { parseKey } from "./hedera/client.js";
import { verifyEvmTransfer, type Payment } from "./hedera/mirror.js";
import { seenRef } from "./ledger.js";

/* ---------------------------------------------------------------------------
 * 1. Standard x402 (v2, exact scheme on Hedera, settled by the Blocky402
 *    facilitator). This is the storefront for agents: ours and anyone else's.
 * ------------------------------------------------------------------------- */

export const NETWORK = env.HEDERA_NETWORK === "mainnet" ? "hedera:mainnet" : "hedera:testnet";
export const HBAR = "0.0.0";
const tinybars = (hbar: number) => String(Math.round(hbar * 1e8));

export const resourceServer = new x402ResourceServer(new HTTPFacilitatorClient({ url: env.X402_FACILITATOR_URL })).register(
  NETWORK,
  new ServerScheme(),
);

export type Listing = { agent: AgentName; hbar: () => number; description: string };

/** Builds the x402 route table: price and payee are read live, so repricing takes effect at once. */
export function storefront(routes: Record<string, Listing>): MiddlewareHandler {
  const table = Object.fromEntries(
    Object.entries(routes).map(([route, l]) => [
      route,
      {
        accepts: [
          {
            scheme: "exact",
            network: NETWORK,
            payTo: () => agentCreds(l.agent).id,
            price: () => ({ asset: HBAR, amount: tinybars(l.hbar()) }),
          },
        ],
        description: l.description,
        mimeType: "application/json",
      },
    ]),
  );
  return paymentMiddleware(table as any, resourceServer);
}

/** A paying x402 client that spends from one agent's own Hedera account. */
export function payingFetch(agent: AgentName, maxHbar = 5) {
  const { id, key } = agentCreds(agent);
  const signer = createClientHederaSigner(id, parseKey(key) as any, { network: NETWORK });
  const client = new x402Client()
    .register(NETWORK, new ClientScheme(signer))
    .setSpendControls({ allowedAssets: [{ network: NETWORK, asset: HBAR, maxAmountPerPayment: tinybars(maxHbar) }] } as any);
  const f = wrapFetchWithPayment(fetch, client);
  return async (url: string) => {
    const res = await f(url);
    const header = res.headers.get("PAYMENT-RESPONSE") ?? res.headers.get("X-PAYMENT-RESPONSE");
    const settlement = header ? decodePaymentResponseHeader(header) : null;
    return { res, settlement };
  };
}

/* ---------------------------------------------------------------------------
 * 2. Player checkout. Humans in the Bazaar pay from MetaMask through Hedera's
 *    EVM relay, which a facilitator cannot co-sign. Same 402 handshake; we
 *    verify the transfer ourselves on the mirror node.
 * ------------------------------------------------------------------------- */

const claiming = new Set<string>(); // in-flight claims; honoured payments live in the ledger (survives restarts)

export function walletCheckout(price: (c: Context) => { payTo: string; hbar: number; description: string }): MiddlewareHandler<{
  Variables: { payment: Payment };
}> {
  return async (c, next) => {
    const p = price(c);
    const quote = {
      x402Version: 2,
      error: "payment required",
      accepts: [{ scheme: "evm-transfer", network: NETWORK, asset: HBAR, amount: tinybars(p.hbar), payTo: p.payTo, description: p.description }],
    };
    const header = c.req.header("X-PAYMENT");
    if (!header) return c.json(quote, 402);
    try {
      const { evmHash } = JSON.parse(Buffer.from(header, "base64").toString("utf8"));
      if (!/^0x[0-9a-fA-F]{64}$/.test(evmHash)) throw new Error("X-PAYMENT needs an evmHash");
      const key = evmHash.toLowerCase();
      if (seenRef(key) || claiming.has(key)) throw new Error("payment already used");
      claiming.add(key);
      try {
        const pay = await verifyEvmTransfer(key, p.payTo);
        if (pay.tinybars < Number(tinybars(p.hbar))) throw new Error(`underpaid: ${pay.tinybars} tinybars`);
        c.set("payment", { ...pay, ref: key });
      } catch (e) {
        claiming.delete(key);
        throw e;
      }
    } catch (e) {
      return c.json({ ...quote, error: (e as Error).message }, 402);
    }
    try {
      await next();
    } finally {
      claiming.delete(c.get("payment").ref);
    }
  };
}
