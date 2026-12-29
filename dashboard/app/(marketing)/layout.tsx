import Link from "next/link";
import type { ReactNode } from "react";

import { Fx } from "@/components/marketing/Fx";
import { Logo } from "@/components/marketing/art";

export default function MarketingLayout({ children }: { children: ReactNode }) {
  return (
    <div className="mk relative isolate">
      <Fx />
      <header className="mk-header sticky top-0 z-50">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3">
          <Link href="/" aria-label="Followthrough home">
            <Logo />
          </Link>
          <nav className="flex items-center gap-1 whitespace-nowrap text-sm font-bold sm:gap-4">
            <Link
              href="/pricing"
              className="rounded-lg px-3 py-2 hover:text-mk-primary"
            >
              Pricing
            </Link>
            <Link
              href="/login"
              className="rounded-lg px-3 py-2 hover:text-mk-primary"
            >
              Sign in
            </Link>
            <Link
              href="/#beta"
              className="mk-btn px-4 py-2 text-sm max-sm:hidden"
            >
              Join the beta
            </Link>
          </nav>
        </div>
      </header>
      <main>{children}</main>
      <footer className="mt-24 border-t border-mk-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-8 text-sm text-mk-muted">
          <span>© {new Date().getFullYear()} Followthrough</span>
          <nav className="flex flex-wrap gap-5 font-bold">
            <Link href="/pricing" className="hover:text-mk-primary">
              Pricing
            </Link>
            <Link href="/privacy" className="hover:text-mk-primary">
              Privacy
            </Link>
            <Link href="/report-abuse" className="hover:text-mk-primary">
              Report abuse
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
