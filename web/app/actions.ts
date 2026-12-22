"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { api, COOKIE } from "../lib/backend";

function profile(form: FormData) {
  const text = (key: string) => String(form.get(key) ?? "").trim();
  return {
    diet: text("diet"),
    city: text("city"),
    address: text("address"),
    allergens: text("allergens").split(",").map((a) => a.trim()).filter(Boolean),
    budget: Number(text("budget") || 500),
  };
}

const problem = (body: any) => encodeURIComponent(body.error?.message ?? "Check the form and try again.");

async function signIn(token: string) {
  (await cookies()).set(COOKIE, token, {
    httpOnly: true, sameSite: "lax", secure: process.env.NODE_ENV === "production", path: "/", maxAge: 7 * 86400,
  });
  redirect("/");
}

export async function signup(form: FormData) {
  const { body } = await api("/api/auth/signup", null, {
    method: "POST",
    body: JSON.stringify({ email: form.get("email"), password: form.get("password"), ...profile(form) }),
  });
  if (!body.token) redirect(`/signup?error=${problem(body)}`);
  await signIn(body.token);
}

export async function login(form: FormData) {
  const { body } = await api("/api/auth/login", null, {
    method: "POST",
    body: JSON.stringify({ email: form.get("email"), password: form.get("password") }),
  });
  if (!body.token) redirect(`/login?error=${problem(body)}`);
  await signIn(body.token);
}

export async function saveProfile(form: FormData) {
  const token = (await cookies()).get(COOKIE)?.value;
  if (!token) redirect("/login");
  const { body } = await api("/api/me", token, { method: "PUT", body: JSON.stringify(profile(form)) });
  redirect(body.ok ? "/" : `/profile?error=${problem(body)}`);
}

export async function logout() {
  (await cookies()).delete(COOKIE);
  redirect("/login");
}
