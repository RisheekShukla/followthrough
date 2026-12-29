/**
 * Gmail content script.
 *
 * The one rule that outranks everything here: sending must never be blocked or altered by a
 * failure on our side. Tracking is added only after the server has answered; on any error,
 * timeout or surprise the email goes out exactly as the user wrote it.
 *
 * Two paths add tracking:
 *   1. Fast path (normal case). The draft is registered ahead of time, when the pointer reaches
 *      the Send button. At the click, the stored answer is applied synchronously and Gmail's own
 *      send carries on untouched. We never hold or replay the click.
 *   2. Slow path (answer not ready at the click). The click is held for at most
 *      REGISTER_TIMEOUT_MS while we register, then replayed. If Gmail ignores the replayed
 *      click, the next real click goes straight through.
 */
import { REGISTER_TIMEOUT_MS } from "../config";
import {
  ask,
  REFUSAL_TEXT,
  refusalCode,
  type RegisterPayload,
  type RegisterResult,
  type Reply,
  type SessionState,
} from "../messages";
import {
  clickSend,
  findComposes,
  getAccountAddress,
  getRecipients,
  getSubject,
  isInsideCompose,
  isUndoControl,
  type Compose,
} from "./gmail-dom";
import {
  applyTracking,
  collectLinks,
  describeLinks,
  eligibility,
  findOwnPixels,
  INELIGIBLE_REASON,
  stripTracking,
} from "./tracking";

const SEND_CONFIRM_MS = 20_000; // how long to wait for the compose window to close
const UNDO_WINDOW_MS = 35_000; // Gmail's Undo Send can be set to at most 30 seconds
const SENDER_VIEW_REPEAT_MS = 30_000;
const SETTLE_MS = 5_000; // after applying tracking, leave the draft alone while Gmail sends it

interface Draft {
  payload: RegisterPayload;
  signature: string;
  anchors: HTMLAnchorElement[];
}

interface ComposeState {
  trackingOn: boolean;
  busy: boolean;
  passThrough: boolean;
  gestureHandled: boolean;
  prepared: { signature: string; result: RegisterResult } | null;
  preparing: string | null;
  /** The server declined to track the draft with this signature, and why. */
  refused: { signature: string; code: string } | null;
  /** The registration applied to the body right now, awaiting confirmation that it was sent. */
  pendingId: string | null;
  /** When tracking was last applied to the body; the draft must not be re-read right after. */
  appliedAt: number;
  originals: Record<string, string>;
  toggle: HTMLElement;
}

const composes = new WeakMap<HTMLElement, ComposeState>();
let session: SessionState = { signedIn: false, email: null, gmailConnected: false, trackByDefault: true };
let lastSent: { messageId: string; at: number } | null = null;
const reportedTokens = new Map<string, number>();

async function refreshSession(): Promise<void> {
  const reply = await ask<SessionState>({ type: "getState" });
  if (reply.ok) session = reply.value;
}

function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  return Promise.race([
    promise,
    new Promise<T>((_, reject) => setTimeout(() => reject(new Error("timeout")), ms)),
  ]);
}

// --- Reading the draft ----------------------------------------------------------------------

/** What would be registered for this draft right now, or null if it cannot be tracked. */
function readDraft(compose: Compose, state: ComposeState): Draft | null {
  // Start from the sender's own content: drop anything a previous attempt added.
  stripTracking(compose.body, state.originals);
  state.originals = {};
  state.pendingId = null;

  const recipients = getRecipients(compose);
  const account = getAccountAddress(document);
  if (eligibility(recipients, account) !== null) return null;

  const anchors = collectLinks(compose.body);
  const content = {
    account_address: account as string,
    recipient_address: recipients[0],
    subject: getSubject(compose),
    links: describeLinks(anchors),
  };
  return {
    anchors,
    signature: JSON.stringify(content),
    payload: { idempotency_key: crypto.randomUUID(), ...content },
  };
}

function active(state: ComposeState): boolean {
  return state.trackingOn && session.signedIn && !state.passThrough;
}

/** Register ahead of the click so the answer is ready when Send is pressed. */
function prefetch(compose: Compose, state: ComposeState): void {
  if (!active(state) || state.busy) return;
  // Clicking Send also focuses it. Re-reading the draft at that moment would strip the tracking
  // that was applied a few milliseconds earlier, just before Gmail reads the body.
  if (state.gestureHandled || Date.now() - state.appliedAt < SETTLE_MS) return;
  const draft = readDraft(compose, state);
  if (
    !draft ||
    state.prepared?.signature === draft.signature ||
    state.preparing === draft.signature ||
    state.refused?.signature === draft.signature
  ) {
    return;
  }
  state.preparing = draft.signature;
  void ask<RegisterResult>({ type: "register", payload: draft.payload }).then((reply) => {
    if (state.preparing === draft.signature) state.preparing = null;
    noteRefusal(compose, state, draft.signature, reply);
    if (!reply.ok) return;
    dropPrepared(state);
    state.prepared = { signature: draft.signature, result: reply.value };
  });
}

