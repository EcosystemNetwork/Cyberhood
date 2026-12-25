# Uniswap developer feedback: Margin Bazaar

**What we built:** an AI agent treasury. The decision that moves its HBAR on Hedera (SaucerSwap) is mirrored on Ethereum Sepolia through Uniswap: risk-off sells ETH for USDC, risk-on buys it back.
**Surfaces used:** the Uniswap Trading API (`/check_approval`, `/quote`, `/swap`) and Uniswap v4 directly (Universal Router `V4_SWAP` plus the v4 Quoter) as a fallback.
**Chain:** Ethereum Sepolia (11155111).
**Code:** [src/uniswap/hedge.ts](src/uniswap/hedge.ts)

## What worked
- **The v4 deployment tables** were accurate. We confirmed the Sepolia Quoter and Universal Router addresses on-chain and got a quote on the first try.
- **The v4 Quoter** with `quoteExactInputSingle` simulated cleanly through viem `simulateContract`. That made a "quote, then swap with 1% min-out" loop easy to build for an autonomous agent.
- **Native ETH pools in v4** (`currency0 = address(0)`) remove the wrap step. For an agent holding gas money in ETH, that is one less transaction and one less failure mode.

## Friction
1. **Testnet prices are arbitrary.** On Sepolia the native ETH/USDC v4 pools price ETH at about 46,700 USDC, so 0.001 ETH returns about 46.75 USDC. That's fine for plumbing, but an agent that reasons about prices gets nonsense. A note in the docs ("testnet pool prices are not market prices; use an oracle for decisions") would save time.
2. **The WETH/USDC v4 pools on Sepolia are empty or nearly so.** Only the native-ETH ones have liquidity, while v3 WETH/USDC is deep. We found this only by querying StateView ourselves. A "pools with liquidity on testnets" list would help.
3. **Encoding a v4 swap by hand is the steepest part.** It means command byte `0x10`, then a packed action list (`0x06, 0x0c, 0x0f`), then three separately ABI-encoded params, then wrapping all of that again. A canonical viem snippet for "swap exact native in, single pool" on the v4 quickstart page would have saved us the most time.
4. **Trading API on testnets:** the supported-chains page says testnets are accessible, but it doesn't say whether routing there is CLASSIC-only or what `permitData` looks like for an ERC-20 input. We wired Permit2 signing from the `/quote` response shape. In practice, a Sepolia `/quote` for native ETH → USDC came back `CLASSIC`, routed through a **v3** pool (not the funded v4 native pool), with no `permitData` because the input was native. The API picking v3 while our direct v4 path used v4 is fine, but which pools the router considers on testnets is not documented anywhere we could find.

## Agent-specific notes
- Agents need **deterministic failure modes**. A typed error code for "no route / insufficient liquidity", separate from transport errors, lets an agent fall back (as ours does, to the v4 router) instead of retrying blindly.
- A **`dryRun` / simulation flag on `/swap`** would let an agent check a trade against its guardrails before it signs.

## One thing we'd ask for
A first-class **"agent quickstart"**: Trading API key, quote, swap, receipt in about 30 lines of viem, plus the v4-direct equivalent. Agent builders hit both paths in the same afternoon.

_Time to first successful integration: v4 quote in under an hour. (Swap broadcast and Trading API timings: to fill in after live runs.)_
