import { createPublicClient, createWalletClient, defineChain, http, parseAbi, parseEther, type Hex } from "viem";
import { privateKeyToAccount } from "viem/accounts";
import { agentCreds, env } from "../config.js";
import { parseKey } from "./client.js";

/**
 * SaucerSwap V1 (Uniswap-V2-style) on Hedera, driven over the JSON-RPC relay.
 * Testnet ids from docs.saucerswap.finance/developerx/contract-deployments,
 * checked against the mirror node.
 */
const TESTNET = {
  router: "0x0000000000000000000000000000000000004b40", // 0.0.19264 SaucerSwapV1RouterV3
  whbar: "0x0000000000000000000000000000000000003ad2", // 0.0.15058 WHBAR token (8 dp)
  usdc: "0x0000000000000000000000000000000000068cda", // 0.0.429274 USDC (6 dp)
  usdcId: "0.0.429274",
} as const;
export const SAUCER = TESTNET;

export const hederaEvm = defineChain({
  id: env.HEDERA_NETWORK === "mainnet" ? 295 : 296,
  name: `Hedera ${env.HEDERA_NETWORK}`,
  nativeCurrency: { name: "HBAR", symbol: "HBAR", decimals: 18 },
  rpcUrls: { default: { http: [env.HEDERA_NETWORK === "mainnet" ? "https://mainnet.hashio.io/api" : "https://testnet.hashio.io/api"] } },
});

const routerAbi = parseAbi([
  "function getAmountsOut(uint amountIn, address[] path) view returns (uint[] amounts)",
  "function swapExactETHForTokens(uint amountOutMin, address[] path, address to, uint deadline) payable returns (uint[] amounts)",
  "function swapExactTokensForETH(uint amountIn, uint amountOutMin, address[] path, address to, uint deadline) returns (uint[] amounts)",
]);
const erc20 = parseAbi(["function approve(address,uint256) returns (bool)", "function balanceOf(address) view returns (uint256)"]);

export const pub = createPublicClient({ chain: hederaEvm, transport: http() });

function wallet() {
  const raw = parseKey(agentCreds("coordinator").key).toStringRaw();
  const account = privateKeyToAccount(`0x${raw}` as Hex);
  return { account, client: createWalletClient({ account, chain: hederaEvm, transport: http() }) };
}

const SLIPPAGE_BPS = 100n; // 1%
const deadline = () => BigInt(Math.floor(Date.now() / 1000) + 300);

export async function usdcBalance(): Promise<number> {
  const { account } = wallet();
  return Number(await pub.readContract({ address: TESTNET.usdc, abi: erc20, functionName: "balanceOf", args: [account.address] })) / 1e6;
}

/** Sell HBAR for USDC. Returns the tx hash and the quoted output. */
export async function hbarToUsdc(hbar: number) {
  const { account, client } = wallet();
  const inTiny = BigInt(Math.round(hbar * 1e8));
  const path = [TESTNET.whbar, TESTNET.usdc] as const;
  const amounts = await pub.readContract({ address: TESTNET.router, abi: routerAbi, functionName: "getAmountsOut", args: [inTiny, [...path]] });
  const minOut = (amounts[1] * (10_000n - SLIPPAGE_BPS)) / 10_000n;
  const hash = await client.writeContract({
    address: TESTNET.router, abi: routerAbi, functionName: "swapExactETHForTokens",
    args: [minOut, [...path], account.address, deadline()], value: parseEther(String(hbar)), gas: 1_500_000n,
  });
  const rcpt = await pub.waitForTransactionReceipt({ hash });
  if (rcpt.status !== "success") throw new Error(`swap reverted: ${hash}`);
  return { hash, outUsdc: Number(amounts[1]) / 1e6 };
}

/** Buy HBAR back with USDC. */
export async function usdcToHbar(usdc: number) {
  const { account, client } = wallet();
  const amountIn = BigInt(Math.round(usdc * 1e6));
  const path = [TESTNET.usdc, TESTNET.whbar] as const;
  const amounts = await pub.readContract({ address: TESTNET.router, abi: routerAbi, functionName: "getAmountsOut", args: [amountIn, [...path]] });
  const minOut = (amounts[1] * (10_000n - SLIPPAGE_BPS)) / 10_000n;
  const ap = await client.writeContract({ address: TESTNET.usdc, abi: erc20, functionName: "approve", args: [TESTNET.router, amountIn], gas: 800_000n });
  await pub.waitForTransactionReceipt({ hash: ap });
  const hash = await client.writeContract({
    address: TESTNET.router, abi: routerAbi, functionName: "swapExactTokensForETH",
    args: [amountIn, minOut, [...path], account.address, deadline()], gas: 1_500_000n,
  });
  const rcpt = await pub.waitForTransactionReceipt({ hash });
  if (rcpt.status !== "success") throw new Error(`swap reverted: ${hash}`);
  return { hash, outHbar: Number(amounts[1]) / 1e8 };
}

/** Quote in HBAR terms: how many HBAR is `usdc` worth right now in the pool. */
export async function quoteUsdcInHbar(usdc: number) {
  if (usdc <= 0) return 0;
  const a = await pub.readContract({ address: TESTNET.router, abi: routerAbi, functionName: "getAmountsOut", args: [BigInt(Math.round(usdc * 1e6)), [TESTNET.usdc, TESTNET.whbar]] });
  return Number(a[1]) / 1e8;
}
