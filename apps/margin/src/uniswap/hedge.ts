import {
  createPublicClient, createWalletClient, encodeAbiParameters, encodePacked, http, parseAbi, parseEther, zeroAddress, type Hex,
} from "viem";
import { privateKeyToAccount } from "viem/accounts";
import { sepolia } from "viem/chains";
import { agentCreds, env } from "../config.js";
import { parseKey } from "../hedera/client.js";

/**
 * Margin's Ethereum leg. The treasury decision that moves HBAR on SaucerSwap is
 * mirrored here on Uniswap: risk-off sells ETH for USDC, risk-on buys it back.
 *
 * Route 1: Uniswap Trading API (quote -> swap), when UNISWAP_API_KEY is set.
 * Route 2: direct Uniswap v4 swap through the Universal Router (native ETH/USDC pool).
 */
export const UNI = {
  chainId: 11155111,
  usdc: "0x1c7D4B196Cb0C7B01d743Fbc6116a902379C7238" as Hex, // Circle Sepolia USDC
  universalRouter: "0x3A9D48AB9751398BbFa63ad67599Bb04e4BdF98b" as Hex, // v4 UniversalRouter (Sepolia)
  quoter: "0x68aFa8b853cAa7a2D40B0F6AEE5C4DbC147C8244" as Hex, // v4 Quoter (Sepolia)
  api: "https://trade-api.gateway.uniswap.org/v1",
};
const POOL = { currency0: zeroAddress, currency1: UNI.usdc, fee: 500, tickSpacing: 10, hooks: zeroAddress } as const;

const pub = createPublicClient({ chain: sepolia, transport: http(env.SEPOLIA_RPC_URL) });
function wallet() {
  const account = privateKeyToAccount(`0x${parseKey(agentCreds("coordinator").key).toStringRaw()}` as Hex);
  return { account, client: createWalletClient({ account, chain: sepolia, transport: http(env.SEPOLIA_RPC_URL) }) };
}

export type HedgeResult = { route: "trading-api" | "v4-router"; hash: Hex; amountIn: string; quotedOut: string };

/* ----------------------------- Trading API ----------------------------- */

