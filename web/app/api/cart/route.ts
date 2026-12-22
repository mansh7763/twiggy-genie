import { api, tokenFrom } from "../../../lib/backend";

export async function GET(request: Request) {
  const token = tokenFrom(request);
  if (!token) return Response.json({ error: "Sign in first." }, { status: 401 });
  const { status, body } = await api("/api/cart", token);
  return Response.json(body, { status });
}
