import { env } from "./config.js";

export class BadAsset extends Error {
  status = 400 as const;
}

/** Only whitelisted symbols ever reach a model prompt or a data provider. */
export function normalizeAsset(raw: string | undefined): string {
  const a = String(raw ?? "").trim().toUpperCase();
  if (!/^[A-Z0-9]{2,10}$/.test(a) || !env.ASSETS.includes(a)) {
    throw new BadAsset(`asset must be one of ${env.ASSETS.join(", ")}`);
  }
  return a;
}
