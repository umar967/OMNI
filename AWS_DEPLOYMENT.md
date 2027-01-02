# OMNI AWS pilot deployment

Recorded 30 December 2026 • Private engineering pilot • Northern Virginia (us-east-1c)

## Operating window and spending

The approved window is 10 AM to 10 PM Pakistan time. EventBridge Scheduler runs omni-startInstances and omni-stopInstances daily in Asia/Karachi. Both schedules are enabled through 9 February 2027 at 11 PM PKT. The final scheduled stop is 10 PM. Confirm the stopped state after closing because scheduled calls can fail. Stop accepting tests before closing to avoid interrupted evaluations.

The AWS Free Plan was active with $69.14 remaining. December net cost rounded to $0.00 at inspection. Usage reports lag. AWS closes the Free Plan at credit exhaustion or 10 February 2027 at 11:31 AM PKT, whichever comes first. Keep the account on Free. Avoid paid upgrades and joining AWS Organizations. External services such as Gemini and domain renewal have separate billing.

Estimated credit use for 41 days from 31 December through 9 February includes compute at $0.09576/hour, one retained Elastic IP at $0.005/hour around the clock and 30 GB gp3 at an assumed $0.08/GB-month. Excludes setup time, extra traffic and other account usage.

| Hours/day | Estimated credits |
| --- | ---: |
| 8 | $39.61 |
| 10 | $47.46 |
| 12 | $55.31 |
| 24 | $102.43 |

Twelve hours leaves roughly $14 of credit margin. Check Billing and Cost Management weekly. At $15 remaining, shorten the window or disable the start schedule and stop the VM. The disk continues consuming credits while stopped.

## Infrastructure and access

One Ubuntu 24.04 x86 EC2 m7i-flex.large with 2 vCPUs, 8 GiB RAM and an encrypted 30 GB gp3 root volume. IMDSv2 required. The default VPC has a dedicated instance security group allowing TCP 22 from the approved operator IPv4 /32. Public TCP 80 and 443 terminate at Caddy. Application access is restricted to the operator IP. The database remains private. The instance has no deployment credentials. Scheduler role OmniPilotSchedule can start and stop this instance only.

The initial AWS provisioning used a temporary root session. Use a scoped operator identity for ongoing work. Keep keys, account IDs, database passwords, local deployment files and private addresses out of Git. The Elastic IP stays assigned during daily stops and consumes credits until released. Resolve it via EC2 using the instance Name tag omni-pilot. If the operator IP changes, update both the SSH /32 rule and the Caddy remote_ip restriction and retain host key verification.

On the original operator workstation, run the following from the repository in PowerShell during pilot hours. The helper and instance ID are intentionally local. Renew the CLI session only if needed. Run the account command once and enter fresh credentials at the prompts.

~~~powershell
aws login --profile omni-review --region us-east-1
.\.omni-db\aws.ps1 -Accounts
.\.omni-db\aws.ps1
~~~

Keep the tunnel open and visit http://127.0.0.1:18001. On another authorized machine, use SSH with the approved key and forward local 127.0.0.1:18001 to remote 127.0.0.1:18000. The AWS dashboard uses a separate database from Oracle and the laptop.

## Build and recovery

Source revision 15c439b. The 89-file source archive matched the checkout. SHA-256 2C27A832A058ED18EFA8D0B74519DA0D1CB2DA15C1B0EF025165B95D382D7B18. Rebuild from the tracked allowlist in build_pilot.py and .dockerignore plus compose.pilot.yaml and playwright-seccomp.json. Exclude workspace data. Dependency versions and base images may change.

On Ubuntu install docker.io, docker-compose-v2 and docker-buildx. Extract to the operator home directory under omni. Make Backend, Frontend and alembic.ini readable by the container user. Generate OMNI_PILOT_DB_PASSWORD once in a mode 600 server-side .env. Preserve the same value on redeploy. Run from that directory.

~~~bash
sudo docker build -t omni-pilot:local .
sudo docker compose -f compose.pilot.yaml up -d --wait
sudo docker update --restart unless-stopped omni-pilot-db-1 omni-pilot-web-1
sudo docker compose -f compose.pilot.yaml ps -a
curl -fsS http://127.0.0.1:18000/api/health
~~~

PostgreSQL 17, app configuration and workspace use Docker volumes on the root disk. Termination deletes this disk. Before expiry or migration, export PostgreSQL and securely copy configuration, workspace and credentials off-host. Test restore before deleting infrastructure. No automatic backup configured. Roll back using a known good image and compatible database backup. Never use compose down -v on active data.

## Validation and remaining work

The database migration exited 0. Database and web health checks passed. The health endpoint returned ok. Both scheduler targets matched this instance. Manual stop confirmed. The first automated cycle, sign-in, Chromium execution and Gemini evaluations have yet to be tested.

Set OMNI_PILOT_ORIGIN to one authorized synthetic staging origin before live testing and recreate the web service. Reapply restart policies. Configure SMTP before public registration. Keep Gemini keys in Settings only. Validate browser isolation, resource limits, HTTPS, backups and access controls before public use. Caddy is configured for myomni.tech with www redirected to the apex. Verify the apex A record and certificate issuance before relying on HTTPS. Public signup is blocked at the proxy. Before releasing the address remove its DNS records. Oracle A1 checker disabled indefinitely. Existing Dubai VM untouched.

