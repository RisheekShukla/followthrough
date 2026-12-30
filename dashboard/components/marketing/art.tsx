/** Small drawings and moving pictures for the public pages. Decorative: text carries the meaning. */

import type { ReactNode } from "react";

export function Logo() {
  return (
    <span className="inline-flex items-center gap-2 text-lg font-extrabold tracking-tight">
      <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden>
        <rect width="28" height="28" rx="8" fill="var(--mk-primary, var(--app-accent))" />
        <path
          d="M7 14.5l4.5 4.5L21 9.5"
          fill="none"
          stroke="var(--mk-on-primary, var(--app-on-accent))"
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx="22" cy="6" r="4" fill="var(--mk-accent, #ffc83d)" />
      </svg>
      Followthrough
    </span>
  );
}

function Frame({ children }: { children: ReactNode }) {
  return (
    <svg viewBox="0 0 96 96" className="h-20 w-20" aria-hidden>
      <circle
        cx="48"
        cy="48"
        r="46"
        fill="var(--mk-bg)"
        stroke="var(--mk-line)"
        strokeWidth="2"
      />
      {children}
    </svg>
  );
}

/** A robot whose eyes blink: mail apps that load pictures on their own. */
export function RobotArt() {
  return (
    <Frame>
      <g className="mk-bob">
        <line
          x1="48"
          y1="20"
          x2="48"
          y2="30"
          stroke="var(--mk-ink)"
          strokeWidth="3"
          strokeLinecap="round"
        />
        <circle cx="48" cy="18" r="4" fill="var(--mk-accent)" />
        <rect
          x="26"
          y="30"
          width="44"
          height="34"
          rx="10"
          fill="var(--mk-primary)"
        />
        <g className="mk-blink" fill="var(--mk-on-primary)">
          <circle cx="39" cy="45" r="5" />
          <circle cx="57" cy="45" r="5" />
        </g>
        <rect
          x="40"
          y="55"
          width="16"
          height="3"
          rx="1.5"
          fill="var(--mk-on-primary)"
        />
        <rect
          x="34"
          y="68"
          width="28"
          height="8"
          rx="4"
          fill="var(--mk-ink)"
          opacity="0.25"
        />
      </g>
    </Frame>
  );
}

/** A shield with a turning radar sweep: security tools that click every link. */
export function ScannerArt() {
  return (
    <Frame>
      <path
        d="M48 18l24 8v18c0 16-10 27-24 34-14-7-24-18-24-34V26z"
        fill="var(--mk-primary)"
      />
      <circle
        cx="48"
        cy="46"
        r="14"
        fill="none"
        stroke="var(--mk-on-primary)"
        strokeWidth="2"
        opacity="0.5"
      />
      <g className="mk-spin">
        <circle cx="48" cy="46" r="14" fill="none" />
        <path d="M48 46L48 32A14 14 0 0 1 62 46Z" fill="var(--mk-accent)" />
      </g>
      <circle cx="48" cy="46" r="3" fill="var(--mk-on-primary)" />
    </Frame>
  );
}

/** An envelope looking back at itself: you, opening your own sent mail. */
export function SelfArt() {
  return (
    <Frame>
      <rect
        x="22"
        y="32"
        width="52"
        height="36"
        rx="6"
        fill="var(--mk-primary)"
      />
      <path
        d="M24 36l24 18 24-18"
        fill="none"
        stroke="var(--mk-on-primary)"
        strokeWidth="3"
        strokeLinecap="round"
      />
      <g className="mk-bob">
        <circle cx="70" cy="30" r="13" fill="var(--mk-accent)" />
        <ellipse cx="70" cy="30" rx="7" ry="4.5" fill="var(--mk-on-accent)" />
        <circle
          className="mk-blink"
          cx="70"
          cy="30"
          r="2.2"
          fill="var(--mk-accent)"
        />
      </g>
    </Frame>
  );
}

export function StepArt({ step }: { step: 1 | 2 | 3 }) {
  return (
    <svg viewBox="0 0 120 80" className="h-24 w-full" aria-hidden>
      <rect
        x="6"
        y="8"
        width="108"
        height="64"
        rx="10"
        fill="var(--mk-bg)"
        stroke="var(--mk-line)"
        strokeWidth="2"
      />
      {step === 1 && (
        <>
          <rect
            x="18"
            y="20"
            width="60"
            height="8"
            rx="4"
            fill="var(--mk-line)"
          />
          <g className="mk-bob">
            <rect
              x="84"
              y="16"
              width="20"
              height="16"
              rx="5"
              fill="var(--mk-primary)"
            />
            <path
              d="M89 24l4 4 7-7"
              fill="none"
              stroke="var(--mk-on-primary)"
              strokeWidth="2.5"
              strokeLinecap="round"
            />
          </g>
          <rect
            x="18"
            y="40"
            width="84"
            height="5"
            rx="2.5"
            fill="var(--mk-line)"
          />
          <rect
            x="18"
            y="52"
            width="56"
            height="5"
            rx="2.5"
            fill="var(--mk-line)"
          />
        </>
      )}
      {step === 2 && (
        <>
          <rect
            x="18"
            y="20"
            width="84"
            height="5"
            rx="2.5"
            fill="var(--mk-line)"
          />
          <rect
            x="18"
            y="32"
            width="64"
            height="5"
            rx="2.5"
            fill="var(--mk-line)"
          />
          <rect
            x="18"
            y="50"
            width="34"
            height="14"
            rx="7"
            fill="var(--mk-primary)"
          />
          <rect
            x="60"
            y="50"
            width="26"
            height="14"
            rx="7"
            fill="var(--mk-accent)"
          />
          <circle cx="79" cy="57" r="5" fill="var(--mk-on-accent)" />
          <circle
            className="mk-tap"
            cx="35"
            cy="57"
            r="6"
            fill="none"
            stroke="var(--mk-on-primary)"
            strokeWidth="2"
          />
        </>
      )}
      {step === 3 && (
        <>
          <rect
            className="mk-grow"
            x="18"
            y="22"
            width="84"
            height="9"
            rx="4.5"
            fill="var(--mk-primary)"
          />
          <rect
            className="mk-grow"
            x="18"
            y="37"
            width="52"
            height="9"
            rx="4.5"
            fill="var(--mk-accent)"
          />
          <rect
            className="mk-grow"
            x="18"
            y="52"
            width="26"
            height="9"
            rx="4.5"
            fill="var(--mk-line)"
          />
        </>
      )}
    </svg>
  );
}