/** Remember (or clear) why the server will not track this draft, and show it on the toggle. */
function noteRefusal(
  compose: Compose,
  state: ComposeState,
  signature: string,
  reply: Reply<RegisterResult>,
): void {
  const code = reply.ok ? null : refusalCode(reply.error);
  state.refused = code ? { signature, code } : null;
  describeToggle(compose, state);
}

/**
 * A registration that was prepared but never put into the email (the draft changed before it
 * was sent). Tell the server, so it does not keep a record for an email that never existed.
 */
function dropPrepared(state: ComposeState): void {
  const stale = state.prepared;
  state.prepared = null;
  if (stale) void ask({ type: "status", messageId: stale.result.message_id, status: "cancelled" });
}

function apply(compose: Compose, state: ComposeState, draft: Draft, result: RegisterResult): void {
  state.originals = applyTracking(compose.body, draft.anchors, result);
  state.prepared = null;
  state.pendingId = result.message_id;
  state.appliedAt = Date.now();
  compose.body.dispatchEvent(new InputEvent("input", { bubbles: true }));
  void confirmSent(compose, state, result.message_id);
}

// --- Compose toggle -------------------------------------------------------------------------

function describeToggle(compose: Compose, state: ComposeState): void {
  const { toggle } = state;
  let blocked: string | null = null;
  if (!session.signedIn) blocked = "Sign in from the Followthrough icon to track emails";
  else {
    const reason = eligibility(getRecipients(compose), getAccountAddress(document));
    if (reason) blocked = INELIGIBLE_REASON[reason];
  }
  // A refusal changes the visible label, not only the tooltip: the sender should not have to
  // hover to find out that this email will go untracked.
  const refused = !blocked && state.refused ? (REFUSAL_TEXT[state.refused.code] ?? null) : null;
  blocked = blocked ?? refused;
  toggle.setAttribute("aria-checked", String(state.trackingOn));
  toggle.dataset.ftBlocked = String(state.trackingOn && blocked !== null);
  toggle.textContent = !state.trackingOn ? "Tracking off" : refused ? "Not tracked" : "Tracking on";
  toggle.title = state.trackingOn ? (blocked ?? "This email will be tracked") : "This email will not be tracked";
}

function setUp(compose: Compose): void {
  const toggle = document.createElement("div");
  toggle.className = "ft-toggle";
  toggle.setAttribute("role", "switch");
  toggle.tabIndex = 0;
  const state: ComposeState = {
    trackingOn: session.trackByDefault,
    busy: false,
    passThrough: false,
    gestureHandled: false,
    prepared: null,
    preparing: null,
    refused: null,
    pendingId: null,
    appliedAt: 0,
    originals: {},
    toggle,
  };
  composes.set(compose.root, state);

  const flip = (event: Event) => {
    event.preventDefault();
    event.stopPropagation();
    state.trackingOn = !state.trackingOn;
    describeToggle(compose, state);
  };
  toggle.addEventListener("click", flip);
  toggle.addEventListener("keydown", (event) => {
    if (event.key === " " || event.key === "Enter") flip(event);
  });
  toggle.addEventListener("mouseenter", () => {
    prefetch(compose, state);
    describeToggle(compose, state);
  });
  // Ask early, when the sender moves on to writing the message, so a refusal (do-not-track
  // list, limit reached) is on the toggle long before Send is pressed.
  compose.body.addEventListener("focusin", () => prefetch(compose, state));
  compose.sendButton.parentElement?.insertAdjacentElement("afterend", toggle);
  describeToggle(compose, state);

  // Get the answer ready before the click: pointer over Send, focus on Send, or a held modifier
  // key (the first half of Ctrl/Cmd+Enter).
  compose.sendButton.addEventListener("mouseenter", () => prefetch(compose, state));
  compose.sendButton.addEventListener("focus", () => prefetch(compose, state));
  compose.root.addEventListener(
    "keydown",
    (event) => {
      if (event.key === "Control" || event.key === "Meta") prefetch(compose, state);
    },
    true,
  );

  // Capture phase, so we see the gesture before Gmail does.
  for (const type of ["mousedown", "mouseup", "click"] as const) {
    compose.root.addEventListener(type, (event) => onPointer(event, compose, state), true);
  }
  compose.root.addEventListener("keydown", (event) => onKey(event, compose, state), true);
}

// --- Send -----------------------------------------------------------------------------------

function hold(event: Event): void {
  event.preventDefault();
  event.stopImmediatePropagation();
}

/**
 * Decide what to do with a send gesture:
 *   "native"  leave it to Gmail (tracking off, not eligible, or we have stepped aside)
 *   "applied" the prepared answer was applied just now; Gmail continues natively
 *   "hold"    nothing prepared yet; hold the gesture and take the slow path
 */
