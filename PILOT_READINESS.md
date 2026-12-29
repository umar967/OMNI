# Milestone 14 • Local engineering pilot

Keep the pilot private. Use the normal desktop server for the existing workspace. Use the isolated container setup below for deployment rehearsal. Neither mode is approved for anonymous internet access.

## Loading and execution

- The dashboard requests `GET /api/reports?compact=true`. The full list remains available for older clients. Compact rows contain finding titles for search, not full explanations. Full details and evidence are loaded separately on demand.
- A process-local cache holds up to 256 summaries. File replacements and evidence directory changes invalidate individual entries. External SQL-only edits do not invalidate the cache. Open the full report to recheck evidence.
- One evaluation runs at a time. At most two more can wait, with one active or pending run per workspace. A full queue returns HTTP 429 before saving a run. At pickup, a stopped or over-five-minute-old job fails without contacting Gemini. A queued credential stays in process memory until pickup. A server restart invalidates sessions and marks interrupted runs failed.
- Polling uses the last journal revision. An unchanged run skips plan loading and screen redraw. Hidden tabs poll less often.
- Keep a single Uvicorn process. Login sessions, email verification and queue capacity are process-local. The evaluation cap does not include separate short inspections and screenshot captures.

## Isolated Docker rehearsal

Use Docker Desktop with Linux containers. From the repository root, build the allowlisted runtime with Python and Git. The build helper reads tracked paths from Git and copies their current contents. Files above the 5 MB total limit and redirected source paths are rejected. Keep secrets out of source files and review edited persona presets before packaging.

~~~powershell
.\.venv\Scripts\python build_pilot.py
$env:OMNI_PILOT_ORIGIN = Read-Host 'Exact authorized staging origin, including scheme'
$env:OMNI_PILOT_DB_PASSWORD = Read-Host 'New pilot PostgreSQL administrator password' -MaskInput
docker compose -f compose.pilot.yaml up -d --wait
docker compose -f compose.pilot.yaml exec web python -m Backend.database.accounts
~~~

Use PowerShell 7 for masked input. Keep the same pilot password in a password manager for later starts. The web process receives the application credential volume read-only. Only the migration job and database receive the administrator secret. The separate project uses named volumes for database, application configuration and workspace. Back up all three together. Use `docker compose -f compose.pilot.yaml down` to stop without deleting data.

Open http://127.0.0.1:18000 and use the newly provisioned engineer account. To enable registration, configure the SMTP environment described in README before launch. Supply Gemini credentials in Settings only. Container browser runs require a direct authorized staging URL. Cross-origin resources, redirects, WebSockets and methods other than GET/HEAD are blocked. Test with synthetic data and a disposable staging target. Mobile and local TestLab capture remain desktop features.

### Local measurements

On Windows, 48 saved reports produced 7,521,930 bytes as full JSON and 17,802 bytes as compact JSON (3,208 bytes when compressed at gzip level 4). The file-backed comparison including serialization took 8,195 ms for full reports, 623 ms for a cold index and 35 ms for a cached index. Both lists had identical IDs, order and evidence warning flags. This comparison does not measure PostgreSQL latency.

Chrome with disposable copies of the 48 reports, simulated screenshot file presence and a test account loaded the dashboard in 2,248 ms and the first report in 479 ms. The smaller fixture in `Frontend/scripts/redesign-check.py --timings` loaded in 176 ms. These are individual local runs, not capacity estimates.

The isolated Docker rehearsal used 568,898 bytes of build input. The Linux image including Python, Playwright, fonts and Chromium was 1,475,662,888 bytes. Migration, account access, nine presets, frontend assets, origin rejection and a sandboxed in-memory browser click passed. A full external evaluation was not attempted in the container.

