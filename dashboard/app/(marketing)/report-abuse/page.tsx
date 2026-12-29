import type { Metadata } from "next";

import { Part, Prose } from "@/components/marketing/Prose";
import { contactEmail } from "@/lib/site";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Report abuse" };

export default function ReportAbusePage() {
  const email = contactEmail();
  return (
    <Prose
      title="Report abuse"
      summary="Got spam, a scam or a harmful link that goes through us? Tell us and we will switch it off."
    >
      <Part title="What to send">
        <ul>
          <li>The link you received (copy it, don’t click it).</li>
          <li>Who sent the email, if you know.</li>
          <li>What’s wrong: spam, phishing, harassment, or something else.</li>
        </ul>
      </Part>
      <Part title="Where to send it">
        <p>
          {email ? (
            <a href={`mailto:${email}?subject=Abuse%20report`}>{email}</a>
          ) : (
            "A reporting address will be listed here before the public launch."
          )}
        </p>
      </Part>
      <Part title="What we do">
        <ul>
          <li>Disable the link, so it stops working for everyone.</li>
          <li>Turn off tracking for accounts that break the rules.</li>
          <li>Stop tracking emails to you, if you ask.</li>
        </ul>
      </Part>
    </Prose>
  );
}
