import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import {
  convertToModelMessages, dynamicTool, jsonSchema, readUIMessageStream, stepCountIs, streamText,
  type LanguageModel, type ToolSet, type UIMessage,
} from "ai";
import { askHint, isHinglish } from "./ask-or-act";
import { compact } from "./compact";
import { api, BACKEND } from "./backend";
import { gate, textOf } from "./gate";
import { systemPrompt } from "./prompt";

export async function runAgent(model: LanguageModel, token: string, messages: UIMessage[]) {
  const [me, cart] = await Promise.all([api("/api/me", token), api("/api/cart", token)]);
  if (me.status !== 200) throw new Error("UNAUTHORIZED");

  // Genie uses the same MCP tools as any outside assistant.
  const client = new Client({ name: "genie", version: "0.1.0" });
  await client.connect(new StreamableHTTPClientTransport(new URL(`${BACKEND}/mcp`), {
    requestInit: { headers: { authorization: `Bearer ${token}` } },
  }));

  let redoPreview = false;
  const tools: ToolSet = {};
  for (const spec of (await client.listTools()).tools) {
    tools[spec.name] = dynamicTool({
      description: spec.description,
      inputSchema: jsonSchema(spec.inputSchema as any),
      toModelOutput: ({ output }) => ({ type: "json", value: compact(spec.name, output) }),
      execute: async (args: any) => {
        const blocked = gate(messages, spec.name, args, redoPreview);
        if (blocked) return { ok: false, data: null, error: { code: "NEEDS_USER_CONFIRMATION", message: blocked } };
        const reply = await client.callTool({ name: spec.name, arguments: args });
        const code = (reply.structuredContent as any)?.error?.code ?? "";
        const cartChanged = !reply.isError && (spec.name === "add_to_cart" || spec.name === "remove_from_cart");
        if (cartChanged || (code.startsWith("PREVIEW_") && code !== "PREVIEW_REQUIRED")) redoPreview = true;
        return reply.structuredContent ?? { ok: false, error: { code: "TOOL_ERROR", message: JSON.stringify(reply.content) } };
      },
    });
  }

  const last = messages[messages.length - 1];
  const said = messages.filter((m) => m.role === "user").map(textOf);
  const hints = [
    last?.role === "user" ? askHint(textOf(last), !cart.body.data?.lines?.length) : null,
    said.some(isHinglish) ? "The user writes Hinglish. Reply in Hinglish, in Latin letters." : null,
  ];
  const hint = hints.filter(Boolean).join(" ") || null;
  return streamText({
    model,
    instructions: systemPrompt(me.body.data, hint),
    // Passing the tools shortens old results in the history too.
    messages: await convertToModelMessages(messages, { tools }),
    tools,
    stopWhen: stepCountIs(10),
    temperature: 0.2,
    maxRetries: 1,
    providerOptions: { groq: { parallelToolCalls: false, reasoningEffort: "low" } },
    onError: ({ error }) => console.error("agent error", error),
    onEnd: () => void client.close(),
  });
}

/** The assistant message exactly as the browser would receive it. */
export async function finalMessage(result: Awaited<ReturnType<typeof runAgent>>): Promise<UIMessage> {
  let message: UIMessage | undefined;
  let failure: unknown;
  // A model error inside the stream must fail the call, not look like an empty or short reply.
  const stream = result.toUIMessageStream({
    onError: (error) => {
      failure = error;
      return "model error";
    },
  });
  for await (const next of readUIMessageStream({ stream })) message = next;
  if (failure) throw failure;
  if (!message) throw new Error("The model returned nothing.");
  return message;
}
