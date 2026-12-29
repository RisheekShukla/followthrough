import type { Metadata } from "next";
import Link from "next/link";
import type { CSSProperties } from "react";

import { AppMock } from "@/components/marketing/AppMock";
import { BetaForm } from "@/components/marketing/BetaForm";
import { IntroDemo } from "@/components/marketing/IntroDemo";
import { Story } from "@/components/marketing/Story";
import { StepArt } from "@/components/marketing/art";
import { FREE_SENDS } from "@/lib/site";

export const metadata: Metadata = {
  title: "Followthrough · Did they read your email? Now you’ll know.",
};

const v = (vars: Record<string, string | number>) => vars as CSSProperties;

// Signals floating around the headline (wide screens only).
const CHIPS = [
  {
    text: "Opened · 3s after send",
    real: false,
    at: "left-[3%] top-[11%]",
    depth: 28,
    bob: "6s",
  },
  {
    text: "Clicked · security scanner",
    real: false,
    at: "right-[2%] top-[14%]",
    depth: -34,
    bob: "7s",
  },
  {
    text: "Opened · 2 hours later",
    real: true,
    at: "left-[5%] top-[40%]",
    depth: -22,
    bob: "5.5s",
  },
  {
    text: "Opened · your Sent folder",
    real: false,
    at: "right-[4%] top-[40%]",
    depth: 30,
    bob: "6.5s",
  },
];

const TICKER_A = [
  { text: "Opened · 3s after send", real: false },
  { text: "Opened in Gmail · 2h later", real: true },
  { text: "Clicked · security scanner", real: false },
  { text: "Clicked pricing link · Chrome", real: true },
  { text: "Opened · your own Sent folder", real: false },
  { text: "Opened · mail app auto-load", real: false },
  { text: "Opened in Gmail · next morning", real: true },
];
const TICKER_B = [...TICKER_A].reverse();

const STEPS = [
  { title: "Add it to Gmail", text: "A small Chrome extension. One sign-in." },
  { title: "Send as usual", text: "Flip tracking on or off per email." },
  { title: "See who’s real", text: "Know exactly who to follow up with." },
] as const;

const FACTS = [
  { count: 60, unit: "s", text: "Opens this soon after sending never count." },
  { count: 0, unit: "", text: "Of your own views are ever counted." },
  { count: FREE_SENDS, unit: "", text: "Tracked emails a month, free." },
];

const FAQ = [
  {
    q: "Can you always tell if someone opened?",
    a: "No, and nobody can. Some inboxes block tracking. When we can’t tell, we say “No signal yet” instead of guessing.",
  },
  {
    q: "Do you read my emails?",
    a: "No. We keep the subject, the recipient (encrypted) and the links you chose to track. Never the body.",
  },
  {
    q: "Why does it need Gmail access?",
    a: "For one job: cleaning your Sent copy so your own views don’t count as opens. Google’s permission for that is broad; our use of it is not.",
  },
  {
    q: "What about people who don’t want to be tracked?",
    a: "Add them to your do-not-track list and their emails always go out clean. We never work around a recipient’s privacy settings.",
  },
  {
    q: "Can I delete my data?",
    a: "Yes. One button in Settings removes everything, for good.",
  },
  {
    q: "Which email does it work with?",
    a: "Gmail in Chrome today. Outlook is planned.",
  },
];

function Ticker({
  items,
  reverse,
}: {
  items: typeof TICKER_A;
  reverse?: boolean;
}) {
  const row = (hidden: boolean) => (
    <div aria-hidden={hidden || undefined}>
      {items.map((item) => (
        <span key={item.text} className="mk-tick">
          <span
            className={`grid h-5 w-5 place-items-center rounded-full text-[0.65rem] ${
              item.real
                ? "bg-mk-primary text-mk-on-primary"
                : "bg-mk-bad text-white"
            }`}
            aria-hidden
          >
            {item.real ? "✓" : "✕"}
          </span>
          <span className={item.real ? "" : "text-mk-muted line-through"}>
            {item.text}
          </span>
          <span className="sr-only">
            {item.real ? "(counted)" : "(not counted)"}
          </span>
        </span>
      ))}
    </div>
  );
  return (
    <div
      className="mk-marquee"
      data-reverse={reverse ? "" : undefined}
      style={v({ "--speed": reverse ? "46s" : "38s" })}
    >
      {row(false)}
      {row(true)}
    </div>
  );
}

