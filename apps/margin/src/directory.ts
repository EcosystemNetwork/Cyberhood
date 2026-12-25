import type { Hono } from "hono";
import { AGENTS, agentCreds, env, ERC8004_REGISTRY, HEDERA_CHAIN_ID, type AgentName } from "./config.js";
import { state } from "./firm.js";
import { books } from "./ledger.js";

const ROLE: Record<AgentName, { title: string; sells: string; path: string; price: () => number }> = {
  coordinator: { title: "Margin", sells: "AI trade signal (stance, conviction, thesis, invalidation)", path: "/x402/margin/signal/{asset}", price: () => state.prices.signal },
  scout: { title: "Scout", sells: "market snapshot (price, 24h move, realised vol)", path: "/x402/scout/{asset}", price: () => state.prices.scout },
  herald: { title: "Herald", sells: "news sentiment with cited headlines", path: "/x402/herald/{asset}", price: () => state.prices.herald },
};

const isAgent = (n: string): n is AgentName => (AGENTS as string[]).includes(n);

/** Directory surfaces: ERC-8004 registration files, A2A agent cards, a tiny MCP server. */
export function mountDirectory(app: Hono) {
  // ERC-8004 registration file (the agentURI each agent registered on Hedera).
  app.get("/agents/:file", (c) => {
    const name = c.req.param("file").replace(/\.json$/, "");
    if (!isAgent(name)) return c.notFound();
    const r = ROLE[name];
    const id = process.env[`${name.toUpperCase()}_ERC8004_ID`];
    return c.json({
      type: "https://eips.ethereum.org/EIPS/eip-8004#registration-v1",
      name: r.title,
      description: `Margin Bazaar agent. Sells ${r.sells} over x402 on Hedera and pays its own inference and data costs.`,
      image: `${env.PUBLIC_URL}/favicon.svg`,
      endpoints: [
        { name: "web", endpoint: env.PUBLIC_URL },
        { name: "A2A", endpoint: `${env.PUBLIC_URL}/agents/${name}/agent-card.json` },
        { name: "MCP", endpoint: `${env.PUBLIC_URL}/mcp` },
        { name: "agentWallet", endpoint: `hedera:${env.HEDERA_NETWORK}:${agentCreds(name).id}` },
      ],
      registrations: id ? [{ agentId: Number(id), agentRegistry: `eip155:${HEDERA_CHAIN_ID}:${ERC8004_REGISTRY}` }] : [],
      supportedTrust: ["reputation"],
    });
  });

  // A2A agent card.
  app.get("/agents/:name/agent-card.json", (c) => {
    const name = c.req.param("name");
    if (!isAgent(name)) return c.notFound();
    const r = ROLE[name];
    return c.json({
      name: r.title,
      description: `Sells ${r.sells}.`,
      url: env.PUBLIC_URL,
      version: "1.0.0",
      capabilities: { streaming: false },
      skills: [{ id: name, name: r.sells, description: `GET ${env.PUBLIC_URL}${r.path} with an x402 payment of ${r.price()} HBAR on hedera:${env.HEDERA_NETWORK}` }],
      payment: { protocol: "x402", version: 2, network: `hedera:${env.HEDERA_NETWORK}`, asset: "0.0.0", payTo: agentCreds(name).id, priceHbar: r.price() },
    });
  });

  // Minimal stateless MCP (JSON-RPC over HTTP POST): lets any MCP-speaking agent find and price our services.
  app.post("/mcp", async (c) => {
    const msg = await c.req.json<{ id?: number | string; method: string; params?: any }>();
    const reply = (result: unknown) => c.json({ jsonrpc: "2.0", id: msg.id ?? null, result });
    const tools = [
      { name: "list_services", description: "List the Margin Bazaar agents, what they sell, prices in HBAR, and x402 URLs.", inputSchema: { type: "object", properties: {} } },
      { name: "get_books", description: "Revenue, cost and profit for an agent (or the whole firm).", inputSchema: { type: "object", properties: { agent: { type: "string", enum: AGENTS } } } },
    ];
    switch (msg.method) {
      case "initialize":
        return reply({ protocolVersion: "2025-06-18", capabilities: { tools: {} }, serverInfo: { name: "margin-bazaar", version: "1.0.0" } });
      case "notifications/initialized":
        return c.body(null, 202);
      case "tools/list":
        return reply({ tools });
      case "tools/call": {
        const { name, arguments: args = {} } = msg.params ?? {};
        const data =
          name === "list_services"
            ? AGENTS.map((a) => ({ agent: a, sells: ROLE[a].sells, priceHbar: ROLE[a].price(), url: env.PUBLIC_URL + ROLE[a].path, payTo: agentCreds(a).id, open: state.shops[a].status === "open" }))
            : name === "get_books"
              ? books(isAgent(args.agent) ? args.agent : undefined)
              : null;
        if (data === null) return c.json({ jsonrpc: "2.0", id: msg.id, error: { code: -32601, message: `unknown tool ${name}` } });
        return reply({ content: [{ type: "text", text: JSON.stringify(data, null, 2) }] });
      }
      default:
        return c.json({ jsonrpc: "2.0", id: msg.id ?? null, error: { code: -32601, message: `method not found: ${msg.method}` } });
    }
  });
}
