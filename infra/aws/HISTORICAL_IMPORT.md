# Historical alerts and original audio

Author: Rishi Sheth. **Local preparation only. AWS actions, deployment and credit use remain
unauthorized.** The commands describing a cloud import are a later runbook, not permission to
execute them.

Anusha confirmed that the demo needs the original 25 historical alerts with playable audio,
followed by five new replay-scenario results. The private bootstrap still creates the users,
cars, devices and model; this importer never creates public development passwords or keys.

## Source and behavior

- The 25 fixture identities come from `backend/app/db/seed_data/alerts.json`. Only their
  matching WAVs are selected from the shared course folder; unrelated files are excluded.
- All 25 downloaded WAVs passed full payload/header/key/SHA-256 checks. They total
  **213,006,796 bytes**. Five files are approximately 41 MB and 1,285 seconds each; their
  complete original bytes are retained. The others are approximately 1–32 seconds long.
- The importer maps each fixture to the actual bootstrap car's plate/make/model and its
  private microphone. It preserves historical timestamps, IDs and classifications, creates
  linked processed F13 records, and remaps object keys to the actual car IDs.
- Historical classifications are supplied fixtures, **not new model predictions**. Typed
  provenance and UI notices distinguish these from the five newly processed replay records.
  No historical clip is reclassified and no historical alert email is sent.
- Local files, SQL mapping, existing Mongo identities and existing object bytes are checked
  before writes. Existing data is never replaced. Conditional object creation and unique
  identities support retries after partial progress; the operation is not cross-store atomic.
- The WAVs and path-bearing review manifest stay outside Git. No account details, addresses,
  private bootstrap bundle, environment file or credentials belong in shared evidence.

## File-only review

These commands access local files only, with no database or cloud requests:

```bash
python3 infra/aws/seed_audio_manifest.py --directory /private/course-wavs \
  --output /private/historical-review.json
python3 infra/aws/seed_audio_manifest.py --verify /private/historical-review.json
cd backend
python -m app.db.import_history --audio-directory /private/course-wavs \
  --manifest /private/historical-review.json
```

The last command defaults to validation with zero writes. Applying requires the explicit
reviewed manifest and either `--apply-local` or `--apply-cloud`. Local mode requires direct
local database/object-store targets and explicit local credentials. Cloud mode requires
production settings and the existing exact deployment/cost acknowledgements with a positive
approved credit budget **before any SDK client or database access**. A zero budget blocks it.

## Later authorized Docker import

After a separately approved cloud setup and private bootstrap, restart the API to load its
active model. Stage only the validated WAVs and a key/size/hash manifest in an application-user
owned private container directory. The reviewed manifest can omit local `file` paths: apply
compares its 25 keys/sizes/hashes against the specified current audio directory.

For copying with Docker, keep the destination directory owned by `autosound` and mode 0700;
copy only its contents into that existing directory. Staged course WAVs and the path-free
manifest must be readable by the application user. Do not make bootstrap or environment files
readable to other users or copy them with the audio. Check permissions before applying.

The application command is:

```bash
python -m app.db.import_history --audio-directory /private/staged-wavs \
  --manifest /private/staged-review.json --apply-cloud
```

When invoking it through guarded `compose.sh exec`, explicitly pass the three already
approved acknowledgement variables with `exec -e ALLOW_AWS_DEPLOYMENT -e AWS_COST_ACK
-e AWS_CREDIT_BUDGET_USD`; Docker does not inherit arbitrary client environment variables.
Never run the development seed in production. Enable the replay feed only after the 25-alert
baseline has been checked. A repeated import should insert zero objects, records and alerts.

The importer preserves each seed `record_id`, which the opt-in demo refresh uses to find
historical alerts. Complete import/repeat checks before starting `demo_data --refresh`.
Refresh intentionally retimes eligible seed alerts for the demo; F13 capture times, audio,
classifications, IDs and import provenance remain original. A subsequent importer apply
rejects those changed alert contents rather than overwriting them. Do not re-import to undo
a demo refresh. See [demo-day feed preparation](docker/SETUP.md#demo-day-start-only-after-separate-authorization).

## Local evidence and recording

`scripts/verify_local.py --historical-audio-dir ... --record-demo` keeps private bootstrap
accounts and verifies all 25 linked alerts/records, staff and owner permissions, and exact
signed audio bytes. It then checks five distinct new replay records and runs a local rehearsal
recording. `scripts/verify_production_local.py --historical-audio-dir ...` repeats historical
checks against the production images before/after replay and after real database restores.

One complete historical verification phase performs 75 authenticated audio downloads
(Cloud Staff, IoT Staff and the correct owner), streaming **639,020,388 bytes** with bounded
memory. Three phases stream about 1.92 GB; allow for this in later cloud transfer planning.

The optional recorder is designed to show C1–C5, short historical samples and all five audible
replay events. **The November 28 full local rehearsal passed:** 232.28 seconds, 26 scenes,
five new replay records, eight audible app-audio plays, H264/AAC export and no browser errors.
Its file and passing metadata are under `outputs/aws-readiness-nov28/recording-rehearsal-release/`.
Post-recording historical verification passed and temporary stores were removed. It is a
captioned local rehearsal, not EC2/SES proof; its backup UI uses simulated dumps, separate from
the production-image genuine restore checks. All 25 files are independently verified; the
video plays representative samples rather than all five 21-minute clips.
The persistent local-rehearsal label identifies the environment. Authentication and sensitive
dialogs are covered before recording; only selected application audio is captured, with no
desktop or microphone capture. The actual AWS trial/tunnel video remains a later task after
explicit authorization. SES delivery remains untested until that authorized setup.

## Verified local checkpoint

The historical follow-up passed **724 backend tests** in the final production image, all
**10 PostgreSQL migration tests** separately, and **18 offline infrastructure tests**. The
production run imported all 25 alerts/records and original WAVs, inserted zero additional
objects/records/alerts on repeat, and verified their signed bytes and owner restrictions before
replay, after five distinct new replay scenarios, and after actual database restores. Strict
SQL schema/data/index/sequence and MongoDB BSON/index comparisons passed; source data and
private login/device/Wi-Fi/model behavior remained intact, including privately configured owner
email identities. No SES delivery was attempted. All owned test resources were removed.

See [sanitized core evidence](evidence/historical-local-nov24.json). Full local evidence is in
`historical-local-nov24/final-image-unit/`, `native/` (earlier unit/migration/application checks;
its optional recording stage failed), and `final-production/` (complete production run passed). Failed video
attempts are retained as failures and are not deliverable demo videos. The historical follow-up
is on the review branch; main contains the earlier approved baseline `cd5b022`.
The later successful November 28 release rehearsal supersedes those failed recording attempts;
their evidence has not been overwritten or relabelled as passing.
