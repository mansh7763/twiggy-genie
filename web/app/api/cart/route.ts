import { api, BACKEND, tokenFrom } from "../../../lib/backend";

export async function GET(request: Request) {
  const token = tokenFrom(request);
  if (!token) return Response.json({ error: "Sign in first." }, { status: 401 });
  try {
    const { status, body } = await api("/api/cart", token);
    return Response.json(body, { status });
  } catch (error) {
    console.error("backend unreachable", BACKEND, error);
    return Response.json({ error: "The ordering service is not reachable.", backend: BACKEND }, { status: 502 });
  }
}
