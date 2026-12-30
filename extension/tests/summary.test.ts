import { describe, expect, it } from "vitest";
import { ago, followUpText, percentText, ratioText, share } from "../src/summary";

describe("popup summary", () => {
  it("fills a ring by the share counted", () => {
    expect(share({ count: 5, out_of: 12 })).toBeCloseTo(5 / 12);
    expect(percentText({ count: 5, out_of: 12 })).toBe("42%");
    expect(ratioText({ count: 5, out_of: 12 }, "no emails")).toBe("5 of 12");
  });

  it("shows no percentage when there is nothing to count against", () => {
    expect(share({ count: 0, out_of: 0 })).toBe(0);
    expect(percentText({ count: 0, out_of: 0 })).toBe("–");
    expect(ratioText({ count: 0, out_of: 0 }, "no links")).toBe("no links");
  });

  it("never fills past a full ring", () => {
    expect(share({ count: 9, out_of: 3 })).toBe(1);
  });

  it("writes how long ago in short form", () => {
    const now = new Date("2026-12-30T12:00:00Z");
    expect(ago("2026-12-30T11:59:40Z", now)).toBe("now");
    expect(ago("2026-12-30T11:15:00Z", now)).toBe("45m");
    expect(ago("2026-12-30T07:00:00Z", now)).toBe("5h");
    expect(ago("2026-12-27T12:00:00Z", now)).toBe("3d");
    expect(ago("2026-12-10T12:00:00Z", now)).toBe("2w");
    expect(ago("2026-12-30T12:05:00Z", now)).toBe("now");
  });

  it("counts follow-ups in plain words", () => {
    expect(followUpText(1)).toBe("1 email needs a follow-up");
    expect(followUpText(3)).toBe("3 emails need a follow-up");
  });
});
