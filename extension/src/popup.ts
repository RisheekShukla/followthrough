import { DASHBOARD_BASE } from "./config";
import { ask, type Request, type SessionState } from "./messages";
import { ago, followUpText, percentText, ratioText, share, STATE_LABEL, type Ratio, type Summary } from "./summary";

const app = document.getElementById("app") as HTMLElement;
const SVG = "http://www.w3.org/2000/svg";

type Child = Node | string | null | undefined | false;

function h<K extends keyof HTMLElementTagNameMap>(tag: K, className = "", ...children: Child[]) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  for (const child of children) if (child) node.append(child);
  return node;
}

function svg(tag: string, attributes: Record<string, string | number>, ...children: SVGElement[]) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, String(value));
  node.append(...children);
  return node;
}

/** Replaces what the popup shows, skipping parts that are not there. */
function put(...children: Child[]) {
  app.replaceChildren(...children.filter((child): child is Node | string => Boolean(child)));
}

function logo(size: number) {
  return svg(
    "svg",
    { width: size, height: size, viewBox: "0 0 28 28", "aria-hidden": "true" },
    svg("rect", { width: 28, height: 28, rx: 8, fill: "var(--accent)" }),
    svg("path", {
      d: "M7 14.5l4.5 4.5L21 9.5",
      fill: "none",
      stroke: "var(--on-accent)",
      "stroke-width": 3,
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
    }),
    svg("circle", { cx: 22, cy: 6, r: 4, fill: "var(--sun)" }),
  );
}

