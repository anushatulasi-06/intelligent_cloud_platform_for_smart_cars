# Prepare one future SES delivery check

CMPE 281, Group 8. **Preparation only. No AWS operations, credit use or email sending is
authorized now.** The agreed choice is the user's own privately chosen email as both sender
and primary-owner recipient in Oregon (`us-west-2`). No SES verification or sending has been
performed by this preparation. Keep the actual address out of the repository and recordings.

## Recipient configuration

Notifications are addressed to the database car owner's `User.email`. `SES_FROM_EMAIL` only
sets the sender. Private bootstrap otherwise uses placeholder owner addresses and creates no
subscriptions, so a successful model/replay check alone does not test email delivery.

Before the first bootstrap of a future empty database, prepare a private 0600 regular JSON
file, no larger than 4 KiB. For example, with non-deliverable example addresses:

```json
{
  "owner@autosound.dev": "privately-chosen-own-email@example.invalid"
}
```

Map the primary logical owner, `owner@autosound.dev`, to the same private address used for
`SES_FROM_EMAIL`. This owner owns Car 1 in a fresh standard bootstrap; confirm the actual car
mapping before testing. Omitted owners retain their defaults. Do not map both owners to the
same address: duplicate addresses are rejected. The JSON key is a logical bootstrap identity,
not an address to verify in SES. Replace the non-deliverable example value privately, keep
the file mode 0600, and never commit it or show it in a recording.

The bootstrap command accepts `--owner-emails-file /private/owner-emails.json` alongside
`--initialize-empty-database` and the existing private credentials-file option. It validates
the file before database access, keeps actual SQL login addresses and the 0600 credentials
bundle aligned, and preserves `bootstrap_identity` so car ownership and historical mapping
remain correct. It changes no passwords/roles, creates no subscriptions and sends no email.
Invalid/duplicate/colliding addresses and unsafe files are rejected. Nonempty databases remain
protected; this is not an existing-user email migration tool.

## Stage privately inside the future API container

Only after the separate deployment/credit authorization and guarded setup, a local private
file can be passed through stdin so its values do not appear in command arguments or logs:

```bash
bash infra/aws/docker/compose.sh exec -T api python -c '
import os, sys
p = "/app/backend/.local_bootstrap/owner-emails.json"
fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "wb") as stream:
    stream.write(sys.stdin.buffer.read(4097))
' < /private/owner-emails.json
```

The API image's application user owns the private bootstrap directory. Exclusive creation
refuses an existing file; do not overwrite it blindly. Use its container path with the
bootstrap option, then restart the API as documented in the setup guide. Never copy the
private credential bundle into public evidence or run development seeding to set an address.

## Bounded procedure for a later authorized trial

1. Verify the privately chosen own email identity in Oregon (`us-west-2`) for its sender and
   recipient roles. Budget notification verification is separate. Respect SES sandbox
   restrictions and keep the account on Free; stop for review if the service is unavailable.
2. Configure `AWS_REGION=us-west-2`, the verified `SES_FROM_EMAIL` and the private owner email
   mapping. Actual AWS settings use `DEV_FAKE_EMAIL=false`; local verification keeps it true.
3. Run historical import and the five replay/other regression checks with email subscriptions
   absent, disabled or `in_app`. Historical import itself never invokes notification delivery.
4. Sign in as the primary owner and enable email for **Car 1, Emergency only** (use the actual
   corresponding bootstrap car if IDs differ). Leave other email subscriptions disabled and
   check that the Emergency alert type is enabled.
5. Trigger one dedicated fresh Siren event as IoT Staff. Record the resulting processed clip
   and alert, then confirm receipt in the chosen address's **inbox and spam/junk folder**.
   Disable that email subscription before further scenarios, generic checks or a second run.
6. If delivery is not confirmed, stop and inspect configuration/logs; do not repeatedly trigger
   messages. API/alert success is not proof of delivery. Keep addresses and message contents
   out of shared screenshots/logs; retain only sanitized status/timing evidence.

This is one intended test event, not an exactly-once delivery guarantee: SDK retries, worker
lease races or an ambiguous service response can affect delivery. The current runtime has no
hard mail-count or credit cap. No part of this procedure has been executed against AWS here.
