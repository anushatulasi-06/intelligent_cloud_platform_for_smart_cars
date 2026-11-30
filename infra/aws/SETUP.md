# Private AWS native API demo setup

CMPE 281, Group 8. Current AWS credit budget is **$0**: do not create resources, install on AWS,
probe stores, start feeds, send mail or upload audio. Use local tests only until separate deployment
and cost authorization. [Option B Docker](docker/SETUP.md) is the recommended later path.

Option A runs API/worker/model on EC2 with systemd, with managed RDS, Atlas, private S3 and
SES. The frontend now runs **locally on the laptop**, calling the EC2 API through SSH. This
replaces the old public HTTP S3 website architecture; `deploy_frontend.sh` refuses publication.
No UI S3 bucket, public API port or paid HTTPS infrastructure is created by this option. Public
hosting needs a separate HTTPS/authentication design and authorization.

## 1. Plan and settings

Read [the deployment guard, eligibility, rates and zero-credit boundary](README.md). Both
options use us-west-2, x86 Linux, a private Single-AZ PostgreSQL 16 db.t4g.micro with 20 GiB,
Atlas M0 if independently available, private S3 Standard app objects and SES. There is no ALB.
Use [Option B resource settings](docker/SETUP.md#2-later-resource-plan), except Option A needs
**20 GiB EC2 gp3** and no Docker metadata-hop change. Security-group inbound remains **SSH
22 from My IP only**; API 8000 must never be opened to the public.

Use the same reviewed VPC for EC2 and private RDS, with DNS/private routing and an RDS inbound
TCP 5432 rule from the EC2 security group. The no-NAT EC2 subnet needs an internet-gateway
route and the assigned public IPv4/EIP for SSH and outbound traffic. Allow DNS, required HTTPS
service/package endpoints and Atlas's advertised database ports; Atlas must allowlist this
instance's actual outbound public IPv4 `/32`. See the linked resource settings for outbound
and network-ACL checks. Keep database ports private and inbound EC2 access limited to SSH.

The planning EC2 candidate is Free-plan-listed c7i-flex.large (2 vCPU/4 GiB x86), not the old
unlisted t3.medium. It has not been AWS capacity-tested; review larger m7i-flex.large if measured
memory requires it. Listed eligibility does not mean zero credit consumption or guaranteed
regional quota. RDS “750 hours free for 12 months” refers to conditional legacy offers, not a
blanket allowance for this account. Follow the source-linked cost table in [README](README.md).

Prepare a private `backend/.env` using
[`backend.env.production.example`](backend.env.production.example), as described in
[Option B settings](docker/SETUP.md#3-code-and-private-settings). Use `APP_ENV=production`,
new random JWT/Wi-Fi secrets, real store configuration, explicit false fake-email/backup flags,
and `CORS_ORIGINS=http://127.0.0.1:5173`. Keep file permissions 0600.

Before preflight, follow [the RDS CA staging steps](docker/SETUP.md#rds-certificate-and-verified-database-url)
during the separately authorized window. Place the official Oregon RDS CA bundle at
`/etc/autosound/rds-ca/us-west-2-bundle.pem` on the validation host and EC2, with directory
mode 0755 and file mode 0644. Use the following private URL with percent-encoded credentials
and the actual RDS DNS hostname, not an IP substitute:

```dotenv
DATABASE_URL=postgresql+psycopg2://<percent-encoded-user>:<percent-encoded-password>@<actual-rds-dns-endpoint>:5432/autosound?sslmode=verify-full&sslrootcert=/etc/autosound/rds-ca/us-west-2-bundle.pem
```

The API, Alembic migrations and real `pg_dump` share this URL and readable CA file.
`verify-full` verifies the trusted certificate chain and server hostname
([PostgreSQL 16 TLS documentation](https://www.postgresql.org/docs/16/libpq-ssl.html)).
Preflight rejects non-loopback PostgreSQL targets without verified TLS or a readable,
parseable CA bundle. No CA download or staging is authorized under the current hold.
Then validate locally, before running the installer:

```bash
python3 infra/aws/validate_production_env.py backend/.env
```

Use the user's own privately chosen email as both SES sender and primary-owner recipient in
Oregon. Configure `SES_FROM_EMAIL` and the private owner-email file consistently. Actual SES
verification and sending remain unperformed; this is separate from AWS Budgets email.
Neither a budget notification nor fake local mail proves SES delivery.

## 2. Later guarded API installation and bootstrap

After separate authorization, set all three deployment/cost/budget variables from the
[guard instructions](README.md#deployment-guard), then run from the reviewed source checkout
on EC2 as ec2-user:

```bash
bash infra/aws/setup_ec2.sh
```

The script first validates settings, then installs Python 3.12 and backup tools/dependencies,
migrates PostgreSQL, and starts one `autosound-api` systemd worker bound to **127.0.0.1:8000**.
It never creates public demo accounts. Before the first bootstrap, prepare the private owner
recipient file described in [SES preparation](SES_TEST.md), mapping logical
`owner@autosound.dev` to that own email; do not substitute a development address or map both
owners to the same address. Initialize a new empty database privately:

```bash
cd backend
.venv/bin/python -m app.db.bootstrap --initialize-empty-database \
  --owner-emails-file "$HOME/.autosound-private/owner-emails.json"
cd ..
SKIP_PULL=1 bash infra/aws/deploy_backend.sh
```

Private random account/device credentials are written to `.local_bootstrap/credentials.json`
inside `backend`, with mode 0600. The guarded deploy command restarts the API so it reloads
the newly registered active model; `SKIP_PULL=1` retains the reviewed source revision. Keep a
secure private copy and sign in with those credentials. Bootstrap also
registers the trained model, alert types, cars and devices, and refuses nonempty application
stores. It creates no historical MongoDB alerts/audio. Do not run the development seed in
production or retain its public passwords/device keys.

The agreed demo requires a separate import of 25 historical alerts/audio before five fresh replay
results. Follow [historical import](HISTORICAL_IMPORT.md), using the validated source WAVs and
reviewed manifest; no automatic Drive download or S3 upload is part of setup. Leave email
subscriptions disabled through bulk checks, then follow [the separate SES trial](SES_TEST.md):
Car 1 Emergency email only, one fresh Siren, confirm inbox/spam receipt, then disable email.

## 3. Private frontend and SSH tunnel

On the laptop, install frontend dependencies/build locally using the repository's supported
Node version (22.12+ or 24), then keep this tunnel open:

```bash
ssh -N -o ExitOnForwardFailure=yes -i /private/path/key.pem \
  -L 127.0.0.1:8000:127.0.0.1:8000 ec2-user@<ec2-address>
```

From the laptop's repository checkout:

```bash
cd frontend
npm ci
VITE_USE_MOCK=false VITE_API_BASE_URL=http://127.0.0.1:8000 npm run build
npm run preview -- --host 127.0.0.1 --port 5173 --strictPort
```

Open **http://127.0.0.1:5173**. This private local preview is suitable for a reviewed class demo;
it is not a public production web server. The remote API allows this precise loopback origin.
Use the same source revision for frontend and backend. Signed private S3 media URLs still use
AWS and consume storage/request/transfer usage when used.

## 4. Later optional feeds, checks and updates

Use [Option B private edge settings and verification guidance](docker/SETUP.md#6-optional-feeds-and-verification-after-authorization).
For native deployment, the corresponding optional services are `autosound-edge` and
`autosound-demo-data`. They require explicit feed cost acknowledgement and enable flags on
setup runs; omission stops/disables a previously enabled feed. Without `--refresh`, position
history preserves existing history and all alerts. For demo-day refresh, follow the private
device-key and `DEMO_DATA_REFRESH_ACK` steps in the linked Docker guide, using the same
`DEMO_DATA_ARGS=--demo-only --refresh --live --offline 1 4` (replace IDs as required).
After separate deployment/cost/positive-budget authorization, the native equivalent to start
both feeds is:

```bash
ALLOW_AWS_DEMO_FEEDS=I_UNDERSTAND_REQUEST_COSTS \
ENABLE_EDGE_DEMO=1 ENABLE_DEMO_DATA=1 \
bash infra/aws/setup_ec2.sh
```

Do not run this under the current zero-credit hold. Start shortly before the demo: every
refresh service restart rebuilds eligible routes marked as owned by the position feed and
retimes all 25 original seed alerts, including Car 1's alert timestamps/latitude/longitude.
Real/replay positions, non-seed alerts and F13 records remain unchanged. Complete historical
import/repeat checks before refreshing. In private `infra/aws/edge.env`, `EDGE_CLIENT=replay_client`
is the default, matching the Docker option. It plays bundled recorded CARLA frames/telemetry,
needs no GPU/server, and captures audio at the recording's event. Choose a scenario first;
Start/Stop route then resume/pause playback. Set `EDGE_CLIENT=demo_client` for the illustrated
virtual car. The shared preflight rejects unknown selectors before service changes; rerun the
guarded setup with the desired feed flags after changing the private file.

Replay camera PUTs occur up to every second while frames advance and every five seconds while
idle/paused (about $0.018/$0.0036 per hour at the reviewed rate). The virtual alternative keeps
its two-second camera (about $0.009/hour). These exclude other usage and are planning assumptions,
not spending caps; no AWS activity is authorized at budget zero. Live CARLA, unlike replay, needs
a separately reviewed simulator machine and private device keys through an SSH API tunnel.

After authorization, `deploy_backend.sh` checks consent and production settings before git
pulls, dependency changes, migrations and service restarts. It does not seed accounts. Retain
private settings and review forward-only migrations before updates/rollback. External checks,
readiness probes, automated live demos, mail and backups all consume AWS usage and are
blocked by the current zero-credit instruction.

The agreed plan is a trial and recording before December 2, then a fresh deployment shortly
before the presentation, retained through its end and fully torn down afterward. Start both
feeds shortly before each demo. Each window still needs separate cost/deployment authorization;
Anusha's current merge is pending. Follow [readiness](AWS_TEST_READINESS.md) for current proof.

Stopping services or EC2 is not teardown. EBS/EIP/RDS storage/S3/backups remain billed; RDS
restarts after seven days. Follow the [reviewed cleanup plan](docker/SETUP.md#7-updates-and-cleanup-after-authorization)
and the retained-cost explanation in [README](README.md#planning-costs-before-credits).
Confirm owned detached EBS volumes are removed, not just the terminated instance. S3 cleanup
must cover object versions/delete markers and incomplete multipart uploads as well as current
objects. Use separately authorized operator permissions for listing/deletion/abort operations;
do not broaden the app's instance role. Verify these retained-resource checks and delayed
billing before declaring teardown complete.
