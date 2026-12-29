/** A picture of the dashboard built from real markup, filled with made-up sample data. */

const TILES = [
  { label: "Opened and engaged", count: 7, tone: "bg-mk-primary" },
  { label: "Engaged, no open seen", count: 2, tone: "bg-mk-accent" },
  { label: "Opened only", count: 11, tone: "bg-mk-muted" },
  { label: "No signal yet", count: 14, tone: "bg-mk-line" },
];

const ROWS = [
  {
    subject: "Proposal for Acme",
    to: "priya@…",
    badge: "Opened and engaged",
    hot: true,
  },
  { subject: "Quick intro", to: "sam@…", badge: "Opened only", hot: false },
  {
    subject: "Pricing follow-up",
    to: "lee@…",
    badge: "Engaged, no open seen",
    hot: true,
  },
  {
    subject: "Renewal next month",
    to: "ana@…",
    badge: "No signal yet",
    hot: false,
  },
];

const TIMELINE = [
  { text: "Sent", when: "10:02", note: "", counted: true },
  {
    text: "Image loaded",
    when: "10:02",
    note: "Automatic · not counted",
    counted: false,
  },
  { text: "Opened in Gmail", when: "14:31", note: "Counted", counted: true },
  {
    text: "Clicked pricing link",
    when: "14:32",
    note: "Counted",
    counted: true,
  },
];

export function AppMock() {
  return (
    <div className="mk-card overflow-hidden text-left" aria-hidden>
      <div className="flex items-center gap-2 border-b border-mk-line px-4 py-3">
        <span className="h-3 w-3 rounded-full bg-mk-bad/70" />
        <span className="h-3 w-3 rounded-full bg-mk-accent" />
        <span className="h-3 w-3 rounded-full bg-mk-primary" />
        <span className="ml-3 truncate rounded-full bg-mk-bg px-3 py-1 text-xs font-bold text-mk-muted">
          Followthrough · Overview
        </span>
        <span className="ml-auto whitespace-nowrap text-xs font-bold text-mk-muted">
          Sample data
        </span>
      </div>

      <div className="grid md:grid-cols-[11rem_1fr]">
        <div className="border-r border-mk-line p-4 text-sm font-bold max-md:hidden">
          <div className="rounded-lg bg-mk-primary px-3 py-2 text-mk-on-primary">
            Overview
          </div>
          <div className="px-3 py-2 text-mk-muted">Messages</div>
          <div className="px-3 py-2 text-mk-muted">Settings</div>
        </div>

        <div className="grid gap-4 p-4 sm:p-6">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {TILES.map((tile) => (
              <div
                key={tile.label}
                className="rounded-2xl border border-mk-line bg-mk-bg p-4"
              >
                <div className="flex items-center gap-2 text-xs font-bold text-mk-muted">
                  <span className={`h-2.5 w-2.5 rounded-full ${tile.tone}`} />
                  {tile.label}
                </div>
                <div
                  className="mt-2 text-4xl font-extrabold tabular-nums tracking-tight"
                  data-count={tile.count}
                >
                  {tile.count}
                </div>
              </div>
            ))}
          </div>

          <div className="grid gap-4 lg:grid-cols-[1.2fr_1fr]">
            <div className="rounded-2xl border border-mk-line bg-mk-bg p-4">
              <div className="text-sm font-extrabold">Recent emails</div>
              <ul className="mt-3 grid gap-2 text-sm">
                {ROWS.map((row) => (
                  <li
                    key={row.subject}
                    className="flex items-center justify-between gap-3 rounded-xl bg-mk-surface px-3 py-2.5"
                  >
                    <span className="min-w-0">
                      <span className="block truncate font-bold">
                        {row.subject}
                      </span>
                      <span className="text-xs text-mk-muted">{row.to}</span>
                    </span>
                    <span
                      className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-bold ${
                        row.hot
                          ? "bg-mk-primary text-mk-on-primary"
                          : "border border-mk-line text-mk-muted"
                      }`}
                    >
                      {row.badge}
                    </span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-mk-line bg-mk-bg p-4">
              <div className="text-sm font-extrabold">Proposal for Acme</div>
              <ol className="mt-3 grid gap-2 text-sm">
                {TIMELINE.map((event) => (
                  <li
                    key={event.text}
                    className={`flex items-center justify-between gap-2 rounded-xl bg-mk-surface px-3 py-2.5 ${event.counted ? "" : "opacity-55"}`}
                  >
                    <span className="min-w-0">
                      <span
                        className={`font-bold ${event.counted ? "" : "line-through"}`}
                      >
                        {event.text}
                      </span>
                      {event.note && (
                        <span
                          className={`ml-2 text-xs font-bold ${event.counted ? "text-mk-primary" : "text-mk-muted"}`}
                        >
                          {event.note}
                        </span>
                      )}
                    </span>
                    <span className="shrink-0 text-xs tabular-nums text-mk-muted">
                      {event.when}
                    </span>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
