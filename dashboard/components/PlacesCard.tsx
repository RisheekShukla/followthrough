import { Hint } from "@/components/Hint";
import { WorldMap } from "@/components/WorldMap";
import { activity, activityText, byCountry, flag, placeName, type Place } from "@/lib/places";

const ABOUT =
  "Location comes from link clicks, and from opens loaded by the recipient's own device. Gmail and Yahoo load images through their own servers, so those opens have no real location and we show none rather than a wrong one. Country and region only; the address itself is never stored. VPNs and office networks can shift the place.";

/** Where counted activity came from: a map, the busiest places, and what stays hidden. */
export function PlacesCard({
  places,
  hiddenOpens,
  scope,
}: {
  places: Place[];
  hiddenOpens: number;
  scope: "email" | "period";
}) {
  const most = Math.max(1, ...places.map(activity));
  return (
    <section
      aria-labelledby="places-heading"
      className="rounded-xl border border-line bg-surface p-4 shadow-sm"
    >
      <h2 id="places-heading" className="flex items-center gap-1.5 font-semibold">
        Where they engaged
        <Hint text={ABOUT} />
      </h2>

      <div
        className={`mt-3 grid items-center gap-x-6 gap-y-4 ${
          scope === "period" ? "lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]" : ""
        }`}
      >
        <div className={places.length === 0 ? "opacity-60" : ""}>
          <WorldMap totals={byCountry(places)} />
        </div>

        <div className="min-w-0">
          {places.length === 0 ? (
            <p className="text-sm text-muted">
              {scope === "email"
                ? "No location yet. One appears when the recipient clicks a link."
                : "No locations in this period yet. They appear when recipients click links."}
            </p>
          ) : (
            <ul className="grid gap-2.5 text-sm">
              {places.map((place) => (
                <li key={`${place.country}/${place.region ?? ""}`}>
                  <div className="flex items-baseline justify-between gap-3">
                    <span className="min-w-0 truncate">
                      <span aria-hidden="true">{flag(place.country)} </span>
                      <span className="font-medium">{placeName(place.country, place.region)}</span>
                    </span>
                    <span className="shrink-0 text-xs tabular-nums text-muted">
                      {activityText(place)}
                    </span>
                  </div>
                  <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-paper" aria-hidden="true">
                    <div
                      className="h-full rounded-full"
                      style={{
                        width: `${(activity(place) / most) * 100}%`,
                        background: "var(--chart-emerald)",
                      }}
                    />
                  </div>
                </li>
              ))}
            </ul>
          )}
          {hiddenOpens > 0 && (
            <p className="mt-3 rounded-lg bg-paper px-3 py-2 text-xs text-muted">
              {hiddenOpens} {hiddenOpens === 1 ? "open" : "opens"} came through Gmail or Yahoo,
              which hide the reader&apos;s location.
            </p>
          )}
          <p className="mt-3 text-[0.6875rem] text-muted">
            <a href="https://db-ip.com" rel="noopener noreferrer" className="hover:underline">
              IP Geolocation by DB-IP
            </a>
          </p>
        </div>
      </div>
    </section>
  );
}
