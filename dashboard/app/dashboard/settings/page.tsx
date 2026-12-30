import { DeleteAccount, DisconnectGmail } from "@/components/AccountActions";
import { LocalTime } from "@/components/LocalTime";
import { SuppressionList } from "@/components/SuppressionList";
import { apiGet, type Account, type Suppression } from "@/lib/api";
import { percent, ratioText } from "@/lib/labels";

const CARD = "rounded-lg border border-line bg-surface p-4";

export default async function SettingsPage() {
  const [account, suppressions] = await Promise.all([
    apiGet<Account>("/v1/account"),
    apiGet<Suppression[]>("/v1/suppressions"),
  ]);
  const { used, limit } = account.usage;
  const share = Math.min(100, percent(used, limit) ?? 0);
  const left = Math.max(0, limit - used);
  const connected = account.gmail.filter((mailbox) => mailbox.connected);

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <h1 className="text-xl font-semibold">Settings</h1>

      {account.tracking_disabled && (
        <p role="alert" className="rounded-lg border border-danger-line bg-danger-soft p-4 text-sm text-danger">
          Tracking is switched off for this account, so your emails are sent untracked and your
          tracked links are paused. Please contact support.
        </p>
      )}

      <section aria-labelledby="usage-heading" className={CARD}>
        <h2 id="usage-heading" className="font-semibold">
          This month
        </h2>
        <p className="mt-2 text-2xl font-semibold tabular-nums">{ratioText(used, limit)}</p>
        <p className="text-sm text-muted">
          tracked emails used on the {account.plan === "pro" ? "Pro" : "Free"} plan, since{" "}
          <LocalTime iso={account.usage.period_start} format="date" />
        </p>
        <div className="mt-3 h-2 overflow-hidden rounded-full bg-paper" aria-hidden="true">
          <div
            className={`h-full rounded-full ${left === 0 ? "bg-danger" : "bg-accent"}`}
            style={{ width: `${share}%` }}
          />
        </div>
        <p className="mt-2 text-sm text-muted">
          {left === 0
            ? "You have reached the limit. Emails still send normally, without tracking, until next month."
            : `${left} left. After that, emails still send normally, just without tracking.`}
        </p>
      </section>

      <section aria-labelledby="dnt-heading" className={CARD}>
        <h2 id="dnt-heading" className="font-semibold">
          Do-not-track list
        </h2>
        <p className="mb-3 mt-1 text-sm text-muted">
          Emails to these people are never tracked: no open tracking and no tracked links. Adding
          a domain covers everyone at that company.
        </p>
        <SuppressionList items={suppressions} />
      </section>

      <section aria-labelledby="gmail-heading" className={CARD}>
        <h2 id="gmail-heading" className="font-semibold">
          Gmail connection
        </h2>
        {connected.length === 0 ? (
          <p className="mt-1 text-sm text-muted">
            Not connected. Connect from the extension&apos;s popup so copies in your Sent folder
            are cleaned and your own views are never counted.
          </p>
        ) : (
          <>
            <p className="mb-3 mt-1 text-sm text-muted">
              Connected: {connected.map((mailbox) => mailbox.address).join(", ")}. Used only to
              replace tracked copies in your Sent folder with clean ones.
            </p>
            <DisconnectGmail />
          </>
        )}
      </section>

      <section aria-labelledby="delete-heading" className={`${CARD} border-danger-line`}>
        <h2 id="delete-heading" className="font-semibold text-danger">
          Delete account
        </h2>
        <div className="mt-2">
          <DeleteAccount />
        </div>
      </section>
    </div>
  );
}
