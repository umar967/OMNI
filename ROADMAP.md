# OMNI roadmap and handoff

## Current handoff

**2027-01-02 — 17E.** Local work through 17D includes dashboard BYOK, scripted connected turns, token measurements, authenticated evidence and live frames, matched browser comparisons and project history. See REASONING_STRATEGY.md and local_mcp/COMPATIBILITY.md. AWS dashboard release 00e5f2a verified over HTTPS on 2027-01-02 with managed AI active. Real provider and ChatGPT, Claude and Gemini client validation remain pending. Hosted MCP stays disabled. MCP defaults to connected turns. Dashboard infers the provider from model ID in personal mode. The compose.managed.yaml overlay disables BYOK and uses the operator-confirmed free project. See AWS_DEPLOYMENT.md for rollout status.

**Next.** 18 general mobile testing when requested. Release gates remain open. See [Reasoning strategy](REASONING_STRATEGY.md). Further deployments and live model calls require separate approval.

| Milestone | Deliverable |
|---|---|
| 17C.1 | Implemented locally — provider boundary and parity tests |
| 17C.2 | Local — Multi-provider dashboard BYOK and capability checks |
| 17C.3 | Local — Connected assistant turns through 17A and 17B, with no separate model key |
| 17C.4 | Local — Paired direct-prompt baseline, token optimization and repeatability measurements |
| 17C.5 | Local — Synthetic OAuth checks passed. Hosted ChatGPT, Claude and Gemini validation pending |
| 17D.1 | Local — Authorized dashboard links and live viewing |
| 17D.2 | Local — Persona and version comparisons, project history and analytics |
| 17E | Managed Gemini pilot and reversible BYOK controls |

### Pilot operations in parallel

2027-01-01 — AWS e784007 deployed including survey and single-frame evidence. See AWS_DEPLOYMENT.md for checks. Hosted MCP remains disabled. Survey hotfix e784007-survey verified using Chrome fixtures and an authenticated AWS transaction with rollback. See Caddyfile.pilot, Frontend/src/app.js and Backend/tests/test_accounts.py. Next, run a supervised live evaluation. Review the stale admin IP rule with the owner.

**P2, supervised pilot validation.** Verified signup and authenticated website evaluation are deployed. Use SSM Run Command for AWS maintenance. SSH ingress is closed. Caddy still restricts admin access to the earlier operator IP. Read AGENTS.md before changes.

1. **2026-12-31** — See Backend/public_browser.py, Backend/isolated-chrome, compose.browser.yaml and AWS_DEPLOYMENT.md. All 356 tests passed including PostgreSQL. AWS browser smoke passed with a mocked model. A separate public HTTPS inspection succeeded.
2. **Next** — Observe a signed-in engineer completing one approved synthetic-data evaluation with their own Gemini key and reviewing evidence. Measure actual costs, confirm workspace separation and rehearse restoration before expanding. Direct same-origin pages only. No live model call was made during deployment.
3. **17 and 18** � Prioritize remote MCP and general app testing. Start with one end-to-end workflow per integration. Reuse the authorization, evidence and feedback contracts.
4. **Later** � Resume remaining infrastructure, load balancing, CI/CD, Terraform, Kubernetes and growth milestones based on measured demand. Expand to the 30-person cohort only after readiness checks. Essential safety work stays a prerequisite throughout.

- Most recent deployment record, December 30, 2026: operator-only HTTPS at myomni.tech through Caddy. Web and database healthy during setup. Signed-out reports returned 401. No cloud users at last check. Local Admin and engineer accounts remain local. SMTP, live cloud evaluations, recovery and the first automatic schedule cycle need verification. Do not assume current cloud availability.
- AWS Free Plan last recorded $69.14, expiration February 10, 2027 or credit exhaustion. Scheduled window 10 AM–10 PM Pakistan time through February 9. Check the [runbook](AWS_DEPLOYMENT.md) and current account before cloud work. No automatic paid upgrade. Keep Oracle checker disabled. Protect data before expiry.
- Product goal: sustainable developer SaaS. First cohort target is 30 invited engineers. Actual participation, paid demand, concurrency and profitability remain unproven. Keep the three semester records independent and synchronized.

## Historical map

These are existing workstreams. Inspect the evidence before treating any item as production-ready. Earlier numbering overlaps across tracks.

### Product and research

