import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { saveProfile } from "../actions";
import { ProfileFields } from "../../components/ProfileFields";
import { api, COOKIE } from "../../lib/backend";

export default async function Profile({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const token = (await cookies()).get(COOKIE)?.value;
  if (!token) redirect("/login");
  const { status, body } = await api("/api/me", token);
  if (status !== 200) redirect("/login");
  const { error } = await searchParams;
  return (
    <main className="form">
      <h1>Your profile</h1>
      {error && <p className="error">{error}</p>}
      <form action={saveProfile}>
        <ProfileFields values={body.data} />
        <button>Save</button>
      </form>
      <a href="/">Back to chat</a>
    </main>
  );
}