async function api<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${UNI.api}${path}`, {
    method: "POST",
    headers: { "x-api-key": env.UNISWAP_API_KEY!, "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify(body),
  });
  const j = (await r.json()) as any;
  if (!r.ok) throw new Error(`uniswap ${path} ${r.status}: ${j.detail ?? j.errorCode ?? JSON.stringify(j)}`);
  return j as T;
}

async function viaTradingApi(tokenIn: Hex, tokenOut: Hex, amount: bigint): Promise<HedgeResult> {
  const { account, client } = wallet();
  if (tokenIn !== zeroAddress) {
    const ap = await api<any>("/check_approval", { walletAddress: account.address, token: tokenIn, amount: amount.toString(), chainId: UNI.chainId });
    if (ap.approval) {
      const h = await client.sendTransaction({ to: ap.approval.to, data: ap.approval.data, value: BigInt(ap.approval.value ?? 0) });
      await pub.waitForTransactionReceipt({ hash: h });
    }
  }
  const q = await api<any>("/quote", {
    type: "EXACT_INPUT", amount: amount.toString(), tokenInChainId: UNI.chainId, tokenOutChainId: UNI.chainId,
    tokenIn, tokenOut, swapper: account.address, slippageTolerance: 1,
  });
  const signature = q.permitData ? await client.signTypedData({ ...q.permitData, primaryType: Object.keys(q.permitData.types).find((t) => t !== "EIP712Domain")! }) : undefined;
  const { swap } = await api<any>("/swap", { quote: q.quote, ...(q.permitData ? { permitData: q.permitData, signature } : {}) });
  const hash = await client.sendTransaction({ to: swap.to, data: swap.data, value: BigInt(swap.value ?? 0), gas: swap.gasLimit ? BigInt(swap.gasLimit) : undefined });
  const r = await pub.waitForTransactionReceipt({ hash });
  if (r.status !== "success") throw new Error(`uniswap swap reverted ${hash}`);
  return { route: "trading-api", hash, amountIn: amount.toString(), quotedOut: q.quote?.output?.amount ?? "?" };
}

/* --------------------------- direct v4 router --------------------------- */

const quoterAbi = parseAbi([
  "function quoteExactInputSingle(((address currency0,address currency1,uint24 fee,int24 tickSpacing,address hooks) poolKey,bool zeroForOne,uint128 exactAmount,bytes hookData) params) returns (uint256 amountOut, uint256 gasEstimate)",
]);

async function viaV4EthToUsdc(amountIn: bigint): Promise<HedgeResult> {
  const { account, client } = wallet();
  const { result } = await pub.simulateContract({
    address: UNI.quoter, abi: quoterAbi, functionName: "quoteExactInputSingle",
    args: [{ poolKey: POOL, zeroForOne: true, exactAmount: amountIn, hookData: "0x" }], account,
  });
  const minOut = (result[0] * 99n) / 100n;
  const swap = encodeAbiParameters(
    [{ type: "tuple", components: [
      { name: "poolKey", type: "tuple", components: [{ name: "currency0", type: "address" }, { name: "currency1", type: "address" }, { name: "fee", type: "uint24" }, { name: "tickSpacing", type: "int24" }, { name: "hooks", type: "address" }] },
      { name: "zeroForOne", type: "bool" }, { name: "amountIn", type: "uint128" }, { name: "amountOutMinimum", type: "uint128" }, { name: "hookData", type: "bytes" },
    ] }],
    [{ poolKey: POOL, zeroForOne: true, amountIn, amountOutMinimum: minOut, hookData: "0x" }],
  );
  const settle = encodeAbiParameters([{ type: "address" }, { type: "uint256" }], [zeroAddress, amountIn]);
  const take = encodeAbiParameters([{ type: "address" }, { type: "uint256" }], [UNI.usdc, minOut]);
  // V4_SWAP command with actions SWAP_EXACT_IN_SINGLE, SETTLE_ALL, TAKE_ALL
  const input = encodeAbiParameters([{ type: "bytes" }, { type: "bytes[]" }], [encodePacked(["uint8", "uint8", "uint8"], [0x06, 0x0c, 0x0f]), [swap, settle, take]]);
  const hash = await client.writeContract({
    address: UNI.universalRouter, abi: parseAbi(["function execute(bytes commands, bytes[] inputs, uint256 deadline) payable"]),
    functionName: "execute", args: ["0x10", [input], BigInt(Math.floor(Date.now() / 1000) + 600)], value: amountIn,
  });
  const r = await pub.waitForTransactionReceipt({ hash });
  if (r.status !== "success") throw new Error(`v4 swap reverted ${hash}`);
  return { route: "v4-router", hash, amountIn: amountIn.toString(), quotedOut: result[0].toString() };
}

/* -------------------------------- public -------------------------------- */

/** Risk-off: sell a slice of ETH for USDC. */
export async function hedgeRiskOff(eth = env.UNISWAP_HEDGE_ETH): Promise<HedgeResult> {
  const amount = parseEther(String(eth));
  if (env.UNISWAP_API_KEY) {
    try {
      return await viaTradingApi(zeroAddress, UNI.usdc, amount);
    } catch (e) {
      console.warn("[uniswap] trading API failed, using v4 router:", (e as Error).message);
    }
  }
  return viaV4EthToUsdc(amount);
}

/** Risk-on: buy ETH back with up to `usdc` USDC (Trading API only: it handles Permit2). */
export async function hedgeRiskOn(usdc: number): Promise<HedgeResult | null> {
  if (!env.UNISWAP_API_KEY || usdc <= 0) return null;
  return viaTradingApi(UNI.usdc, zeroAddress, BigInt(Math.floor(usdc * 1e6)));
}

export async function sepoliaBalances() {
  const { account } = wallet();
  const [eth, usdc] = await Promise.all([
    pub.getBalance({ address: account.address }),
    pub.readContract({ address: UNI.usdc, abi: parseAbi(["function balanceOf(address) view returns (uint256)"]), functionName: "balanceOf", args: [account.address] }),
  ]);
  return { address: account.address, eth: Number(eth) / 1e18, usdc: Number(usdc) / 1e6 };
}
