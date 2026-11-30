# Private AWS Docker demo setup

CMPE 281, Group 8. **Do not execute AWS steps while the authorized credit budget is $0.**
This is the recommended later deployment path for C1–C5. It uses one x86 EC2 host for API,
worker/model and nginx UI; PostgreSQL is RDS, MongoDB is Atlas, objects are private S3, and
alert mail uses SES. Local PostgreSQL/MongoDB containers are not part of this AWS option.
Read [safety rules and exact cost assumptions](../README.md) first. No ALB or public UI bucket
is needed. The private SSH workflow replaces the old public HTTP instructions.

## 1. Authorize and size before creating anything

Confirm the account is still Free, its credit balance/expiry, allowed instance types and region.
The planning candidate is **c7i-flex.large, 2 vCPU/4 GiB, x86**, in **us-west-2**. It is currently
listed Free-plan eligible but consumes credits and has not been tested for this AWS workload.
If memory/build pressure needs 8 GiB, review m7i-flex.large and its higher cost before changing
anything. Do not switch to ARM: current backup tooling is amd64. Do not upgrade the account,
activate advanced features, or launch a GPU instance to work around a restriction.

After separate authorization of a positive planning budget, set the three variables documented
in [the deployment guard](../README.md#deployment-guard) on the EC2 shell. Missing consent or a
zero budget blocks the scripts before installation/downloads. Console resource creation must
also wait for that authorization. An AWS budget email is an alert, not a hard cap.

## 2. Later resource plan

Use us-west-2 throughout; review the console estimate before confirming each creation.

| Resource | Private demo settings |
|---|---|
| EC2 | Amazon Linux 2023, x86_64, candidate c7i-flex.large; **30 GiB gp3**, baseline IOPS/throughput |
| Security group | **SSH 22 from My IP only**. No inbound 80, 8000, database or CARLA ports |
| Address | One public IPv4/Elastic IP for SSH; charged both in use and idle |
| Instance role | `autosound-ec2-role`, EC2 trust, [`iam-instance-policy.json`](../iam-instance-policy.json) scoped to the app bucket and SES |
| Metadata | IMDS response hop limit 2 so backend containers can use the instance role |
| RDS | PostgreSQL 16, **Single-AZ db.t4g.micro, 20 GiB gp2/gp3**, private access, database `autosound`; allow PostgreSQL only from the EC2 security group |
| Atlas | M0 in AWS Oregon if independently available; private password user, allow only the EC2 address `/32` |
| S3 | One uniquely named private app-data bucket; keep Block Public Access on; no public policy |
| SES | Verify the user's own privately chosen email for both sender and primary-owner recipient in Oregon; sandbox restrictions apply |

Place EC2 and the private RDS database/subnet group in the **same reviewed VPC**, with working
private routing and DNS resolution. The RDS security group must allow TCP 5432 from the EC2
security group; EC2 must permit the corresponding outbound connection. Keep RDS publicly
inaccessible. Do not assume that independently chosen default VPCs or security groups connect.

For this no-NAT design, the EC2 subnet needs an internet-gateway route and the instance needs
its assigned public IPv4/EIP for SSH and outbound access. Confirm VPC DNS and outbound access
to the resolver, HTTPS endpoints used by S3/SES and package/image downloads, and the database
ports advertised by Atlas. Atlas's allowlist must match this instance's actual outbound public
IPv4 `/32`. Review restrictive network ACLs and return traffic if used. These are outbound
requirements; keep inbound access limited to SSH from My IP and retain private database ports.

Do not enable Multi-AZ, provisioned IOPS, public RDS, NAT, ALB, paid email add-ons or extra logging
without a new cost review. Choose self-managed RDS credentials to avoid silently adding a
Secrets Manager subscription. Never store AWS access keys in `backend/.env`; use the instance role.
SES identity verification enables application alert delivery only. Budget-email recipients belong
to AWS Budgets separately; a budget notification is not evidence that SES alert mail works.

## 3. Code and private settings

Once the resource plan is authorized, SSH with the key pair scoped to this host. Clone the
public repository or copy only tracked source; never transfer local `.env`, databases,
`node_modules`, virtualenvs, datasets or private credential bundles. Record the deployed commit.
The setup wrapper can create `backend/.env` from the production template and stop, but does
so only after consent. Alternatively prepare the file locally and transfer it privately.

Populate [`backend.env.production.example`](../backend.env.production.example):

- `APP_ENV=production`, private RDS/Atlas URLs, the app bucket and `AWS_REGION=us-west-2`.
- Generate a new JWT with `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.
- Generate a Wi-Fi key with `python3 -c "from base64 import urlsafe_b64encode; import secrets; print(urlsafe_b64encode(secrets.token_bytes(32)).decode())"`.
- `CORS_ORIGINS=http://127.0.0.1:5173`; leave S3 endpoint overrides blank for AWS S3.
- The privately chosen own email as verified `SES_FROM_EMAIL`, `DEV_FAKE_EMAIL=false`,
  `DEV_FAKE_BACKUP=false`; use that same address in the primary owner-email mapping below.

### RDS certificate and verified database URL

During the later separately authorized window, obtain the official **Oregon RDS CA bundle**
and stage it before settings validation or installation. Use this same absolute path on the
host running preflight and on EC2. These are future staging commands, not authorized now:

```bash
sudo install -d -m 0755 /etc/autosound /etc/autosound/rds-ca
sudo install -m 0644 /private/staged/us-west-2-bundle.pem \
  /etc/autosound/rds-ca/us-west-2-bundle.pem
```

The bundle is a public CA certificate, not a private key. Directory mode 0755 and file mode
0644 allow the container's UID 10001 to read it. In the private settings file, use:

```dotenv
DATABASE_URL=postgresql+psycopg2://<percent-encoded-user>:<percent-encoded-password>@<actual-rds-dns-endpoint>:5432/autosound?sslmode=verify-full&sslrootcert=/etc/autosound/rds-ca/us-west-2-bundle.pem
```

Percent-encode the actual username/password and retain the actual RDS DNS hostname; an IP
substitute will not provide the required hostname match. `verify-full` checks both the trusted
certificate chain and hostname ([PostgreSQL 16 TLS documentation](https://www.postgresql.org/docs/16/libpq-ssl.html)).
The API, migrations and real `pg_dump` use this URL. Compose mounts the bundle read-only at
the identical path in `api` and `demo-data`, with `create_host_path: false`; a missing bundle
must fail rather than become a directory. Preflight requires a readable, parseable CA bundle
and verified TLS for non-loopback PostgreSQL targets.

Keep secrets in the private file with permissions 0600 and retain the Wi-Fi encryption key
securely. Run the **local-only** preflight before installing anything:

```bash
python3 infra/aws/validate_production_env.py backend/.env
```

It rejects placeholders, blank/default secrets, invalid Wi-Fi keys, duplicate settings and public
HTTP CORS origins without printing their values. The production application validates again.

## 4. Later install and private bootstrap

Only after the approved budget/consent variables are set and settings pass validation:

```bash
bash infra/aws/docker/setup_ec2_docker.sh
```

Docker Compose **2.24 or newer** is required. The installer pins 2.29.7 when absent and refuses
an older installed version. Optional `edge.env` entries use `required: false` so the first
API/frontend-only install can proceed without feed settings; the guard still requires and
validates that private file before either feed is enabled
([Compose environment-file options](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)).

For a reviewed prebuilt-image transfer, verify the archive checksum and load it on the host
first. Only in the authorized window, set `USE_PREBUILT_IMAGES=1` plus
`PREBUILT_BACKEND_IMAGE_ID` and `PREBUILT_FRONTEND_IMAGE_ID` to the independently recorded full
`sha256:<64 lowercase hexadecimal characters>` IDs. Retain the fixed tags
`autosound-backend:aws` and `autosound-frontend:aws`. Pass those variables on every setup run,
including feed startup. The guarded installer verifies both loaded tag IDs before feed controls
and uses `up --no-build --pull never -d`; missing/mismatched images fail with no fallback build
or image pull. Omitting the flag retains the normal build path. Consent, production settings,
CA staging and feed guards still apply; transferring images does not authorize AWS usage.

This installs/builds dependencies, migrates the schema and starts **API + frontend only**.
No public demo users, historical alerts, camera feed or position feed are created. With a new
empty database, initialize private accounts, cars, devices, alert types and the trained model.
The planned SES trial needs real owner-recipient configuration: first follow
[the private owner-email staging procedure](../SES_TEST.md), before the first bootstrap.
Map logical `owner@autosound.dev` to the same privately chosen own email used as the sender;
do not map both owners to one address. No actual address belongs in this repository, and no
SES verification or sending has been performed by this preparation. Then, only in the authorized window:

```bash
bash infra/aws/docker/compose.sh exec -T api \
  python -m app.db.bootstrap --initialize-empty-database \
  --owner-emails-file /app/backend/.local_bootstrap/owner-emails.json
bash infra/aws/docker/compose.sh restart api
```

The restart reloads the newly registered active model: the API initially started with an empty
database and must refresh that model state before readiness/classification checks. The bootstrap
refuses a nonempty application database. It writes random account passwords and
device keys to `/app/backend/.local_bootstrap/credentials.json` (0600), on the API's persistent
`private-bootstrap` named volume. Container recreation retains it; do not remove that volume
with `down -v` or a volume prune. Export a private offline copy without printing credentials:

```bash
umask 077
install -d -m 700 "$HOME/.autosound-private"
bash infra/aws/docker/compose.sh cp \
  api:/app/backend/.local_bootstrap/credentials.json "$HOME/.autosound-private/credentials.json"
sudo chown "$(id -u):$(id -g)" "$HOME/.autosound-private/credentials.json"
chmod 600 "$HOME/.autosound-private/credentials.json"
```

Keep both the volume and the private backup until credentials are securely retained. Do not print
their contents in logs/screenshots, commit them, or reuse development passwords. If a bootstrap
reports an uncertain database commit, preserve the prepared credential bundle and inspect the
database privately before retrying; never delete the only credential copy. Existing data must
use an explicit migration/admin process; bootstrap never overwrites it. It creates no historical
MongoDB alerts. This project's demo separately requires the 25 historical alerts and original
audio: follow [the reviewed historical import](../HISTORICAL_IMPORT.md), verify all 25 and its
idempotent repeat, then enable the replay feed for five new results. Keep email subscriptions
disabled during bulk verification; [the SES check](../SES_TEST.md) is a separate bounded phase:
Car 1 Emergency email only, one fresh Siren, confirm inbox/spam receipt, then disable email.

Keep the deployment variables in the current SSH shell. `docker/compose.sh` forwards them
explicitly through sudo for exec/cp/logs/ps/stop and the scoped `restart api` command. Use the
setup wrapper for builds/updates rather than direct `up --build`; other starts are refused.

## 5. Connect privately

On the laptop, keep this tunnel open:

```bash
ssh -N -o ExitOnForwardFailure=yes -i /private/path/key.pem \
  -L 127.0.0.1:5173:127.0.0.1:80 \
  -L 127.0.0.1:8000:127.0.0.1:8000 ec2-user@<ec2-address>
```

Open **http://127.0.0.1:5173**. Nginx forwards `/api/` to the API internally. External edge
clients on this laptop use `EDGE_API_URL=http://127.0.0.1:8000` through SSH and their private
registered device keys. Other machines need their own authorized tunnel; do not open API ports.
The backend binds the Docker network internally, but both published host ports bind 127.0.0.1.
Private S3 signed URLs still require internet connectivity in the browser and consume S3 usage.

## 6. Optional feeds and verification after authorization

Use private credentials from bootstrap (or F4 registration) in gitignored `infra/aws/edge.env`.
The supplied template contains placeholders, not working public keys. `EDGE_CLIENT=replay_client`
is the default: it replays bundled CARLA camera frames and telemetry with sound at the recorded
event, without a GPU or CARLA server. Set `EDGE_CLIENT=demo_client` for an illustrated virtual
car. Unknown selectors fail preflight; use the setup wrapper after a change, not a direct start.
Validate the private file locally:

```bash
python3 infra/aws/validate_production_env.py --edge-settings infra/aws/edge.env
```

Only after approving continuing request costs, rerun the wrapper with
the desired feed flags below. In replay, choose a
scenario to start its recording; Start/Stop route resume/pause it. A new scenario replaces the
previous recording. Sound capture/ACK happens at its event; classification is asynchronous.
This is recorded footage, not a live simulated vehicle. The local recordings are copied into the
backend image, so rebuild locally after source changes before claiming verification.

Replay sends a camera PUT up to every second while frames advance, and resends a still frame
every five seconds when idle/paused: about $0.018/hour active or $0.0036/hour idle at the reviewed
S3 request rate, before other usage. The virtual alternative sends every two seconds ($0.009/hour).
See [planning assumptions](../README.md#planning-costs-before-credits); no AWS activity is
authorized under the current zero-credit budget. `ENABLE_DEMO_DATA=1`
separately requests synthetic position history for seed-matching cars. Without `--refresh`,
existing positions and all alerts remain unchanged. Both feeds are off by default.
Pass desired feed flags on every rerun;
feeds omitted on a later setup run are stopped. Stop edge-demo before a real CARLA client uses
those devices. A live CARLA server's machine, map, graphics and hosting are a separate decision;
recorded replay requires none of those resources.

### Demo-day start, only after separate authorization

Finish the private bootstrap and the 25-alert historical import first. Check that a repeat
import inserts nothing **before** refreshing: the importer intentionally rejects changed
historical contents, including timestamps changed by the demo refresh.

Privately open `/app/backend/.local_bootstrap/credentials.json` in the API's persistent
bootstrap volume, as described in section 4. Copy the **actual** car ID, microphone ID/key and
camera ID/key into the matching `EDGE_*` settings in gitignored `infra/aws/edge.env`. Do not
assume the example IDs match a real database. Never paste keys into chat, commit them, or
record the credential screen. Retain mode 0600 on the file. Set `EDGE_CLIENT=replay_client`.

For the demo, replace the existing `DEMO_DATA_ARGS` line and add this exact acknowledgement
in that private file (no duplicate settings):

```dotenv
DEMO_DATA_REFRESH_ACK=I_UNDERSTAND_DEMO_DATA_REWRITE
DEMO_DATA_ARGS=--demo-only --refresh --live --offline 1 4
```

Replace `1` with the actual replay car ID and `4` with the intended offline demonstration car
ID if bootstrap IDs differ. `--offline` suppresses live synthetic points; it does not prevent
initial history creation. Run the local edge-settings validator above. The installer refuses
`--refresh` without the acknowledgement before installation or service changes, and the feed
checks the acknowledgement again before database access in production.

The following is a **future runbook command, not authorized to run now**. On the reviewed EC2
checkout, after the three deployment/cost/positive-budget variables from section 1 have been
separately authorized and set, start **both** feeds together:

```bash
ALLOW_AWS_DEMO_FEEDS=I_UNDERSTAND_REQUEST_COSTS \
ENABLE_EDGE_DEMO=1 ENABLE_DEMO_DATA=1 \
bash infra/aws/docker/setup_ec2_docker.sh
```

Start shortly before the demo. The position feed writes its route history on its first start
or with `--refresh`; every refresh start/container restart rebuilds only eligible marked demo
routes. It also retimes **all 25 original seed alerts, including Car 1's**, changing their alert
timestamps and latitude/longitude into a recent demo window. Real/replay positions, non-seed
alerts and F13 records/capture times remain unchanged. Models, predictions, audio bytes,
imported IDs and internal MongoDB import metadata remain intact; there are no added provenance
API fields or historical UI badges/notices. Route history alone becomes offline after 90 seconds;
`--live` keeps the other demonstration cars moving.
Keep bulk-check email subscriptions disabled, then use [the separate SES procedure](../SES_TEST.md).

Using private logins, check F4/F5 Wi-Fi/device commands, F11 edge status, F13 upload/process/audio,
C4 classification/alerts and F14 storage/backup. A successful HTTP request is not proof of physical
Wi-Fi changes or a real hardware reboot. Any real-store readiness call, upload, email, backup,
automated live verifier or continuously running feed consumes AWS usage; none is authorized
under the current zero-credit budget. Local production tests do not prove these AWS integrations.

## 7. Updates and cleanup after authorization

The agreed sequence is a trial and recording before December 2, followed by a fresh deployment
shortly before the presentation, retained through its end and then fully torn down. Start both
feeds shortly before each demo. This schedule does not authorize usage: approve each window's
duration and positive budget separately. Anusha's merge is pending. See
[the readiness checklist](../AWS_TEST_READINESS.md) for current local proof and pending AWS checks.

Record the current commit before update. Retain the private bootstrap volume and its offline
backup across recreation. Pull/review the desired commit, retain private settings, then rerun
the wrapper with the same consent and desired feed flags. Database migrations are forward-only;
checking out old code is not an automatic database rollback. Model activation/rollback belongs
to F8b after the artifact and model row have been verified.

Stopping EC2/RDS leaves billed disks, EIP, S3 and backups; RDS restarts after seven days. To end
usage, separately authorize and review teardown: stop feeds, export needed evidence privately,
terminate the owned EC2 instance, release its EIP, delete owned RDS and unwanted retained
snapshots, empty/delete the owned app bucket and remove the Atlas deployment if no longer
needed. Retained snapshots/objects continue to cost. Never bulk-delete unrelated resources.

Check every owned EC2 volume's delete-on-termination setting and confirm that no owned detached
EBS volumes remain after termination. For S3, an empty current-object view is insufficient when
versioning was enabled: review and remove owned object versions and delete markers, and list
and abort owned incomplete multipart uploads before declaring cleanup complete. Confirm the
bucket is empty across those views before deleting it. Perform these actions with a separately
authorized operator identity holding the necessary listing/deletion/abort permissions; do not
expand the application's instance-role policy for teardown. Retain only explicitly approved
backups/snapshots, record their continuing cost, and reconcile delayed billing after cleanup.