function onSendGesture(compose: Compose, state: ComposeState): "native" | "applied" | "hold" {
  if (!active(state)) return "native";
  const draft = readDraft(compose, state);
  if (!draft) return "native";
  if (state.prepared?.signature === draft.signature) {
    apply(compose, state, draft, state.prepared.result);
    return "applied";
  }
  return "hold";
}

function onPointer(event: MouseEvent, compose: Compose, state: ComposeState): void {
  const target = event.target as Element | null;
  if (!target || !compose.sendButton.contains(target)) return;
  if (state.gestureHandled) {
    // Tracking was applied earlier in this same click; let the rest of it through untouched.
    if (event.type === "click") state.gestureHandled = false;
    return;
  }
  if (state.busy) return hold(event);
  const decision = onSendGesture(compose, state);
  if (decision === "applied") state.gestureHandled = event.type !== "click";
  if (decision !== "hold") return;
  hold(event);
  if (event.type === "click") void registerThenReplay(compose, state);
}

function onKey(event: KeyboardEvent, compose: Compose, state: ComposeState): void {
  const onButton =
    compose.sendButton.contains(event.target as Node) && (event.key === "Enter" || event.key === " ");
  const shortcut = event.key === "Enter" && (event.ctrlKey || event.metaKey);
  if (!(onButton || shortcut)) return;
  if (state.busy) return hold(event);
  if (onSendGesture(compose, state) !== "hold") return;
  hold(event);
  void registerThenReplay(compose, state);
}

/** Slow path: the answer was not ready, so hold the send briefly, register, then replay it. */
async function registerThenReplay(compose: Compose, state: ComposeState): Promise<void> {
  if (state.busy) return;
  state.busy = true;
  try {
    const draft = readDraft(compose, state);
    if (draft) {
      const reply = await withTimeout(
        ask<RegisterResult>({ type: "register", payload: draft.payload }),
        REGISTER_TIMEOUT_MS + 500,
      );
      noteRefusal(compose, state, draft.signature, reply);
      if (reply.ok) {
        dropPrepared(state); // an earlier answer for a draft that has since changed
        apply(compose, state, draft, reply.value);
      }
    }
  } catch {
    // Timeout or error: make sure nothing half-applied is left, then send untracked.
    try {
      stripTracking(compose.body, state.originals);
    } catch {
      /* the body is gone or unreadable; nothing to undo */
    }
    state.originals = {};
  } finally {
    // From here on this compose is left to Gmail. If Gmail ignores the replayed click, the
    // compose stays open and the user's next click sends normally, with the tracking that was
    // applied above still in place.
    state.passThrough = true;
    clickSend(compose.sendButton);
    setTimeout(() => {
      state.busy = false;
    }, 500);
  }
}

/** Gmail closes the compose window when a send goes through; a validation error leaves it open. */
async function confirmSent(compose: Compose, state: ComposeState, messageId: string): Promise<void> {
  const deadline = Date.now() + SEND_CONFIRM_MS;
  while (Date.now() < deadline) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    if (state.pendingId !== messageId) return; // replaced by a later attempt
    if (!document.contains(compose.root)) {
      lastSent = { messageId, at: Date.now() };
      void ask({ type: "status", messageId, status: "sent" });
      return;
    }
  }
  // Still open: the send did not happen. The registration stays `prepared` and expires.
}

document.addEventListener(
  "click",
  (event) => {
    const target = event.target as Element | null;
    if (!target || !lastSent || !isUndoControl(target)) return;
    if (Date.now() - lastSent.at > UNDO_WINDOW_MS) return;
    void ask({ type: "status", messageId: lastSent.messageId, status: "cancelled" });
    lastSent = null;
  },
  true,
);

// --- The sender viewing their own tracked email ---------------------------------------------

function reportOwnViews(): void {
  const now = Date.now();
  const fresh: string[] = [];
  for (const { image, token } of findOwnPixels(document)) {
    if (isInsideCompose(image)) continue; // a draft being written: the pixel must stay
    image.remove(); // stops repeat fetches while the message stays on screen
    if (now - (reportedTokens.get(token) ?? 0) > SENDER_VIEW_REPEAT_MS) {
      reportedTokens.set(token, now);
      fresh.push(token);
    }
  }
  if (fresh.length > 0 && session.signedIn) void ask({ type: "senderView", tokens: fresh });
}

// --- Page observation -----------------------------------------------------------------------

function scan(): void {
  try {
    for (const compose of findComposes(document)) {
      if (!composes.has(compose.root)) setUp(compose);
    }
    reportOwnViews();
  } catch {
    // Gmail changed something we rely on. Do nothing: email keeps working without tracking.
  }
}

let scheduled = false;
new MutationObserver(() => {
  if (scheduled) return;
  scheduled = true;
  setTimeout(() => {
    scheduled = false;
    scan();
  }, 250);
}).observe(document.documentElement, { childList: true, subtree: true });

chrome.storage.onChanged.addListener(() => void refreshSession());
void refreshSession().then(scan);
