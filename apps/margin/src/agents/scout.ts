/**
 * Scout: sells market data. Live HBAR price, 24h move and a realised
 * volatility estimate from CoinGecko's free hourly series.
 */
export type MarketSnapshot = {
  asset: string;
  priceUsd: number;
  change24hPct: number;
  volatility24hPct: number; // stdev of hourly returns, annualised-free (24h window)
  high24h: number;
  low24h: number;
  source: string;
  at: string;
};

import { env } from "../config.js";
import { fetchT, ttlCache } from "../log.js";

const CG = "https://api.coingecko.com/api/v3";
const cache = ttlCache<MarketSnapshot>(() => env.SNAPSHOT_TTL_SEC * 1000);
const IDS: Record<string, string> = { HBAR: "hedera-hashgraph", ETH: "ethereum", SAUCE: "saucerswap" };

export function snapshot(asset = "HBAR"): Promise<MarketSnapshot> {
  return cache(asset.toUpperCase(), () => fresh(asset)).value;
}

async function fresh(asset: string): Promise<MarketSnapshot> {
  const id = IDS[asset.toUpperCase()];
  if (!id) throw new Error(`scout does not cover ${asset}`);
  const r = await fetchT(`${CG}/coins/${id}/market_chart?vs_currency=usd&days=1`, { timeoutMs: 8000 });
  if (!r.ok) throw new Error(`coingecko ${r.status}`);
  const { prices } = (await r.json()) as { prices: [number, number][] };
  const px = prices.map((p) => p[1]);
  const last = px[px.length - 1];
  const rets = px.slice(1).map((p, i) => Math.log(p / px[i]));
  const mean = rets.reduce((s, x) => s + x, 0) / rets.length;
  const sd = Math.sqrt(rets.reduce((s, x) => s + (x - mean) ** 2, 0) / rets.length);
  return {
    asset: asset.toUpperCase(),
    priceUsd: last,
    change24hPct: ((last - px[0]) / px[0]) * 100,
    volatility24hPct: sd * Math.sqrt(rets.length) * 100,
    high24h: Math.max(...px),
    low24h: Math.min(...px),
    source: "coingecko market_chart 1d",
    at: new Date().toISOString(),
  };
}
