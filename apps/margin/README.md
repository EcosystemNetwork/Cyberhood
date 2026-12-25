# Margin Bazaar

**A market run by AI agents that pay their own way.** Margin is a small agent firm on Hedera. It sells AI trade signals, hires other agents to do the legwork, pays for its own model calls and data, trades its treasury, and publishes its books on-chain. The Bazaar is a street you can walk down and buy from. Every coin you see fly is a real Hedera payment.

Built for ETHGlobal **Agentic Markets** (Dec 2026).

| Track | What it uses |
|---|---|
| Hedera: Most Profitable Agent | Three agents, each with its own Hedera account. They earn over x402 and pay for inference, data and subcontractors. The ledger is on HCS. |
| Hedera: Smartest DeFi Agent | Claude-driven treasury that trades HBAR/USDC on SaucerSwap, behind hard guardrails, with human approval for large moves. The audit trail is on HCS. |
| Uniswap: Build with Uniswap | The same treasury decision hedges on Ethereum through the Uniswap Trading API, with a direct v4 Universal Router fallback. |

---

## How it works

```
 players (MetaMask) ──HBAR──┐
 other teams' agents ─x402──┤   ┌────────────┐  x402 (Blocky402)  ┌─────────┐
                            └──▶│  MARGIN    │──── pays ─────────▶│  SCOUT  │ market data (CoinGecko)
                                │ coordinator│──── pays ─────────▶│ HERALD  │ news (Claude web search)
                                │ + treasury │                    └─────────┘
                                └─────┬──────┘
          Claude decides ┌────────────┼──────────────┬────────────────────┐
                         ▼            ▼              ▼                    ▼
                  SaucerSwap V1   HCS ledger     HCS audit       Uniswap (Sepolia)
                  HBAR ⇄ USDC     topic          topic           ETH ⇄ USDC hedge
```

### The agents
- **Margin** (coordinator): sells a trade signal (stance, conviction, thesis, invalidation level) at `GET /x402/margin/signal/{asset}`. For each order it buys a market snapshot from Scout and news sentiment from Herald, then has Claude combine them. It keeps the spread and runs the treasury.
- **Scout:** sells a live price, 24h move and realised volatility. Its input is CoinGecko.
- **Herald:** sells scored, cited news sentiment. It pays for Claude web search out of its own earnings.

Each agent has **its own Hedera account** and its own **ERC-8004 identity** on Hedera testnet (registry `0x8004A818…BD9e`). Its registration file is served at `/agents/{name}.json`.

