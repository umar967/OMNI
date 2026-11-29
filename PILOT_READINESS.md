# Milestone 5 engineering pilot

**Decision:** ready for a supervised, single-engineer local fixture trial. Before inviting five engineers, run the same journey once with the engineer's actual model and a disposable staging site, then have the engineer judge the resulting findings. A successful browser fixture establishes integration; finding usefulness and external model availability remain open.

## Start locally on Windows

Use a workstation with Python 3.11+, Google Chrome and a graphical desktop. From the repository root in PowerShell:

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:OMNI_PILOT_ORIGIN = Read-Host 'Exact staging origin (scheme, host, and optional port)'
$env:OMNI_MODEL_PROVIDER = 'gemini'
$env:GEMINI_MODEL = Read-Host 'Gemini model ID enabled for your API key'
.\start.ps1
~~~

Existing installations can reuse their virtual environment. Use an origin such as
http://127.0.0.1:5173 for a synthetic app already running on that port. Open
http://127.0.0.1:8000. FastAPI serves the frontend directly; there is no separate
frontend build or service. The server binds loopback. Set the staging origin before
startup; an unset origin preserves the existing general local workflow. Each engineer
runs their own backend. For local Ollama live execution set OMNI_MODEL_PROVIDER to
ollama and OLLAMA_MODEL to an installed model and start Ollama on loopback port
11434. Screenshot-only evaluations use Gemini.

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
4. Prepare the plan, review its cases, confirm staging authorization, enter your own
   Gemini key in the password field and start. A backend environment key is an
   optional fallback. Follow Chrome and the activity log. Stop session requests a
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
| Real provider operation | PARTIALLY WORKING | Gemini and local Ollama adapters and mocked responses, retries, quotas and timeouts tested. Live model access, cost, validity of model ID and account quota require an engineer's smoke run |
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
- Credentials entered for one run stay in transient request/worker memory.
  Operator-provided environment credentials and Backend/.env remain available as
  legacy local configuration. Backend/.env.example is the tracked template.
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
