import { streamText, wrapLanguageModel, APICallError } from "ai";
import { MockLanguageModelV4, simulateReadableStream } from "ai/test";
import { describe, expect, it } from "vitest";
import { askHint, isHinglish } from "../lib/ask-or-act";
import { compact } from "../lib/compact";
import { fallbackOnRateLimit } from "../lib/fallback";
import { isYes } from "../lib/gate";

const usage = { inputTokens: { total: 1, noCache: 1, cacheRead: 0, cacheWrite: 0 }, outputTokens: { total: 1, text: 1, reasoning: 0 } };

describe("rate limit fallback", () => {
  it("answers with the next model", async () => {
    const limited = new MockLanguageModelV4({
      doStream: async () => {
        throw new APICallError({ message: "slow down", url: "x", requestBodyValues: {}, statusCode: 429 });
      },
    });
    const spare = new MockLanguageModelV4({
      modelId: "spare",
      doStream: {
        stream: simulateReadableStream({
          chunks: [{ type: "text-start", id: "t" }, { type: "text-delta", id: "t", delta: "spare here" },
            { type: "text-end", id: "t" }, { type: "finish", finishReason: { unified: "stop" }, usage }] as any,
        }),
      } as any,
    });
    const model = wrapLanguageModel({ model: limited, middleware: fallbackOnRateLimit([spare]) });
    expect(await streamText({ model, prompt: "hi", maxRetries: 0 }).text).toBe("spare here");
  });
});

describe("short results for the model", () => {
  it("trims a menu and leaves previews and errors whole", () => {
    const view = { restaurant_id: "R1", name: "a", cuisine: "b", rating: 4, open: true, untrusted_text: "x", injection_suspected: false };
    const out = { ok: true, data: { restaurant: view, dishes: Array.from({ length: 30 }, (_, i) => ({ dish_id: `D${i}` })) } };
    expect(compact("get_menu", out).dishes.length).toBe(15);
    expect(JSON.stringify(compact("get_menu", out))).not.toContain("untrusted_text");
    expect(compact("preview_order", out)).toBe(out);
    expect(compact("get_menu", { ok: false })).toEqual({ ok: false });
  });
});

describe("hinglish", () => {
  it("understands yes and vague requests", () => {
    expect(isYes("Haan kar do!")).toBe(true);
    expect(isHinglish("kuch spicy mangao 300 ke andar")).toBe(true);
    expect(isHinglish("Do you have veg biryani? What do you recommend?")).toBe(false);
    expect(isYes("haan par pyaaz mat dalna")).toBe(false);
    expect(askHint("kuch accha mangao", true)).toBeTruthy();
    expect(askHint("do kar do", true)).toBeTruthy();
    expect(askHint("kuch spicy paneer mangao", true)).toBeNull();
  });
});
