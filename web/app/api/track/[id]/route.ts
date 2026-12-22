// Pushes order status to the browser. The browser cannot hold the token, so this route reads it from the cookie.
import { api, tokenFrom } from "../../../../lib/backend";

export const maxDuration = 60;

export async function GET(request: Request, context: { params: Promise<{ id: string }> }) {
  const token = tokenFrom(request);
  if (!token) return Response.json({ error: "Sign in first." }, { status: 401 });
  const { id } = await context.params;
  const path = `/api/orders/${encodeURIComponent(id)}`;
  const first = await api(path, token);
  if (first.status !== 200) return Response.json(first.body, { status: first.status });

  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    async start(controller) {
      let order = first.body.data;
      // End before the platform limit; EventSource reconnects by itself.
      const stopAt = Date.now() + 50_000;
      while (!request.signal.aborted) {
        controller.enqueue(encoder.encode(`data: ${JSON.stringify(order)}\n\n`));
        if (["DELIVERED", "CANCELLED"].includes(order.status) || Date.now() > stopAt) break;
        await new Promise((resolve) => setTimeout(resolve, 5000));
        const next = await api(path, token).catch(() => null);
        if (next?.status === 200) order = next.body.data;
      }
      if (!request.signal.aborted) controller.close();
    },
  });
  return new Response(stream, { headers: { "content-type": "text/event-stream", "cache-control": "no-store" } });
}