| ID | Scope and current boundary |
| --- | --- |
| 1 | Enhanced Playwright observations, visible controls, geometry and browser evidence |
| 2 | Dataset feasibility and limits on inferring human behaviour from traces |
| 3 | [Universal Persona Foundation](Backend/persona_engine/README.md), common schema, resolver, capability checks and provenance |
| 4A | [Dataset preparation](Backend/research/MILESTONE_4A.md), access, licensing and reproducibility |
| 4B | [Mapping User Attention](Backend/research/mapping_pilot/README.md), provisional statistical pilot |
| 4C | [FiWI](Backend/research/fiwi_external/README.md), external attention evaluation and distribution shift |
| 4D | [Mind2Web](Backend/research/mind2web_pilot/README.md), provisional action grounding |
| 5 | Engineering pilot and Gemini BYOK integration, browser decisions, evidence and review. [Stage A](Backend/PERCEPTION_STAGE_A.md) and [B1](Backend/PERCEPTION_STAGE_B1.md) cover perception and retention. [UEyes B2A](Backend/UEYES_STAGE_B2A.md) is a preparation record |
| 6 | Presets and custom profiles. Check supported capabilities before extending the library or builder |
| 7 | Benchmarking across fixtures and personas. Real engineer validation remains open |

The execution quality track adds independent verification, durable journaling, target revalidation, claim validation, recovery and reason-based reporting. Backend/interaction_budget.py supports fixed, adaptive and continuation modes. Inspect caller defaults before changing policy. Keep the 25-dispatch pilot baseline and test any permitted extension separately.

### Task generation and verification

| ID | Existing work or evidence |
| --- | --- |
| T1 | [Research and dataset suitability](Backend/research/TASK_GENERATION_M1.md) |
| T2 | [Shared built-in/custom contracts and hidden evaluation criteria](Backend/TASK_ENGINE.md) |
| T3 | [Local objective interpretation](Backend/research/TASK_GENERATION_M3.md) |
| T4 | [Dataset-informed task library](Backend/research/TASK_GENERATION_M4.md) |
| T5 | [Isolated website capability inspection](Backend/research/TASK_GENERATION_M5.md) |
| T6 | [Persona-aware task selection](Backend/research/TASK_GENERATION_M6.md) |
| T7 | [Offline selection benchmark](Backend/research/TASK_GENERATION_M7.md) |
| T8 | [Planning changes and comparison](Backend/research/TASK_GENERATION_M8.md) |
| T9 | [Local dashboard journeys](Backend/research/TASK_GENERATION_M9.md) |
| T10 | [Automatic verification contracts](Backend/research/TASK_GENERATION_M10.md) |
| T11 | [Cross-site verification](Backend/research/TASK_GENERATION_M11.md) |
| T12 | [Independent discovery and execution benchmark](Backend/research/benchmark_m12.json) |
| T13 | [Completion consistency benchmark](Backend/research/benchmark_m13.json) |
| 14 | [Pilot stabilization](PILOT_READINESS.md), compact reports, bounded execution and container rehearsal |

Other foundations include PostgreSQL migration, role-based dashboards, email code handling, the Android calculator proof of concept and [local MCP](local_mcp/README.md). Its historical label 15A refers to the desktop adapter. The active 15A below is infrastructure. Local HTTP development transport is tested. Hosted MCP and general mobile testing remain planned.

## Implementation backlog

Use one milestone per chat. All items below are planned unless explicitly marked partial. For each item implement the work, demonstrate its exit checks, document tradeoffs and leave the next handoff. Identify external approval gates before touching live resources.

### 15A — Routing and isolation • partial

- Prototype NGINX locally in parallel with the existing Caddy configuration. Route /login, /signup, /dashboard, /admin, /testing-deck, /execution and /reports with history fallback. Preserve old hash links, query strings, report IDs and /api compatibility. Add /api/v1 only with compatibility tests.
- Preserve backend role enforcement, strict origins, secure session cookies, HTTPS renewal, proxy trust boundaries and operator restrictions. Add request size limits, authentication throttling and secret-safe logging. Separate internal-only PostgreSQL and migration networking from the application network. Preserve named volumes.
- Exit when refresh, back/forward, deck reset, active runs and role denial work, database egress and external connections fail, and migration, restart and rollback succeed. Compare proxies and document whether switching is justified. No live cutover by default.

### 15B — Identity and tenant isolation

- Rehearse account-only migration with a rollback backup, collision checks and workspace mapping. Preserve existing password hashes securely. Keep historical customer data local by default. Require approval before transferring accounts.
- Support owner-only bootstrap, email verification, password recovery, rate limits, expiry and revocation. Keep one sign-in and server-enforced roles. Test email with a local mail sink before configuring a real sender.
- Exit when users cannot read other tenants’ reports, evidence, feedback or runs, admin cannot retrieve BYOK keys, expired codes fail and rollback restores access.

