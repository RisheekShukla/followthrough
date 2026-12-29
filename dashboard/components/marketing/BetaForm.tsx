"use client";

import { type FormEvent, useState } from "react";

type Status = "idle" | "sending" | "done" | "error";

const field =
  "w-full rounded-xl border border-mk-line bg-mk-bg px-4 py-3 text-mk-ink placeholder:text-mk-muted";

export function BetaForm() {
  const [status, setStatus] = useState<Status>("idle");
  const [problem, setProblem] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setStatus("sending");
    setProblem("");
    try {
      const response = await fetch("/api/v1/beta-signups", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: String(data.get("email") ?? "").trim(),
          company: String(data.get("company") ?? ""),
          role: String(data.get("role") ?? ""),
          website: String(data.get("website") ?? ""),
        }),
      });
      if (response.ok) return setStatus("done");
      setProblem(
        response.status === 422
          ? "That email address does not look right."
          : response.status === 429
            ? "Too many tries. Please wait a few minutes."
            : "Something went wrong. Please try again.",
      );
    } catch {
      setProblem("Could not reach us. Check your connection and try again.");
    }
    setStatus("error");
  }

  if (status === "done") {
    return (
      <div role="status" className="mk-card p-8 text-center">
        <div className="text-4xl" aria-hidden>
          🎉
        </div>
        <p className="mt-3 text-xl font-extrabold">You&apos;re on the list.</p>
        <p className="mt-1 text-mk-muted">
          We&apos;ll email you when your spot opens.
        </p>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="mk-card grid gap-3 p-6 text-left sm:p-8">
      <label className="grid gap-1 text-sm font-bold">
        Work email
        <input
          className={field}
          name="email"
          type="email"
          required
          maxLength={254}
          autoComplete="email"
          placeholder="you@company.com"
        />
      </label>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="grid gap-1 text-sm font-bold">
          Company
          <input
            className={field}
            name="company"
            maxLength={120}
            autoComplete="organization"
            placeholder="Acme"
          />
        </label>
        <label className="grid gap-1 text-sm font-bold">
          Role
          <input
            className={field}
            name="role"
            maxLength={80}
            autoComplete="organization-title"
            placeholder="Account executive"
          />
        </label>
      </div>
      {/* Not for people: hidden from sight and from screen readers. Bots fill it in. */}
      <div
        aria-hidden
        className="absolute -left-[9999px] h-0 w-0 overflow-hidden"
      >
        <label>
          Website
          <input name="website" tabIndex={-1} autoComplete="off" />
        </label>
      </div>
      {problem && (
        <p role="alert" className="text-sm font-bold text-mk-bad">
          {problem}
        </p>
      )}
      <button className="mk-btn mt-1" disabled={status === "sending"}>
        {status === "sending" ? "Sending…" : "Join the beta"}
      </button>
      <p className="text-xs text-mk-muted">
        Used only to invite you.{" "}
        <a className="underline" href="/privacy">
          Privacy
        </a>
      </p>
    </form>
  );
}
