"use client";

import { useState, type FormEvent } from "react";
import { signIn, signOut, signUp, useSession } from "@/lib/auth-client";

export default function Home() {
  const { data: session, isPending } = useSession();
  const [mode, setMode] = useState<"sign-in" | "sign-up">("sign-in");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    const form = new FormData(e.currentTarget);
    const email = String(form.get("email"));
    const password = String(form.get("password"));
    const { error } =
      mode === "sign-up"
        ? await signUp.email({ email, password, name: String(form.get("name") || email) })
        : await signIn.email({ email, password });
    if (error) setError(error.message ?? "Something went wrong");
    setBusy(false);
  }

  if (isPending) return <p>Loading…</p>;

  if (session) {
    return (
      <main>
        <h1>Signed in</h1>
        <p>
          {session.user.name} ({session.user.email})
        </p>
        <button onClick={() => signOut()}>Sign out</button>
      </main>
    );
  }

  return (
    <main>
      <h1>{mode === "sign-in" ? "Sign in" : "Create account"}</h1>
      <form onSubmit={onSubmit} style={{ display: "grid", gap: 8 }}>
        {mode === "sign-up" && <input name="name" placeholder="Name" />}
        <input name="email" type="email" placeholder="Email" required />
        <input name="password" type="password" placeholder="Password (8+ characters)" minLength={8} required />
        <button type="submit" disabled={busy}>
          {mode === "sign-in" ? "Sign in" : "Sign up"}
        </button>
      </form>
      {error && <p style={{ color: "crimson" }}>{error}</p>}
      <p>
        <button type="button" onClick={() => setMode(mode === "sign-in" ? "sign-up" : "sign-in")}>
          {mode === "sign-in" ? "Need an account? Sign up" : "Have an account? Sign in"}
        </button>
      </p>
    </main>
  );
}
