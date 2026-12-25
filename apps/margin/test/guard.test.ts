import { test } from "node:test";
import assert from "node:assert/strict";

process.env.MAX_TRADE_HBAR = "25";
process.env.MIN_RESERVE_HBAR = "50";
process.env.HUMAN_APPROVAL_ABOVE_HBAR = "15";
const { guard } = await import("../src/agents/coordinator.js");

const base = { reasoning: "x", pricingChange: null };

test("caps oversized trades", () => {
  const g = guard({ ...base, action: "swap_usdc_to_hbar", sizeHbar: 100 }, 500);
  assert.equal(g.sizeHbar, 25);
});

test("blocks trades that breach the operating reserve", () => {
  const g = guard({ ...base, action: "swap_hbar_to_usdc", sizeHbar: 10 }, 55);
  assert.equal(g.action, "none");
});

test("asks a human above the approval threshold", () => {
  const g = guard({ ...base, action: "swap_hbar_to_usdc", sizeHbar: 20 }, 500);
  assert.equal(g.needsApproval, true);
});

test("passes small trades through", () => {
  const g = guard({ ...base, action: "swap_hbar_to_usdc", sizeHbar: 5 }, 500);
  assert.equal(g.action, "swap_hbar_to_usdc");
  assert.equal(g.needsApproval, undefined);
});
