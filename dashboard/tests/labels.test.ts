import { describe, expect, it } from "vitest";

import {
  eventTitle,
  OUTCOME_LABEL,
  OUTCOMES,
  percent,
  ratioText,
  reasonText,
  shortUrl,
  STATE_INFO,
  STATES,
} from "@/lib/labels";

// Every reason the backend can store (backend/app/services/classification.py and the
// dashboard's "That was me"). A new one must get plain wording here.
const BACKEND_REASONS = [
  "apple_mail_privacy_protection",
  "automation_user_agent",
  "missing_user_agent",
  "not_a_navigation",
  "prefetch",
  "too_soon_after_send",
  "browser_navigation",
  "gmail_image_proxy",
  "mail_client_fetch",
  "outlook_client",
  "yahoo_image_proxy",
  "no_navigation_metadata",
  "cloud_network",
  "soon_after_send",
  "unrecognised_client",
  "sender_view",
  "marked_by_sender",
];

describe("labels", () => {
  it("has wording for every state and outcome", () => {
    for (const state of STATES) {
      expect(STATE_INFO[state].label).toBeTruthy();
      expect(STATE_INFO[state].meaning).toBeTruthy();
    }
    for (const outcome of OUTCOMES) expect(OUTCOME_LABEL[outcome]).toBeTruthy();
  });

  it("has plain wording for every backend reason", () => {
    for (const reason of BACKEND_REASONS) {
      expect(reasonText(reason), reason).not.toContain("_");
      expect(reasonText(reason), reason).not.toBe(reason.replaceAll("_", " "));
    }
  });

  it("falls back to readable text for an unknown reason", () => {
    expect(reasonText("some_new_reason")).toBe("some new reason");
    expect(reasonText(null)).toBe("");
  });

  it("says when an event is not counted", () => {
    expect(eventTitle("open", true)).toBe("Open");
    expect(eventTitle("click", false)).toBe("Link click (not counted)");
  });

  it("always shows what a number is out of", () => {
    expect(ratioText(6, 14)).toBe("6 of 14");
    expect(percent(6, 14)).toBe(43);
    expect(percent(0, 0)).toBeNull(); // no percentage of nothing
  });

  it("shortens long links but keeps the start", () => {
    expect(shortUrl("http://www.india.com/")).toBe("www.india.com");
    const long = shortUrl(`https://example.org/${"a".repeat(100)}`, 30);
    expect(long).toHaveLength(30);
    expect(long.startsWith("example.org/")).toBe(true);
  });
});
