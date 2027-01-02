# OMNI | Final Year Project

**Milestone 15A • December 30, 2026 • Private deployment, pilot pending**

## Research question

Can software engineers use a simulated persona to discover reproducible usability problems on an authorized staging site? The primary measure is whether an engineer can reproduce the reported problem and finds it useful. A model saying it completed a task is insufficient evidence.

## What to demonstrate

1. Give a first-time user and a power user the same goal on a synthetic storefront. For example, add two units of a specified product to the cart.
2. Show how the [task engine](Backend/TASK_ENGINE.md) interprets the objective. Keep internal verification conditions out of the persona prompt.
3. Show the [persona profile](Backend/persona_engine/README.md), permitted observations and the action selected through Gemini BYOK. Compare what each persona actually did.
4. Inspect the [action journal](Backend/ACTION_EXECUTION.md) and before/after evidence. A dispatched click alone cannot establish the cart contents.
5. Compare a correct cart with a wrong-quantity cart. Explain the [independent verdict](Backend/TASK_OUTCOMES.md), then distinguish [simulated feedback](Backend/FINDING_VALIDATION.md) from observed events. Ask the engineer to accept, reject or correct the finding.

Use a local fixture until the hosted browser has an authorized target. Record the objective, fixture revision, persona, policy, model, run ID and outcome for each comparison. Keep private evidence outside Git.

## Evidence to date

| Chrome verification study | Correctly verified positive cases | False completions on negative cases |
| --- | ---: | ---: |
| Original verifier | 3/9 | 2/12 |
| Revised verifier, same fixtures | 9/9 | 0/12 |
| Additional cases after changes were frozen | 4/5 | 0/5 |

[Milestone 11 methods and results](Backend/research/TASK_GENERATION_M11.md) · [Case records](Backend/research/benchmark_m11.json)

The additional miss involved a price without a visible price label. These authored fixtures measure verdict correctness under controlled conditions. They cannot establish independent task discovery, human realism or commercial demand. The attention and action-grounding pilots remain provisional and inactive.

## Pilot protocol

Invite up to 30 engineers. Record invitations, participation and repeat use separately. For each participant, obtain permission and use synthetic data. Alternate persona order across paired tasks. Have the engineer assess the outcome against the expected endpoint and review the feedback before revealing the persona label where practical.

| Measure | Calculation | Current result |
| --- | --- | --- |
| Reproducible findings | Unique findings reproduced / unique findings reviewed | Pending |
| Useful feedback | Unique findings accepted / unique findings assessed, excluding duplicates | Pending |
| False completion | Incorrect completion claims / independently negative cases | Pending |
| Coverage | Independently judged outcomes / all attempted runs | Pending |

Report raw counts, missing evidence and unreviewed cases. Separate blocked, interrupted and unverified runs. Do not generalize a convenience sample to all developers.

## Milestone log

| Milestone | Change and evidence | Next experiment |
| --- | --- | --- |
| 11 | Paired browser verification study above | Retain the missed price case |
| 14 | [Controlled local pilot](PILOT_READINESS.md) | Compare hosted and local execution |
| 15A | AWS health and signed-out access checks passed. No hosted persona study yet | Run a supervised paired task after isolation checks |

At every milestone append a dated row with the research question, evidence link, denominator, limitation and next experiment. Record no new experiment explicitly when appropriate. Update [DevOps](DEVOPS.md) and [Technology Venture](TECHNOLOGY_VENTURE.md) in the same change.

## P1 • 31 December 2026 • Engineer access

A local Chrome test exercised one synthetic registration through the real dashboard and API with mocked delivery. Project access returned 401 before verification. The verified engineer saw their display name and received 403 for admin data. This measures application behaviour only. Inbox delivery, external usability and customer feedback remain unmeasured.

### 2026-12-31 — Sender domain verified

Resend confirmed myomni.tech for outbound email in Tokyo. DKIM and both sending aliases passed. DMARC is monitoring only. The pilot uses Resend Free. AWS web and database containers passed health checks. The web container authenticated to Resend over TLS (SMTP 235) with its mounted secret. Resend reported one backend verification email delivered to Gmail. The owner confirmed receipt. Public email-verified engineer registration and dashboard reads opened on HTTPS. Checks from EC2 loopback outside the operator allowlist reached signup validation and rejected admin and run requests. No hosted signup has yet been completed. The local Chrome test used simulated delivery. Public users cannot start evaluations or save dashboard changes.

On 2026-12-31 both existing accounts (one admin and one engineer) were copied to the empty AWS accounts table and verified after commit. No local records were removed. Historical projects and reports were outside this transfer. Exclude both accounts from new signup metrics. Live sign-in remains to be tested.

