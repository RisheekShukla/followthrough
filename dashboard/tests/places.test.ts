import { describe, expect, it } from "vitest";

import { activityText, byCountry, countryName, flag, placeName } from "../lib/places";

describe("places", () => {
  it("names a place from its code and region", () => {
    expect(placeName("IN", "Maharashtra")).toBe("Maharashtra, India");
    expect(placeName("DE", null)).toBe("Germany");
    expect(placeName("SG", "Singapore")).toBe("Singapore");
  });

  it("falls back to the code for something that is not a country", () => {
    expect(countryName("??")).toBe("??");
    expect(flag("??")).toBe("");
  });

  it("builds the flag from the country code", () => {
    expect(flag("in")).toBe("🇮🇳");
    expect(flag("US")).toBe("🇺🇸");
  });

  it("adds regions of one country together for the map", () => {
    const places = [
      { country: "IN", region: "Maharashtra", opens: 1, clicks: 2 },
      { country: "IN", region: "Karnataka", opens: 0, clicks: 1 },
      { country: "US", region: "California", opens: 0, clicks: 1 },
    ];
    expect(byCountry(places)).toEqual({ IN: 4, US: 1 });
  });

  it("describes activity without zero parts", () => {
    expect(activityText({ country: "IN", region: null, opens: 0, clicks: 1 })).toBe("1 click");
    expect(activityText({ country: "IN", region: null, opens: 2, clicks: 3 })).toBe(
      "3 clicks · 2 opens",
    );
  });
});
