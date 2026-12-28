# OMNI

For a controlled engineering pilot, start with the [local setup, readiness audit and first-session guide](PILOT_READINESS.md).

OMNI is an AI-powered UX testing prototype. It evaluates screenshots using Gemini and explores live websites with a first-time-user persona using Playwright and Gemini BYOK.

## Features

- Persona-based screenshot and live website evaluation
- Screenshot analysis with Gemini
- Evidence-based findings with severity levels
- Structured JSON reports

## Project structure

```text
OMNI/
|-- Backend/
|   |-- app/                 # API routes, schemas, and storage
|   |-- agents/              # Screenshot evaluation and exploration logic
|   |-- personas/            # Shared persona definitions
|   |-- screenshots/         # Sample and uploaded evidence
|   |-- results/             # Reports and saved exploration sessions
|   |-- screenshot_meta/     # Uploaded screenshot metadata
|   |-- tests/               # Python tests
|   |-- main.py              # Screenshot evaluation CLI
|   |-- explore_website.py   # Live exploration CLI
|   |-- review_saved_run.py  # Saved-run review CLI
|   |-- flow_coverage.py     # Flow coverage logic
|   |-- flow_catalog.json   # Known flow definitions
|   |-- PRESENTATION.md      # Demonstration guide
|   |-- .env                 # Backend credentials (not committed)
|   |-- .env.example         # Configuration template
|-- Frontend/                # OMNI UI, styles, and UI checks
|-- requirements.txt         # All Python runtime and test dependencies
|-- start.ps1                # Start the API and serve the frontend
|-- README.md
```


## Setup

1. Clone the repository:

   ```bash
   git clone https://github.com/umar967/OMNI.git
   cd OMNI
   ```

2. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   ```

   On Windows PowerShell:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

3. Install the dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

4. For dashboard use, save your Gemini model in Settings and supply your API key
   for the evaluation. For CLI use, supply your own `GEMINI_API_KEY` via the
   local process environment. `Backend/.env.example` documents optional settings.

## Usage

Complete [account setup](#local-postgresql-and-account-setup) before first use. Run these commands from the OMNI repository root. Start the workspace with `./start.ps1` and open http://127.0.0.1:8000/.

To run a persona-based UX evaluation:

```bash
python -m Backend.main
```

By default, `Backend/main.py` evaluates `Backend/screenshots/signup.png` using the older-user persona and writes the result to `Backend/results/cli_report.json`. Use `--persona`, `--screenshot`, `--task`, and `--output` to override these defaults; run `python -m Backend.main --help` for details.

## Report format

Each finding includes:

- The UX issue and category
- A severity level (`Low`, `Medium`, or `High`)
- An explanation of its impact on the persona
- Visible evidence from the screenshot
- A practical recommendation

## Live first-time-user exploration

Start the website locally, then run:

```powershell
python -m Backend.explore_website --url http://127.0.0.1:5173/ --max-actions 40
```

The runner loads `Backend/personas/first_time_user.json` and uses Gemini to choose each
next action from the current viewport, with previous actions and observations as
memory. It highlights the target and continues automatically; no Enter prompts.
By default, each decision and the final review use the Gemini API. Successful
requests have no artificial spacing. Action requests use a 30-second HTTP timeout;
final reviews use 60 seconds. Temporary network/server failures get one retry
after two seconds, with SDK retries disabled to avoid nested retry loops.
Quota errors are retried only when the API supplies a retry delay of at most
10 seconds; longer or unspecified waits stop promptly and preserve history.
A model failure skips the final review to avoid immediately hitting the same
failure again. Use the saved-run reviewer later to review preserved interactions.
Set `GEMINI_MODEL` to a model available to your key. Optional settings are
`GEMINI_ACTION_TIMEOUT_SECONDS`, `GEMINI_REVIEW_TIMEOUT_SECONDS`, and
`GEMINI_MAX_RETRIES` (retries after the first attempt, default and maximum 3; replaces GEMINI_MAX_ATTEMPTS). The old
`GEMINI_REQUEST_SPACING_SECONDS` setting is no longer used. Testing Deck activity
logs show Gemini attempts and retry waits. These are per-request HTTP timeouts,
not a guaranteed deadline for the entire browser session.

Local CPU sessions use a compact action prompt and a smaller experience-review
schema. The browser still executes actual actions and records before/after DOM
observations; prompts omit entered field values and avoid offering already-filled
fields again. Local decisions allow 140 output tokens and feedback 500, and the
activity log includes model input/output token counts. The default session is
four interactions; blocked actions and repeated ineffective actions move to review.
Local feedback focuses on the impression, a helpful aspect and an improvement;
it does not generate a separate defect inventory. Missing or unsupported feedback
is shown explicitly rather than presented as a successful zero-issue evaluation.

Live reports summarize interactions performed, persona comments, helpful aspects,
and suggested improvements. Evidence displays real before/after viewport PNGs
captured during each browser action, with an amber outline on the target and
password/file inputs masked. Click an image to open its full size. Capture failure
does not discard interaction history. Older runs without PNGs show an explicit
missing-screenshots message; screenshots are never reconstructed from DOM logs.
Screen recording is not implemented yet. Screenshots are browser evidence only;
the current local persona still chooses actions from live DOM observations.

No feature template is required for a live task. Set the starting URL, select a
persona, and enter a concrete action with a stopping condition in Task or
instructions, for example: "Add Studio Headphones to the cart, confirm the item
appears, then stop before checkout." Starting at the product/catalog page reduces
navigation steps. The explicit task overrides the persona's default goal; persona
traits determine the perspective. Same-site navigation and reversible add-to-cart
actions are supported. Account submissions, payments and external navigation
remain outside the current runner's scope. Select enough interactions for the
route; the limit is not a guarantee of task completion.

For dashboard evaluations, open Settings, enter a Gemini model ID enabled for your key,
and save the configuration. Enter your key there once per tab session. Evaluations reuse the key for 30 minutes after saving. Reloading, closing the tab, opening the account screens, or removing the key ends that credential session.
CLI evaluations use your local process environment (`GEMINI_API_KEY` and optionally
`GEMINI_MODEL`). To repeat a completed run's review without replaying actions,
run `python -m Backend.review_saved_run --run Backend/results/exploration_<timestamp>`.

Every run creates a separate `Backend/results/exploration_<timestamp>/` folder containing
`persona.json`, `history.json` (before/after observations, decisions, execution
errors and measured changes), and `report.json` (candidate findings with evidence
step numbers, flow assessments, coverage gaps and testing limitations).
The main feedback is in `persona_feedback`: `overall_impression`,
`what_worked_well`, `difficult_moments`, and `suggested_improvements`.
Comments use the persona's voice and cite executed steps plus an exact recorded
label or text excerpt. `findings` contains optional concrete issues, so an empty
findings list can still accompany useful experience feedback. Reactions are AI
inferences, not measured human feelings. Reference checks exclude comments with
missing steps or unmatched quotes; they cannot prove a reaction or recommendation
is correct. Exclusions are recorded under `review_validation`.
Use the saved-run reviewer to generate this format from an existing history
without repeating browser actions. A broader feedback report can take longer on
a CPU; this does not make unvisited flows tested.
The `coverage.flows` section is generated directly from browser observations,
even when the model's final issue review fails. Each flow is marked `confirmed`,
`attempted`, `blocked`, or `untested`, with step numbers to inspect in
`history.json`. The run also saves a copy of `flow_catalog.json` so the coverage
rules used for that run remain available. These rules currently describe the
OMNI TestLab site; update them if testing another website. They do not direct
the persona's actions.
Ctrl+C stops exploration and attempts a final review of the saved partial run.
An API failure preserves the recorded evidence and reports the failure.

The persona chooses its own route. The action limit bounds exploration, not
coverage: this is not a guarantee that all flows or issues were discovered.
Account submissions and checkout are blocked; account testing needs a dedicated
test setup. External navigation and new tabs are not explored. This version reads
viewport DOM text and controls only; it does not assess visual contrast/layout,
traverse iframes/shadow DOM, record video, or measure human experiences. Findings
are hypotheses for review against the saved evidence. A successful browser action
does not prove that a user flow completed. DOM observations may miss delayed or
purely visual changes. Automation failures are recorded separately from findings.

## Security

Keep API keys and other credentials in `Backend/.env`. Do not place secrets directly in source files or commit them to the repository.

## Using the D:\FYP\OMNI working folder

This folder is the active local project. Run `./start.ps1` from here and open http://127.0.0.1:8000/. The optional evaluation target is maintained outside this repository and can be started separately on port 5173.

All Python features, configuration, tests, and saved data live under `Backend/`. The API and CLI share its `personas/`, `screenshots/`, `results/`, and `agents/` folders. Persona edits preserve extra behavioral fields. API projects, review plans, and execution state are stored in `Backend/projects/`, `Backend/plans/`, and `Backend/runs/` as needed. `OMNI_DATA_DIR` can override the API data root for an isolated workspace. `Frontend/` contains only the OMNI interface and its JavaScript checks.

Reports Library includes both screenshot evaluations and Backend/results/exploration_*/report.json. Exploration reports show recorded persona feedback, candidate observations, flow coverage and sanitized before/after history. Failed or incomplete reviews are labeled accordingly. Browser cookies, browser_state.json and entered field values are not served to the frontend.

`Backend/.env` is the single local environment file and is loaded without exposing its key to the frontend. Dashboard runs require an engineer-supplied key even when a CLI key exists. A configured key does not establish that the model is currently available or its quota is sufficient. Testing Deck defaults to **Live persona session**: enter the target URL and task, select a persona and interaction limit, review the criteria, then start. Chrome opens a fresh session, the persona chooses real actions from the live DOM, and Reports Library shows first-person experience feedback with recorded evidence. Screenshot review remains available as a separate method. Google Chrome must be installed. Sessions cannot currently be paused. Account submissions, password entry, payments and external navigation remain blocked, so a signup task can inspect and interact with safe form fields but cannot complete account creation. Feedback is a simulated persona perspective, not a human participant's testimony.

Run all Python tests from the repository root with `.venv/Scripts/python.exe -m unittest discover -s Backend/tests -t . -v`. The API uses `Backend.app.server:app`; `start.ps1` sets the correct working directory.

### Persona-ready observations (Milestone 1)

The CLI and live runner share `Backend/explore_website.py:observe()`. Each control
now includes a viewport-relative `bounding_box` in CSS pixels, normalized center
coordinates and viewport intersection fraction in `viewport_position`, computed
`style` (font size, foreground and background colors), `visibility`, and
`label_metadata`. The observation also records the viewport width and height.
Existing names, disabled states, password redaction, options, and numeric control
IDs are preserved. IDs identify handles within one observation, not across steps.

The existing viewport and open-dialog filtering remains in effect. Visibility
metadata is not an occlusion or actionability test: transparent controls remain
included under the existing rules, with ancestor opacity recorded separately.
Colors are raw computed CSS values; transparent backgrounds are not composited
and no contrast or prominence score is inferred. Persona filtering comes next.

`Backend/tests/test_observation.py` exercises local HTML in headless Chrome,
including geometry, labels, stable snapshots, target identity, scrolling, hidden
and disabled controls, and dialogs. It makes no model or network requests.
Set `OMNI_TEST_BROWSER_CHANNEL` to another installed Playwright browser channel
if needed (an empty value uses bundled Chromium).

### Universal Persona Foundation (Milestone 3)

Built-in and custom personas now share a versioned Pydantic schema and resolver.
The existing persona API and frontend remain compatible; structured requests are
also accepted. `GET /api/personas/schema` supplies the future builder contract,
and `POST /api/personas/validate` returns normalization and capability diagnostics.
See [the foundation contracts and compatibility guide](Backend/persona_engine/README.md).
This milestone adds no behavioral simulation or fitted human calibration.

### Independent Task Outcome Verification

Live API plans accept an optional developer-authored `task_contract`; the CLI
accepts `--task-contract`. Deterministic DOM checks support configured product
listing, product search and exact single-product cart endpoints. Execution,
task outcome and review statuses are separate. Tasks without a supported endpoint
remain unverified regardless of model claims. See [configuration and limitations](Backend/TASK_OUTCOMES.md).

## Separate OMNI-TestLab folder

OMNI-TestLab lives outside this repository, for example at `D:\FYP\OMNI-TestLab`.
OMNI runs at `http://127.0.0.1:8000`; TestLab runs separately on port 5173.
Start the existing external TestLab project in another PowerShell terminal:

