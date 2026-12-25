import { env } from "./config.js";

/** One JSON object per line: what Railway (and any log drain) indexes best. */
const LEVELS = { debug: 10, info: 20, warn: 30, error: 40 } as const;
type Level = keyof typeof LEVELS;
const min = LEVELS[env.LOG_LEVEL];

function write(level: Level, msg: string, fields?: Record<string, unknown>) {
  if (LEVELS[level] < min) return;
  const line = JSON.stringify({ t: new Date().toISOString(), level, msg, ...fields });
  (level === "error" || level === "warn" ? process.stderr : process.stdout).write(line + "\n");
}

export const log = {
  debug: (m: string, f?: Record<string, unknown>) => write("debug", m, f),
  info: (m: string, f?: Record<string, unknown>) => write("info", m, f),
  warn: (m: string, f?: Record<string, unknown>) => write("warn", m, f),
  error: (m: string, f?: Record<string, unknown>) => write("error", m, f),
};

export const errMsg = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** fetch with a hard timeout: no external provider can hang a request forever. */
export async function fetchT(url: string, init: RequestInit & { timeoutMs?: number } = {}) {
  const { timeoutMs = 10_000, ...rest } = init;
  return fetch(url, { ...rest, signal: AbortSignal.timeout(timeoutMs) });
}

/** Tiny promise limiter: at most `n` jobs in flight, the rest queue. */
export function limiter(n: number) {
  let active = 0;
  const queue: (() => void)[] = [];
  return async function run<T>(job: () => Promise<T>): Promise<T> {
    if (active >= n) await new Promise<void>((r) => queue.push(r));
    active++;
    try {
      return await job();
    } finally {
      active--;
      queue.shift()?.();
    }
  };
}

/** Run `fn` with a TTL cache keyed by `key`; concurrent callers share one in-flight call. */
export function ttlCache<T>(ttlMs: () => number) {
  const store = new Map<string, { at: number; value: Promise<T> }>();
  return (key: string, fn: () => Promise<T>): { value: Promise<T>; fresh: boolean } => {
    const hit = store.get(key);
    if (hit && Date.now() - hit.at < ttlMs()) return { value: hit.value, fresh: false };
    const value = fn();
    store.set(key, { at: Date.now(), value });
    value.catch(() => store.delete(key));
    return { value, fresh: true };
  };
}
