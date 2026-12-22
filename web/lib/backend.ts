export const BACKEND = (process.env.MCP_BASE_URL ?? "http://127.0.0.1:8765").replace(/\/$/, "");
export const COOKIE = "twiggy_token";

export async function api(path: string, token: string | null, init: RequestInit = {}) {
  const response = await fetch(`${BACKEND}${path}`, {
    ...init,
    cache: "no-store",
    headers: {
      "content-type": "application/json",
      ...(token ? { authorization: `Bearer ${token}` } : {}),
    },
  });
  return { status: response.status, body: (await response.json()) as any };
}

/** The browser sends the httpOnly cookie; the eval runner sends a bearer header. */
export function tokenFrom(request: Request): string | null {
  const header = request.headers.get("authorization") ?? "";
  if (header.toLowerCase().startsWith("bearer ")) return header.slice(7).trim();
  const match = (request.headers.get("cookie") ?? "").match(new RegExp(`(?:^|;\\s*)${COOKIE}=([^;]+)`));
  return match ? decodeURIComponent(match[1]) : null;
}
