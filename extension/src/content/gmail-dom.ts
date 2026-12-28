/**
 * Everything that depends on how Gmail builds its page lives here.
 *
 * Gmail's markup is undocumented and changes without notice, so each lookup tries several
 * selectors. When nothing matches, callers get null / empty results and the email is sent
 * untracked — a missed selector must never block or alter a send.
 */

const EMAIL = /[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi;

const BODY_SELECTORS = [
  'div[contenteditable="true"][g_editable="true"]',
  'div[contenteditable="true"][aria-label="Message Body"]',
  'div.editable[contenteditable="true"]',
];
const SEND_SELECTORS = [
  "div.aoO[role='button']",
  "div[role='button'][data-tooltip^='Send ']",
  "div[role='button'][aria-label^='Send ']",
];

export interface Compose {
  root: HTMLElement;
  body: HTMLElement;
  sendButton: HTMLElement;
}

function first(root: ParentNode, selectors: string[]): HTMLElement | null {
  for (const selector of selectors) {
    const found = root.querySelector<HTMLElement>(selector);
    if (found) return found;
  }
  return null;
}

const RECIPIENT_FIELDS =
  "[email], [data-hovercard-id], input[name='to'], input[name='cc'], input[name='bcc'], " +
  "textarea[name='to'], textarea[name='cc'], textarea[name='bcc'], " +
  "input[aria-label*='recipients' i], input[peoplekit-id]";
const HEADER_FIELDS = `input[name='subjectbox'], ${RECIPIENT_FIELDS}`;

function bodiesIn(node: ParentNode): number {
  return node.querySelectorAll(BODY_SELECTORS.join(",")).length;
}

/**
 * The element that holds one whole compose: recipients, subject, body and Send.
 *
 * Gmail keeps the recipient and subject fields in a different branch from the body and the
 * Send button, so the nearest element containing body + Send is too small. Keep climbing until
 * the recipient/subject fields are inside too, but never so far that a second draft is included.
 */
type Found = { root: HTMLElement; sendButton: HTMLElement };

function composeRoot(body: HTMLElement, doc: Document): Found | null {
  let withSend = null as Found | null;
  for (let node = body.parentElement; node && node !== doc.body; node = node.parentElement) {
    if (bodiesIn(node) > 1) break; // reached a container shared with another draft
    const sendButton: HTMLElement | null = withSend?.sendButton ?? first(node, SEND_SELECTORS);
    if (!sendButton) continue;
    withSend = { root: node, sendButton };
    const hasHeader = [...node.querySelectorAll(HEADER_FIELDS)].some((field) => !body.contains(field));
    if (hasHeader || node.matches("[role='dialog']")) return withSend;
  }
  return withSend;
}

/** Open compose windows and inline replies: a rich-text body with a Send button near it. */
export function findComposes(doc: Document): Compose[] {
  const composes: Compose[] = [];
  const seen = new Set<HTMLElement>();
  for (const body of doc.querySelectorAll<HTMLElement>(BODY_SELECTORS.join(","))) {
    const found = composeRoot(body, doc);
    if (found && !seen.has(found.root)) {
      seen.add(found.root);
      composes.push({ ...found, body });
    }
  }
  return composes;
}

export function isInsideCompose(node: Element): boolean {
  return node.closest(BODY_SELECTORS.join(",")) !== null;
}

/** Every address in To, Cc and Bcc, lower-cased and de-duplicated. */
export function getRecipients(compose: Compose): string[] {
  const found = new Set<string>();
  const add = (value: string | null | undefined) => {
    for (const match of value?.match(EMAIL) ?? []) found.add(match.toLowerCase());
  };
  const fields = compose.root.querySelectorAll<HTMLElement>(RECIPIENT_FIELDS);
  for (const field of fields) {
    if (compose.body.contains(field)) continue; // an address typed in the message is not a recipient
    add(field.getAttribute("email"));
    add(field.getAttribute("data-hovercard-id"));
    if (field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement) add(field.value);
  }
  return [...found];
}

export function getSubject(compose: Compose): string | null {
  const input = compose.root.querySelector<HTMLInputElement>(
    "input[name='subjectbox'], input[name='subject']",
  );
  return input?.value.trim() || null;
}

/** The Gmail account this tab is signed in to. */
export function getAccountAddress(doc: Document): string | null {
  const account = doc.querySelector("a[aria-label*='@'][href*='accounts.google.com']");
  const fromLabel = account?.getAttribute("aria-label")?.match(EMAIL)?.[0];
  const fromTitle = doc.title.match(EMAIL)?.[0];
  return (fromLabel ?? fromTitle)?.toLowerCase() ?? null;
}

/** Gmail's "Undo" link in the toast shown after sending. */
export function isUndoControl(target: Element): boolean {
  return target.closest("#link_undo") !== null;
}

/** Trigger Gmail's own Send, as if the user had clicked the button. */
export function clickSend(button: HTMLElement): void {
  for (const type of ["mousedown", "mouseup", "click"]) {
    button.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true, view: window }));
  }
}
