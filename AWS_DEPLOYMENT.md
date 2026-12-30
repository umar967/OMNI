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
