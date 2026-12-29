import { API_PUBLIC } from "@/lib/api";

export const dynamic = "force-dynamic";
export const metadata = { robots: { index: false, follow: false } };

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ failed?: string; expired?: string }>;
}) {
  const { failed, expired } = await searchParams;
  return (
    <main className="mx-auto mt-[18vh] max-w-sm px-6">
      <h1 className="text-xl font-semibold">Followthrough</h1>
      <p className="mt-2 text-sm text-muted">
        See what happened to the emails you tracked. Sign in with the same Google account you use
        in the Gmail extension.
      </p>
      {failed && (
        <p role="alert" className="mt-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          Sign-in did not finish. Please try again.
        </p>
      )}
      {expired && !failed && (
        <p role="status" className="mt-4 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-900">
          You were signed out. Please sign in again.
        </p>
      )}
      <a
        href={`${API_PUBLIC}/v1/auth/google/login`}
        className="mt-6 inline-block rounded-md bg-accent px-4 py-2 text-sm font-medium text-white hover:brightness-110"
      >
        Sign in with Google
      </a>
    </main>
  );
}
