"""One-off trial of Sent-copy cleaning on a real Gmail mailbox.

Sends one tracked test email from a connected account, then replaces the Sent copy with a clean
one and permanently deletes the original. Prints every step so the result can be checked by hand.

    docker compose run --rm backend python -m scripts.trial_sent_copy \
        --from you@gmail.com --to other-inbox@example.com

Add --dry-run to send the email and show what cleaning would do without changing the mailbox.
"""

import argparse
import sys
import time
import uuid
from email import policy
from email.message import EmailMessage

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.security import derive_token, encrypt_address, hash_address, hash_token
from app.models import ConnectedAccount, Message, RecipientBinding, TrackedLink
from app.services.gmail import GmailError, client_for_account
from app.services.messages import mark_sent
from app.services.sent_copy import _find_original, build_clean_copy, clean_sent_copy, contains_token

DESTINATION = "https://example.org/trial-link?source=followthrough"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="sender", required=True)
    parser.add_argument("--to", dest="recipient", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    base = get_settings().public_base_url

    with SessionLocal() as db:
        account = db.scalar(
            select(ConnectedAccount).where(
                ConnectedAccount.external_account_id == args.sender.lower(),
                ConnectedAccount.refresh_token_encrypted.is_not(None),
            )
        )
        if account is None:
            print(f"No Gmail connection stored for {args.sender}.")
            print(f"Open {base}/v1/auth/google/gmail/connect in a browser first.")
            return 1
        gmail = client_for_account(account)
        print(f"1. Gmail access works for {args.sender}")

        message = Message(
            id=uuid.uuid4(),
            workspace_id=account.workspace_id,
            account_id=account.id,
            idempotency_key=f"trial-{uuid.uuid4().hex}",
            request_fingerprint="trial",
            subject_or_label="Sent-copy cleaning trial",
        )
        pixel_token = derive_token(message.id, "pixel")
        link_token = derive_token(message.id, "link:0")
        pixel_url, tracked_url = f"{base}/p/{pixel_token}.png", f"{base}/r/{link_token}"
        db.add(message)
        db.add(
            RecipientBinding(
                message_id=message.id,
                opaque_token_hash=hash_token(pixel_token),
                recipient_address_encrypted=encrypt_address(args.recipient),
                recipient_address_hash=hash_address(args.recipient),
            )
        )
        db.add(
            TrackedLink(
                message_id=message.id,
                position=0,
                token_hash=hash_token(link_token),
                validated_destination=DESTINATION,
            )
        )

        mail = EmailMessage()
        mail["From"] = args.sender
        mail["To"] = args.recipient
        mail["Subject"] = "Followthrough trial: Sent-copy cleaning"
        mail.set_content(f"This is a test email.\n\nTest link <{tracked_url}>\n")
        mail.add_alternative(
            '<div dir="ltr">This is a test email.<br><br>'
            f'<a href="{tracked_url}">Test link</a>'
            # The same image the extension adds: some mail apps skip a fully hidden one.
            f'<img src="{pixel_url}" width="1" height="1" alt=""'
            ' style="border:0;width:1px;height:1px"></div>',
            subtype="html",
        )
        sent_id, thread_id = gmail.send(mail.as_bytes(policy=policy.SMTP))
        mark_sent(db, message, source="observed")
        db.commit()
        print(f"2. Sent test email to {args.recipient} (Gmail id {sent_id}, thread {thread_id})")

        time.sleep(4)
        found = _find_original(gmail, args.recipient, pixel_token)
        if found is None:
            print("3. Could not find the sent email in Sent. Stopping; nothing was changed.")
            return 1
        original_id, raw, labels, _ = found
        print(f"3. Found it in Sent: id {original_id}, labels {labels}, {len(raw)} bytes")

        if args.dry_run:
            clean = build_clean_copy(raw, pixel_token, {tracked_url: DESTINATION})
            print(f"4. DRY RUN: clean copy would be {len(clean)} bytes;")
            print(f"   tracking image present in clean copy: {contains_token(clean, pixel_token)}")
            print(f"   tracked link present in clean copy:   {contains_token(clean, link_token)}")
            print("   Mailbox not changed.")
            return 0

        status = clean_sent_copy(db, message.id)
        db.refresh(message)
        print(f"4. Cleaning finished with status: {status} ({message.sent_copy_detail or 'ok'})")
        if status != "cleaned":
            return 1

        clean_labels, clean_thread = gmail.get_labels(message.clean_copy_provider_id)
        clean_raw, _, _ = gmail.get_raw(message.clean_copy_provider_id)
        try:
            gmail.get_labels(original_id)
            original_state = "STILL PRESENT (unexpected)"
        except GmailError:
            original_state = "deleted"
        print(f"5. Clean copy:  id {message.clean_copy_provider_id}, labels {clean_labels}")
        print(f"   same conversation as the original: {clean_thread == thread_id}")
        print(f"   tracking image in clean copy: {contains_token(clean_raw, pixel_token)}")
        print(f"   tracked link in clean copy:   {contains_token(clean_raw, link_token)}")
        print(f"6. Original:    id {original_id}, {original_state}")
        print("\nNow check Gmail: Sent should show ONE copy of the trial email, in one")
        print('conversation, with no "deleted message" bar and nothing in Trash.')
    return 0


if __name__ == "__main__":
    sys.exit(main())