```powershell
cd D:\FYP\OMNI-TestLab
npm install
npm run dev -- --port 5173
```

For a fresh setup, clone `https://github.com/umar967/OMNI-TestLab.git` into a
sibling folder, not inside OMNI. TestLab is not a Git submodule of this repository.
Testing Deck connects through its URL and can also target other websites.
Dependencies for OMNI are maintained in the root `requirements.txt`;
`Backend/requirements.txt` remains a compatible entry point.

## Local PostgreSQL and account setup

Use Docker Desktop with Linux containers. Run these commands once from the repository root after installing requirements. Stop evaluations before importing.

```powershell
.\.venv\Scripts\python -c "import secrets,pathlib; p=pathlib.Path('.omni-db'); p.mkdir(exist_ok=True); f=p/'password'; f.exists() or f.open('x').write(secrets.token_hex(32))"
docker compose up -d --wait db
.\.venv\Scripts\python -m Backend.database
.\start.ps1
```

The local database listens on 127.0.0.1:55432. Keep the ignored .omni-db directory private and back it up securely with the Docker volume and workspace. The importer applies Alembic migrations and compares each JSONB record to its original before enabling PostgreSQL. Repeat the import after offline use to refresh all records. The app role has read, insert and update access to workspace_documents.

Files still determine which records exist and are the recovery source. The API writes atomic JSON first and syncs PostgreSQL on writes and reads. Browser state, histories, research data and binary evidence stay on disk. Direct database edits are unsupported. If Docker is unavailable the app reads JSON and retries PostgreSQL after 30 seconds. To force file-only mode set $env:OMNI_STORAGE = "json" before starting the server. Custom OMNI_DATA_DIR workspaces remain separate.