The subsequent engineer workspace migration verified 454/454 file checksums and 175 PostgreSQL documents. The AWS dashboard index returned 42 browser, 4 mobile and 2 screenshot reports, 2 projects and 9 personas. These imported records are historical data, not new pilot usage. Local copies were retained.

### Hosted browser pilot

| Date | Milestone | Evidence |
|---|---|---|
| 2026-12-31 | P2 | Can a persona inspect and use a public page without direct network access? The AWS test used real sandboxed Chromium, synthetic HTML and simulated Gemini replies. A queued HTTP evaluation saved one report and four captures. A separate live HTTPS inspection of example.com succeeded. No live Gemini or video playback result was measured. All 356 Python tests passed with PostgreSQL enabled. |


### 2026-12-31 — Review plan checks

The persona follows the original task. The engineer sees separate checks for observable outcomes and persona experience. For episode playback, the review looks for the requested episode and advancing playback time. Subjective checks remain for human review.

The update is live on myomni.tech for newly generated plans.

### 2026-12-31 — Hosted browser preview and outcomes

The hosted execution page displays the last masked browser view between actions and supports a separate read-only window. Session completion, feedback and verified task success remain distinct. The log includes the task verdict and its reason.

### 2026-12-31 — Pilot survey

Replaced the per-report feedback form with an optional account-linked pilot survey. Engineers may respond from the sidebar at any time. After three completed evaluations, the dashboard or execution view invites them once until dismissed or answered. Updates preserve history. Ratings measure reported experience and perceived realism, not observed accuracy.

### 2026-12-31 — Browser evidence

New browser journeys save one masked viewport image after each step. Both page observations remain available for verification. An acknowledged click by itself cannot establish that the task was completed. Existing paired evidence remains intact.

### Milestone 17A — Local MCP over HTTP

The local HTTP bridge completed persona selection, task generation, staging inspection, planning, authorized evaluation, status polling and report retrieval. A second run exercised cancellation. The Python MCP SDK and Chrome ran against synthetic fixtures with simulated Gemini replies. Tests covered denial across engineer workspaces and handling of untrusted report fields. Hosted assistants remain untested.

### Milestone 17B — Dashboard authorization for MCP

The integrated local MCP service can request a browser evaluation with dashboard approval. The engineer reviews the task, site, selected checks, persona, model and interaction ceiling. A temporary Chrome fixture and the Python MCP SDK exercised account consent, approval, execution and report retrieval using a simulated model. Two sessions verified workspace separation. Hosted assistant compatibility remains untested.

| Date | AWS pilot update |
|---|---|
| 2027-01-01 | AWS ran the isolated browser fixture with a simulated provider, producing one report and two PNGs. Session execution succeeded. The objective lacked independent confirmation. Real-user validation remains pending. |
| 2027-01-01 | Chrome with synthetic API data confirmed immediate invitation removal and persistence on reload. Independent AWS transaction tested login, dismissal, survey submission and PKR readback with rollback. |
| 2027-01-01 | [Reasoning strategy](REASONING_STRATEGY.md) — Proposed paired comparison of direct prompting and OMNI with identical browser access, tasks, personas and model. Measure accuracy, false successes, persona consistency, findings, tokens, latency, cost and repeatability. No benchmark results yet. |
| 2027-01-01 | 17C.1 implemented locally. Scripted and mocked Gemini replies produced matching prompts, actions, outcomes and persona feedback within each of the CLI and dashboard runners. Interrupted fixtures retained the executed action. This establishes software parity under controlled inputs, not equivalence of real models or human behavior. |
| 2027-01-01 | 17C.2 — Mocked OpenAI, Claude, DeepSeek and Mistral transports alongside Gemini. No live model comparisons. |
| 2027-01-01 | 17C.3 — Scripted assistant clients completed Chrome journeys and feedback using projected observations and independent verification. |
| 2027-01-01 | 17C.4 — 36 paired synthetic decision prompts measured 50,746 previous versus 42,502 optimized input tokens. Direct baseline 27,706. No live performance inference. |
| 2027-01-01 | 17C.5 — Synthetic grants and loopback SDK passed. Real platforms pending. |
| 2027-01-01 | 17D.1 — Read-only step previews and evidence links passed local checks. |
| 2027-01-01 | 17D.2 — Matched comparisons, persona and UTC monthly history. 377 backend tests and local browser checks passed. |
| 2027-01-02 | Pilot now serves 17D dashboard history and comparisons. Live model evaluation pending. |
| 2027-01-02 | Dashboard infers routing from model ID. A connected MCP client can start with plan ID alone. |
| 2027-01-02 | 17E — Pilot AI removes the personal key requirement. Automated dashboard journeys cover managed and personal access. |
| 2027-01-02 | 17E deployed. 20 focused tests passed. Google model discovery succeeded. Live evaluation pending. |
