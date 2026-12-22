// gpt-oss on Groq sometimes leaks formatting into a tool name and the whole call is rejected.
// Nothing has been shown or executed at that point, so it is safe to ask again.
import type { LanguageModelMiddleware } from "ai";

const GLITCH = /tool call validation failed|tool_use_failed|failed to parse tool call/i;

const isGlitch = (error: unknown) =>
  GLITCH.test(String((error as any)?.message ?? (error as any)?.error?.message ?? JSON.stringify(error)));

export const retryGlitches: LanguageModelMiddleware = {
  specificationVersion: "v4",
  wrapStream: async ({ doStream }) => {
    for (let attempt = 1; ; attempt++) {
      try {
        const result = await doStream();
        const reader = result.stream.getReader();
        const head: any[] = [];
        let failed = false;
        // Hold chunks only until the model commits to text or a tool call, so streaming stays live.
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          head.push(value);
          if (value.type === "error" && isGlitch(value.error) && attempt < 3) failed = true;
          if (failed || ["text-delta", "tool-input-start", "tool-call", "error"].includes(value.type)) break;
        }
        if (failed) {
          await reader.cancel();
          continue;
        }
        const stream = new ReadableStream({
          start: (controller) => head.forEach((chunk) => controller.enqueue(chunk)),
          async pull(controller) {
            const { done, value } = await reader.read();
            if (done) controller.close();
            else controller.enqueue(value);
          },
          cancel: (reason) => reader.cancel(reason),
        });
        return { ...result, stream };
      } catch (error) {
        if (attempt >= 3 || !isGlitch(error)) throw error;
      }
    }
  },
};
