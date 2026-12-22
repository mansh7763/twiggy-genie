import { login } from "../actions";

export default async function Login({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  return (
    <main className="form">
      <h1>Sign in to Twiggy</h1>
      {error && <p className="error">{error}</p>}
      <form action={login}>
        <label>Email<input name="email" type="email" required /></label>
        <label>Password<input name="password" type="password" required /></label>
        <button>Sign in</button>
      </form>
      <a href="/signup">Create an account</a>
    </main>
  );
}