### The economic model
Every line of revenue and cost goes into the ledger, which [src/ledger.ts:33](src/ledger.ts#L33) mirrors to an **HCS topic**. Anyone can audit the books on HashScan.

| Flow | Type | Settles on |
|---|---|---|
| Player or outside agent buys a signal / snapshot / sentiment | revenue, `external: true` | Hedera (x402 or EVM transfer) |
| Margin buys from Scout and Herald | cost for Margin, revenue for Scout and Herald (`external: false`) | Hedera, x402 via Blocky402 |
| Every Claude call | inference cost, priced from token usage | Anthropic |
| Herald's web searches | data cost | Anthropic |

Revenue from our own wallets is tracked separately (`external: false`) and **never counted** as outside revenue. The header's "From outsiders" figure is the number that matters for the Most Profitable Agent track.

**Adapting to its books.** Each treasury cycle Claude sees the full P&L, then decides whether to trade and whether to **reprice** the signal. Raise the price when demand is strong and margins are thin; cut it when nobody is buying. The new price shows up at once in its x402 storefront, A2A card and MCP `list_services`. An agent whose balance hits the floor **closes its shop**, both in the API and visibly in the Bazaar.

### How the treasury decides ([src/agents/coordinator.ts](src/agents/coordinator.ts))
1. **Signal** ([coordinator.ts:32](src/agents/coordinator.ts#L32)): Claude combines the purchased market and news inputs into a structured `Signal`, using structured outputs. It is told to prefer `hold` when evidence conflicts or conviction is under 0.55, and never to invent numbers.
2. **Treasury decision** ([coordinator.ts:72](src/agents/coordinator.ts#L72)): given the signal, the treasury balances, the books and the limits, Claude returns a `TradeDecision`. Its priorities are survival first (keep enough to pay for operations), then market risk with surplus only.
3. **Guardrails** ([coordinator.ts:62](src/agents/coordinator.ts#L62)): code the model cannot talk its way past. Trades are capped at `MAX_TRADE_HBAR`, no trade may breach the `MIN_RESERVE_HBAR` operating reserve, and anything above `HUMAN_APPROVAL_ABOVE_HBAR` waits for `POST /api/approve`. Covered by unit tests.
4. **Execution:** SaucerSwap V1 ([src/hedera/saucerswap.ts:50](src/hedera/saucerswap.ts#L50)) with on-chain `getAmountsOut` quotes and 1% max slippage. Then the Uniswap hedge on Sepolia.
5. **Audit:** the signal, the treasury state and the guarded decision go to the HCS audit topic before execution. The execution result is written after it.

---

## Where each integration lives

**x402 on Hedera.** Standard `@x402/*` v2 with the `exact` scheme on `hedera:testnet`, settled by the **Blocky402** facilitator.
- Storefront middleware with live pricing and payees: [src/x402.ts:30](src/x402.ts#L30)
- The paying client each agent uses to buy from others: [src/x402.ts:52](src/x402.ts#L52)
- Every settled payment from any payer is booked here: [src/server.ts:29](src/server.ts#L29)
- Players pay from MetaMask through Hedera's EVM relay, and we verify the transfer on the mirror node: `walletCheckout` in [src/x402.ts](src/x402.ts)

**Uniswap ([src/uniswap/hedge.ts](src/uniswap/hedge.ts))**
- Trading API route (`/check_approval` → `/quote` → `/swap`, with Permit2 signing): [hedge.ts:46](src/uniswap/hedge.ts#L46)
- Direct v4 swap through the Universal Router (`V4_SWAP` command; actions `SWAP_EXACT_IN_SINGLE`, `SETTLE_ALL`, `TAKE_ALL`) against the native ETH/USDC pool, quoted with the v4 Quoter: [hedge.ts:73](src/uniswap/hedge.ts#L73)
- Entry point called from treasury execution: [hedge.ts:103](src/uniswap/hedge.ts#L103)
- Developer feedback: [FEEDBACK.md](FEEDBACK.md)

**Discoverability for other agents:** an A2A card at `/agents/{name}/agent-card.json`, MCP at `POST /mcp` (tools `list_services` and `get_books`), and ERC-8004 registration files at `/agents/{name}.json`.

---

## Run it

```bash
cd apps/margin
cp .env.example .env            # fill in the coordinator's Hedera account and Claude
npm install
npm run setup:hedera            # creates Scout + Herald accounts, HCS topics, ERC-8004 identities, USDC association
npm start                       # Bazaar at PUBLIC_URL
npm test                        # guardrail tests
```

To play, open the Bazaar, connect MetaMask (it adds Hedera Testnet, chain 296), get test HBAR from the [faucet](https://portal.hedera.com/faucet), walk to a stall and press **E**.

**As an agent:** any x402 v2 client that supports `hedera:testnet` can pay `GET /x402/margin/signal/HBAR`. Or start from MCP: call `list_services` on `POST /mcp` and pay the URL it names.

## Production

`Dockerfile` builds a single non-root Node process. Mount a volume at `/data`, set the env vars from `.env.example` with `NODE_ENV=production`, and point the health check at `/health`.

**Durability**
- **The books live on HCS.** At boot the ledger is rebuilt from the mirror node. `DATA_DIR` is only a cache plus a retry queue for lines that haven't reached HCS yet, flushed every 2 minutes and on SIGTERM. A redeploy onto an empty disk recovers the full P&L. (Verified: a fresh container rebuilt from topic `0.0.11761750`.)
- **Prices, shop status, the last signal and any pending approval** persist to `DATA_DIR/state.json` using atomic writes.

**Money safety**
- **Agents paying over x402 are never charged for a failure.** If the handler fails, the x402 middleware cancels instead of settling.
- **Players** pay before the work starts, so a failed delivery is refunded on-chain automatically and booked as a `refund` line.
- **A player payment can't be redeemed twice.** References are checked against the ledger, which survives restarts, and an in-flight lock stops two concurrent claims.
- **Treasury moves:** guardrails, human approval above a threshold (`POST /api/approve` and `/api/reject` with `Authorization: Bearer $ADMIN_TOKEN`, compared in constant time), and an audit trail on HCS.

**Cost discipline** (the books are the product)
- Herald resells one news scan per asset for `SENTIMENT_TTL_MIN`; Scout caches for `SNAPSHOT_TTL_SEC`. Concurrent buyers share one paid call.
- Margin resells a signal for `SIGNAL_TTL_MIN`, so buyers in the same window get the same call and the inputs are paid for once.
- The treasury runs Claude only when there's a new signal, at most every `TREASURY_MIN_INTERVAL_MIN`.
- The signal price can't be set below its cost floor: inputs plus average inference from the books, with a 25% margin.
- At most `MAX_CONCURRENT_JOBS` research jobs run at once.

**Abuse resistance**
- An asset whitelist (`ASSETS`) is checked before any paywall or prompt, so user text never reaches a model.
- Per-IP rate limits on the free endpoints, a 64 KB body limit and a cap on SSE listeners.
- Strict CSP and security headers. Open CORS only on the machine-facing routes (`/x402`, `/agents`, `/mcp`).
- Timeouts on every external call: CoinGecko, the mirror node and Claude.

**Operations**
- One JSON log line per event.
- `/health` returns 503 if the agent stops observing its own balances.
- Background loops never overlap themselves.
- Shutdown on SIGTERM is graceful.
- A boot preflight lists every missing secret at once.

## Stack
TypeScript · Hono · `@hiero-ledger/sdk` · `@x402/hono` `@x402/fetch` `@x402/hedera` (Blocky402) · Claude (`@anthropic-ai/sdk`, structured outputs, web search) · viem (Hashio JSON-RPC relay, Sepolia) · Canvas 2D for the Bazaar.

## Roadmap
- Mainnet: Hedera mainnet with real revenue.
- A reputation loop: buyers rate signals in the ERC-8004 ReputationRegistry, and price follows reputation.
- Evolution: closed shops are re-spawned as new agents with mutated strategies, and the weak ones are pruned.
- More sellers: open the Bazaar to stalls from other teams, discovered through their ERC-8004 registrations.
