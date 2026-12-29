import type { Metadata } from "next";
import Link from "next/link";
import type { CSSProperties } from "react";

import { PLANS } from "@/lib/site";

export const metadata: Metadata = {
  title: "Pricing",
  description: "Free during the beta. Paid plans are coming later.",
};

export default function PricingPage() {
  return (
    <>
      <section
        data-spot
        className="mk-spot relative isolate overflow-hidden px-5 pb-10 pt-14 lg:pt-24"
      >
        <div className="mk-aurora" aria-hidden>
          <i />
          <i />
          <i />
        </div>
        <div className="mk-grid" aria-hidden />
        <div className="mx-auto max-w-6xl">
          <div className="text-center">
            <span
              className="mk-pill mk-fade"
              style={{ "--i": 0 } as CSSProperties}
            >
              Free during the beta
            </span>
            <h1 className="mt-6 text-[clamp(3rem,9vw,7rem)] font-extrabold leading-[0.95] tracking-[-0.03em]">
              <span className="mk-word" style={{ "--i": 1 } as CSSProperties}>
                Honest
              </span>{" "}
              <span
                className="mk-grad inline-block pb-[0.08em]"
                style={{ "--i": 2 } as CSSProperties}
              >
                pricing.
              </span>
            </h1>
            <p
              className="mk-fade mt-5 text-xl text-mk-muted"
              style={{ "--i": 4 } as CSSProperties}
            >
              Start free. Paid plans come later.
            </p>
          </div>

          <div className="mt-12 grid gap-5 lg:grid-cols-3">
            {PLANS.map((plan, i) => (
              <div
                key={plan.name}
                className="mk-fade"
                style={{ "--i": 5 + i * 1.5 } as CSSProperties}
              >
                <article
                  data-tilt
                  className={`mk-card mk-tilt flex h-full flex-col p-7 ${plan.available ? "border-2 !border-mk-primary shadow-xl shadow-black/5" : ""}`}
                >
                  <div className="flex items-center justify-between">
                    <h2 className="text-xl font-extrabold">{plan.name}</h2>
                    <span
                      className={
                        plan.available
                          ? "mk-pill"
                          : "rounded-full border border-mk-line px-3 py-1 text-xs font-bold text-mk-muted"
                      }
                    >
                      {plan.available ? "Available now" : "Coming soon"}
                    </span>
                  </div>
                  <p className="mt-4">
                    <span className="text-5xl font-extrabold tracking-tight">
                      {plan.price}
                    </span>{" "}
                    <span className="text-mk-muted">{plan.per}</span>
                  </p>
                  <p className="mt-2 text-mk-muted">{plan.tagline}</p>

                  <ul className="mt-6 grid gap-2.5">
                    {plan.now.map((feature) => (
                      <li key={feature} className="flex gap-2.5">
                        <span
                          className="font-extrabold text-mk-primary"
                          aria-hidden
                        >
                          ✓
                        </span>
                        {feature}
                      </li>
                    ))}
                    {plan.planned.map((feature) => (
                      <li key={feature} className="flex gap-2.5 text-mk-muted">
                        <span aria-hidden>○</span>
                        <span>
                          {feature}{" "}
                          <span className="text-xs font-bold">· planned</span>
                        </span>
                      </li>
                    ))}
                  </ul>

                  <div className="mt-auto pt-8">
                    {plan.available ? (
                      <Link href="/#beta" className="mk-btn w-full">
                        Join the beta
                      </Link>
                    ) : (
                      <button
                        className="mk-btn-quiet w-full justify-center opacity-60"
                        disabled
                      >
                        Coming soon
                      </button>
                    )}
                  </div>
                </article>
              </div>
            ))}
          </div>

          <p className="mt-8 text-center text-sm text-mk-muted">
            Prices in US dollars. “Planned” means not built yet. No card needed
            for Free.
          </p>
        </div>
      </section>
    </>
  );
}
