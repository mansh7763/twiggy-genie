import { streamText, wrapLanguageModel } from "ai";
import { MockLanguageModelV4, simulateReadableStream } from "ai/test";
import { describe, expect, it } from "vitest";
import { retryGlitches } from "../lib/retry";

const usage = { inputTokens: { total: 1, noCache: 1, cacheRead: 0, cacheWrite: 0 }, outputTokens: { total: 1, text: 1, reasoning: 0 } };
const good = [
  { type: "text-start", id: "t" }, { type: "text-delta", id: "t", delta: "fine" }, { type: "text-end", id: "t" },
  { type: "finish", finishReason: { unified: "stop" }, usage },
];
const bad = [{ type: "error", error: { message: "Tool call validation failed: not in request.tools" } }];
const streams = (...chunks: any[][]) =>
  new MockLanguageModelV4({ doStream: chunks.map((c) => ({ stream: simulateReadableStream({ chunks: c as any }) })) as any });

describe("retry on a garbled tool call", () => {
  it("asks again and returns the good answer", async () => {
    const model = streams(bad, good);
    const result = streamText({ model: wrapLanguageModel({ model, middleware: retryGlitches }), prompt: "hi" });
    expect(await result.text).toBe("fine");
    expect(model.doStreamCalls.length).toBe(2);
  });
});
