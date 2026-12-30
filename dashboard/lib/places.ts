// Where counted activity came from. The API gives a two-letter country code and, when it is
// known, a region (state or province). Never anything finer than that.

export type Place = { country: string; region: string | null; opens: number; clicks: number };

const NAMES = new Intl.DisplayNames(["en"], { type: "region" });

export function countryName(code: string): string {
  try {
    return NAMES.of(code.toUpperCase()) ?? code;
  } catch {
    return code;
  }
}

/** "Maharashtra, India", or just "India" when the region is not known. */
export function placeName(country: string, region: string | null): string {
  const name = countryName(country);
  return region && region !== name ? `${region}, ${name}` : name;
}

/** The flag for a two-letter country code, as an emoji. */
export function flag(code: string): string {
  if (!/^[a-z]{2}$/i.test(code)) return "";
  return String.fromCodePoint(...[...code.toUpperCase()].map((c) => 0x1f1a5 + c.charCodeAt(0)));
}

export function activity(place: Place): number {
  return place.opens + place.clicks;
}

/** Activity added up per country, for colouring the map. */
export function byCountry(places: Place[]): Record<string, number> {
  const totals: Record<string, number> = {};
  for (const place of places) {
    totals[place.country] = (totals[place.country] ?? 0) + activity(place);
  }
  return totals;
}

/** "2 clicks · 1 open": only the parts that are not zero. */
export function activityText(place: Place): string {
  const parts = [];
  if (place.clicks) parts.push(`${place.clicks} ${place.clicks === 1 ? "click" : "clicks"}`);
  if (place.opens) parts.push(`${place.opens} ${place.opens === 1 ? "open" : "opens"}`);
  return parts.join(" · ");
}
