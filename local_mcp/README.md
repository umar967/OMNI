# OMNI local MCP • Milestone 15A

This desktop adapter uses stdio and a running local OMNI API at `http://127.0.0.1:8000`. Stdio opens no network listener. The optional 17A bridge below listens on loopback only. Use only with a trusted desktop client, a trusted local server, an engineer account and synthetic staging data. A connected client can read workspace reports and save plans. Report contents can be sent to that client's model. Do not connect a sensitive workspace.

## Windows setup

From the repository root use a Python installation that includes Tk. The separate environment keeps MCP packages out of the web application and deployment image.

~~~powershell
.\.venv\Scripts\python -m venv .venv-mcp
.\.venv-mcp\Scripts\python -m pip install -r local_mcp\requirements.txt
~~~

Start PostgreSQL and the updated desktop backend. Stop the old backend first if running, after active evaluations finish. Enter an authorized origin including scheme and optional port, without a page path. Setting the origin also restricts dashboard live evaluations in that server process. Clear the variable and restart for normal desktop operation.

~~~powershell
docker compose start db
$env:OMNI_PILOT_ORIGIN = Read-Host 'Authorized staging origin'
.\start.ps1
~~~

In a client supporting local stdio servers, add the following entry using your own absolute paths. Launch the script directly through Python. No tokens, environment secrets or shell wrapper are required.

~~~json
{
  "mcpServers": {
    "omni": {
      "command": "D:\\FYP\\OMNI\\.venv-mcp\\Scripts\\python.exe",
      "args": ["D:\\FYP\\OMNI\\local_mcp\\server.py"]
    }
  }
}
~~~

The first workspace request prompts for local engineer login. Only enter credentials in the local OMNI dialog. A separate masked prompt requests a Gemini key on the first approved start. It is held in this adapter process for 30 minutes and forwarded only in the evaluation request header. Dashboard tab credentials are separate. Close the MCP process to remove or replace its key. A dispatched job can continue in OMNI after a client disconnects. Use Stop before disconnecting if needed. Normal shutdown requests logout. A forced kill can leave the backend session valid until expiry.

## Workflow

1. Use `omni_list_personas` and `omni_get_persona` to choose a profile.
2. Call `omni_generate_tasks` with objective and persona ID. Optionally call `omni_inspect_website` with the staging URL. Inspection requires desktop approval.
3. Save a plan with `omni_create_plan`. Use the suggestion's exact instructions, original objective and suggestion ID to retain generated verification. Omit the latter two for a custom task. Planning, inspection and execution require the configured origin. Listing profiles, generating tasks and reading reports do not.
4. Review the plan. Call `omni_start_evaluation` with plan ID and chosen Gemini model. Confirm locally only if authorized. A live run may consume billable Gemini quota.
5. Poll `omni_get_status` every few seconds. Use `omni_stop_evaluation` for a locally approved stop. After a timeout check the dashboard before starting another evaluation.
6. Use `omni_list_reports` and `omni_get_report`. Follow the local dashboard link for screenshots and journals. Preserve unverified verdicts. Use `omni_submit_feedback` for engineer-approved comments and finding assessments.

Example first request for the client

> Use OMNI to list personas and generate backpack shopping tasks for a first-time user. Show the suggestions and wait before contacting any website.

## Reproduce tests

~~~powershell
.\.venv-mcp\Scripts\python local_mcp\test_session.py
.\.venv\Scripts\python local_mcp\check.py
~~~

The integration test uses an isolated temporary database and workspace, loopback fixtures, Chrome, the real MCP client/server protocol, scripted desktop decisions and a mocked Gemini transport. It requires an interactive Windows installation with Chrome. The check runs both stdio and local HTTP using separate temporary workspaces. The read-only test deliberately calls an unavailable stop tool to check denial.

## Milestone 17A — Streamable HTTP development bridge

Use the same local backend, virtual environments and trusted staging setup as above. From a second interactive terminal run one of these commands.

~~~powershell
# Six tools for personas, offline suggestions, status and report access
.\.venv-mcp\Scripts\python local_mcp\http_bridge.py

# Ten tools including inspection, plan creation, start and cancellation
.\.venv-mcp\Scripts\python local_mcp\http_bridge.py --allow-runs
~~~

Generate a fresh high-entropy token in a password manager (at least 32 random ASCII characters without spaces). Enter it at the hidden prompt. Sign in to OMNI using the desktop dialog. Configure a trusted local Streamable HTTP client for `http://127.0.0.1:8765/mcp` with the token in its private Bearer authentication setting. Keep secrets out of chat, source files and command arguments.

Each process serves a single engineer account. Anyone with the temporary token can use its enabled tools. Access expires after 30 minutes. Stop the bridge with Ctrl+C to revoke access and log out the bridge session. Normal dashboard logout affects its own session. Stop any active evaluation separately before disconnecting. Inspection, start and cancellation require desktop confirmation. Run mode can save plans. The old report feedback tool stays stdio-only.

The bridge supports stateless JSON replies over POST. Do not proxy or tunnel it publicly. Hosted use still requires scoped OAuth grants, web consent, hosted report links, revocation and client-specific testing. The tested client is the Python MCP SDK. No hosted assistant or mobile integration is claimed.
