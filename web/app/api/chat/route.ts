import { createGroq } from "@ai-sdk/groq";
import { finalMessage, runAgent } from "../../../lib/agent";
import { tokenFrom } from "../../../lib/backend";

export const maxDuration = 60;

export async function POST(request: Request) {
  const token = tokenFrom(request);
  if (!token) return Response.json({ error: "Sign in first." }, { status: 401 });
  if (!process.env.GROQ_API_KEY) return Response.json({ error: "GROQ_API_KEY is not set." }, { status: 500 });
  const { messages } = await request.json();
  const model = createGroq()(process.env.GROQ_MODEL ?? "openai/gpt-oss-120b");

  let result;
  try {
    result = await runAgent(model, token, messages);
  } catch (error) {
    const unauthorized = (error as Error).message === "UNAUTHORIZED";
    console.error(error);
    return Response.json(
      { error: unauthorized ? "Sign in again." : "The ordering service is not reachable." },
      { status: unauthorized ? 401 : 502 },
    );
  }

  // The eval runner asks for plain JSON instead of a stream.
  if (new URL(request.url).searchParams.get("format") !== "json") {
    return result.toUIMessageStreamResponse({ onError: () => "Something went wrong. Please try again." });
  }
  try {
    const message = await finalMessage(result);
    return Response.json({ message: { ...message, id: message.id || crypto.randomUUID() }, usage: await result.totalUsage });
  } catch (error) {
    console.error(error);
    const status = (error as any)?.statusCode === 429 ? 429 : 502;
    return Response.json({ error: "The model call failed." }, { status });
  }
}
