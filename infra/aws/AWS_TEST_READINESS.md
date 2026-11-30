# AWS trial readiness and credit planning

Author: Rishi Sheth. Reviewed baseline: `cd5b022`, now on main. **Review only; authorized AWS usage and credit
consumption remain $0.** This is a proposal, not permission to create resources, probe stores,
send email or deploy. No account balance, identifier, recipient or credentials are recorded.

## Current compatibility follow-up

The review stays on `fix/aws-local-safety-replay`; remote main is `cd5b022` and Anusha's
UI baseline is `origin/feature/deployment` at `e04f447`. No changes are committed directly to
main. Anusha will review and merge the branch after the requested corrections.

The entire frontend and the public alert/record response schemas now match her UI/API
baseline exactly. The extra F7 download line and F7/F12/F13 historical notices are removed;
her original native audio player remains. `import_provenance` is retained internally for
historical-import auditing, not added to ordinary public responses. Historical predictions
remain fixtures; the team recording explains their distinction from new loaded-model results.

Acknowledged `--refresh` again moves **all 25 seed alerts, including car 1's seven alerts**.
Original IDs, audio, classifications, import audit metadata and F13 capture records remain
intact. Actual replay/real positions and non-seed alerts are preserved. Only this feed's
eligible marked position routes are rebuilt. The production acknowledgement still fails
before database access. Import and verify idempotence before refreshing; an importer refuses
retimed contents rather than replacing them.

The current isolated application run passed **757 backend tests** (10 skipped), all **10 real
PostgreSQL migration tests**, historical25 signed audio checks and the full C1–C5 API/browser
walkthrough with five new replay/model results. **43 infrastructure tests** passed without
networking. The current-code production runtime also passed **757 tests** (10 skipped) and
`pip check`. The current production integration passed real PostgreSQL/MongoDB dumps and
restores, source-preservation checks, historical audio checks and refresh before/after replay.
Both phases retimed all 25 original seed alerts; the second included all seven on replay car 1
while preserving its entire position history and six non-seed alerts.

The new **275.80-second Group 8 team demo** passed: 32 scenes, five fresh model-linked replay
results and eight audible app-audio plays. F4 actually saves a disposable device with its key
concealed; F6, the new-alerts drawer and F12 Ack/Resolve are included. Full media decode,
audio timing, privacy checks, post-recording historical checks and owned-resource cleanup
passed. This is the corrected review-branch take, not a claim that main has been merged.

Review the [team MP4](../../docs/team-demo/CMPE281_Group8_C1-C5_Local_Demo.mp4) and
[sanitized current results](evidence/team-review-nov28.json). Full local logs/JUnit, original
capture and privacy-review frames are under `outputs/team-review-nov28/`.

The production test image overlays the current backend on the previously tested, locally
cached runtime (`7b0e82550c4e…`); its dependencies and backup tools are unchanged. The current
frontend is freshly built with the installed dependencies and packaged on cached nginx.
Build steps use `--network=none` and `--pull=false`. A fresh from-scratch package build was
not performed: the offline cold package-cache attempts were refused by missing network
access. This validates current code in the existing production runtime, not future unlocked
dependency downloads. Reverify if dependency versions or runtime packages change.

The final deployment review also fixes first-install Compose parsing when the optional feed
settings are absent; enabled feeds still require validated private settings before installation.
Real offline Compose parsing covers all profiles and the API/position-feed read-only RDS CA
mounts. Remote database preflight requires verified TLS and a readable, parseable CA bundle;
the URL, migrations and real backup tool retain the same certificate settings. The guides
now include VPC/internet-routing prerequisites and complete retained-volume/S3 cleanup.
An isolated PostgreSQL 16 TLS run also passed: trusted CA/hostname connection, rejection of
wrong CA and hostname, a genuine application `pg_dump`/`pg_restore` catalog check, and dump
rejection with either bad TLS setting. Its temporary keys, stores and archives were removed.
This proves the local client path; no RDS connection or AWS certificate download occurred.

All test services are disposable, network-isolated and use local stores/dummy AWS credentials.
SES is disabled. These results establish local readiness, not AWS connectivity, SES delivery,
regional eligibility, available credits or measured EC2 capacity. No AWS account has been
accessed during this follow-up and the current authorized AWS allowance remains **$0**.

