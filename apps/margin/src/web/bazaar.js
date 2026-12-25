// Margin Bazaar: the agent economy as a night-market street.
// Every coin that flies is a real Hedera payment; every bubble is a real decision.

const W = 1120, H = 560, GROUND = 360;
const cv = document.getElementById("street");
const g = cv.getContext("2d");
const $ = (id) => document.getElementById(id);
const fmtUsd = (n) => (n < 0 ? "-$" : "$") + Math.abs(n).toFixed(n !== 0 && Math.abs(n) < 1 ? 4 : 2);

const STALLS = {
  scout: { x: 190, color: "#4fb3c9", title: "Scout", sells: "market snapshot", path: "/buy/scout/" },
  coordinator: { x: 560, color: "#f0b84a", title: "Margin", sells: "trade signal", path: "/buy/margin/signal/", big: true },
  herald: { x: 900, color: "#c77be0", title: "Herald", sells: "news sentiment", path: "/buy/herald/" },
};

let S = null; // server state
const bubbles = {}; // agent -> {text, until}
const coins = [];
const sparks = [];
const keys = new Set();
const player = { x: 560, y: 470, vx: 0, face: 1, step: 0 };
let account = null;

/* ------------------------------ data ------------------------------ */

async function refresh() {
  S = await (await fetch("/api/state")).json();
  $("net").textContent = S.network;
  $("rev").textContent = fmtUsd(S.firm.revenue);
  $("cost").textContent = fmtUsd(S.firm.cost);
  $("profit").textContent = fmtUsd(S.firm.profit);
  $("profit").style.color = S.firm.profit >= 0 ? "var(--green)" : "var(--red)";
  $("ext").textContent = fmtUsd(S.firm.externalRevenue);
  if (S.topics.ledger) {
    $("topic").textContent = `HCS ${S.topics.ledger} ↗`;
    $("topic").href = `https://hashscan.io/${S.network}/topic/${S.topics.ledger}`;
  }
  renderLedger(S.ledger);
  renderShop();
  renderProof();
  if (S.lastSignal) renderSignal(S.lastSignal.signal, S.lastSignal.asset);
  if (S.lastDecision) renderDecision(S.lastDecision);
}

function renderLedger(rows) {
  $("ledger").innerHTML = rows
    .slice()
    .reverse()
    .map((e) => {
      const link = e.txId ? `https://hashscan.io/${S.network}/transaction/${e.txId}` : null;
      const amt = `${e.kind === "revenue" ? "+" : "−"}${e.asset === "USD" ? "$" + e.amount.toFixed(4) : e.amount + " ℏ"}`;
      return `<li><span class="${e.kind === "revenue" ? "rev" : "cost"}">${amt}</span>
        <span>${esc(e.agent)} · ${esc(e.memo)}${e.external && e.kind === "revenue" ? '<span class="tag">outsider</span>' : ""}</span>
        <span>${link ? `<a href="${link}" target="_blank" rel="noopener">tx ↗</a>` : e.hcsSeq ? `#${e.hcsSeq}` : ""}</span></li>`;
    })
    .join("");
}

function renderShop() {
  const sel = $("asset");
  if (sel && !sel.options.length) sel.innerHTML = S.assets.map((a) => `<option>${esc(a)}</option>`).join("");
  for (const [k, st] of Object.entries(STALLS)) {
    const btn = document.querySelector(`[data-buy="${k}"]`);
    if (!btn) continue;
    const a = S.agents.find((x) => x.name === k);
    const price = k === "coordinator" ? S.prices.signal : S.prices[k];
    btn.disabled = a?.shop.status === "closed";
    btn.innerHTML = `<b>${esc(st.title)}</b><span>${esc(st.sells)}</span><em>${a?.shop.status === "closed" ? "closed" : price + " ℏ"}</em>`;
  }
}

