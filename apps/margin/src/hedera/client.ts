import {
  AccountBalanceQuery,
  AccountId,
  Client,
  Hbar,
  PrivateKey,
  TopicCreateTransaction,
  TopicMessageSubmitTransaction,
  TransferTransaction,
} from "@hiero-ledger/sdk";
import { agentCreds, env, type AgentName } from "../config.js";

const clients = new Map<AgentName, Client>();

export function parseKey(raw: string): PrivateKey {
  const k = raw.trim();
  // Portal ECDSA keys come as 0x-hex; DER strings start with 302.
  if (k.startsWith("302")) return PrivateKey.fromStringDer(k);
  return PrivateKey.fromStringECDSA(k.replace(/^0x/, ""));
}

/** A Hedera client that signs and pays as the given agent's own account. */
export function clientFor(agent: AgentName): Client {
  let c = clients.get(agent);
  if (!c) {
    const { id, key } = agentCreds(agent);
    c = env.HEDERA_NETWORK === "mainnet" ? Client.forMainnet() : Client.forTestnet();
    c.setOperator(AccountId.fromString(id), parseKey(key));
    clients.set(agent, c);
  }
  return c;
}

export async function hbarBalance(accountId: string, agent: AgentName = "coordinator"): Promise<number> {
  const bal = await new AccountBalanceQuery().setAccountId(accountId).execute(clientFor(agent));
  return bal.hbars.toBigNumber().toNumber();
}

export async function payHbar(from: AgentName, to: string, hbar: number, memo: string) {
  const { id } = agentCreds(from);
  const client = clientFor(from);
  const tx = await new TransferTransaction()
    .addHbarTransfer(id, new Hbar(-hbar))
    .addHbarTransfer(to, new Hbar(hbar))
    .setTransactionMemo(memo.slice(0, 100))
    .execute(client);
  await tx.getReceipt(client);
  return tx.transactionId.toString();
}

export async function createTopic(agent: AgentName, memo: string): Promise<string> {
  const client = clientFor(agent);
  const tx = await new TopicCreateTransaction().setTopicMemo(memo).execute(client);
  const receipt = await tx.getReceipt(client);
  return receipt.topicId!.toString();
}

export async function submitToTopic(agent: AgentName, topicId: string, message: unknown) {
  const client = clientFor(agent);
  const tx = await new TopicMessageSubmitTransaction()
    .setTopicId(topicId)
    .setMessage(JSON.stringify(message))
    .execute(client);
  const receipt = await tx.getReceipt(client);
  return { txId: tx.transactionId.toString(), seq: Number(receipt.topicSequenceNumber) };
}
