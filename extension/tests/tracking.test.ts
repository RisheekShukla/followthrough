import { beforeEach, describe, expect, it } from "vitest";
import type { RegisterResult } from "../src/messages";
import {
  applyTracking,
  collectLinks,
  describeLinks,
  eligibility,
  findOwnPixels,
  hasTracking,
  stripTracking,
} from "../src/content/tracking";

const BASE = "https://track.example.test";
const PIXEL = `${BASE}/p/PiXeLtOkEn_-0123456789abcdef.png`;

function bodyWith(html: string): HTMLElement {
  document.body.innerHTML = `<div id="body" contenteditable="true">${html}</div>`;
  return document.getElementById("body") as HTMLElement;
}

const DRAFT = `
  <div>Hi, see <a href="https://example.org/deck">our deck</a> and
  <a href="https://example.org/pricing">example.org/pricing</a>.</div>
  <div class="gmail_quote">On Monday they wrote:
    <blockquote><a href="https://old.example/quoted">quoted link</a></blockquote>
  </div>`;

function result(links: RegisterResult["links"]): RegisterResult {
  return { message_id: "m-1", pixel_url: PIXEL, links };
}

describe("eligibility", () => {
  it("tracks only one-to-one emails from a known account", () => {
    expect(eligibility(["a@example.org"], "me@gmail.com")).toBeNull();
    expect(eligibility([], "me@gmail.com")).toBe("no_recipient");
    expect(eligibility(["a@example.org", "b@example.org"], "me@gmail.com")).toBe("multiple_recipients");
    expect(eligibility(["a@example.org"], null)).toBe("no_account");
  });
});

describe("collecting links", () => {
  it("lists the sender's links in order and skips quoted ones", () => {
    const anchors = collectLinks(bodyWith(DRAFT));
    expect(describeLinks(anchors)).toEqual([
      { url: "https://example.org/deck", text: "our deck" },
      { url: "https://example.org/pricing", text: "example.org/pricing" },
    ]);
  });
});

describe("applying tracking", () => {
  let body: HTMLElement;
  let anchors: HTMLAnchorElement[];
  beforeEach(() => {
    body = bodyWith(DRAFT);
    anchors = collectLinks(body);
  });

  it("rewrites only the links the server chose and adds one pixel above the quote", () => {
    // The server skipped link 1 (its text is a URL) and tracked link 0.
    const originals = applyTracking(
      body,
      anchors,
      result([{ position: 0, url: "https://example.org/deck", tracked_url: `${BASE}/r/LINK0` }]),
    );

    expect(anchors[0].getAttribute("href")).toBe(`${BASE}/r/LINK0`);
    expect(anchors[1].getAttribute("href")).toBe("https://example.org/pricing");
    expect(body.querySelector(".gmail_quote a")?.getAttribute("href")).toBe("https://old.example/quoted");
    expect(originals).toEqual({ [`${BASE}/r/LINK0`]: "https://example.org/deck" });

    const pixels = body.querySelectorAll("img");
    expect(pixels).toHaveLength(1);
    expect(pixels[0].getAttribute("src")).toBe(PIXEL);
    expect(pixels[0].nextElementSibling?.classList.contains("gmail_quote")).toBe(true);
    expect(hasTracking(body)).toBe(true);
  });

  it("ignores a server answer that points somewhere other than our own address", () => {
    applyTracking(body, anchors, {
      message_id: "m-1",
      pixel_url: "https://evil.example/p/x.png",
      links: [{ position: 0, url: "https://example.org/deck", tracked_url: "https://evil.example/r/x" }],
    });
    expect(anchors[0].getAttribute("href")).toBe("https://example.org/deck");
    expect(body.querySelectorAll("img")).toHaveLength(0);
  });

  it("can be undone and re-applied without doubling up", () => {
    const original = body.innerHTML;
    const tracked = [{ position: 0, url: "https://example.org/deck", tracked_url: `${BASE}/r/LINK0` }];

    const originals = applyTracking(body, anchors, result(tracked));
    stripTracking(body, originals);
    expect(body.innerHTML).toBe(original);

    // A retried send: strip, then apply again. Still exactly one pixel.
    const again = applyTracking(body, collectLinks(body), result(tracked));
    stripTracking(body, again);
    applyTracking(body, collectLinks(body), result(tracked));
    expect(body.querySelectorAll("img")).toHaveLength(1);
  });

  it("leaves the user's own images alone when stripping", () => {
    body.insertAdjacentHTML("afterbegin", '<img src="https://example.org/logo.png">');
    const originals = applyTracking(body, anchors, result([]));
    stripTracking(body, originals);
    expect(body.querySelectorAll("img")).toHaveLength(1);
    expect(body.querySelector("img")?.getAttribute("src")).toBe("https://example.org/logo.png");
  });
});

describe("recognising our own pixel while reading mail", () => {
  it("finds it directly and behind Gmail's image proxy", () => {
    document.body.innerHTML = `
      <img id="direct" src="${PIXEL}">
      <img id="proxied" src="https://ci3.googleusercontent.com/meips/ADKq_Nabc=s0-d-e1-ft#${BASE}/p/OtherToken_0123456789abcdef.png">
      <img id="other" src="https://ci3.googleusercontent.com/meips/xyz#https://someone-else.example/p/NotOurs0123456789abcdef.png">
      <img id="photo" src="https://example.org/photo.png">`;
    const found = findOwnPixels(document);
    expect(found.map((item) => item.image.id)).toEqual(["direct", "proxied"]);
    expect(found.map((item) => item.token)).toEqual([
      "PiXeLtOkEn_-0123456789abcdef",
      "OtherToken_0123456789abcdef",
    ]);
  });
});
