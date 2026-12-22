// Each Groq model has its own free quota, so when one is rate limited the next can still answer.
import type { LanguageModelV4 } from "@ai-sdk/provider";
import type { LanguageModelMiddleware } from "ai";

const isRateLimit = (error: any) => (error?.lastError ?? error)?.statusCode === 429;

/** reasoningEffort is only valid for gpt-oss models. */
function optionsFor(model: LanguageModelV4, params: any) {
  if (model.modelId.includes("gpt-oss")) return params;
  const { reasoningEffort: _, ...groq } = params.providerOptions?.groq ?? {};
  return { ...params, providerOptions: { ...params.providerOptions, groq } };
}

export function fallbackOnRateLimit(others: LanguageModelV4[]): LanguageModelMiddleware {
  return {
    specificationVersion: "v4",
    wrapStream: async ({ doStream, params }) => {
      try {
        return await doStream();
      } catch (error) {
        let last = error;
        for (const model of others) {
          if (!isRateLimit(last)) break;
          console.warn(`rate limited, trying ${model.modelId}`);
          try {
            return await model.doStream(optionsFor(model, params));
          } catch (next) {
            last = next;
          }
        }
        throw last;
      }
    },
  };
}
