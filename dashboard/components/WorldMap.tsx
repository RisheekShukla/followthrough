import { geoCentroid, geoNaturalEarth1, geoPath } from "d3-geo";
import countries from "i18n-iso-countries";
import { feature } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";
import world from "world-atlas/countries-110m.json";

import { countryName } from "@/lib/places";

// Drawn on the server: the map data never reaches the browser, only the finished picture.
const WIDTH = 800;
const HEIGHT = 400;
const ANTARCTICA = "010";

const topology = world as unknown as Topology<{ countries: GeometryCollection }>;
const shapes = feature(topology, topology.objects.countries).features.filter(
  (shape) => shape.id !== ANTARCTICA,
);
const projection = geoNaturalEarth1().fitSize([WIDTH, HEIGHT], {
  type: "FeatureCollection",
  features: shapes,
});
const path = geoPath(projection);
// A few disputed territories have no country code, so the position in the list is the key.
const OUTLINES = shapes.map((shape, index) => ({
  key: index,
  id: shape.id === undefined ? "" : String(shape.id),
  d: path(shape) ?? "",
  centre: projection(geoCentroid(shape)),
}));

/** A world map with the countries that had activity filled in. `totals` is keyed by country code. */
export function WorldMap({ totals }: { totals: Record<string, number> }) {
  const active = new Map<string, { code: string; count: number }>();
  for (const [code, count] of Object.entries(totals)) {
    const id = countries.alpha2ToNumeric(code);
    if (id && count > 0) active.set(id, { code, count });
  }
  const most = Math.max(1, ...[...active.values()].map((entry) => entry.count));

  return (
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="h-auto w-full" role="img" aria-hidden="true">
      {OUTLINES.map((outline) => {
        const hit = active.get(outline.id);
        return (
          <path
            key={outline.key}
            d={outline.d}
            fill={hit ? "var(--chart-emerald)" : "var(--app-line)"}
            fillOpacity={hit ? 0.45 + 0.55 * (hit.count / most) : 1}
            stroke="var(--app-surface)"
            strokeWidth={0.6}
          >
            {hit && <title>{`${countryName(hit.code)}: ${hit.count}`}</title>}
          </path>
        );
      })}
      {OUTLINES.filter((outline) => active.has(outline.id) && outline.centre).map((outline) => {
        const [x, y] = outline.centre as [number, number];
        return (
          <g key={outline.key}>
            <circle
              cx={x}
              cy={y}
              r={9}
              fill="var(--chart-emerald)"
              opacity={0.35}
              className="origin-center animate-ping motion-reduce:hidden"
              style={{ transformBox: "fill-box" }}
            />
            <circle
              cx={x}
              cy={y}
              r={5}
              fill="var(--chart-emerald)"
              stroke="var(--app-surface)"
              strokeWidth={2}
            />
          </g>
        );
      })}
    </svg>
  );
}