The bundled [Playwright sandbox profile](https://github.com/microsoft/playwright/blob/v1.66.0/utils/docker/seccomp_profile.json) is from Microsoft Playwright v1.66.0, Apache-2.0, SHA-256 `cc3e61cabda6bbc1e53e54d27ba4d55a9d3be829b6dd1a596f4a7b31b1cc7849`. The profile permits Chromium namespace creation. Its chroot rule depends on SYS_CHROOT in the container capability list. The non-root application had zero effective capabilities during the rehearsal. Keep sandboxing and no-new-privileges enabled.

### Release blockers

Confirm Chromium sandbox support on the target host. Keep the browser isolated from database credentials, metadata services and internal networks with separate worker infrastructure and outbound network policy before accepting untrusted targets. The current browser shares its container with the API. Browser routing alone cannot provide network isolation. Add HTTPS, a trusted proxy and host configuration, tested restore procedures, invite controls and abuse protections before public deployment. Validate a real BYOK evaluation and real email delivery separately. No benchmark establishes human realism.

## Original supervised trial

**Decision:** ready for a supervised, single-engineer local fixture trial. Before inviting five engineers, run the same journey once with the engineer's actual model and a disposable staging site, then have the engineer judge the resulting findings. A successful browser fixture establishes integration; finding usefulness and external model availability remain open.

## Start locally on Windows

Use a workstation with Python 3.11+, Google Chrome and a graphical desktop. From the repository root in PowerShell:

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:OMNI_PILOT_ORIGIN = Read-Host 'Exact staging origin (scheme, host, and optional port)'
$env:GEMINI_MODEL = Read-Host 'Gemini model ID enabled for your API key'
.\start.ps1
~~~

Existing installations can reuse their virtual environment. Use an origin such as
http://127.0.0.1:5173 for a synthetic app already running on that port. Open
http://127.0.0.1:8000. FastAPI serves the frontend directly; there is no separate
frontend build or service. The server binds loopback. Set the staging origin before
startup; an unset origin preserves the existing general local workflow. Each engineer
runs their own backend. Choose the Gemini model in Settings and supply your own key once per tab session.

## First engineer session

1. Use an isolated staging tenant with synthetic data, no real account session,
   side-effect-free GET routes and working same-origin resources. Verify that
   sending permitted observations to the selected model is authorized. Changing
   origin requires restarting with the new environment setting.
2. Create a Project with its staging URL, open it, and select **Test this website**.
   Choose Live persona session, First-Time User and a short observable objective.
   Begin with four interactions. Record the expected result independently.
3. For a listing, search or cart endpoint, expand **Optional observable endpoint**
   and supply a developer-authored condition using actual staging selectors. See
   [fixture examples](Backend/tests/fixtures/testlab_outcomes.json). Without a
   supported contract the task outcome remains unknown even if Chrome clicks
   successfully or the model says it finished.
4. Prepare the plan, review its cases, confirm staging authorization and start. If the session needs a key, the plan links to Settings and returns after saving. Follow Chrome and the activity log. Stop session requests a
   cooperative stop at an action boundary. Already dispatched actions can finish.
5. Open the report. Compare the task outcome with the expected result. Check the
   observed event, reproduction steps and before/after evidence for each proposed
   issue. Choose a finding, record accept/reject/duplicate/incorrect and optionally
   assess severity. Choose Report overall to document a missed issue or comment.
   Reload to verify feedback. Record a clean report as a valid outcome.
6. If a provider or browser fails, inspect the partial report and journal before
   another run. On an uncertain dispatch inspect staging state before retrying.
   Stop the local server with Ctrl+C after the session.

## Feature audit and evidence

| Feature | Status | What was exercised or what remains |
|---|---|---|
| Open application and create project | WORKING | Uvicorn lifespan, real HTTP, dashboard form and persistent project creation in a disposable data directory |
| Staging URL and objective | WORKING | Project-to-deck transfer, plan creation and staging-origin rejection at the API |
| Built-in personas and schema validation | WORKING | Canonical resolver and API compatibility suite; dashboard run with First-Time User |
| Custom persona builder | PARTIALLY WORKING | Basic profile/criteria form and canonical validation API; full schema-driven editor absent |
| Advanced execution capabilities | PARTIALLY WORKING | Desktop mouse/keyboard supported; unsupported profiles rejected; provisional artifacts inactive |
| Per-run Gemini BYOK | WORKING | Password field, same-origin header to the local server, ContextVar in the single worker, SDK client construction and reset; console, JSON responses, browser storage and persisted workspace JSON checked with a sentinel |
| Real provider operation | PARTIALLY WORKING | Gemini adapter and mocked responses, retries, quotas and timeouts tested. Live model access, cost, validity of model ID and account quota require an engineer's smoke run |
| Chrome execution and evidence | WORKING | Headed target browser, real click, changed visible text, before/after captures, durable action journal, stale-target and crash regressions |
| Independent verification | PARTIALLY WORKING | Exact configured listing, search and cart conditions covered by verifier tests. Arbitrary objectives remain unknown |
| Execution controls | WORKING | Action budget, stop request, queued cancellation, unsupported target restrictions and partial evidence; in-flight SDK calls wait for their timeout |
| UX reports | WORKING | Library, project, URL, task, persona, observations, screenshots, incomplete evidence, reproduction, suggestions and developer-review hypotheses; severity can be assessed by engineer. Confidence is qualitative |
| Screenshot reviews | PARTIALLY WORKING | Separate Gemini path; model observations carry unverified status. Automated URL capture remains limited to local TestLab; uploads are supported |
| Engineer feedback | WORKING | Atomic local per-report sidecar, finding index and title, disposition, optional severity, comment and timestamp; survives reload and leaves source evidence intact |
| Local API protections | WORKING for single-user localhost | Host/origin/client-header mutation checks, bounded requests and identifier validation. Other programs on the same workstation are trusted |
| User authentication and multi-tenant isolation | NOT IMPLEMENTED | Welcome is a local preference screen. Use individual loopback instances |
| Functional QA and human-realism validation | NOT IMPLEMENTED | Outside the UX pilot; dashboard sample data is illustrative |

## Security and reliability boundaries

- Pilot mode restricts routed requests to the configured origin and GET/HEAD,
  blocks WebSockets and service workers in the target context, and disables
  downloads. This can prevent real features from loading, especially POST-based
  search and third-party assets. Record resulting coverage gaps. Browser routing
  is an application guard, not a network sandbox. Same-origin GET endpoints or
  arbitrary JavaScript may still cause side effects.
- Settings holds credentials in tab memory for up to 30 minutes after saving. Each run gets its own transient worker context.
  Operator-provided environment credentials and Backend/.env remain available as
  CLI-only key sources. Backend/.env.example is the tracked template.
  A pattern scan of reachable Git history found no common Gemini/OpenAI/AWS key
  or private-key-marker matches; that scan cannot certify the absence of all secrets.
  Avoid header logging, proxies, browser traces and network exports containing keys.
- Raw screenshots, DOM evidence, objectives and engineer comments are sensitive
  local files. Password/file input masking is partial. Authentication, comprehensive
  PII redaction, encryption at rest, retention automation and signed audit logs
  are outside this local pilot. Use synthetic data and review exports manually.
- Abrupt process termination can leave a run failed on restart. Recorded journal
  files and reports are local; no automatic replay of uncertain side effects.
  A cancelled run can show a failed lifecycle badge while its report records
  execution_status=cancelled.
- Feedback is stored under Backend/engineer_feedback, excluded from Git. It is
  separate from model prompts, calibration and the original report.

## Change scope and next decision

Backend/app/server.py, schemas.py and live.py implement run-scoped key delivery,
pilot scope, cancellation and feedback. The existing Gemini transport and screenshot
agent share credential lookup. Backend/action_safety.py preserves pre-click and
submit validation while distinguishing a post-click layout-induced hover.
Frontend/src/api.js, app.js and the testing, settings and reports pages expose these
paths. No research artifact or live persona weight was changed.

The full journey fixture in Backend/tests/test_engineer_pilot.py exercises the UI
and worker together. Normal entry points for other checks:

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s Backend/tests -v
node Frontend/scripts/check.mjs
node Frontend/scripts/report-check.mjs
git diff --check
~~~

Final checks: 216 Python tests passed in 34.654 seconds, including real Uvicorn
startup, HTTP API, two Chrome sessions, mocked provider transport and feedback
persistence. Frontend syntax, report rendering and Git whitespace checks passed.

Next, run one engineer-owned provider smoke test against the approved staging
origin. Review whether the top finding is reproducible, actionable and supported
by the saved evidence. Expand to the remaining pilot engineers after that check.
