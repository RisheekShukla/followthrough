"use client";

import { useEffect, useState } from "react";

/**
 * The whole idea in one moving picture, for someone who has never used email tracking:
 * you send an email, they open it, you get told. Loops through four moments.
 */
const HOLD = [1500, 1700, 1700, 3200]; // how long each moment stays, in ms

export function IntroDemo() {
  const [step, setStep] = useState(0);

  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setStep(3);
      return;
    }
    const timer = setTimeout(() => setStep((step + 1) % HOLD.length), HOLD[step]);
    return () => clearTimeout(timer);
  }, [step]);

  const sent = step >= 1;
  const opened = step >= 2;
  const clicked = step >= 3;
  const active = step === 0 ? 0 : step === 1 ? 1 : 2;

  const card = (index: number) =>
    `mk-card relative flex-1 p-5 text-left transition-all duration-500 ${
      active === index
        ? "scale-[1.03] !border-mk-primary shadow-2xl shadow-mk-primary/25"
        : "opacity-70"
    }`;
  const label = "flex items-center gap-2 text-xs font-extrabold uppercase tracking-widest";
  const dot =
    "grid h-6 w-6 place-items-center rounded-full bg-mk-accent text-[0.7rem] text-mk-on-accent";

  return (
    <div className="flex flex-col items-stretch gap-3 md:flex-row md:gap-0" aria-hidden>
      {/* 1. You send */}
      <div className={card(0)}>
        <div className={label}>
          <span className={dot}>1</span>You send
        </div>
        <div className="mt-4 rounded-xl border border-mk-line bg-mk-bg p-3 text-sm">
          <div className="text-mk-muted">
            To <span className="font-bold text-mk-ink">Priya</span>
          </div>
          <div className="mt-1 font-bold">Proposal for Acme</div>
          <div className="mt-3 h-1.5 w-4/5 rounded-full bg-mk-line" />
          <div className="mt-1.5 h-1.5 w-3/5 rounded-full bg-mk-line" />
          <div
            className={`mt-4 inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-extrabold transition-all duration-300 ${
              sent
                ? "bg-mk-line text-mk-muted"
                : "scale-105 bg-mk-primary text-mk-on-primary shadow-lg shadow-mk-primary/40"
            }`}
          >
            {sent ? "Sent ✓" : "Send"}
          </div>
        </div>
      </div>

      <Wire on={sent} />

      {/* 2. They open */}
      <div className={card(1)}>
        <div className={label}>
          <span className={dot}>2</span>They open
        </div>
        <div className="mt-4 rounded-xl border border-mk-line bg-mk-bg p-3 text-sm">
          <div className="text-xs font-bold text-mk-muted">Priya’s inbox</div>
          <div
            className={`mt-2 flex items-center gap-2.5 rounded-lg px-3 py-2.5 transition-all duration-500 ${
              !sent
                ? "translate-y-2 opacity-0"
                : opened
                  ? "bg-mk-surface"
                  : "bg-mk-surface shadow-md"
            }`}
          >
            <span
              className={`h-2.5 w-2.5 shrink-0 rounded-full transition-colors duration-500 ${opened ? "bg-mk-line" : "bg-mk-primary"}`}
            />
            <span className={opened ? "text-mk-muted" : "font-extrabold"}>Proposal for Acme</span>
            {opened && (
              <span className="mk-pop ml-auto text-xs font-extrabold text-mk-primary">Read</span>
            )}
          </div>
          <div className="mt-2 h-8 rounded-lg bg-mk-surface opacity-50" />
          <div className="mt-2 h-8 rounded-lg bg-mk-surface opacity-30" />
        </div>
      </div>

      <Wire on={opened} />

      {/* 3. You know */}
      <div className={card(2)}>
        <div className={label}>
          <span className={dot}>3</span>You know
        </div>
        <div className="mt-4 grid min-h-[8.6rem] content-start gap-2 text-sm">
          {opened && (
            <div className="mk-pop flex items-center gap-2.5 rounded-xl border border-mk-line bg-mk-bg px-3 py-2.5">
              <span className="grid h-6 w-6 place-items-center rounded-full bg-mk-primary text-xs text-mk-on-primary">
                ✓
              </span>
              <span>
                <b>Priya opened it</b> <span className="text-mk-muted">· just now</span>
              </span>
            </div>
          )}
          {clicked && (
            <>
              <div className="mk-pop flex items-center gap-2.5 rounded-xl border border-mk-line bg-mk-bg px-3 py-2.5">
                <span className="grid h-6 w-6 place-items-center rounded-full bg-mk-primary text-xs text-mk-on-primary">
                  ↗
                </span>
                <b>Clicked your pricing link</b>
              </div>
              <div className="mk-pop rounded-xl bg-mk-accent px-3 py-2.5 text-center font-extrabold text-mk-on-accent">
                Good time to follow up
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

/** The line between two cards; a dot travels along it when that step happens. */
function Wire({ on }: { on: boolean }) {
  return (
    <div className="relative mx-auto h-6 w-0.5 shrink-0 self-center bg-mk-line md:mx-0 md:h-0.5 md:w-10">
      <span
        className={`absolute h-2.5 w-2.5 rounded-full bg-mk-primary transition-all duration-700 max-md:-left-1 md:-top-1 ${
          on
            ? "opacity-100 max-md:top-full md:left-full"
            : "opacity-0 max-md:top-0 md:left-0"
        }`}
      />
    </div>
  );
}
