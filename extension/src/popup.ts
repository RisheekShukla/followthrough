import { ask, type SessionState } from "./messages";

const app = document.getElementById("app") as HTMLElement;

function element<K extends keyof HTMLElementTagNameMap>(tag: K, text = "", className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function render(state: SessionState, error?: string) {
  app.className = "";
  app.replaceChildren();
  if (error) app.append(element("p", error, "warn"));

  if (!state.signedIn) {
    app.append(element("p", "Sign in to track emails you send from Gmail.", "muted"));
    const button = element("button", "Sign in with Google", "primary");
    button.onclick = () => run({ type: "signIn" }, button);
    app.append(button);
    return;
  }

  app.append(element("p", `Signed in as ${state.email ?? "your account"}`));
  if (!state.gmailConnected) {
    app.append(
      element("p", "Gmail is not connected, so your own views of sent mail may be counted. Sign in again to reconnect.", "warn"),
    );
  }
  const label = element("label");
  const checkbox = element("input");
  checkbox.type = "checkbox";
  checkbox.checked = state.trackByDefault;
  checkbox.onchange = () => run({ type: "setTrackByDefault", value: checkbox.checked });
  label.append(checkbox, "Track new emails by default");
  app.append(label);

  const reconnect = element("button", state.gmailConnected ? "Sign out" : "Reconnect Gmail");
  reconnect.onclick = () => run({ type: state.gmailConnected ? "signOut" : "signIn" }, reconnect);
  app.append(reconnect);
}

async function run(request: Parameters<typeof ask>[0], button?: HTMLButtonElement) {
  if (button) button.disabled = true;
  const reply = await ask<SessionState>(request);
  if (reply.ok) {
    render(reply.value);
  } else {
    const current = await ask<SessionState>({ type: "getState" });
    if (current.ok) render(current.value, "That did not work. Please try again.");
  }
}

void run({ type: "getState" });
