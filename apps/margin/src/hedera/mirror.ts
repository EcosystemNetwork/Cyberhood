import { env } from "../config.js";

export const MIRROR =
  env.HEDERA_NETWORK === "mainnet" ? "https://mainnet.mirrornode.hedera.com" : "https://testnet.mirrornode.hedera.com";

async function get<T>(path: string): Promise<T> {
  const r = await fetch(MIRROR + path);
  if (!r.ok) throw new Error(`mirror ${r.status} ${path}`);
  return (await r.json()) as T;
}

/** Hedera tx ids look like 0.0.123@1700000000.123456789; the mirror wants 0.0.123-1700000000-123456789. */
export const mirrorTxId = (txId: string) => txId.replace("@", "-").replace(/\.(\d+)$/, "-$1");

export type Payment = { from: string; to: string; tinybars: number; consensusAt: string; ref: string };

/** Verify a native HBAR transfer by Hedera transaction id. Retries while the mirror catches up. */
export async function verifyHbarTransfer(txId: string, payTo: string): Promise<Payment> {
  for (let i = 0; i < 8; i++) {
    try {
      const { transactions } = await get<{ transactions: any[] }>(`/api/v1/transactions/${mirrorTxId(txId)}`);
      const tx = transactions?.[0];
      if (tx) {
        if (tx.result !== "SUCCESS") throw new Error(`transaction ${tx.result}`);
        const credit = tx.transfers.find((t: any) => t.account === payTo && t.amount > 0);
        const debit = tx.transfers.filter((t: any) => t.amount < 0).sort((a: any, b: any) => a.amount - b.amount)[0];
        if (!credit) throw new Error(`no credit to ${payTo}`);
        return { from: debit.account, to: payTo, tinybars: credit.amount, consensusAt: tx.consensus_timestamp, ref: txId };
      }
    } catch (e) {
      if (!(e as Error).message.startsWith("mirror 404")) throw e;
    }
    await new Promise((r) => setTimeout(r, 1500));
  }
  throw new Error("payment not found on mirror node");
}

/** Verify an EVM-style payment (MetaMask via the JSON-RPC relay) by its 0x hash. */
export async function verifyEvmTransfer(hash: string, payTo: string): Promise<Payment> {
  for (let i = 0; i < 10; i++) {
    try {
      const r = await get<any>(`/api/v1/contracts/results/${hash}`);
      if (r.result !== "SUCCESS") throw new Error(`transaction ${r.result}`);
      const toAcct = await accountOf(r.to);
      if (toAcct !== payTo) throw new Error(`paid ${toAcct}, expected ${payTo}`);
      const fromAcct = await accountOf(r.from);
      return { from: fromAcct, to: payTo, tinybars: Number(r.amount), consensusAt: r.timestamp, ref: hash };
    } catch (e) {
      if (!(e as Error).message.startsWith("mirror 404")) throw e;
    }
    await new Promise((r) => setTimeout(r, 1500));
  }
  throw new Error("payment not found on mirror node");
}

export async function accountOf(evmOrId: string): Promise<string> {
  if (/^\d+\.\d+\.\d+$/.test(evmOrId)) return evmOrId;
  const a = await get<{ account: string }>(`/api/v1/accounts/${evmOrId}`);
  return a.account;
}

export async function evmAddressOf(accountId: string): Promise<string> {
  const a = await get<{ evm_address: string }>(`/api/v1/accounts/${accountId}`);
  return a.evm_address;
}

export async function balanceHbar(accountId: string): Promise<number> {
  const a = await get<{ balance: { balance: number } }>(`/api/v1/accounts/${accountId}`);
  return a.balance.balance / 1e8;
}
