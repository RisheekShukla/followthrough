"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

export function NavLink({ href, children }: { href: string; children: ReactNode }) {
  const path = usePathname();
  const active = href === "/dashboard" ? path === "/dashboard" : path.startsWith(href);
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`rounded px-2.5 py-1 ${
        active ? "bg-paper font-medium text-ink" : "text-muted hover:text-ink"
      }`}
    >
      {children}
    </Link>
  );
}
