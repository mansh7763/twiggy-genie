import { signup } from "../actions";
import { ProfileFields } from "../../components/ProfileFields";

export default async function Signup({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  return (
    <main className="form">
      <h1>Create your Twiggy account</h1>
      {error && <p className="error">{error}</p>}
      <form action={signup}>
        <label>Email<input name="email" type="email" required /></label>
        <label>Password (8 or more characters)<input name="password" type="password" minLength={8} required /></label>
        <ProfileFields />
        <button>Sign up</button>
      </form>
      <a href="/login">I already have an account</a>
    </main>
  );
}
