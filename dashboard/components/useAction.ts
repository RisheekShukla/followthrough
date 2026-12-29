"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

/** Runs a change, then reloads the page data. Reports "busy" and any error to the caller. */
export function useAction() {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<void>) {
    setWorking(true);
    setError(null);
    try {
      await action();
      startTransition(() => router.refresh());
    } catch {
      setError("That did not save. Please try again.");
    } finally {
      setWorking(false);
    }
  }
  return { run, busy: working || pending, error };
}