References: [AWS Free Plan](https://aws.amazon.com/free/), [EC2 pricing](https://aws.amazon.com/ec2/pricing/on-demand/), [EBS pricing](https://aws.amazon.com/ebs/pricing/), [IPv4 pricing](https://aws.amazon.com/vpc/pricing/).

## P1 • December 31, 2026

Use the optional compose.resend.yaml override only after verifying the sender domain. Mount the sending-only SMTP credential at /etc/omni/resend-key on the host, readable by container UID 10001 under a protected parent directory. Keep it outside Git. Use both Compose files for subsequent web updates, preserve volumes and verify restart policy. Test real inbox receipt, invalid code rejection, verified engineer login and role denial before removing the Caddy signup block. Restrict admin and SSH independently. Maintain one worker. The 100-send rolling limit is in memory and cannot enforce a provider-wide budget.

### 2026-12-31 — Sender domain verified

Resend confirmed myomni.tech for outbound email in Tokyo. DKIM and both sending aliases passed. DMARC is monitoring only. The pilot uses Resend Free. AWS web and database containers passed health checks. The web container authenticated to Resend over TLS (SMTP 235) with its mounted secret. Resend reported one backend verification email delivered to Gmail. The owner confirmed receipt. Public email-verified engineer registration and dashboard reads opened on HTTPS. Checks from EC2 loopback outside the operator allowlist reached signup validation and rejected admin and run requests. No hosted signup has yet been completed. The local Chrome test used simulated delivery. Public users cannot start evaluations or save dashboard changes.

For the registration-only rollout, render Caddyfile.pilot with OMNI_OPERATOR_CIDR set to the trusted operator IPv4 /32 before validation and reload. Keep the backend loopback-only. Caddy strips incoming operator headers and supplies its own to trusted clients. Restore the private Caddyfile backup to close public access.

On 2026-12-31 both existing accounts (one admin and one engineer) were copied to the empty AWS accounts table and verified after commit. No local records were removed. Historical projects and reports were outside this transfer. Exclude both accounts from new signup metrics. Live sign-in remains to be tested.

The subsequent engineer workspace migration verified 454/454 file checksums and 175 PostgreSQL documents. The AWS dashboard index returned 42 browser, 4 mobile and 2 screenshot reports, 2 projects and 9 personas. These imported records are historical data, not new pilot usage. Local copies were retained.

### 2026-12-31 — Authenticated website runner

This supersedes the registration-only instructions. Use the existing single-worker web service. Build the Dockerfile on Linux x86-64 with the included headless shell, util-linux unshare and existing seccomp profile. The deployed image layers the reviewed files onto the previous pilot image. Preserve the database and /data volumes. Keep the backend loopback binding and Caddy operator header overwrite.

Use compose.pilot.yaml, compose.resend.yaml and compose.browser.yaml in that order, with --env-file .browser.env containing OMNI_HOST_IPV4 set to the server public IPv4. Leave OMNI_PILOT_ORIGIN empty for public mode. Render Caddyfile.pilot with the existing operator /32, validate with caddy validate and reload. Check health, registered account isolation and mail secret mount after each restart. Sessions and pending verification codes expire on restart.

The isolated browser has no external interface. A separate application reader resolves a public IPv4 at visit start and connects only to that address. TLS checks the hostname. Only direct standard-port same-origin GET and HEAD are served. No redirects, cookies, cross-origin CDNs, sockets, authenticated flows, payments or form submissions. Use the final URL. Some modern apps and video players will be incomplete. Local sites require local OMNI. Public mode is opt-in and existing review-only plans remain non-executable.

One browser at a time across scans and runs. One evaluation worker and two queue places. Five-minute queue timeout and five-minute browser budget at action boundaries. Provider requests and review can extend elapsed time. Up to 360 requests per visit, 6 MiB per response and 48 MiB total, 10 runs per workspace per UTC day and a 2 GiB disk reserve for new engineer writes. Monitor storage and credit balance. No automatic evidence deletion.

Rollback on this host by restoring /etc/caddy/Caddyfile.pre-browser to /etc/caddy/Caddyfile and reloading Caddy first. Retag omni-pilot:pre-browser as omni-pilot:local and recreate only web with the pilot and resend files, omitting the browser overlay. Restore the previous restart policy. Never remove volumes. Both configurations validated. Live rollback was not exercised.

Deployment checks passed for the hosted HTTPS assets, read-only example.com inspection, 48 imported reports and 2 projects. A disposable offline container passed a mocked API journey. Live signed-in Gemini verification remains pending.

2026-12-31 - Deployed the three review plan files from 5b0b324 over the existing pilot image. Rollback image: omni-pilot:before-review-cases. No database changes.

2026-12-31 - Hosted preview release 6fab2089233e deployed and healthy over HTTPS. Rollback image omni-pilot:before-preview. Browser assets now include pinned public HTTPS image, stylesheet and font origins. Offline rendering tested with synthetic content. No live Steam retest.

### 2026-12-31 — Pilot survey

Pending survey release. AWS CLI authentication expired and pinned SSH timed out after hours. Layer the survey changes on the deployed preview release, including Backend/app/server.py, Backend/app/survey.py, Backend/database/__main__.py, Backend/database/versions/0004_platform_feedback.py and updated Frontend/src files. Run the Alembic upgrade and grant SELECT, INSERT on both new tables before replacing web. Check active runs, retain previous image and keep the additive tables on rollback. No AWS changes made for this release.

### 2026-12-31 — Browser evidence

Pending single-frame release also needs the updated journal, capture, CLI, verification, finding, storage, browser runner, frontend components and reports. Verify a two-step fixture produces two PNGs. Keep the historical evidence volume unchanged.

## 2027-01-01 — AWS release e784007 and SSM

This supersedes earlier SSH instructions and pending survey and evidence notes. The pilot security group permits inbound TCP 80 and 443 only. Use the omni-review CLI profile in us-east-1 with SSM Run Command (AWS-RunShellScript). The OmniPilotSessionAgent instance profile limits registration and message channels to the pilot instance. A health and version command succeeded before and after removing SSH. Interactive Session Manager was not tested. Caddy still limits admin routes to the former operator IP. Review separately before changing access.

A layer over the running image added 24 tracked runtime files. All SHA-256 checks matched. The isolated simulated browser run produced one report and two PNGs. HTTPS returned 200 for the app and survey module, 401 for anonymous survey access and 404 for /mcp. Hosted MCP remains disabled. No live provider call or real survey submission was tested.

The private server backup ~/omni-release-e784007/before.dump passed pg_restore listing before migration 0004_platform_feedback. Restoration remains untested. To roll back the web service, retag omni-pilot:before-e784007 as omni-pilot:local and run from ~/omni with sudo docker compose --env-file .env --env-file .browser.env -f compose.pilot.yaml -f compose.resend.yaml -f compose.browser.yaml up -d --no-deps --wait web. Keep additive tables and volumes. Check health and HTTPS again.

### 2027-01-01 — Survey hotfix e784007-survey
Caddy permits /api/survey and /api/survey/dismiss through the existing origin and session checks. Restore from /etc/caddy/Caddyfile.before-survey only if reverting the proxy change is necessary. The previous web image is omni-pilot:release-e784007. Chrome tested the hosted UI with synthetic responses. The AWS web image separately tested an authenticated survey and PKR readback against PostgreSQL with transaction rollback. No live Gemini run.

## 2027-01-02 — AWS dashboard release 975dcb0

SSM transferred 25 tracked runtime changes over e784007-survey. Archive SHA-256 1e36dc1187462157a3fb03d4fafad7c96df5744300031639eea4c74f51b95807. All 25 files matched the built image. Zero active runs immediately before rollout. Replaced only web, with no migrations or proxy changes. Web and PostgreSQL reported healthy. HTTPS served matching app, settings, history, reports and testing modules. Anonymous reports returned 401 and /mcp returned 404. All five provider adapters loaded. Live inference and real MCP clients remain untested.

Rollback via SSM from /home/ubuntu/omni after checking for active evaluations.

```sh
docker tag omni-pilot:before-975dcb0 omni-pilot:local
docker compose --env-file .env --env-file .browser.env -f compose.pilot.yaml -f compose.resend.yaml -f compose.browser.yaml up -d --no-deps --wait web
```

## 2027-01-02 — 17E managed AI deployment procedure

Keep the Gemini project on Free tier with billing disabled. The operator confirmed this setting. OMNI cannot verify billing from the key or enforce a spending cap if billing later changes. Disable managed mode before changing the project's billing. No alternate paid provider, new quota or extra infrastructure is configured.

The server uses a separate read-only pilot-gemini.key owned by UID 10001 with mode 0400. Never include it in Git, build contexts, logs or command parameters. Recreate web after secret rotation. In /home/ubuntu/omni keep .managed.env with OMNI_FREE_TIER_CONFIRMED=1 and OMNI_PILOT_MODEL=gemini-3.5-flash-lite. Use the managed overlay on subsequent pilot deployments.

```sh
docker compose --env-file .env --env-file .browser.env --env-file .managed.env -f compose.pilot.yaml -f compose.resend.yaml -f compose.browser.yaml -f compose.managed.yaml up -d --no-deps --wait web
```

To restore personal keys, omit the managed overlay and .managed.env and recreate only web. For code rollback first retag omni-pilot:before-RELEASE as omni-pilot:local using the deployed revision in place of RELEASE. Recheck the health flag, anonymous report denial and disabled MCP. Browser tests use synthetic credentials and mocked model replies.

### 17E rollout verified

Release 00e5f2a, rollback image omni-pilot:before-00e5f2a. All six runtime files matched. The running web container read the secret and both containers were healthy. HTTPS health showed managed_ai enabled with gemini-3.5-flash-lite. App, settings and testing modules matched. Anonymous reports returned 401 and MCP returned 404. Google model discovery succeeded. No live inference tested.
