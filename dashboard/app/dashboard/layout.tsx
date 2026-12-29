import Link from "next/link";
import type { ReactNode } from "react";

import { NavLink } from "@/components/NavLink";
import { apiGet, type Me } from "@/lib/api";

export const dynamic = "force-dynamic";
export const metadata = { robots: { index: false, follow: false } };

export default async function AppLayout({ children }: { children: ReactNode }) {
  const me = await apiGet<Me>("/v1/me");
  return (
    <>
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <Link href="/dashboard" className="font-semibold">
            Followthrough
          </Link>
          <nav aria-label="Main" className="flex gap-1 text-sm">
            <NavLink href="/dashboard">Overview</NavLink>
            <NavLink href="/dashboard/messages">Messages</NavLink>
            <NavLink href="/dashboard/settings">Settings</NavLink>
          </nav>
          <div className="ml-auto flex items-center gap-3 text-sm text-muted">
            <span className="max-w-[14rem] truncate">{me.email}</span>
            <form action="/auth/logout" method="post">
              <button type="submit" className="rounded px-2 py-1 hover:bg-paper hover:text-ink">
                Sign out
              </button>
            </form>
          </div>
        </div>
      </header>
      {!me.gmail_connected && (
        <p role="status" className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-center text-sm text-amber-900">
          Gmail is not connected for this account, so your Sent folder copies are not being
          cleaned. Connect it from the extension&apos;s popup.
        </p>
      )}
      <main className="mx-auto max-w-5xl px-4 py-6">{children}</main>
    </>
  );
}