export default function LandingPage() {
  return (
    <>
      {/* ---------- Screen 1: the idea, for someone new to email tracking ---------- */}
      <section data-spot className="mk-spot relative isolate overflow-hidden">
        <div className="mk-aurora" aria-hidden>
          <i />
          <i />
          <i />
        </div>
        <div className="mk-grid" aria-hidden />
        <div className="mx-auto max-w-6xl px-5 pb-20 pt-12 text-center sm:pt-14">
          <span className="mk-pill mk-fade" style={v({ "--i": 0 })}>
            <span className="mk-pulse h-2 w-2 rounded-full bg-mk-on-accent" aria-hidden />
            For Gmail · Free beta
          </span>
          <h1 className="mt-7 text-[clamp(2.6rem,8vw,5.5rem)] font-extrabold leading-[0.95] tracking-[-0.04em]">
            <span className="lg:whitespace-nowrap">
            <span className="mk-word" style={v({ "--i": 1 })}>
              Did
            </span>{" "}
            <span className="mk-word" style={v({ "--i": 2 })}>
              they
            </span>{" "}
            <span className="mk-word" style={v({ "--i": 3 })}>
              read
            </span>{" "}
            <span className="mk-word" style={v({ "--i": 4 })}>
              your
            </span>{" "}
            <span className="mk-word" style={v({ "--i": 5 })}>
              email?
            </span>
            </span>
            <br />
            <span className="mk-grad inline-block pb-[0.08em]" style={v({ "--i": 7 })}>
              Now you’ll know.
            </span>
          </h1>
          <p
            className="mk-fade mx-auto mt-6 max-w-2xl text-lg text-mk-muted sm:text-2xl"
            style={v({ "--i": 10 })}
          >
            See when someone opens your email or clicks your link. Follow up at the right moment.
          </p>
          <div className="mk-fade mt-8 flex flex-wrap justify-center gap-3" style={v({ "--i": 12 })}>
            <Link href="#beta" className="mk-btn text-lg">
              Join the beta — free
            </Link>
            <Link href="#secret" className="mk-btn-quiet text-lg">
              Used a tracker before?
              <span className="mk-scrollcue ml-2 inline-block" aria-hidden>
                ↓
              </span>
            </Link>
          </div>
          <div className="mk-fade mx-auto mt-10 max-w-5xl" style={v({ "--i": 14 })}>
            <IntroDemo />
          </div>
        </div>
      </section>

      {/* ---------- Screen 2: for people who already use a tracker ---------- */}
      <section
        id="secret"
        data-spot
        className="mk-spot relative isolate scroll-mt-16 overflow-hidden"
      >
        <div className="mk-aurora" aria-hidden>
          <i />
          <i />
          <i />
        </div>
        <div className="mk-grid" aria-hidden />

        <div
          className="pointer-events-none absolute inset-0 max-xl:hidden"
          aria-hidden
        >
          {CHIPS.map((chip, i) => (
            <div
              key={chip.text}
              className={`mk-chip-pos ${chip.at}`}
              style={v({ "--depth": chip.depth })}
            >
              <div
                className={`mk-chip ${chip.real ? "mk-chip-real" : "mk-chip-fake"}`}
                style={v({ "--i": i, "--bob": chip.bob })}
              >
                <b>{chip.real ? "✓" : "✕"}</b>
                <span>{chip.text}</span>
              </div>
            </div>
          ))}
        </div>

        <div className="mx-auto max-w-6xl px-5 pb-16 pt-16 text-center sm:pt-24">
          <span data-reveal className="mk-pill">
            <span
              className="mk-pulse h-2 w-2 rounded-full bg-mk-on-accent"
              aria-hidden
            />
            Used a tracker before? It has a dirty secret
          </span>
          <h2
            data-reveal
            className="mt-7 text-[clamp(3.2rem,10vw,7rem)] font-extrabold leading-[0.92] tracking-[-0.04em]">
            <span>
              12
            </span>{" "}
            <span>
              opens.
            </span>
            <br />
            <span
              className="mk-grad inline-block pb-[0.08em] lg:whitespace-nowrap"
              style={v({ "--i": 4 })}
            >
              Only 3 were human.
            </span>
          </h2>
          <p
            data-reveal
            style={v({ "--d": 1 })}
            className="mx-auto mt-7 max-w-xl text-lg text-mk-muted sm:text-2xl"
          >
            Robots, scanners and <em>you</em> made up the rest. We count the
            people.
          </p>
          <div
            data-reveal
            style={v({ "--d": 2 })}
            className="mt-9 flex flex-wrap justify-center gap-3"
          >
            <Link href="#beta" className="mk-btn text-lg">
              Join the beta
            </Link>
            <Link href="#story" className="mk-btn-quiet text-lg">
              Catch the fakes
              <span className="mk-scrollcue ml-2 inline-block" aria-hidden>
                ↓
              </span>
            </Link>
          </div>
        </div>

        <div className="mk-stage mx-auto max-w-6xl px-5">
          <div data-scrub className="mk-tiltup rounded-3xl">
            <AppMock />
          </div>
        </div>
        <div className="h-20" />
      </section>

      {/* ---------- Ticker ---------- */}
      <section
        className="grid gap-3 py-10"
        aria-label="Examples of signals that are and are not counted"
      >
        <Ticker items={TICKER_A} />
        <Ticker items={TICKER_B} reverse />
      </section>

      {/* ---------- Pinned scroll story ---------- */}
      <Story />

      {/* ---------- Facts ---------- */}
      <section className="mx-auto max-w-6xl px-5 pt-24">
        <div className="grid gap-5 md:grid-cols-3">
          {FACTS.map((fact, i) => (
            <div key={fact.text} data-reveal style={v({ "--d": i })}>
              <div data-tilt className="mk-card mk-tilt h-full p-8">
                <div className="text-7xl font-extrabold tracking-tight text-mk-primary sm:text-8xl">
                  <span data-count={fact.count}>{fact.count}</span>
                  {fact.unit}
                </div>
                <p className="mt-3 text-lg font-bold">{fact.text}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* ---------- How it works ---------- */}
      <section id="how" className="mx-auto max-w-6xl scroll-mt-24 px-5 pt-28">
        <p data-reveal className="mk-eyebrow">
          How it works
        </p>
        <h2
          data-reveal
          className="mt-3 text-5xl font-extrabold leading-none tracking-tight sm:text-7xl"
        >
          Set up in a minute.
        </h2>
        <ol className="mt-12 grid gap-5 md:grid-cols-3">
          {STEPS.map((step, i) => (
            <li key={step.title} data-reveal style={v({ "--d": i })}>
              <div data-tilt className="mk-card mk-tilt h-full p-7">
                <StepArt step={(i + 1) as 1 | 2 | 3} />
                <div className="mt-5 flex items-center gap-3">
                  <span className="grid h-9 w-9 place-items-center rounded-full bg-mk-accent font-extrabold text-mk-on-accent">
                    {i + 1}
                  </span>
                  <h3 className="text-2xl font-extrabold">{step.title}</h3>
                </div>
                <p className="mt-2 text-lg text-mk-muted">{step.text}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      {/* ---------- FAQ ---------- */}
      <section id="faq" className="mx-auto max-w-3xl scroll-mt-24 px-5 pt-28">
        <p data-reveal className="mk-eyebrow">
          No small print
        </p>
        <h2
          data-reveal
          className="mt-3 text-5xl font-extrabold leading-none tracking-tight sm:text-7xl"
        >
          Straight answers.
        </h2>
        <div className="mt-10 grid gap-3">
          {FAQ.map((item, i) => (
            <details
              key={item.q}
              data-reveal
              style={v({ "--d": i * 0.5 })}
              className="mk-card px-6 py-5"
            >
              <summary className="flex items-center justify-between gap-4 text-lg font-bold sm:text-xl">
                {item.q}
                <span
                  className="mk-plus text-3xl leading-none text-mk-primary"
                  aria-hidden
                >
                  +
                </span>
              </summary>
              <p className="mt-3 text-lg text-mk-muted">{item.a}</p>
            </details>
          ))}
        </div>
      </section>

      {/* ---------- Join the beta ---------- */}
      <section id="beta" className="scroll-mt-20 px-3 pt-28 sm:px-5">
        <div
          data-spot
          className="mk-dark mk-spot relative isolate mx-auto max-w-6xl overflow-hidden rounded-[2.5rem] px-5 py-20 text-center sm:py-28"
        >
          <div className="mk-aurora" aria-hidden>
            <i />
            <i />
            <i />
          </div>
          <div className="mk-grid" aria-hidden />
          <h2
            data-reveal
            className="text-[clamp(2.8rem,9vw,7rem)] font-extrabold leading-[0.95] tracking-[-0.03em]"
          >
            Stop chasing <span className="text-mk-accent">ghosts.</span>
          </h2>
          <p
            data-reveal
            style={v({ "--d": 1 })}
            className="mt-5 text-xl text-mk-muted"
          >
            Join the beta. It’s free.
          </p>
          <div
            data-reveal
            style={v({ "--d": 2 })}
            className="mx-auto mt-10 max-w-xl"
          >
            <BetaForm />
          </div>
        </div>
      </section>
    </>
  );
}