Before the first sign-in, run `.\.venv\Scripts\python -m Backend.database.accounts` in a local terminal. Choose an Admin password and a separate engineer email and password for the existing workspace. Use an unregistered email. Open http://127.0.0.1:8000/ and sign in with Admin or your engineer email. Public signups create isolated engineer workspaces under `Backend/workspaces/`. Keep passwords in a password manager. There is no self-service password reset.

Account sign-in requires PostgreSQL, including when document storage uses JSON fallback. Run a single local server process. Its HTTP-only sessions expire after eight hours or on restart. Suspension revokes engineer sessions and allows existing evaluation jobs to finish. The admin page exposes account status and aggregate counts. These local application roles do not restrict access by someone with direct operating-system or database access.

### Relational workspace tables

Run `python -m Backend.database` with evaluations stopped to apply migration 0003, grant application permissions and rebuild the relational records. Restart the API afterwards. Refresh the public schema in HeidiSQL. The users view omits account hashes. Join users.workspace to workspaces.id. All record links use the workspace plus the local identifier.

Projects and personas link to test_plans, which own test_cases. Evaluation_runs reference plans. Reports can link to a run, persona and project. Reports own findings, task_objectives, feedback and interactions. Observations and evidence reference an interaction and phase. Positions start at one and follow the saved array order. Missing historical links stay NULL. Feedback finding_index is the original zero-based index. Screenshots contains uploaded image metadata. Browser evidence files remain relative to the exploration's evidence directory.

The API keeps atomic JSON recovery files and workspace_documents for compatibility. Typed columns supply common application fields. Nested and provider-specific content remains in JSONB. Dashboard writes and CLI report saves synchronize relational records. History metadata refreshes when a report is saved or read. The original journal remains authoritative for dispatch, and full browser state stays outside the relational import. Reports reflect recorded outcomes, including historical ones that the dashboard may reassess on read. Use the application to change records. Direct database edits and file deletions are not synchronized as application operations.

To run the rollback-only PostgreSQL integration tests after migration, set `$env:OMNI_TEST_POSTGRES = "1"` and run `python -m unittest Backend.tests.test_relational`.

### Email verification for new signups

Set OMNI_SMTP_HOST, OMNI_SMTP_USER (sender email) and OMNI_SMTP_PASSWORD (SMTP credential) in the backend process environment or hosting secret manager before starting OMNI. Keep credentials out of Git. The optional OMNI_SMTP_PORT defaults to 465 with implicit TLS. Other ports such as 587 require STARTTLS.

Signup requires an 8–256 character password and a six-digit inbox code. Codes expire after 10 minutes or five incorrect attempts. Resending after one minute replaces the previous code. Missing SMTP settings block new registrations. Existing accounts and local bootstrap are unaffected. Test delivery to a controlled inbox before public launch. Run a single backend worker because challenges and sessions live in process memory and expire on restart.