## Confirmed team plan and remaining gates

Anusha has supplied the SES identity decision: use the account owner's chosen private email
as **both sender and primary owner recipient in Oregon (`us-west-2`)**. The actual address
stays outside Git. Verify it during the later authorized window, use `--owner-emails-file`
before empty-database bootstrap, and enable only car 1's intended email category for one
fresh test event. Confirm arrival in inbox/spam, then disable it before more bulk scenarios.
Budget-notification email verification is separate from SES verification.

Use a common Group 8 C1–C5 recording with neutral team captions. The current local recording
adds the F6 fleet dashboard, F12 Ack/Resolve, alerts drawer and a real saved F4 test device
with its one-time key concealed. It preserves Anusha's current UI. A later actual AWS take
uses the same team title with an explicit AWS environment label; never relabel a local take
as EC2 evidence. No new AWS recording or SES delivery is claimed now.

The sequence is two separately authorized windows: first a bounded trial with the recorded
backup demo and complete teardown, then a fresh presentation deployment on the evening of
December 1 or morning of December 2. Keep that second deployment through the end of the
presentation, start both simulator feeds shortly before presenting, and fully tear down
afterward. Exact presentation time/required uptime and each window's credit allowance still
need the account owner's decision. Neither window is authorized by a teammate's request.

Before starting AWS, Anusha must merge the reviewed revision and the owner must approve a
positive allowance/window. Only then check the active Free plan, eligible credit balance and
expiry, Oregon quota/capacity, and actual EC2/RDS/Atlas M0/S3/IAM/SES/tunnel settings. Prepare
private secrets, owner-email mapping and bootstrap device keys outside Git. Stop if the free
plan/service eligibility is insufficient; never upgrade to Paid or add paid services as a
workaround. Nothing in this packet authorizes cloud operations now.

## Earlier November 28 checkpoint

The pre-compatibility checkpoint at `a315410` passed 752 production-image backend tests
(10 skipped), 26 infrastructure tests, historical import, five new replay results and genuine
local database backup/restore. Its 232.28-second, 26-scene rehearsal used individual framing
and is superseded by the team recording. Its old refresh preserved seed alerts on the replay
car; that behavior is deliberately restored to all-25 retiming above. Preserve the old logs
as dated evidence, not as proof of the new tree.

The November 24 checkpoint passed 724 production-image tests (10 skipped), 10 separate
PostgreSQL migrations and 18 infrastructure tests. The older 646-test checkpoint remains
separate. See [historical/private-recipient evidence](evidence/historical-local-nov24.json) and
[the earlier refresh checkpoint](evidence/local-refresh-nov28.json). Full local logs are under
`outputs/historical-local-nov24/` and `outputs/aws-readiness-nov28/`; these contain no evidence
of an actual AWS deployment.

## One bounded two hour trial

