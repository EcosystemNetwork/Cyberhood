import { EventEmitter } from "node:events";

/** Everything the Bazaar animates comes through here and out over SSE. */
export type BazaarEvent =
  | { type: "courier"; from: string; to: string; hbar: number; ref: string; memo: string }
  | { type: "ledger"; entry: unknown }
  | { type: "signal"; asset: string; signal: unknown; buyer: string }
  | { type: "decision"; decision: unknown }
  | { type: "shop"; agent: string; status: "open" | "closed"; reason: string; generation: number }
  | { type: "say"; agent: string; text: string };

export const bus = new EventEmitter();
bus.setMaxListeners(200);
export const emit = (e: BazaarEvent) => bus.emit("event", e);
