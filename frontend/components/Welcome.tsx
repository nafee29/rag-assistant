"use client";

import { useState } from "react";
import { Logo } from "@/components/Logo";
import { authClient } from "@/lib/auth-client";

const FIELD = "mt-1 w-full rounded-md border border-line bg-white px-3 py-2";

export function Welcome() {
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function enter(request: () => Promise<{ error: { message?: string } | null }>) {
    setBusy(true);
    setProblem(null);
    const { error } = await request().catch(() => ({ error: { message: undefined } }));
    if (!error) return window.location.reload();
    setProblem(error.message ?? "Something went wrong. Please try again.");
    setBusy(false);
  }

  function submit(form: FormData) {
    const email = String(form.get("email"));
    const password = String(form.get("password"));
    void enter(() =>
      creating
        ? authClient.signUp.email({ email, password, name: email.split("@")[0]! })
        : authClient.signIn.email({ email, password }),
    );
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center px-6 py-10">
      <Logo className="mb-4 -ml-2 size-24" />
      <h1 className="text-2xl font-semibold">Ask your documents</h1>
      <p className="mt-2 text-muted">
        Upload PDFs, ask questions, and see the exact passage behind every answer.
      </p>
      <button
        disabled={busy}
        onClick={() => void enter(() => authClient.signIn.anonymous())}
        className="mt-6 rounded-md bg-brand px-5 py-2.5 font-medium text-white hover:bg-brand/90 disabled:opacity-40"
      >
        Try the demo
      </button>
      <p className="mt-2 text-sm text-muted">No account needed. It uses sample documents.</p>

      <form
        className="mt-8 space-y-4 border-t border-line pt-6"
        onSubmit={(e) => {
          e.preventDefault();
          submit(new FormData(e.currentTarget));
        }}
      >
        <h2 className="font-semibold">{creating ? "Create an account" : "Sign in"}</h2>
        <label className="block text-sm">
          Email
          <input name="email" type="email" required autoComplete="email" className={FIELD} />
        </label>
        <label className="block text-sm">
          Password{creating && ", at least 10 characters"}
          <input
            name="password"
            type="password"
            required
            minLength={creating ? 10 : undefined}
            maxLength={128}
            autoComplete={creating ? "new-password" : "current-password"}
            className={FIELD}
          />
        </label>
        {problem && (
          <p role="alert" className="text-sm text-warn">
            {problem}
          </p>
        )}
        <button
          disabled={busy}
          className="w-full rounded-md border border-brand px-5 py-2.5 font-medium text-brand hover:bg-brand-soft disabled:opacity-40"
        >
          {creating ? "Create account" : "Sign in"}
        </button>
      </form>
      <button
        onClick={() => {
          setCreating(!creating);
          setProblem(null);
        }}
        className="mt-4 text-sm text-brand hover:underline"
      >
        {creating ? "I already have an account" : "Create an account"}
      </button>
    </main>
  );
}
