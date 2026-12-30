/** A small "?" that shows a short explanation on hover, keyboard focus or tap. No script.
 * On a phone the explanation appears as a strip along the bottom of the screen. */
export function Hint({ text, align = "left" }: { text: string; align?: "left" | "right" }) {
  return (
    <span className="group relative inline-flex align-middle">
      <button
        type="button"
        aria-label={`What this means: ${text}`}
        className="grid h-4 w-4 cursor-help place-items-center rounded-full border border-line text-[0.625rem] font-semibold leading-none text-muted hover:border-muted hover:text-ink"
      >
        ?
      </button>
      <span
        role="tooltip"
        className={`pointer-events-none invisible absolute top-6 z-30 w-60 max-sm:fixed max-sm:inset-x-4 max-sm:bottom-4 max-sm:top-auto max-sm:w-auto rounded-lg border border-line bg-surface p-3 text-left text-xs font-normal leading-relaxed text-ink opacity-0 shadow-lg transition-opacity group-focus-within:visible group-focus-within:opacity-100 group-hover:visible group-hover:opacity-100 ${
          align === "right" ? "right-0" : "left-0"
        }`}
      >
        {text}
      </span>
    </span>
  );
}
