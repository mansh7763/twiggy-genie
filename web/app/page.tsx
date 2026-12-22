import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { logout } from "./actions";
import Chat from "../components/Chat";
import { COOKIE } from "../lib/backend";

export default async function Home() {
  if (!(await cookies()).get(COOKIE)) redirect("/login");
  return (
    <main>
      <header>
        <h1>Twiggy Genie</h1>
        <nav><a href="/profile">Profile</a><form action={logout}><button>Sign out</button></form></nav>
      </header>
      <Chat />
    </main>
  );
}