### 15C — Jobs, browser workers and load balancing

- Extract durable job state and shared sessions before scaling APIs. Evaluate Redis and Celery against a PostgreSQL-backed queue. Keep secrets out of job payloads. Design ephemeral, scoped credential delivery or explicit reauthorization after restart.
- Isolate Playwright from application credentials, internal services and metadata. Enforce authorized destinations, DNS and redirect checks, controlled egress, resource limits, cancellation, per-tenant fairness and bounded retries.
- Exit with two local API replicas behind a proxy, worker interruption and recovery tests, no repeated uncertain actions, and preserved evidence. Retain staging restrictions until isolation passes.

### 15D — CI/CD

- Build GitHub Actions for pull requests, Python and frontend checks, mocked browser smoke tests, secret and dependency scans, image scanning and immutable build artifacts. Separate deployment from CI.
- Demonstrate failed checks blocking release, approval-gated deployment, least-privilege short-lived credentials, health verification and rollback in a disposable environment. No auto-deployment on push.

### 15E — Infrastructure as code

- Model existing AWS compute, encrypted storage, security groups, stable address, scheduler and least-privilege roles with Terraform. Plan imports and protected state without publishing account identifiers.
- Exit with formatting, validation, cost review, safe drift demonstration and a reviewed no-replacement plan. Do not apply or import live resources without owner approval.

### 15F — Monitoring, backups and recovery

- Add health, queue, saturation, failures, latency, storage and credit alerts. Redact credentials and sensitive evidence. Start with lightweight metrics and local Prometheus/Grafana.
- Define retention and coordinated encrypted off-host backups for PostgreSQL, workspace and configuration. Restore a disposable copy and verify reports, evidence and ownership. Record measured recovery time, recovery point, cost and alert delivery.

### 15G — Kubernetes demonstration

- Use local Kind or Minikube with the same images. Add Deployments, Services, Ingress, configuration, secrets references, storage, probes, network policies, resource limits and autoscaling prerequisites.
- Demonstrate pod failure, scaling, rolling update, rollback and persistent data recovery. Document local limitations and compare cost with Compose. No managed cluster by default.

### 15H — Cost and resource metering

- Track job duration, browser minutes, queue wait, CPU, memory, evidence bytes, retries, failures and available provider usage without collecting prompts or tokens as credentials.
- Reconcile aggregate measurements with billing periods, pre-credit charges and settled cash. Report cost per attempt and per successful evaluation including failed work. Verify no double counting, tenant leakage or fabricated values.

### 15I — Business analytics

- Build aggregate admin views for activation, repeat use, reviewed findings, capacity, cost, runway and paid conversion. Show date range, sample size, source and missing data. Separate forecasts from observed revenue.
- Exit with synthetic totals reconciled to source records, privacy tests, role denial and a documented KPI dictionary. Keep personal data and customer evidence out of analytics.

### 16 — Controlled engineering pilot

- Before inviting anyone, verify HTTPS, authentication, authorization, backup restoration, isolation, spending limits and support procedures. Run local load tests for 1, 5, 10 and 30 clients with mocked model traffic. Record queue time, p95 latency, errors, resource use and capacity.
- Recruit in small cohorts toward 30 with explicit permission, synthetic tasks and informed feedback. Pause on security failures, evidence loss or runaway spend. Report actual participation, failures, reproducibility and unresolved defects.

### 16A — Venture validation and investor pitch

- Collect founder payment evidence privately, time logs, actual hosting and support costs, willingness to pay and paid commitments. Test the subscription hypothesis and calculate contribution margin, break-even, runway and sensitivity to usage.
- Deliver an investor narrative with customer evidence, acquisition plan, costed use of funds, measurable milestones and risks. Recalculate the preliminary $300 classroom ask from the uncovered budget. Label forecasts clearly.

### 17 — Reasoning architecture and remote MCP

**17A implemented locally.** See [Streamable HTTP instructions](local_mcp/README.md). The Python MCP SDK exercised all ten HTTP tools and the existing eleven stdio tools against synthetic staging data with real Chrome and mocked Gemini. Single-engineer, loopback-only access. No public endpoint.

**17B local OAuth pilot implemented.** [Setup and integration tests](local_mcp/README.md). Local opt-in only. One preregistered public client, S256 PKCE, four scopes, per-session grants, dashboard run consent, cancellation and report links. The integrated server exposes nine tools. Standalone site inspection remains in 17A. Tests use two engineers, Chrome, Python MCP SDK and mocked model responses. No cloud endpoint or hosted assistant connection.

