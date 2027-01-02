# OMNI | DevOps semester project

**Milestone 15A • December 30, 2026 • Single-server AWS pilot**

## Demonstration architecture

~~~text
myomni.tech and www
  → Name.com DNS → Elastic IPv4 → EC2 security group
  → Caddy on 80/443 → 127.0.0.1:18000 → Docker web:8000
      ├─ FastAPI serves the dashboard and API
      ├─ Playwright runs inside the web service
      └─ PostgreSQL 17 → Docker volume → encrypted EBS
~~~

The server uses Ubuntu 24.04, 2 vCPUs, 8 GiB RAM and a 30 GiB root volume in Northern Virginia. PostgreSQL has no published host port. Its outbound network is still shared. Database, configuration and workspace volumes share a single failure domain.

## What we can demonstrate now

| Control | Evidence from deployment | Remaining risk |
| --- | --- | --- |
| Infrastructure | [Dockerfile](Dockerfile), [Compose](compose.pilot.yaml), migration exit 0 and healthy services | One host, no failover |
| Routing | Apex HTTPS returned 200, www redirected with 301 and HTTP redirected with 308 | Caddy allows only the approved operator IP |
| Access control | Signed-out reports request returned 401. SSH restricted to one IPv4 | Public signup blocked. Cloud accounts absent at last inspection |
| Operations | EventBridge targets checked for 10 AM start and 10 PM stop in Asia/Karachi through February 9, 2027 | Verify first automatic cycle and readiness after boot |
| Execution | [Server](Backend/app/server.py) admits one active and two queued evaluations | Sessions and queue are process-local. Browser isolation pending |

The [AWS runbook](AWS_DEPLOYMENT.md) records deployment commands and recovery steps. Its [Word companion](AWS_DEPLOYMENT.docx) includes redacted CLI captures. Oracle capacity checks are disabled. No public engineer launch has been verified.

## Implementation and acceptance plan

| Stage | Deliverable | How to demonstrate it |
| --- | --- | --- |
| 15A | Test NGINX alongside Caddy locally, clean /admin and /dashboard URLs, private database network | Deep links survive refresh. Unauthorized requests fail. Database has no internet route. Preserve rollback to Caddy |
| 15B | Account migration and verification | Test role separation and cross-workspace denial with synthetic accounts |
| 15C | Shared sessions, durable queue, isolated workers and load balancing | Two API replicas share a session. Stop one replica during a test. Check for lost jobs or repeated actions |
| 15D | GitHub Actions CI/CD | Run Python, frontend and report checks, scan secrets and image, require approval, deploy an immutable image and demonstrate rollback |
| 15E | Terraform | Review import plan for existing resources. Reject unexpected replacement, paid changes and public database access |
| 15F | Monitoring and encrypted off-host backup | Restore a disposable copy and measure recovery time and data loss |
| 15G | Local Kubernetes using Kind | Demonstrate Service routing, health probes, pod replacement, scaling and rollout undo |
| 15H–16 | Cost monitoring and load test | Measure queue delay, memory, CPU, failed runs and cost per evaluation before increasing capacity |

Thirty invited engineers do not establish support for thirty simultaneous browsers. Load-test with simulated provider replies first. Keep AWS on the Free Plan. No managed Kubernetes cluster or paid load balancer is provisioned.

## Milestone log

| Milestone | Change | Validation and rollback |
| --- | --- | --- |
| 14 | Local container rehearsal | [Local checks](PILOT_READINESS.md) |
| 15A | Private AWS deployment, DNS and Caddy | HTTPS verified during setup. Retain the prior image and compatible database backup before future changes |

At every milestone append a dated row with revision, deployment status, tests, rollback path and spending impact. Update [FYP](FYP.md) and [Technology Venture](TECHNOLOGY_VENTURE.md) together. Never include credentials, customer evidence or unrestricted infrastructure exports.

## P1 • 31 December 2026 • Pilot first

Priority is verified signup, a small controlled cohort, then MCP and mobile before scaling. The optional compose.resend.yaml uses a separate SMTP login and sender with a host-mounted secret. Docker Compose validation passed. Python ran 350 tests, 348 passed and two skipped. Frontend and report checks passed. Retain the private Caddy configuration until delivery and access tests succeed. Rollback uses the pre-mail image and base Compose file. No database migration required.
The two skipped PostgreSQL checks passed separately after starting the local container. The AWS web update returned HTTP 200 on /api/health. Real email delivery and external access remain pending.

### 2026-12-31 — Sender domain verified

Resend confirmed myomni.tech for outbound email in Tokyo. DKIM and both sending aliases passed. DMARC is monitoring only. The pilot uses Resend Free. AWS web and database containers passed health checks. The web container authenticated to Resend over TLS (SMTP 235) with its mounted secret. Resend reported one backend verification email delivered to Gmail. The owner confirmed receipt. Public email-verified engineer registration and dashboard reads opened on HTTPS. Checks from EC2 loopback outside the operator allowlist reached signup validation and rejected admin and run requests. No hosted signup has yet been completed. The local Chrome test used simulated delivery. Public users cannot start evaluations or save dashboard changes.

On 2026-12-31 both existing accounts (one admin and one engineer) were copied to the empty AWS accounts table and verified after commit. No local records were removed. Historical projects and reports were outside this transfer. Exclude both accounts from new signup metrics. Live sign-in remains to be tested.

