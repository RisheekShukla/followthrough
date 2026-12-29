"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

import { Rejected } from "@/lib/client";

/** Runs a change, then reloads the page data. Reports "busy" and any error to the caller. */
export function useAction() {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /** Resolves to true when the change was saved. */
  async function run(action: () => Promise<void>): Promise<boolean> {
    setWorking(true);
    setError(null);
    try {
      await action();
      startTransition(() => router.refresh());
      return true;
    } catch (problem) {
      setError(problem instanceof Rejected ? problem.message : "That did not save. Please try again.");
      return false;
    } finally {
      setWorking(false);
    }
  }
  return { run, busy: working || pending, error };
}