**17C prerequisites.** Configure trusted HTTPS origin and callback registration for each real client, protect discovery and authorization routes through the reverse proxy, enforce request limits and review grant storage and revocation for the deployment lifecycle. The current loopback configuration refuses hosted mode. Retest workspace isolation and key handling before public access.

**17C–D pending.** Deploy separately after access controls are tested. Verify each assistant individually and document compatibility. The survey and single-frame changes are already deployed. See the current handoff for the revised sequence.


- Extend the existing desktop adapter with authenticated remote transport, scoped OAuth grants, tenant checks, explicit run consent, bounded tools and report links. Preserve the dashboard for administration, credentials and detailed review.
- Verify revocation, hostile tool content, cross-tenant denial and cancellation. List only clients actually tested. Do not expose raw keys to assistants.

### 18 — General mobile testing

- Expand the calculator proof of concept to authorized Android fixtures. Design device isolation, package allowlists, permission boundaries, reset, native observations and shared persona, journal and reporting contracts.
- Test multiple apps, stale elements, crashes, permission prompts and disconnects. Demonstrate safe cleanup and verifiable endpoints before accepting external APKs.

### 19 — Commercial launch

- Validate pricing, subscriptions, quotas, usage reconciliation, billing webhooks, cancellation, data export, deletion, privacy, support and incident response. Use sandbox payments first.
- Exit only after measured reliability and margins, recovery rehearsal, security review and owner approval for recurring expenditure, live billing and release.

## Handoff template

Copy this block to the top when closing a milestone. Keep historical detail in the three project documents.

- Date, milestone and status (planned / partial / verified / blocked)
- Baseline revision, files changed and environment tested
- Checks passed, failed, skipped and evidence links
- Security, privacy, cost and rollback implications
- Decisions still needed and exact next action
- Updates to [FYP](FYP.md), [DevOps](DEVOPS.md) and [Technology Venture](TECHNOLOGY_VENTURE.md)

## P1 handoff • 2026-12-31

AWS web updated behind private Caddy. Backend/app/signup_mail.py supports distinct sender and mounted secret. compose.resend.yaml validated but inactive. Chrome simulated signup passed. Python 348 passed plus two PostgreSQL passes separately. Frontend checks passed. Next: owner signs in to Resend Free, verify myomni.tech DNS, obtain a domain-scoped sending-only key privately, use the local ignored .omni-db/enable-mail.ps1 helper after review, test delivery with an authorized inbox and verify external access controls before opening signup. Do not publish the key. No public registration yet.

### 2026-12-31 — Sender domain verified

Resend confirmed myomni.tech for outbound email in Tokyo. DKIM and both sending aliases passed. DMARC is monitoring only. The pilot uses Resend Free. AWS web and database containers passed health checks. The web container authenticated to Resend over TLS (SMTP 235) with its mounted secret. Resend reported one backend verification email delivered to Gmail. The owner confirmed receipt. Public email-verified engineer registration and dashboard reads opened on HTTPS. Checks from EC2 loopback outside the operator allowlist reached signup validation and rejected admin and run requests. No hosted signup has yet been completed. The local Chrome test used simulated delivery. Public users cannot start evaluations or save dashboard changes.

On 2026-12-31 both existing accounts (one admin and one engineer) were copied to the empty AWS accounts table and verified after commit. No local records were removed. Historical projects and reports were outside this transfer. Exclude both accounts from new signup metrics. Live sign-in remains to be tested.

The subsequent engineer workspace migration verified 454/454 file checksums and 175 PostgreSQL documents. The AWS dashboard index returned 42 browser, 4 mobile and 2 screenshot reports, 2 projects and 9 personas. These imported records are historical data, not new pilot usage. Local copies were retained.


### 2026-12-31 — Review plan checks

Browser review plans now separate the persona task from generated test titles on the AWS pilot. Existing saved plans retain their original wording.

The update is live on myomni.tech for newly generated plans.

### 2026-12-31 — Hosted browser preview and outcomes

Preview updates occur between actions. Test real pilot pages for missing assets and latency. Cross-origin scripts and state-changing requests remain restricted. A completed session may have an unverified task.

### 2026-12-31 — Pilot survey

Local pilot survey ready. Deploy migration and web changes together during the AWS operating window. Confirm admin access and survey availability. Do not count repeat submissions as additional respondents.

### 2026-12-31 — Browser evidence

Single-image evidence, activity outcomes and survey deployed on 2027-01-01.
