import { describe, expect, it } from "vitest";
import {
  findComposes,
  getAccountAddress,
  getRecipients,
  getSubject,
  isInsideCompose,
  isUndoControl,
} from "../src/content/gmail-dom";

/** A simplified copy of Gmail's compose markup. Real Gmail must still be checked by hand. */
function compose(recipients: string, extra = ""): string {
  return `
    <div role="dialog" class="compose">
      <form>
        <div class="recipients">${recipients}</div>
        <input name="subjectbox" value="  Proposal for Q1 ">
      </form>
      <div contenteditable="true" g_editable="true" role="textbox" aria-label="Message Body">
        Hello, write to someone@inbody.example for details. ${extra}
      </div>
      <table><tr><td>
        <div class="dC"><div role="button" class="T-I J-J5-Ji aoO" data-tooltip="Send ‪(Ctrl-Enter)‬">Send</div></div>
      </td></tr></table>
    </div>`;
}

const chip = (email: string) => `<div data-hovercard-id="${email}"><span email="${email}">Name</span></div>`;

describe("finding compose windows", () => {
  it("pairs each message body with its own Send button", () => {
    document.body.innerHTML = `<div>${compose(chip("a@example.org"))}${compose(chip("b@example.org"))}</div>`;
    const found = findComposes(document);
    expect(found).toHaveLength(2);
    expect(found[0].root).not.toBe(found[1].root);
    expect(found[0].root.contains(found[0].sendButton)).toBe(true);
    expect(found[0].root.contains(found[1].sendButton)).toBe(false);
  });

  it("finds nothing when there is no rich-text body (for example plain-text mode)", () => {
    document.body.innerHTML = `<div role="dialog"><textarea name="body"></textarea>
      <div role="button" class="aoO">Send</div></div>`;
    expect(findComposes(document)).toEqual([]);
  });

  it("finds nothing on a page without a compose window", () => {
    document.body.innerHTML = "<div>Inbox</div>";
    expect(findComposes(document)).toEqual([]);
  });
});

/**
 * Closer to real Gmail: recipients and subject sit in a form that is a sibling branch of the
 * table holding the body and the Send button.
 */
function splitCompose(recipients: string): string {
  return `
    <div class="M9">
      <table class="cf An"><tbody>
        <tr><td><form class="bAs">
          <div class="recipients">${recipients}</div>
          <input name="subjectbox" value="Split layout">
        </form></td></tr>
        <tr><td><table class="iN"><tbody>
          <tr><td><div contenteditable="true" g_editable="true" role="textbox">Hello</div></td></tr>
          <tr><td><div class="dC"><div role="button" class="T-I J-J5-Ji aoO">Send</div></div></td></tr>
        </tbody></table></td></tr>
      </tbody></table>
    </div>`;
}

describe("compose layouts where the header is outside the body's branch", () => {
  it("still reads recipients and subject", () => {
    document.body.innerHTML = splitCompose(chip("split@example.org"));
    const [found] = findComposes(document);
    expect(getRecipients(found)).toEqual(["split@example.org"]);
    expect(getSubject(found)).toBe("Split layout");
  });

  it("keeps two open drafts apart", () => {
    document.body.innerHTML =
      `<div class="page"><div class="thread">${splitCompose(chip("one@example.org"))}</div>` +
      `<div class="popups">${splitCompose(chip("two@example.org"))}</div></div>`;
    const found = findComposes(document);
    expect(found).toHaveLength(2);
    expect(getRecipients(found[0])).toEqual(["one@example.org"]);
    expect(getRecipients(found[1])).toEqual(["two@example.org"]);
  });

  it("does not borrow another draft's recipients when its own header is missing", () => {
    const headless = `<div class="reply"><table><tbody>
      <tr><td><div contenteditable="true" g_editable="true">Reply text</div></td></tr>
      <tr><td><div role="button" class="aoO">Send</div></td></tr></tbody></table></div>`;
    document.body.innerHTML = `<div class="page">${headless}${splitCompose(chip("other@example.org"))}</div>`;
    const reply = findComposes(document)[0];
    expect(getRecipients(reply)).toEqual([]);
  });
});

describe("reading the draft", () => {
  it("reads recipients from chips, typed text and hidden fields, without duplicates", () => {
    document.body.innerHTML = compose(
      chip("First@Example.org") +
        '<input name="to" value="first@example.org">' +
        '<input aria-label="To recipients" value="typed@example.org">' +
        '<input name="bcc" value="Hidden Person <hidden@example.org>">',
    );
    const [found] = findComposes(document);
    expect(getRecipients(found).sort()).toEqual([
      "first@example.org",
      "hidden@example.org",
      "typed@example.org",
    ]);
  });

  it("does not treat an address written in the message as a recipient", () => {
    document.body.innerHTML = compose(chip("only@example.org"), '<span email="notme@inbody.example">x</span>');
    expect(getRecipients(findComposes(document)[0])).toEqual(["only@example.org"]);
  });

  it("reads the subject", () => {
    document.body.innerHTML = compose(chip("a@example.org"));
    expect(getSubject(findComposes(document)[0])).toBe("Proposal for Q1");
  });

  it("knows which elements are inside a draft", () => {
    document.body.innerHTML = compose(chip("a@example.org"), '<img id="in">') + '<img id="out">';
    expect(isInsideCompose(document.getElementById("in") as Element)).toBe(true);
    expect(isInsideCompose(document.getElementById("out") as Element)).toBe(false);
  });
});

describe("page-level lookups", () => {
  it("reads the signed-in account from the account button, else the tab title", () => {
    document.title = "Inbox (3) - Title.Person@gmail.com - Gmail";
    document.body.innerHTML = "<div></div>";
    expect(getAccountAddress(document)).toBe("title.person@gmail.com");

    document.body.innerHTML =
      '<a aria-label="Google Account: Some Name (Button.Person@gmail.com)" href="https://accounts.google.com/x"></a>';
    expect(getAccountAddress(document)).toBe("button.person@gmail.com");

    document.title = "Gmail";
    document.body.innerHTML = "";
    expect(getAccountAddress(document)).toBeNull();
  });

  it("recognises Gmail's Undo link", () => {
    document.body.innerHTML = '<span id="link_undo"><b id="inner">Undo</b></span><span id="other">x</span>';
    expect(isUndoControl(document.getElementById("inner") as Element)).toBe(true);
    expect(isUndoControl(document.getElementById("other") as Element)).toBe(false);
  });
});
