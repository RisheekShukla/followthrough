import type { ReactNode } from "react";

/** Layout for the short legal-style pages: a headline, a one-line summary, then small sections. */
export function Prose({
  title,
  summary,
  children,
}: {
  title: string;
  summary: string;
  children: ReactNode;
}) {
  return (
    <article className="mx-auto max-w-2xl px-5 pt-10 lg:pt-16">
      <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl">
        {title}
      </h1>
      <p className="mk-card mt-6 p-5 text-lg">
        <span className="mk-pill mr-2">TL;DR</span>
        {summary}
      </p>
      <div className="mt-8 grid gap-8">{children}</div>
    </article>
  );
}

export function Part({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section>
      <h2 className="text-xl font-extrabold">{title}</h2>
      <div className="mt-2 grid gap-2 text-mk-muted [&_a]:font-bold [&_a]:text-mk-primary [&_a]:underline [&_li]:ml-5 [&_li]:list-disc">
        {children}
      </div>
    </section>
  );
}