The subsequent engineer workspace migration verified 454/454 file checksums and 175 PostgreSQL documents. The AWS dashboard index returned 42 browser, 4 mobile and 2 screenshot reports, 2 projects and 9 personas. These imported records are historical data, not new pilot usage. Local copies were retained.

### Hosted browser pilot

| Date | Milestone | Evidence |
|---|---|---|
| 2026-12-31 | P2 | Deployed authenticated browser evaluation with Caddy, Docker and one shared browser slot. A Linux network namespace isolates Chromium. The application connects to a pinned public IPv4 address with same-origin GET and HEAD only. Both containers passed health checks. Signed-out inspection, planning, run and feedback requests returned 401. Off-allowlist admin access returned 403. See AWS_DEPLOYMENT.md for rollback. Rollback configuration validated, full rollback drill pending. |


### 2026-12-31 — Review plan checks

New browser plans bind evidence to the original objective independently of the displayed test title. Older plans fall back to their saved titles. No database migration is required.

The AWS pilot passed the isolated browser smoke test with simulated model replies. The web container is healthy and HTTPS served both new labels.

### 2026-12-31 — Hosted browser preview and outcomes

Hosted inspection and execution now accept HTTPS stylesheets, images and fonts from up to 12 additional public origins with pinned addresses and MIME checks. Navigation and active scripts remain restricted to the starting origin. A network-isolated Chromium fixture verified the rendered image dimensions and JPEG background color.

### 2026-12-31 — Pilot survey

Local PostgreSQL migrated to 0004_platform_feedback. The app role needs SELECT and INSERT on platform_feedback and survey_dismissals. Chrome verified submission, reload, admin filters and CSV export with synthetic accounts. Previous report feedback remains stored. Pilot rollout pending.

### 2026-12-31 — Browser evidence

The dashboard and CLI mark new browser journal entries after_only. Each step attempts capture even when reading the resulting page fails. Masked PNG capture retries twice on failure, never repeating the interaction. Historical reports retain the old evidence policy.

### Milestone 17A — Local MCP over HTTP

The optional local Streamable HTTP bridge binds to 127.0.0.1:8765/mcp with a short-lived bearer token and one engineer per process. Six tools are enabled by default and ten in run mode. The original stdio flow remains available. Checks cover origin rejection, payload limits, session expiry, logout and scope denial. No AWS configuration or public routing changed. Keep this bridge off public networks.

### Milestone 17B — Dashboard authorization for MCP

The local OAuth service is opt-in and uses the backend virtual environment. It supports one registered loopback callback, S256 PKCE, scoped access tokens, revocation, and single-use dashboard approvals. Restarting the worker clears in-memory grants. The hosted container refuses this development mode. No AWS, DNS, database or reverse proxy migration is part of 17B.

| Date | AWS pilot update |
|---|---|
| 2027-01-01 | Deployed e784007 with survey migration 0004. Verified all 24 release files, web health, anonymous survey denial and SSM Run Command after closing SSH. Rollback image omni-pilot:before-e784007 retained. See AWS_DEPLOYMENT.md. |
| 2027-01-01 | Caddy now allows the two authenticated survey writes. Verified HTTP 401 for unsigned writes, 403 for unexpected paths and foreign origins, and healthy e784007-survey on AWS. |
| 2027-01-01 | [Reasoning strategy](REASONING_STRATEGY.md) — Reviewed 17A and 17B. Both execution paths still use Gemini BYOK. Proposed provider boundary, bounded assistant turns, per-client staging gates and authenticated links. No hosted MCP change or deployment. |
| 2027-01-01 | 17C.1 shared reasoning interface and Gemini adapter implemented locally. 371 backend tests passed with Chrome and rollback-only PostgreSQL, plus frontend checks, four MCP session tests and stdio, HTTP and OAuth integrations. Fixed 17B model validation and Chrome response inspection. No deployment or schema change. |
| 2027-01-01 | 17C.2 — 31 targeted tests and frontend checks passed. Switching providers clears the session key. Text-only adapters reject screenshots. |
| 2027-01-01 | 17C.3 — Local stdio, HTTP and OAuth checks passed. Added replay, isolation, timeout and revocation tests. No hosted endpoint. |
| 2027-01-01 | 17C.4 — 28 prompt and reasoning checks passed. Numeric usage only, unknown totals for incomplete counts. |
| 2027-01-01 | 17C.5 — Single registration per instance. Hosted release blocked pending validation. |
| 2027-01-01 | 17D.1 — Forms masked in transient previews. Evidence denied to second workspace. |
| 2027-01-01 | 17D.2 — Project links checked with local MCP clients. Hosted rollout and real vendor verification pending. |
| 2027-01-02 | SSM deployed 975dcb0. Web and database healthy. Previous image retained as omni-pilot:before-975dcb0. |
| 2027-01-02 | Local provider selection simplification. Fixed destinations retained. AWS remains at 975dcb0. |
| 2027-01-02 | 17E — Optional Compose overlay, read-only Gemini secret and backend rejection of personal overrides. Rollback documented in AWS_DEPLOYMENT.md. |
| 2027-01-02 | 17E release 00e5f2a on AWS verified via HTTPS. Managed AI enabled. No migration. |
