import type { Metadata } from "next";
import Link from "next/link";

import { Part, Prose } from "@/components/marketing/Prose";
import { contactEmail } from "@/lib/site";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Privacy" };

export default function PrivacyPage() {
  const email = contactEmail();
  return (
    <Prose
      title="Privacy"
      summary="We keep the least we can, never read email bodies, never sell data, and you can delete everything yourself."
    >
      <Part title="If you use Followthrough">
        <ul>
          <li>Your Google account email, to sign you in.</li>
          <li>
            For each tracked email: subject, recipient address (encrypted) and
            the links you track.
          </li>
          <li>
            Opens and clicks: the time and what kind of app it was. For link clicks, also the country and region. Never the IP address.
          </li>
          <li>Never the body of your emails.</li>
        </ul>
      </Part>
      <Part title="Gmail access">
        <p>
          Used for one thing: replacing your Sent copy with a clean one, so your
          own views are not counted. We do not read, scan or store the rest of
          your mailbox. You can disconnect in Settings at any time.
        </p>
      </Part>
      <Part title="If you receive a tracked email">
        <ul>
          <li>
            The sender can see that the email was opened or a link was clicked,
            and when.
          </li>
          <li>We do not build profiles of you or follow you across senders.</li>
          <li>If you click a link, the sender sees the country and region you clicked from. Nothing finer.</li>
          <li>
            Blocking images in your mail app stops open tracking. We never work
            around that.
          </li>
          <li>
            Want out, or think someone is misusing us?{" "}
            <Link href="/report-abuse">Tell us</Link>.
          </li>
        </ul>
      </Part>
      <Part title="If you join the beta list">
        <p>
          We keep your email, company and role, only to invite you. Ask and we
          remove it.
        </p>
      </Part>
      <Part title="Deleting your data">
        <p>
          Settings → Delete account removes your account and everything in it,
          for good. Backups age out within 14 days.
        </p>
      </Part>
      <Part title="Sharing">
        <p>
          We do not sell data or show ads. Link addresses may be checked against
          Google Safe Browsing to block harmful links. Locations are worked out on our own server, using data from{" "}
          <a href="https://db-ip.com">DB-IP</a>.
        </p>
      </Part>
      <Part title="Contact">
        <p>
          {email ? (
            <a href={`mailto:${email}`}>{email}</a>
          ) : (
            "A contact address will be listed here before the public launch."
          )}
        </p>
      </Part>
      <p className="text-sm text-mk-muted">
        Beta notice. Last updated 29 December 2026.
      </p>
    </Prose>
  );
}
