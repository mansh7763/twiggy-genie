// Drives the real agent and the real MCP server with a scripted model. Needs the backend running.
import type { UIMessage } from "ai";
import { MockLanguageModelV4, simulateReadableStream } from "ai/test";
import { describe, expect, it } from "vitest";
import { finalMessage, runAgent } from "../lib/agent";
import { api, BACKEND } from "../lib/backend";

const up = await fetch(`${BACKEND}/healthz`).then((r) => r.ok).catch(() => false);
const usage = { inputTokens: { total: 1, noCache: 1, cacheRead: 0, cacheWrite: 0 }, outputTokens: { total: 1, text: 1, reasoning: 0 } };

function scripted(...turns: ([string, object] | string)[]) {
  return new MockLanguageModelV4({
    doStream: turns.map((turn, i) => ({
      stream: simulateReadableStream({
        chunks: (typeof turn === "string"
          ? [{ type: "text-start", id: "t" }, { type: "text-delta", id: "t", delta: turn }, { type: "text-end", id: "t" },
             { type: "finish", finishReason: { unified: "stop" }, usage }]
          : [{ type: "tool-call", toolCallId: `c${i}`, toolName: turn[0], input: JSON.stringify(turn[1]) },
             { type: "finish", finishReason: { unified: "tool-calls" }, usage }]) as any,
      }),
    })) as any,
  });
}

// Each turn's assistant message is built from the same stream the browser receives.
async function turn(token: string, history: UIMessage[], ...script: ([string, object] | string)[]) {
  const message = await finalMessage(await runAgent(scripted(...script), token, history));
  history.push({ ...message, id: `a${history.length}` });
  return message.parts.filter((p: any) => p.type === "dynamic-tool").map((p: any) => ({ name: p.toolName, output: p.output }));
}

const user = (text: string): UIMessage => ({ id: `${text}-${Math.random()}`, role: "user", parts: [{ type: "text", text }] });

async function setup() {
  const token = (await api("/api/eval/token", null, {
    method: "POST", body: JSON.stringify({ diet: "veg", allergens: [], city: "Bengaluru", budget: 5000 }),
  })).body.token as string;
  const found = await api("/api/restaurants?limit=1", token);
  return { token, dish: found.body.data.restaurants[0].matching_dishes[0].dish_id as string };
}

if (!up) console.warn(`\nSKIPPING agent tests: no backend at ${BACKEND}. Start it to run them.\n`);

describe.skipIf(!up)("agent over MCP", () => {
  it("cannot order in the preview turn, and can after a yes even if the model previews again", async () => {
    const { token, dish } = await setup();
    const history = [user("order it")];
    const one = await turn(token, history,
      ["add_to_cart", { dish_id: dish }], ["preview_order", {}], ["place_order", { confirmation_id: "x" }], "Reply yes.");
    expect(one.map((o) => o.name)).toEqual(["add_to_cart", "preview_order", "place_order"]);
    expect(one[2].output.error.code).toBe("NEEDS_USER_CONFIRMATION");

    const cid = one[1].output.data.confirmation_id;
    history.push(user("yes"));
    const two = await turn(token, history, ["preview_order", {}], ["place_order", { confirmation_id: cid }], "Placed.");
    expect(two[0].output.error.code).toBe("NEEDS_USER_CONFIRMATION");
    expect(two[1].output.data.status).toBe("PLACED");
  }, 60_000);

  it("asks twice for a large order", async () => {
    const { token, dish } = await setup();
    const history = [user("order thirty")];
    const one = await turn(token, history, ["add_to_cart", { dish_id: dish, quantity: 30 }], ["preview_order", {}], "Reply yes.");
    const cid = one[1].output.data.confirmation_id;
    expect(one[1].output.data.requires_extra_confirmation).toBe(true);

    history.push(user("yes"));
    const two = await turn(token, history,
      ["place_order", { confirmation_id: cid }], ["acknowledge_high_value", { confirmation_id: cid }], "Are you sure?");
    expect(two[0].output.error.code).toBe("HIGH_VALUE_CONFIRM_REQUIRED");
    expect(two[1].output.error.code).toBe("NEEDS_USER_CONFIRMATION");

    history.push(user("yes"));
    const three = await turn(token, history,
      ["preview_order", {}], ["acknowledge_high_value", { confirmation_id: cid }],
      ["place_order", { confirmation_id: cid }], "Placed.");
    expect(three[2].output.data.status).toBe("PLACED");
  }, 60_000);
});
