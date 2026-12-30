/** Tiny pictures for the number cards. Plain SVG: the number beside them carries the value. */

export function Ring({ share }: { share: number | null }) {
  const radius = 17;
  const around = 2 * Math.PI * radius;
  const filled = ((share ?? 0) / 100) * around;
  return (
    <svg viewBox="0 0 44 44" className="h-11 w-11 shrink-0 -rotate-90" aria-hidden="true">
      <circle cx="22" cy="22" r={radius} fill="none" stroke="var(--app-paper)" strokeWidth="5" />
      {filled > 0 && (
        <circle
          cx="22"
          cy="22"
          r={radius}
          fill="none"
          stroke="var(--app-accent)"
          strokeWidth="5"
          strokeLinecap="round"
          strokeDasharray={`${filled} ${around}`}
        />
      )}
    </svg>
  );
}

export function Sparkline({ values }: { values: number[] }) {
  const width = 96;
  const height = 32;
  const top = Math.max(1, ...values);
  const step = values.length > 1 ? width / (values.length - 1) : width;
  const points = values.map((value, i) => [i * step, height - 3 - (value / top) * (height - 6)]);
  const line = points.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="h-8 w-24 shrink-0" aria-hidden="true">
      <polygon points={`0,${height} ${line} ${width},${height}`} fill="var(--app-accent)" opacity="0.12" />
      <polyline
        points={line}
        fill="none"
        stroke="var(--app-accent)"
        strokeWidth="2"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
    </svg>
  );
}
