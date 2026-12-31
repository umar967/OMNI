# OMNI contributor instructions

OMNI is a black-box UX testing product for engineers. Simulated personas attempt ordinary tasks and describe their experience. Engineers inspect evidence and decide what to fix. Preserve the distinction between simulation, browser facts and human research.

## Start a fresh chat

1. Read the current handoff and requested milestone in [ROADMAP.md](ROADMAP.md). Read only the linked documents and code relevant to that work. This repository is the handoff between chats.
2. Check git status --short and git log -1 --oneline. Inspect applicable nested instructions, actual execution paths and existing tests. Preserve user changes and historical reports. If docs disagree with code, verify and record the discrepancy.
3. Follow the current pilot-first order in ROADMAP.md over historical numbering. Work on the requested milestone. If asked to continue without a number, resume the first unfinished item in the handoff. Implement, test and document it. A roadmap entry alone does not authorize deployment, purchases or external access.
4. Prefer small reversible changes. Keep local development functional and avoid unrelated rewrites. Never commit, push, sync or publish without explicit approval.

## Architecture and non-negotiable behaviour

- [README](README.md) covers startup. Windows PowerShell at the repository root, Python in .venv, vanilla JS in Frontend/src, FastAPI in Backend/app/server.py. Review Frontend/src/app.js and api.js for routing and API changes. Preserve deep links, back/forward, deck reset and active runs.
- PostgreSQL, SQLAlchemy and Alembic live under Backend/database. Local compose.yaml and cloud compose.pilot.yaml are different environments. Preserve volumes, account ownership and workspace boundaries. Test migrations on disposable copies. Back up and test restoration before destructive changes.
- [Persona framework](Backend/persona_engine/README.md) and [task generation](Backend/TASK_ENGINE.md) apply the same validation to built-in and custom inputs. Keep objective interpretation, selection, capability inspection and verification contract generation independent of paid models. Never send hidden evaluation criteria, advance site knowledge, private selectors or unfiltered history to the persona.
- Gemini BYOK is the sole live reasoning provider. Keep dashboard keys in tab memory for 30 minutes with removal, replacement and sign-out clearing. Never persist or log keys in storage, reports, telemetry, queues, CI or MCP. No fallback provider. Use synthetic data and mocked provider responses by default. Live calls require explicit approval.
- Trace Backend/app/live.py and Backend/explore_website.py plus their shared modules. Preserve [journal and revalidation](Backend/ACTION_EXECUTION.md), [task outcomes](Backend/TASK_OUTCOMES.md), [finding validation](Backend/FINDING_VALIDATION.md) and Backend/interaction_budget.py. Count dispatched interactions. Reobserve confirmed stale targets. Never blindly retry uncertain side effects. Preserve partial evidence and separate execution, outcome and review states. Model claims cannot establish success.
- Keep persona language accessible. Separate technical interpretation from user feedback. Preserve screenshot evidence and logs without adding the verbose verified-observations panel back to the UI.
- Preserve authorization, consent, payment, deletion, login, navigation and browser isolation safeguards. No real customer data. Never open arbitrary network targets to hosted browsers before isolated egress controls and authorization checks are tested.
- Calibration artifacts remain provisional and inactive. No training, dataset expansion or activation unless specifically requested. Keep raw data, credentials, .env files, .omni-db, private identifiers, customer evidence and backups out of Git.

## Deployment and budget

Read [AWS deployment](AWS_DEPLOYMENT.md) before infrastructure work. Recheck live state before making claims. Maintain zero out-of-pocket cloud spending. No paid-plan conversion, new billable resources, public exposure, security rule changes, production deployment or data migration without explicit authorization. Use least privilege. Never request passwords or private keys in chat. Keep Oracle capacity checks disabled until the owner explicitly resumes them. Prefer local containers and local Kubernetes for experiments.

## Checks and handoff

Run relevant focused checks first. For implementation changes use the following from the repository root and report actual failures, skips and environment limitations. For documentation-only changes verify links, calculations, formatting and Git status.

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s Backend/tests -t . -v
node Frontend/scripts/check.mjs
node Frontend/scripts/report-check.mjs
git diff --check
~~~

Confirm Chrome coverage in Backend/tests/test_engineer_pilot.py for journey changes. Use the isolated PostgreSQL instructions in README for database changes. For desktop MCP changes run the separate [MCP checks](local_mcp/README.md). For deployment changes validate Compose with disposable secrets and test restart, health, access denial and rollback locally. Distinguish local fixtures, live cloud checks and real provider tests.

At every milestone update these three separate documents in the same working tree:

- [FYP.md](FYP.md) — research question, implementation, methods, actual results and limitations.
- [DEVOPS.md](DEVOPS.md) — architecture, configuration, deployment status, security, test evidence and rollback.
- [TECHNOLOGY_VENTURE.md](TECHNOLOGY_VENTURE.md) — actual cash, credits, founder effort, unit economics, pilot KPIs and investor implications. Never turn assumptions into actual results.

Append a dated milestone row to each. Record no change or pending evidence where applicable. Update AWS_DEPLOYMENT.md if operations changed. Refresh ROADMAP.md status and next handoff with files, checks, blockers and next action. Report changes, user decisions and unverified behaviour. Keep roadmap summaries short so later chats need only the current block.