After separate credit authorization, propose **Option B alone**: Oregon, one x86 `c7i-flex.large`,
30 GiB gp3, one IPv4, private Single-AZ RDS `db.t4g.micro`/20 GiB, available Atlas M0, private
S3 Standard and basic SES. UI/API use SSH. No GPU, ALB, NAT, public UI bucket or second cloud
DB. Keep [guards/private bootstrap](README.md#deployment-guard); no live commands are supplied here.

| Trial time | Work and exit condition |
|---|---|
| 0–30 minutes | Timer starts at first billable resource. Startup/private settings/bootstrap/tunnel. If readiness or eligibility fails by minute 30, abort into teardown. |
| 30–40 minutes | Real role/store checks and readiness; import the reviewed 25 historical alerts/audio, then check idempotence and signed downloads. |
| 40–60 minutes | C1–C5 role/UI walkthrough and five new replay results; C2 config/commands and C3 idempotency/processing/audio. Record the actual trial with audible clips, one camera/browser and sanitized evidence. |
| 60–75 minutes | Quiesce replay, one real backup, download/verify archives and restore into disposable local stores only. |
| 75–90 minutes | One intended verified-recipient SES test event, confirm receipt, finish role/failure checks and evidence. Stop feeds. SDK retries are not an exactly-once delivery guarantee. |
| 90–120 minutes | Remove owned resources, including IP/disks/database/snapshots/objects; handle Atlas separately. Verify cleanup; retain nothing without separate approval. |

Two hours is a stop target, **not a billing cap**: delays/retained resources cost extra. Stay until
cleanup is confirmed. Stopping EC2/RDS retains costs; RDS can restart after seven days. Logical
dumps exclude media/secrets/server roles and are not atomic across databases; retain a private recovery plan.

Anusha confirmed that the 25 historical alerts with playable audio are required in addition to
five new replay results. Their original WAVs have been downloaded and validated locally;
see [the safe historical import](HISTORICAL_IMPORT.md). Include their reviewed import and
signed-audio checks in the trial. No AWS upload has been performed.

## Credit estimate for review

Use **November 23, 2026 [README rates](README.md#planning-costs-before-credits), not fresh quotes**:
USD credit-equivalent usage before conditional benefits. Assumes resources last only the stated
duration. Recheck billing/proration, eligibility and allowances before approval.

For Option B, with `t` hours:

`fixed(t) = t × (0.08479 EC2 + 0.016 RDS + 0.005 IPv4 + (30 × 0.08 + 20 × 0.115) / 730)`

| Illustrative duration | Fixed resources | Camera PUT bound at 1/second | Subtotal before other usage |
|---|---:|---:|---:|
| 1 hour | $0.1122 | $0.0180 | $0.1302 |
| 2 hours | $0.2245 | $0.0360 | $0.2605 |
| 4 hours | $0.4489 | $0.0720 | $0.5209 |

Camera assumes continuous advancement; idle sends every five seconds, and this plan enables
the feed only during validation. The 1/4-hour rows are comparisons, not approved plans. An approved
8 GiB `m7i-flex.large` alternative adds the dated $0.01097/hour; never change size automatically.

For the two-hour trial, use these explicit additional planning bounds:

- **1,000 other PUT/LIST** and **20,000 GET/HEAD**: **$0.013**.
  `requests = 0.000005 × other_put_list + 0.0000004 × get_head`.
- **1 GB average S3 data**: **$0.000063**; retention/versioning is extra.
- **3 GB internet egress**: budget **$0.27**, without assuming unused shared free transfer.
  Three complete historical verification phases alone stream about 1.92 GB; media may be long.
- **One small SES email**, no attachments/add-ons: about **$0.0002**. Confirm Atlas M0 remains free.

With full historical-media checks, that is roughly **$0.54 before unmodeled items**. RDS CPU surplus, cross-AZ traffic, logs,
snapshots, retries, delays, retention and other account usage add cost. Propose **$1 credit per
two-hour trial plus a reserve** as contingency planning, not a cap/guarantee. It authorizes
nothing under the current $0 instruction.

For repeated trials, let `C` be currently available eligible credits, `R` a protected reserve and
`A` the reviewed per-trial planning allowance:

`planning_count = max(0, floor((C − R) / A))`

| Hypothetical credits, not an account balance | Illustrative 20% reserve | $1 allowances remaining |
|---|---:|---:|
| $10 | $2 | 8 two-hour trials |
| $20 | $4 | 16 two-hour trials |
| $50 | $10 | 40 two-hour trials |

These are **not guaranteed test counts**. A trial includes startup/validation/teardown, not one
unit test; local regressions consume no AWS credits. Expiry, restrictions, uncovered charges and
runtime/other usage reduce capacity. Credits do not extend the Free-plan period or make a cloud
trial consume zero credits. Reconcile actual usage and cleanup before approving another trial.

## Written decisions confirmed by Anusha

Anusha reviewed `cd5b022` and approved its merge; that exact baseline is now on main. She
confirmed Option B with the private SSH tunnel, fresh AWS/Atlas resources and the 4 GB
`c7i-flex.large` candidate with one API worker. This is her expected sizing, not a measured
cloud-capacity result. The 25 historical alerts/audio are required in addition to five new
replay alerts. SES verification is not complete; the owner will use one privately chosen email as both
sender and primary-owner recipient in Oregon. Her proposed sequence is a two-hour trial with full cleanup,
then a fresh deployment shortly before the demo, removed afterward. Canvas now lists the
demo/presentation on December 2; the presentation time and later deployment duration are not
supplied. Neither event has an authorized credit allowance.

Before either future cloud window, the owner must stage that chosen SES address privately,
the scheduled presentation time/required uptime, and a reviewed credit allowance for that window. Real cloud
resource settings, permissions and connections are established and verified only during the
authorized trial. Keep all credentials and account identifiers out of group text and evidence.

There is now a private `--owner-emails-file` bootstrap option: notification recipients come
from the actual car owner's database address, not `SES_FROM_EMAIL`. Configure that file
before the empty-database bootstrap and keep email subscriptions off during bulk checks.
[SES_TEST.md](SES_TEST.md) describes the separate one-event delivery procedure. No identities
have been verified and no real email has been sent by this preparation.

The account owner chooses the credit allowance after these decisions; a teammate's deployment
request does not authorize credit use. Current instruction prohibits all further AWS actions,
including read-only console/API work. This packet is preparation only.

## Evidence to capture during a later authorized trial

| Area | Pass evidence |
|---|---|
| Revision and private access | Tested commit recorded; ports restricted to SSH/tunnel; production preflight passes without printing secrets; private bootstrap remains private |
| Store/worker readiness | Public health 200 and authorized Cloud Staff readiness 200 with actual RDS, Atlas, S3, loaded model and live workers; expected 401/403 for other roles |
| C1 and access control | Correct owner-scoped dashboard/map/tracking/subscription behavior with current positions; cross-owner and staff-only access remains denied |
| C2 | Device registration and Wi-Fi configuration/command ACKs work; five recorded scenarios advance frames/GPS; capture cancellation and pause/resume behave as documented |
| C3/C4 | Each of five new replay clips has a processed record and linked loaded-model result; 25 imported classifications remain historical fixtures. Signed audio bytes match the input; scenario selection and model prediction are distinguishable |
| C5 and recovery | Real archive downloads have stable hashes and restore into fresh local stores; original cloud source preserved; active model/configuration and admin role checks pass |
| SES | One intended verified recipient receives the expected alert/test email; identity, role and sandbox configuration confirmed without storing addresses in public evidence |
| Completion | Sanitized UI screenshots/results; trial-owned resources removed and cleanup confirmed; actual credit usage reconciled when billing catches up before another trial |

The historical follow-up is implemented locally on the review branch; its evidence and rehearsal
are documented in [HISTORICAL_IMPORT.md](HISTORICAL_IMPORT.md).

Its production-image checkpoint passed 724 backend tests, 10 separate PostgreSQL migration
tests, 18 infrastructure tests, the complete 25-alert/byte-identical-audio import and five new
replay results, plus real backup/restore. The subsequent November 28 full local walkthrough
passed as described above. A real AWS/tunnel recording belongs to the later authorized work,
not to this local evidence.

Ready for a controlled AWS attempt means local evidence is green, the written configuration
choices are settled, the branch/revision is agreed, and the private configuration prerequisites
are available. It is not proof that real AWS connectivity works; the authorized trial establishes
that. Resource creation, chargeable probes and deployments still require the account owner's
explicit approval of the reviewed credit allowance. No deployment is authorized now.

## Primary references

- [AWS Free versus Paid account plans](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html): staying on an active Free plan protects against cash charges; service usage can still consume credits.
- [Current EC2 Free-plan instance eligibility](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html): includes the two x86 Flex candidates, not the original `t3.medium`.
- [AWS Budgets behavior](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html): notifications can lag usage and do not make the planning allowance a hard billing cap.
- [Public IPv4 pricing](https://aws.amazon.com/vpc/pricing/), [RDS PostgreSQL pricing](https://aws.amazon.com/rds/postgresql/pricing/) and [EBS pricing](https://aws.amazon.com/ebs/pricing/): recheck exact regional/configuration rates before any separately approved trial.

## Final-project closeout: Canvas checked November 28

This section records course requirements and preparation status, not a submission or permission
to deploy. Dates below are the current Canvas dates in Pacific time. No grades or private
account details are retained.

| Course item | Confirmed requirement | Current status |
|---|---|---|
| [Smart Cars / Option 2](https://sjsu.instructure.com/courses/1633357/assignments/7867844) | The project must be demonstrated on Amazon EC2; integrated team presentation includes PPTs and a scenario demo video | Local proof is complete; an actual authorized EC2 demo remains required. Recorded CARLA replay must stay labelled as replay |
| [Project demo and presentation](https://sjsu.instructure.com/courses/1633357/assignments/7867850) | **December 2, 2026, 11:59 PM**; 5 points; Canvas text/media/file submission | The current local team rehearsal is included. Team slides and actual EC2 scenario video remain pending. Confirm the actual presentation time; the deadline is not a meeting appointment |
| [Project Package and Report](https://sjsu.instructure.com/courses/1633357/assignments/7867846) | **December 11, 2026, 11:59 PM**; 4 points; programs, final report, demo videos and all project documents/code in the linked Drive folder | Final IEEE report, slides, current cloud video and final combined package still pending. Use December 11; the older project brief says December 16 |
| [Individual Deliverable 3](https://sjsu.instructure.com/courses/1633357/assignments/7867834) | UI/backend component implementation, unit demonstration and uploaded scenario video; AI work also needs model management/deployment | Canvas lists the individual ZIP and MP4 submitted November 11. The assignment is locked; these older files do not represent the current team build |
| [Individual Lab 2](https://sjsu.instructure.com/courses/1633357/assignments/7867839) | **December 2, 2026, 11:59 PM**; 5 points; separate Google App Engine/other-cloud lab screen recording plus DOC/PDF procedure/report with screenshots | A separate assignment, not satisfied by this Smart Cars AWS package. No cloud lab actions or submission performed in this review |

**Submission-location issue:** the final-package assignment's
[Drive link](https://drive.google.com/drive/folders/1Tk7mvjw8pY84G5YnUFEfuP1cGkFzSrna)
opens a folder titled **2025-Fall-CMPE281-Projects**, with **New disabled** in the school
account. It also appears in the course's previous-project-resources announcement. The correct
2026 Group 8 upload location/write access needs confirmation. Do not upload into a previous
team's folder. No access request, message or upload has been sent.

The [November 26 TA announcement](https://sjsu.instructure.com/courses/1633357/discussion_topics/5986881)
says code-on-video grading for Deliverable 3 is being clarified with the professor. It does
not establish a settled new rule. A short source-code and test-results segment is a sensible
recording precaution; it must be described as a recommendation. No exact video duration or
slide-count limit was found on the checked CMPE281 project pages.

### Report coverage required by Canvas

The final report must follow IEEE paper format and cover: introduction/motivation/objectives;
related work; cloud infrastructure and components; simulator implementation and connectivity;
SQL design/query algorithms and NoSQL big-data implementation; cloud functional services,
scalability and load balancing; GUI implementation; edge station design/simulation;
scenario-based application examples; and conclusions/lessons learned. Performance evaluation
and experiments are marked extra points. Canvas repeats a Section 5 heading: preserve both
the cloud-data and cloud-services topics when normalizing the report numbering.

Report the implemented single-host, single-API-worker architecture accurately. Nginx proxying
one API is not implemented multi-instance load balancing/autoscaling. Include its design and
limits; do not invent implementation or benchmark results or add paid infrastructure to fill
a report heading. Historical fixture probabilities and retimed demo display timestamps must
remain distinct from five fresh loaded-model predictions and actual capture times.

Tracked ownership is Pavan: C1; Rishi Sheth: C2 (device manager/Wi-Fi/simulator) and C3 (F13
device data); Anusha: C4/C5. Anusha's latest group instruction is to approve report content
before Pavan rephrases it. No finished final report/slides were found in the reviewed repo;
their current team draft and approval remain to be supplied/reconciled. This review does not
claim that no draft exists elsewhere. The requested code/docs refresh work is complete on
the review branch; demo-day AWS feed startup has deliberately not been executed.

### Record and save during the later authorized trial

Yes: capture a current integrated **screen recording**, keep the original take and verify the
export plays with audible scenario clips and narration. Include a concise architecture/commit
intro, private owner/IoT/Cloud role flows, C2 registration/Wi-Fi/command behavior, both feeds,
changing replay camera/GPS, five captured/processed sounds and model results, historical audio,
F13 linkage, model administration, database/storage/backup and real recovery evidence. Use neutral Group 8 framing throughout; present C1–C5 equally. Contribution notes for
individual grading belong in separate individual materials. Hide passwords, device keys, private settings,
bootstrap bundles, personal addresses, account identifiers and signed URLs before capture.
Recording the tested code/unit output briefly is recommended while the grading question is open.
The current local team demonstration saves a disposable F4 device with its one-time key
concealed, shows F6 and the alerts drawer, and uses real F12 Ack/Resolve controls. It uses the
common title **CMPE 281 Group 8 · Intelligent Cloud Platform for Smart Cars · C1–C5** without
individual ownership credits. Its opening, captions, filename and result identify local
services and recorded CARLA inputs. Authentication and credential dialogs remain hidden.

The verified export is [CMPE281_Group8_C1-C5_Local_Demo.mp4](../../docs/team-demo/CMPE281_Group8_C1-C5_Local_Demo.mp4):
275.80 seconds, 32 scenes, five fresh replay/model results and eight audible app-audio plays.
The backup UI is explicitly simulated; the separate current production-runtime test proves
genuine recovery. The older 232.28-second individual take remains archived as prior evidence.
After Anusha merges, confirm the merged application tree matches this tested tree; record
again if the merge changes behavior. The actual AWS/tunnel recording is still pending and
must use the same team title with an actual AWS environment label. Do not relabel this local
MP4. OBS/FFmpeg/FFprobe are installed; actual AWS window/audio/narration setup still needs its
short authorized preflight. No exact presentation start/end time is supplied yet.

| Save with the final team package | Purpose/status |
|---|---|
| Source ZIP + Git URL + exact commit + SHA-256 manifest | Prepare from tracked files; include model artifacts, dependency files, frontend/backend/edge source, tests and canonical setup guides |
| Final IEEE report and team slides (PPTX, optionally PDF) | Required team documents; still pending team draft/content approval |
| Current integrated demo MP4 + chapters/contribution notes | Required scenario evidence; actual EC2 recording still pending |
| Design documents/diagrams, API/schema reference and run instructions | Include/reconcile D1/D2 with the implemented system; the local Group 8 component-design PDF is available |
| Sanitized evidence: local/cloud environment label, tests, screenshots, audio hashes, recovery results | Local JSON/JUnit/UI evidence exists; actual cloud evidence remains pending |
| Trial start/end, cleanup checklist and reconciled usage record | Retain privately and sanitize any course-facing summary; not yet possible under the AWS hold |

Recovery files are a **separate private handoff**, not public submission attachments: genuine
PostgreSQL/Mongo archives with hashes; a media/object manifest and retained original media;
model/schema revision; and protected settings/bootstrap credentials/Wi-Fi encryption key.
The local test created, downloaded and restored real archives inside disposable stores, then
removed them. Host evidence retains verification/hashes/logs, not recoverable archive binaries.
Do not mistake those logs for a retained full backup. Sequential database dumps are not atomic
and do not contain S3 media, secrets or server roles.

### What remains before AWS and what the owner must supply later

1. Agree/review/merge the combined source revision and obtain the team's current report/slides.
   Retain the tested image identities. Some Docker/package dependencies are not fully locked;
   a fresh build with changed dependencies needs local re-verification before cloud use.
2. Confirm the real presentation time/required uptime and correct 2026 upload folder/write access.
3. Stage the chosen own-email SES sender/primary-owner recipient and retain generated private settings
   securely outside Git. The local capture rehearsal and storage-space check passed; finish
   the separate OBS window/audio/narration preflight before an authorized real-cloud recording.
4. Obtain explicit separate account-owner authorization for an allowance and time window.
   Current authorized AWS actions and credits remain **zero**; no account checks occur now.
5. Only in an authorized window: verify active Free plan, eligible/expiring credits, Oregon
   availability/quotas and Atlas M0; configure the agreed EC2/RDS/Atlas/S3/IAM/SES/tunnel setup.
6. Run the timed integration/recording/recovery plan above, save evidence/private recovery files,
   and verify complete cleanup and delayed usage before another approved trial.

Using the dated assumptions, one two-hour trial is about **$0.54 credit equivalent**, with a
proposed **$1 planning allowance plus reserve**, not a hard cap. A fresh deployment shortly
before the December 2 demo is a separate window whose uptime must be budgeted. No credits
are authorized for either window, and the current account balance has not been re-read.