function renderProof() {
  const hs = (p) => `https://hashscan.io/${S.network}/${p}`;
  const rows = [];
  for (const a of S.agents) {
    const id = S.identity?.[a.name];
    rows.push(`<li><b>${esc(stallName(a.name))}</b> <a href="${hs("account/" + a.accountId)}" target="_blank" rel="noopener">${esc(a.accountId)}</a>${id ? ` · ERC-8004 <a href="${hs("contract/0x8004A818BFB912233c491871b3d84c89A494BD9e")}" target="_blank" rel="noopener">#${esc(id)}</a>` : ""}</li>`);
  }
  if (S.topics.ledger) rows.push(`<li>Books on HCS: <a href="${hs("topic/" + S.topics.ledger)}" target="_blank" rel="noopener">${esc(S.topics.ledger)}</a></li>`);
  if (S.topics.audit) rows.push(`<li>Decision audit on HCS: <a href="${hs("topic/" + S.topics.audit)}" target="_blank" rel="noopener">${esc(S.topics.audit)}</a></li>`);
  $("proof").innerHTML = `<h2>Proof</h2><ul>${rows.join("")}</ul><p class="muted small">Agents: <a href="/mcp" title="POST JSON-RPC">MCP</a> · x402 at <code>/x402/margin/signal/{asset}</code></p>`;
}

function renderSignal(sig, asset) {
  $("signal").innerHTML = `<h2>Latest signal · ${esc(asset)}</h2>
    <div class="stance ${sig.stance}">${sig.stance.toUpperCase()} <small class="muted">${Math.round(sig.conviction * 100)}% conviction · ${sig.horizonHours}h</small></div>
    <p>${esc(sig.thesis)}</p>
    ${sig.invalidation ? `<p class="muted">Wrong below/above $${sig.invalidation}</p>` : ""}`;
}

function renderDecision(d) {
  const verdict = d.blocked ? `<b class="bad">Guardrail: ${esc(d.blocked)}</b>` : d.needsApproval ? `<b class="warn">Waiting for human approval</b>` : "";
  $("decision").innerHTML = `<h2>Treasury</h2>
    <p><b>${esc(d.action.replaceAll("_", " "))}</b>${d.sizeHbar ? ` · ${d.sizeHbar} ℏ` : ""}</p>
    ${verdict}<p class="muted">${esc(d.reasoning)}</p>`;
}

const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

function listen() {
  const es = new EventSource("/api/stream");
  es.onmessage = (m) => {
    const e = JSON.parse(m.data);
    if (e.type === "say") say(e.agent, e.text);
    if (e.type === "courier") courier(e);
    if (e.type === "signal") renderSignal(e.signal, e.asset);
    if (e.type === "decision") renderDecision(e.decision);
    if (e.type === "shop") say(e.agent, e.status === "closed" ? `Closing shop: ${e.reason}` : `Open again (gen ${e.generation})`);
    if (e.type === "ledger" || e.type === "shop") refresh();
  };
}

const say = (agent, text) => (bubbles[agent] = { text, until: performance.now() + 6000 });

const PORTAL = { x: W - 52, y: GROUND - 160 };
function courier(e) {
  if (e.to === "uniswap") {
    const s = STALLS.coordinator;
    coins.push({ from: { x: s.x, y: GROUND - 40 }, to: PORTAL, t: 0, hbar: "🦄", ref: e.ref, chain: "sepolia" });
    return;
  }
  const to = STALLS[e.to];
  const fromStall = STALLS[e.from];
  const from = fromStall ? { x: fromStall.x, y: GROUND - 40 } : { x: player.x, y: player.y - 30 };
  if (!to) return;
  coins.push({ from, to: { x: to.x, y: GROUND - 40 }, t: 0, hbar: e.hbar, ref: e.ref });
}

/* ------------------------------ wallet ------------------------------ */

const HEDERA = { testnet: { chainId: "0x128", rpc: "https://testnet.hashio.io/api", explorer: "https://hashscan.io/testnet" } };

$("connect").onclick = connect;
document.addEventListener("click", (e) => {
  const b = e.target.closest?.("[data-buy]");
  if (b) buy(b.dataset.buy).catch((err) => modal(`<h3>Purchase failed</h3><p>${esc(err.message)}</p>`));
});
async function connect() {
  if (!window.ethereum) return modal("<h3>No wallet found</h3><p>Install MetaMask (or any EVM wallet), then fund it from the <a href='https://portal.hedera.com/faucet' target='_blank'>Hedera testnet faucet</a>.</p>");
  [account] = await ethereum.request({ method: "eth_requestAccounts" });
  const net = HEDERA[S?.network ?? "testnet"];
  try {
    await ethereum.request({ method: "wallet_switchEthereumChain", params: [{ chainId: net.chainId }] });
  } catch {
    await ethereum.request({
      method: "wallet_addEthereumChain",
      params: [{ chainId: net.chainId, chainName: "Hedera Testnet", rpcUrls: [net.rpc], nativeCurrency: { name: "HBAR", symbol: "HBAR", decimals: 18 }, blockExplorerUrls: [net.explorer] }],
    });
  }
  $("connect").textContent = account.slice(0, 6) + "…" + account.slice(-4);
}

let busy = false;
const asset = () => $("asset")?.value || "HBAR";

async function buy(agent) {
  if (busy) return;
  const stall = STALLS[agent];
  const me = S?.agents.find((a) => a.name === agent);
  if (!me) return;
  if (me.shop.status === "closed") return say(agent, "Sorry, shop's closed.");
  if (!me.evm) return modal("<h3>Stall not ready</h3><p>This agent's EVM address is not resolvable yet. Try again in a minute.</p>");
  const url = stall.path + asset();
  const quote = await fetch(url);
  if (quote.status !== 402) return modal(`<h3>Stall unavailable</h3><p>${esc((await quote.json().catch(() => ({}))).error ?? quote.status)}</p>`);
  const req = (await quote.json()).accepts[0];
  const tinybars = BigInt(req.amount);
  const hbar = Number(tinybars) / 1e8;
  say(agent, `That's ${hbar} ℏ, friend.`);
  const ok = await confirmBox(`<h3>${esc(stall.title)}: ${esc(stall.sells)} · ${esc(asset())}</h3>
    <p>Price <b>${hbar} ℏ</b> on Hedera ${esc(S.network)}, paid straight to <b>${esc(stallName(agent))}</b> (${esc(me.accountId)}).</p>
    <p class="muted">If the agent can't deliver, the payment is refunded on-chain automatically.</p>`, `Pay ${hbar} ℏ`);
  if (!ok) return;
  if (!account) await connect();
  if (!account) return;
  busy = true;
  try {
    const hash = await ethereum.request({
      method: "eth_sendTransaction",
      params: [{ from: account, to: me.evm, value: "0x" + (tinybars * 10_000_000_000n).toString(16) }],
    });
    coins.push({ from: { x: player.x, y: player.y - 30 }, to: { x: stall.x, y: GROUND - 40 }, t: 0, hbar, ref: hash });
    modal(`<h3>Payment sent</h3><p class="muted">Waiting for Hedera consensus, then ${esc(stall.title)} gets to work. Signals take up to a minute.</p>`);
    const res = await fetch(url, { headers: { "X-PAYMENT": btoa(JSON.stringify({ evmHash: hash })) } });
    const body = await res.json().catch(() => ({}));
    const payLink = `<a href="${HEDERA.testnet.explorer}/transaction/${hash}" target="_blank" rel="noopener">Your payment on HashScan ↗</a>`;
    if (res.status === 502 && body.refunded)
      return modal(`<h3>Refunded</h3><p>${esc(stall.title)} couldn't deliver, so your ${hbar} ℏ went back to you.</p><p>${payLink} · <a href="${HEDERA.testnet.explorer}/transaction/${esc(body.refundTx)}" target="_blank" rel="noopener">Refund ↗</a></p>`);
    if (!res.ok) return modal(`<h3>Payment not accepted</h3><p>${esc(body.error ?? res.status)}</p><p>${payLink}</p>`);
    modal(`<h3>${esc(stall.title)} delivered</h3>${deliverable(body)}<p>${payLink}</p>`);
  } finally {
    busy = false;
  }
}

function deliverable(b) {
  if (b.stance)
    return `<div class="stance ${esc(b.stance)}">${esc(b.stance.toUpperCase())} <small class="muted">${Math.round(b.conviction * 100)}% · ${esc(b.horizonHours)}h${b.resold ? " · same call as recent buyers" : ""}</small></div>
      <p>${esc(b.thesis)}</p><ul>${(b.risks || []).map((r) => `<li>${esc(r)}</li>`).join("")}</ul>`;
  if (b.score !== undefined)
    return `<p><b>Sentiment ${b.score > 0 ? "+" : ""}${Number(b.score).toFixed(2)}</b> (confidence ${Math.round(b.confidence * 100)}%)</p><p>${esc(b.summary)}</p>
      <ul>${(b.headlines || []).map((h) => `<li><a href="${esc(h.url)}" target="_blank" rel="noopener">${esc(h.title)}</a> · ${esc(h.impact)}</li>`).join("")}</ul>`;
  if (b.priceUsd !== undefined)
    return `<p><b>$${Number(b.priceUsd).toPrecision(4)}</b> · 24h ${Number(b.change24hPct).toFixed(2)}% · vol ${Number(b.volatility24hPct).toFixed(2)}%</p><p class="muted">range $${Number(b.low24h).toPrecision(4)} – $${Number(b.high24h).toPrecision(4)}</p>`;
  return `<pre class="raw">${esc(JSON.stringify(b, null, 2))}</pre>`;
}

function confirmBox(html, label) {
  return new Promise((resolve) => {
    modal(`${html}<div class="row"><button type="button" id="ok">${esc(label)}</button><button type="button" id="cancel" class="ghost">Not now</button></div>`);
    $("ok").onclick = () => ($("modal").close(), resolve(true));
    $("cancel").onclick = () => ($("modal").close(), resolve(false));
    $("modal").addEventListener("close", () => resolve(false), { once: true });
  });
}

function modal(html) {
  $("modal-body").innerHTML = html;
  if (!$("modal").open) $("modal").showModal();
}

/* ------------------------------ input ------------------------------ */

addEventListener("keydown", (e) => {
  if ($("modal").open) return;
  keys.add(e.key.toLowerCase());
  if (e.key.toLowerCase() === "e") {
    const near = nearest();
    if (near) buy(near).catch((err) => modal(`<h3>Purchase failed</h3><p>${esc(err.message)}</p>`));
  }
});
addEventListener("keyup", (e) => keys.delete(e.key.toLowerCase()));
cv.addEventListener("click", (e) => {
  const r = cv.getBoundingClientRect();
  const mx = ((e.clientX - r.left) / r.width) * W, my = ((e.clientY - r.top) / r.height) * H;
  const hit = coins.find((c) => Math.hypot(c.x - mx, c.y - my) < 18);
  if (hit) return open(hit.chain === "sepolia" ? `https://sepolia.etherscan.io/tx/${hit.ref}` : `https://hashscan.io/${S.network}/transaction/${hit.ref}`, "_blank");
  // Tap a stall to walk over and shop there; tap the street to walk.
  const stall = Object.entries(STALLS).find(([, s]) => Math.abs(mx - s.x) < (s.big ? 110 : 85) && my < GROUND && my > GROUND - 200);
  if (stall) {
    player.target = { x: stall[1].x, then: stall[0] };
  } else if (my > GROUND) player.target = { x: mx, y: my };
});

function nearest() {
  let best = null, d = 95;
  for (const [k, s] of Object.entries(STALLS)) {
    const dd = Math.abs(player.x - s.x);
    if (dd < d && player.y < GROUND + 120) (best = k), (d = dd);
  }
  return best;
}

/* ------------------------------ render ------------------------------ */

const stars = Array.from({ length: 70 }, () => ({ x: Math.random() * W, y: Math.random() * 180, s: Math.random() * 1.6 + 0.4, p: Math.random() * 6 }));

function frame(t) {
  update(t);
  g.clearRect(0, 0, W, H);
  sky(t);
  lanternString(t);
  portal(t);
  for (const [k, s] of Object.entries(STALLS)) stall(k, s, t);
  ground();
  drawPlayer(t);
  for (const c of coins) coin(c);
  for (const p of sparks) (g.fillStyle = `rgba(240,184,74,${p.a})`), g.fillRect(p.x, p.y, 3, 3);
  for (const [k, s] of Object.entries(STALLS)) bubble(k, s, t);
  const near = nearest();
  const pr = $("prompt");
  if (near && S) {
    const a = S.agents.find((x) => x.name === near);
    const price = near === "coordinator" ? S.prices.signal : S.prices[near];
    pr.hidden = false;
    pr.innerHTML = a?.shop.status === "closed" ? `${STALLS[near].title} is closed` : `<kbd>E</kbd> Buy ${STALLS[near].sells} from <b>${stallName(near)}</b> · ${price} ℏ`;
  } else pr.hidden = true;
  requestAnimationFrame(frame);
}

function update() {
  const sp = 3.2;
  player.vx = (keys.has("d") || keys.has("arrowright") ? 1 : 0) - (keys.has("a") || keys.has("arrowleft") ? 1 : 0);
  const vy = (keys.has("s") || keys.has("arrowdown") ? 1 : 0) - (keys.has("w") || keys.has("arrowup") ? 1 : 0);
  if (player.target && (player.vx || vy)) player.target = null; // keyboard overrides tap-to-walk
  if (player.target) {
    const dx = player.target.x - player.x;
    const dy = (player.target.y ?? player.y) - player.y;
    if (Math.abs(dx) < 4 && Math.abs(dy) < 4) {
      const then = player.target.then;
      player.target = null;
      if (then) buy(then).catch((err) => modal(`<h3>Purchase failed</h3><p>${esc(err.message)}</p>`));
    } else {
      player.vx = Math.sign(dx) * (Math.abs(dx) > 4 ? 1 : 0);
      player.y += Math.sign(dy) * Math.min(Math.abs(dy), sp * 0.7);
    }
  }
  player.x = Math.max(30, Math.min(W - 30, player.x + player.vx * sp));
  player.y = Math.max(GROUND + 70, Math.min(H - 20, player.y + vy * sp * 0.7));
  if (player.vx) player.face = player.vx;
  if (player.vx || vy) player.step += 0.25;
  for (const c of coins) {
    c.t += 0.012;
    const k = Math.min(1, c.t);
    c.x = c.from.x + (c.to.x - c.from.x) * k;
    c.y = c.from.y + (c.to.y - c.from.y) * k - Math.sin(k * Math.PI) * 120;
    if (c.t >= 1 && !c.done) {
      c.done = true;
      for (let i = 0; i < 16; i++) sparks.push({ x: c.x, y: c.y, vx: (Math.random() - 0.5) * 4, vy: -Math.random() * 4, a: 1 });
    }
  }
  for (let i = coins.length - 1; i >= 0; i--) if (coins[i].t > 1.6) coins.splice(i, 1);
  for (const p of sparks) (p.x += p.vx), (p.y += p.vy), (p.vy += 0.15), (p.a -= 0.025);
  for (let i = sparks.length - 1; i >= 0; i--) if (sparks[i].a <= 0) sparks.splice(i, 1);
}

function sky(t) {
  const grad = g.createLinearGradient(0, 0, 0, GROUND);
  grad.addColorStop(0, "#0b0a18");
  grad.addColorStop(1, "#2a1730");
  g.fillStyle = grad;
  g.fillRect(0, 0, W, GROUND);
  for (const s of stars) (g.fillStyle = `rgba(255,240,210,${0.35 + 0.35 * Math.sin(t / 700 + s.p)})`), g.fillRect(s.x, s.y, s.s, s.s);
  // skyline
  g.fillStyle = "#17121f";
  for (let i = 0; i < 16; i++) {
    const bw = 60 + ((i * 37) % 50), bh = 70 + ((i * 53) % 110);
    g.fillRect(i * 74 - 10, GROUND - 150 - bh + 150, bw, bh);
  }
}

function lanternString(t) {
  g.strokeStyle = "#3a3042";
  g.lineWidth = 1.5;
  g.beginPath();
  for (let x = 0; x <= W; x += 10) g.lineTo(x, 70 + Math.sin(x / 140) * 18);
  g.stroke();
  for (let x = 40; x < W; x += 80) {
    const y = 74 + Math.sin(x / 140) * 18;
    g.fillStyle = `rgba(240,120,74,${0.75 + 0.2 * Math.sin(t / 400 + x)})`;
    g.beginPath();
    g.ellipse(x, y + 8, 7, 9, 0, 0, Math.PI * 2);
    g.fill();
  }
}

function portal(t) {
  // The exchange gate to Ethereum: where Margin's Uniswap hedges leave the street.
  const { x, y } = PORTAL;
  for (let i = 3; i > 0; i--) {
    g.fillStyle = `rgba(255,0,122,${0.08 * i + 0.05 * Math.sin(t / 500)})`;
    g.beginPath();
    g.ellipse(x, y, 16 + i * 6, 42 + i * 8, 0, 0, Math.PI * 2);
    g.fill();
  }
  g.strokeStyle = "#ff4fa3";
  g.lineWidth = 2;
  g.beginPath();
  g.ellipse(x, y, 20, 48, 0, 0, Math.PI * 2);
  g.stroke();
  g.fillStyle = "#f3ead8";
  g.font = "11px ui-sans-serif";
  g.textAlign = "center";
  g.fillText("Uniswap", x, y + 74);
  g.fillText("(Sepolia)", x, y + 87);
}

function ground() {
  g.fillStyle = "#1c1722";
  g.fillRect(0, GROUND, W, H - GROUND);
  g.fillStyle = "#231d2b";
  for (let y = GROUND + 8; y < H; y += 22) for (let x = (y / 22) % 2 ? 0 : 30; x < W; x += 60) g.fillRect(x, y, 54, 16);
}

function stallName(agent) {
  return STALLS[agent].title;
}

function stall(key, s, t) {
  const a = S?.agents.find((x) => x.name === key);
  const closed = a?.shop.status === "closed";
  const w = s.big ? 220 : 170, h = s.big ? 190 : 160, x = s.x - w / 2, top = GROUND - h;
  const runway = a?.balance != null ? Math.max(0, Math.min(1, a.balance / 100)) : 0.6;

  // glow scaled by runway: a rich agent's stall is bright
  if (!closed) {
    const glow = g.createRadialGradient(s.x, GROUND - 60, 10, s.x, GROUND - 60, w);
    glow.addColorStop(0, hexA(s.color, 0.18 + runway * 0.25));
    glow.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = glow;
    g.fillRect(s.x - w, top - 60, w * 2, h + 120);
  }
  // back wall + posts
  g.fillStyle = closed ? "#15121b" : "#2b2233";
  g.fillRect(x + 8, top + 30, w - 16, h - 30);
  g.fillStyle = "#3b2d28";
  g.fillRect(x, top + 10, 8, h - 10);
  g.fillRect(x + w - 8, top + 10, 8, h - 10);
  // vault behind Margin
  if (s.big) {
    g.fillStyle = closed ? "#222" : "#3d3646";
    g.beginPath();
    g.arc(s.x + 60, top + 82, 28, 0, Math.PI * 2);
    g.fill();
    g.strokeStyle = "#f0b84a88";
    g.lineWidth = 3;
    g.stroke();
    g.save();
    g.translate(s.x + 60, top + 82);
    g.rotate(t / 1500);
    g.fillStyle = "#f0b84a";
    for (let i = 0; i < 4; i++) (g.rotate(Math.PI / 2), g.fillRect(-2, -18, 4, 10));
    g.restore();
  }
  // keeper
  if (!closed) {
    const bob = Math.sin(t / 500 + s.x) * 2;
    g.fillStyle = s.color;
    g.fillRect(s.x - 14, GROUND - 92 + bob, 28, 34);
    g.fillStyle = "#e9c9a6";
    g.fillRect(s.x - 10, GROUND - 114 + bob, 20, 20);
    g.fillStyle = "#1a1208";
    g.fillRect(s.x - 6, GROUND - 107 + bob, 3, 3);
    g.fillRect(s.x + 3, GROUND - 107 + bob, 3, 3);
  }
  // counter
  g.fillStyle = "#5a3f2c";
  g.fillRect(x - 6, GROUND - 58, w + 12, 14);
  g.fillStyle = "#3f2c20";
  g.fillRect(x, GROUND - 44, w, 44);
  // awning stripes
  for (let i = 0; i < 8; i++) {
    g.fillStyle = closed ? (i % 2 ? "#2a2530" : "#1f1b25") : i % 2 ? s.color : "#f3ead8";
    const sw = (w + 20) / 8;
    g.beginPath();
    g.moveTo(x - 10 + i * sw, top);
    g.lineTo(x - 10 + (i + 1) * sw, top);
    g.lineTo(x - 10 + (i + 1) * sw, top + 26);
    g.quadraticCurveTo(x - 10 + (i + 0.5) * sw, top + 40, x - 10 + i * sw, top + 26);
    g.fill();
  }
  // shutter when closed
  if (closed) {
    g.fillStyle = "#2a2530";
    g.fillRect(x + 8, top + 30, w - 16, h - 88);
    g.fillStyle = "#3a3442";
    for (let y = top + 34; y < GROUND - 60; y += 9) g.fillRect(x + 8, y, w - 16, 2);
    g.fillStyle = "#ef6b6b";
    g.font = "bold 14px ui-sans-serif, system-ui";
    g.textAlign = "center";
    g.fillText("CLOSED: OUT OF FUNDS", s.x, top + 80);
  }
  // nameplate
  g.textAlign = "center";
  g.font = "bold 14px ui-sans-serif, system-ui";
  const name = stallName(key);
  const tw = g.measureText(name).width + 18;
  g.fillStyle = "#0f0d14ee";
  g.fillRect(s.x - tw / 2, top - 30, tw, 22);
  g.strokeStyle = closed ? "#3a3442" : s.color;
  g.strokeRect(s.x - tw / 2 + 0.5, top - 29.5, tw - 1, 21);
  g.fillStyle = closed ? "#7a7280" : "#f3ead8";
  g.fillText(name, s.x, top - 14);
  // books under counter
  if (a) {
    g.font = "12px ui-monospace, monospace";
    g.fillStyle = a.books.profit >= 0 ? "#6fd39a" : "#ef6b6b";
    g.fillText(`P&L ${fmtUsd(a.books.profit)}`, s.x, GROUND - 26);
    g.fillStyle = "#a59c8a";
    g.fillText(a.balance != null ? `${a.balance.toFixed(1)} ℏ` : "…", s.x, GROUND - 10);
    // runway meter
    g.fillStyle = "#0f0d14";
    g.fillRect(s.x - 40, top - 4, 80, 5);
    g.fillStyle = runway > 0.3 ? "#6fd39a" : "#ef6b6b";
    g.fillRect(s.x - 40, top - 4, 80 * runway, 5);
  }
}

function bubble(key, s, now) {
  const b = bubbles[key];
  if (!b || now > b.until) return;
  g.font = "13px ui-sans-serif, system-ui";
  const lines = wrap(b.text, 230);
  const w = Math.max(...lines.map((l) => g.measureText(l).width)) + 20, h = lines.length * 17 + 12;
  const x = Math.min(W - w - 6, Math.max(6, s.x - w / 2)), y = GROUND - (s.big ? 190 : 160) - 44 - h;
  g.globalAlpha = Math.min(1, (b.until - now) / 400);
  g.fillStyle = "#f3ead8";
  g.beginPath();
  g.roundRect(x, y, w, h, 8);
  g.fill();
  g.beginPath();
  g.moveTo(s.x - 6, y + h);
  g.lineTo(s.x + 6, y + h);
  g.lineTo(s.x, y + h + 8);
  g.fill();
  g.fillStyle = "#1a1208";
  g.textAlign = "left";
  lines.forEach((l, i) => g.fillText(l, x + 10, y + 20 + i * 17));
  g.globalAlpha = 1;
}

function wrap(text, max) {
  const out = [];
  let line = "";
  for (const w of text.split(" ")) {
    const test = line ? line + " " + w : w;
    if (g.measureText(test).width > max && line) (out.push(line), (line = w));
    else line = test;
  }
  out.push(line);
  return out.slice(0, 4);
}

function coin(c) {
  if (c.x == null) return;
  g.fillStyle = "#f0b84a";
  g.beginPath();
  g.arc(c.x, c.y, 9, 0, Math.PI * 2);
  g.fill();
  g.fillStyle = "#1a1208";
  g.font = "bold 11px ui-sans-serif";
  g.textAlign = "center";
  g.fillText("ℏ", c.x, c.y + 4);
  g.fillStyle = "#f3ead8";
  g.font = "11px ui-monospace, monospace";
  g.fillText(`${c.hbar}`, c.x, c.y - 14);
}

function drawPlayer() {
  const { x, y } = player;
  const leg = Math.sin(player.step) * 4;
  g.fillStyle = "rgba(0,0,0,.35)";
  g.beginPath();
  g.ellipse(x, y + 2, 14, 4, 0, 0, Math.PI * 2);
  g.fill();
  g.fillStyle = "#2b2b3a";
  g.fillRect(x - 8, y - 14, 6, 14 + leg * 0.3);
  g.fillRect(x + 2, y - 14, 6, 14 - leg * 0.3);
  g.fillStyle = "#6fd39a";
  g.fillRect(x - 11, y - 40, 22, 28);
  g.fillStyle = "#e9c9a6";
  g.fillRect(x - 9, y - 58, 18, 18);
  g.fillStyle = "#1a1208";
  g.fillRect(x + player.face * 3 - 1, y - 52, 3, 3);
  g.fillStyle = "#f3ead8";
  g.font = "11px ui-sans-serif";
  g.textAlign = "center";
  g.fillText(account ? account.slice(0, 6) + "…" : "you", x, y - 64);
}

function hexA(hex, a) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
}

refresh().catch(() => {});
setInterval(() => refresh().catch(() => {}), 15000);
listen();
requestAnimationFrame(frame);
