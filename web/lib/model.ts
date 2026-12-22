import { createGroq } from "@ai-sdk/groq";
import { wrapLanguageModel } from "ai";
import { fallbackOnRateLimit } from "./fallback";
import { retryGlitches } from "./retry";

export function genieModel() {
  const groq = createGroq();
  const primary = process.env.GROQ_MODEL || "openai/gpt-oss-120b";
  const others = (process.env.GROQ_FALLBACK_MODELS ?? "openai/gpt-oss-20b,qwen/qwen3.8-27b")
    .split(",").map((id) => id.trim()).filter((id) => id && id !== primary);
  return wrapLanguageModel({
    model: groq(primary),
    // Outermost first: a garbled reply is retried, and each attempt may fall back on a rate limit.
    middleware: [retryGlitches, fallbackOnRateLimit(others.map((id) => groq(id)))],
  });
}