function icon(path: string) {
  return svg(
    "svg",
    { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" },
    svg("path", { d: path }),
  );
}

const openTab = (path: string) => void chrome.tabs.create({ url: `${DASHBOARD_BASE}${path}` });

function header(status: { text: string; tone: "on" | "bad" | "" } | null) {
  return h(
    "div",
    "head",
    h("div", "brand", logo(24), "Followthrough"),
    status && h("span", `pill ${status.tone}`, status.text),
  );
}

function ring(name: string, ratio: Ratio, empty: string) {
  const radius = 24;
  const around = 2 * Math.PI * radius;
  const fill = svg("circle", {
    class: "fill",
    cx: 29,
    cy: 29,
    r: radius,
    "stroke-dasharray": around,
    "stroke-dashoffset": around,
  });
  // Start empty, then fill on the next frame so the ring draws itself in.
  requestAnimationFrame(() => fill.setAttribute("stroke-dashoffset", String(around * (1 - share(ratio)))));
  const picture = h("div", "ring", h("b", "", percentText(ratio)));
  picture.prepend(svg("svg", { width: 58, height: 58, "aria-hidden": "true" }, svg("circle", { class: "back", cx: 29, cy: 29, r: radius }), fill));
  return h("div", "", picture, h("div", "ring-name", name), h("div", "ring-of", ratioText(ratio, empty)));
}

function numbersCard(summary: Summary) {
  const title = h("h2", "card-title", `Last ${summary.days} days`, h("span", "", `${summary.sent} sent`));
  if (summary.sent === 0) {
    return h("section", "card", title, h("p", "quiet", "No tracked emails yet. Send one from Gmail and it shows up here."));
  }
  return h(
    "section",
    "card",
    title,
    h(
      "div",
      "rings",
      ring("Opened", summary.opened, "no emails"),
      ring("Clicked", summary.clicked, "no links"),
      ring("Replied", summary.replied, "no emails"),
    ),
  );
}

function latestCard(summary: Summary) {
  if (summary.latest.length === 0) return null;
  const rows = summary.latest.map((message) => {
    const row = h(
      "button",
      "row",
      h("span", "row-top", h("span", "row-subject", message.subject || "(no subject)"), h("span", "row-ago", ago(message.sent_at))),
      h("span", "row-bottom", h("span", `badge ${message.state}`, STATE_LABEL[message.state]), h("span", "row-to", message.recipient ?? "")),
    );
    row.onclick = () => openTab(`/dashboard/messages/${encodeURIComponent(message.id)}`);
    return h("li", "", row);
  });
  return h("section", "card", h("h2", "card-title", "Latest emails"), h("ul", "rows", ...rows));
}

function skeletonCard() {
  const block = (height: number) => {
    const node = h("div", "skeleton");
    node.style.height = `${height}px`;
    return node;
  };
  const card = h("section", "card", block(12), block(64));
  card.style.display = "grid";
  card.style.gap = "10px";
  card.setAttribute("aria-busy", "true");
  return card;
}

function signedOut(error?: string) {
  const step = (label: string, path: string) => h("div", "step", icon(path), label);
  const button = h("button", "btn primary", "Sign in with Google");
  button.onclick = () => void act({ type: "signIn" }, button);
  app.replaceChildren(
    header(null),
    h(
      "section",
      "card hero",
      h("h1", "", "Did they read your email? ", h("em", "", "Now you'll know.")),
      h("p", "", "Real opens and clicks from people, not robots."),
      h(
        "div",
        "loop",
        step("You send", "M22 2 11 13M22 2l-7 20-4-9-9-4z"),
        h("span", "arrow", "→"),
        step("They open", "M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7zm10 3a3 3 0 1 0 0-6 3 3 0 0 0 0 6z"),
        h("span", "arrow", "→"),
        step("You know", "M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0"),
      ),
      error && h("p", "error", error),
      button,
    ),
  );
}

function signedIn(state: SessionState, error?: string) {
  const data = h("div", "", skeletonCard());

  const toggle = h("button", "switch");
  toggle.setAttribute("role", "switch");
  toggle.setAttribute("aria-checked", String(state.trackByDefault));
  toggle.setAttribute("aria-label", "Track new emails by default");
  toggle.onclick = () => void act({ type: "setTrackByDefault", value: toggle.getAttribute("aria-checked") !== "true" });

  const dashboard = h("button", "btn primary", "Open dashboard");
  dashboard.onclick = () => openTab("/dashboard");

  const signOut = h("button", "link", "Sign out");
  signOut.onclick = () => void act({ type: "signOut" }, signOut);

  let reconnect: HTMLElement | null = null;
  if (!state.gmailConnected) {
    const button = h("button", "btn", "Reconnect Gmail");
    button.onclick = () => void act({ type: "signIn" }, button);
    reconnect = h(
      "section",
      "card",
      h("p", "error", "Gmail is not connected, so your own views of sent mail may be counted."),
      button,
    );
    reconnect.style.display = "grid";
    reconnect.style.gap = "8px";
  }

  const status = !state.gmailConnected
    ? { text: "Gmail not connected", tone: "bad" as const }
    : state.trackByDefault
      ? { text: "Tracking on", tone: "on" as const }
      : { text: "Tracking off", tone: "" as const };

  put(
    header(status),
    error ? h("p", "error", error) : null,
    reconnect,
    data,
    h(
      "section",
      "card setting",
      h("div", "setting-text", h("strong", "", "Track new emails"), h("small", "", "You can still switch it off per email")),
      toggle,
    ),
    dashboard,
    h("div", "foot", h("span", "", state.email ?? "Signed in"), signOut),
  );

  void loadSummary(data);
}

let latestLoad = 0;

async function loadSummary(target: HTMLElement) {
  const mine = ++latestLoad;
  const reply = await ask<Summary>({ type: "getSummary" });
  if (mine !== latestLoad || !target.isConnected) return;
  if (!reply.ok) {
    target.replaceChildren(h("section", "card", h("p", "quiet", "Couldn't load your numbers. Tracking still works.")));
    return;
  }
  const summary = reply.value;
  let nudge: HTMLElement | null = null;
  if (summary.followUpsDue > 0) {
    nudge = h("button", "nudge", followUpText(summary.followUpsDue));
    nudge.onclick = () => openTab("/dashboard/messages?follow_up=1");
  }
  target.replaceChildren(...[numbersCard(summary), nudge, latestCard(summary)].filter((node): node is HTMLElement => node !== null));
}

function render(state: SessionState, error?: string) {
  if (state.signedIn) signedIn(state, error);
  else signedOut(error);
}

async function act(request: Request, button?: HTMLButtonElement) {
  if (button) button.disabled = true;
  const reply = await ask<SessionState>(request);
  if (reply.ok) {
    render(reply.value);
    return;
  }
  const current = await ask<SessionState>({ type: "getState" });
  if (current.ok) render(current.value, "That did not work. Please try again.");
  else if (button) button.disabled = false;
}

app.replaceChildren(header(null), skeletonCard());
void act({ type: "getState" });
