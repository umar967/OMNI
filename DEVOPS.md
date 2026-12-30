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
