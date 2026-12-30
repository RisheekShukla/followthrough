import { cookies } from "next/headers";
import Link from "next/link";
import type { ReactNode } from "react";

import { NavLink } from "@/components/NavLink";
import { ThemeSwitch } from "@/components/ThemeSwitch";
import { Logo } from "@/components/marketing/art";
import { apiGet, type Me } from "@/lib/api";
import { THEME_COOKIE, type Theme } from "@/lib/theme";

export const dynamic = "force-dynamic";
export const metadata = { robots: { index: false, follow: false } };

export default async function AppLayout({ children }: { children: ReactNode }) {
  const me = await apiGet<Me>("/v1/me");
  const theme: Theme = (await cookies()).get(THEME_COOKIE)?.value === "dark" ? "dark" : "light";
  return (
    <div id="app-root" data-theme={theme} className="min-h-screen bg-paper text-ink">
      <header className="sticky top-0 z-40 border-b border-line bg-surface/90 backdrop-blur">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <Link href="/dashboard" aria-label="Followthrough overview">
            <Logo />
          </Link>
          <nav aria-label="Main" className="flex gap-1 text-sm">
            <NavLink href="/dashboard">Overview</NavLink>
            <NavLink href="/dashboard/messages">Messages</NavLink>
            <NavLink href="/dashboard/settings">Settings</NavLink>
          </nav>
          <div className="ml-auto flex items-center gap-2 text-sm text-muted">
            <span className="max-w-[14rem] truncate">{me.email}</span>
            <ThemeSwitch initial={theme} />
            <form action="/auth/logout" method="post">
              <button type="submit" className="rounded px-2 py-1 hover:bg-paper hover:text-ink">
                Sign out
              </button>
            </form>
          </div>
        </div>
      </header>
      {!me.gmail_connected && (
        <p role="status" className="border-b border-warn-line bg-warn-soft px-4 py-2 text-center text-sm text-warn">
          Gmail is not connected for this account, so your Sent folder copies are not being
          cleaned. Connect it from the extension&apos;s popup.
        </p>
      )}
      <main className="mx-auto max-w-5xl px-4 py-6">{children}</main>
    </div>
  );
}
