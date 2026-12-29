import { describe, expect, it } from "vitest";

import { REFUSAL_TEXT, refusalCode, refusalError } from "../src/messages";

describe("refusal codes", () => {
  it("survives the trip from the background worker as an error string", () => {
    for (const code of Object.keys(REFUSAL_TEXT)) {
      expect(refusalCode(String(refusalError(code)))).toBe(code);
    }
  });

  it("is null for ordinary failures, so they are not shown as a refusal", () => {
    expect(refusalCode("Error: HTTP 500")).toBeNull();
    expect(refusalCode("Error: timeout")).toBeNull();
    expect(refusalCode("AbortError: The operation was aborted")).toBeNull();
  });

  it("ignores a code this version does not know", () => {
    expect(refusalCode("Error: refused:something_new")).toBeNull();
  });

  it("explains every refusal in words", () => {
    for (const text of Object.values(REFUSAL_TEXT)) expect(text).toMatch(/^Not tracked: /);
  });
});
