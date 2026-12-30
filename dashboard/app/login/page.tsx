import Link from "next/link";

import { Logo } from "@/components/marketing/art";
import { API_PUBLIC } from "@/lib/api";

export const dynamic = "force-dynamic";
export const metadata = { title: "Sign in", robots: { index: false, follow: false } };

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ failed?: string; expired?: string }>;
}) {
  const { failed, expired } = await searchParams;
  return (
    <div className="mk relative isolate grid min-h-screen place-items-center overflow-hidden px-5 py-10">
      <div className="mk-aurora" aria-hidden>
        <i />
        <i />
        <i />
      </div>
      <div className="mk-grid" aria-hidden />
      <main className="mk-card mk-fade w-full max-w-sm p-8 text-center shadow-2xl shadow-black/10">
        <Link href="/" aria-label="Followthrough home" className="inline-block">
          <Logo />
        </Link>
        <h1 className="mt-6 text-3xl font-extrabold tracking-tight">Welcome back</h1>
        <p className="mt-2 text-mk-muted">Use the same Google account as in the Gmail extension.</p>
        {failed && (
          <p
            role="alert"
            className="mt-5 rounded-xl border border-mk-bad px-3 py-2 text-sm font-bold text-mk-bad"
          >
            Sign-in did not finish. Please try again.
          </p>
        )}
        {expired && !failed && (
          <p
            role="status"
            className="mt-5 rounded-xl bg-mk-accent px-3 py-2 text-sm font-bold text-mk-on-accent"
          >
            You were signed out. Please sign in again.
          </p>
        )}
        <a href={`${API_PUBLIC}/v1/auth/google/login`} className="mk-btn mt-7 w-full">
          Sign in with Google
        </a>
        <p className="mt-5 text-sm text-mk-muted">
          New here?{" "}
          <Link href="/#beta" className="font-bold text-mk-primary underline">
            Join the beta
          </Link>
        </p>
      </main>
    </div>
  );
}
