"use client";

import { useEffect, useRef, useState } from "react";

import { RobotArt, ScannerArt, SelfArt } from "./art";

type Kind = "robot" | "scanner" | "self" | "human";

// The 12 "opens" a typical tracker would report for one email. Illustration, not a measurement.
const OPENS: Kind[] = [
  "robot", "human", "scanner", "robot", "self", "robot",
  "human", "robot", "scanner", "self", "robot", "human",
]; // prettier-ignore

const STAGES: {
  eyebrow: string;
  title: string;
  text: string;
  fix?: string;
  removes?: Kind;
  count: number;
}[] = [
  {
    eyebrow: "The claim",
    title: "Your tracker says 12 opens.",
    text: "Looks great. Let’s check who they were.",
    count: 12,
  },
  {
    eyebrow: "Fake 1 · Robots",
    title: "5 were mail apps.",
    text: "They load images by themselves, seconds after you hit send.",
    fix: "We ignore opens in the first minute.",
    removes: "robot",
    count: 7,
  },
  {
    eyebrow: "Fake 2 · Scanners",
    title: "2 were security scanners.",
    text: "Company tools click everything before a human sees it.",
    fix: "We spot them and leave them out.",
    removes: "scanner",
    count: 5,
  },
  {
    eyebrow: "Fake 3 · You",
    title: "2 were you.",
    text: "Peeking at your own Sent folder counts as an open.",
    fix: "Your own views never count.",
    removes: "self",
    count: 3,
  },
  {
    eyebrow: "The truth",
    title: "3 real people.",
    text: "That’s who you follow up with.",
    count: 3,
  },
];

const ART: Partial<Record<Kind, React.ReactNode>> = {
  robot: <RobotArt />,
  scanner: <ScannerArt />,
  self: <SelfArt />,
};

function Glyph({ kind }: { kind: Kind }) {
  const common = {
    viewBox: "0 0 24 24",
    className: "h-1/2 w-1/2",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };
  if (kind === "robot")
    return (
      <svg {...common}>
        <rect x="4" y="8" width="16" height="11" rx="3" />
        <path d="M12 4v4M9 13h.01M15 13h.01" />
      </svg>
    );
  if (kind === "scanner")
    return (
      <svg {...common}>
        <path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z" />
        <path d="M9 12h6" />
      </svg>
    );
  if (kind === "self")
    return (
      <svg {...common}>
        <path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12z" />
        <circle cx="12" cy="12" r="2.5" />
      </svg>
    );
  return (
    <svg {...common}>
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21c0-4 3.5-7 8-7s8 3 8 7" />
    </svg>
  );
}

/** A pinned scene: as the visitor scrolls, the fake opens are removed one group at a time. */
export function Story() {
  const section = useRef<HTMLElement>(null);
  const rail = useRef<HTMLDivElement>(null);
  const [stage, setStage] = useState(0);

  useEffect(() => {
    let queued = false;
    const measure = () => {
      queued = false;
      const el = section.current;
      if (!el) return;
      const box = el.getBoundingClientRect();
      const travel = box.height - window.innerHeight;
      const p = travel > 0 ? Math.max(0, Math.min(1, -box.top / travel)) : 0;
      if (rail.current) rail.current.style.transform = `scaleX(${p})`;
      setStage(Math.min(STAGES.length - 1, Math.floor(p * STAGES.length)));
    };
    const onScroll = () => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(measure);
    };
    measure();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, []);

  const removed = new Set(STAGES.slice(0, stage + 1).map((s) => s.removes));
  const done = stage === STAGES.length - 1;

  return (
    <section
      id="story"
      ref={section}
      className="mk-dark relative"
      style={{ height: `${STAGES.length * 90}vh` }}
      aria-label="How a typical tracker’s 12 opens turn out to be 3 real people"
    >
      <div className="sticky top-0 flex h-[100svh] flex-col overflow-hidden">
        <div className="mk-aurora opacity-50" aria-hidden>
          <i />
          <i />
          <i />
        </div>

        <div className="mx-auto grid w-full max-w-6xl flex-1 content-center items-center gap-6 px-5 pt-16 lg:grid-cols-2 lg:gap-16">
          {/* Words */}
          <div className="relative h-[13.5rem] sm:h-[17rem] lg:h-[26rem]">
            {STAGES.map((s, i) => (
              <div
                key={s.title}
                className="mk-story-copy"
                data-on={i === stage ? "" : undefined}
                data-past={i < stage ? "" : undefined}
                aria-hidden={i !== stage}
              >
                {s.removes && (
                  <div className="mb-4 max-lg:hidden">{ART[s.removes]}</div>
                )}
                <p className="mk-eyebrow">{s.eyebrow}</p>
                <h2 className="mt-3 text-4xl font-extrabold leading-[1.02] tracking-tight sm:text-6xl lg:text-7xl">
                  {s.title}
                </h2>
                <p className="mt-4 max-w-md text-lg text-mk-muted sm:text-xl">
                  {s.text}
                </p>
                {s.fix && (
                  <p className="mt-3 font-bold text-mk-primary sm:text-lg">
                    <span aria-hidden>✓ </span>
                    {s.fix}
                  </p>
                )}
              </div>
            ))}
          </div>

          {/* Picture */}
          <div className="mk-card p-5 sm:p-8" aria-hidden>
            <div className="flex items-end justify-between">
              <div>
                <div
                  className={`text-7xl font-extrabold leading-none tabular-nums tracking-tight sm:text-8xl ${
                    done
                      ? "text-mk-primary"
                      : stage === 0
                        ? "text-mk-ink"
                        : "text-mk-accent"
                  }`}
                >
                  <span
                    key={STAGES[stage].count + (done ? "d" : "")}
                    className="mk-pop inline-block"
                  >
                    {STAGES[stage].count}
                  </span>
                </div>
                <div className="mt-2 text-sm font-bold text-mk-muted">
                  {done
                    ? "real people"
                    : stage === 0
                      ? "“opens”"
                      : "left to check"}
                </div>
              </div>
              <div className="text-right text-xs font-bold text-mk-muted">
                Proposal for Acme
                <br />
                illustration
              </div>
            </div>
            <div className="mt-6 grid grid-cols-6 gap-2.5 sm:gap-3">
              {OPENS.map((kind, n) => {
                const out = kind !== "human" && removed.has(kind);
                return (
                  <div
                    key={n}
                    className="mk-tile"
                    style={{ "--n": n } as React.CSSProperties}
                    data-out={out ? "" : undefined}
                    data-win={done && kind === "human" ? "" : undefined}
                  >
                    <Glyph kind={kind} />
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Progress */}
        <div className="mx-auto w-full max-w-6xl px-5 pb-6">
          <div className="h-1 overflow-hidden rounded-full bg-mk-line">
            <div
              ref={rail}
              className="h-full origin-left rounded-full bg-mk-primary"
              style={{ transform: "scaleX(0)" }}
            />
          </div>
          <p className="mt-2 text-xs font-bold text-mk-muted">
            {done ? "That’s the honest number." : "Keep scrolling ↓"}
          </p>
        </div>
      </div>
    </section>
  );
}
