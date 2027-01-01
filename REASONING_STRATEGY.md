# OMNI reasoning and product strategy

Proposed design, 1 January 2027. No new provider, hosted endpoint, client compatibility or token savings are claimed. Use [the roadmap](ROADMAP.md) for release status.

OMNI owns testing methodology, execution, verification and storage. The selected model decides how a persona approaches the user's task and describes the simulated experience. A model can propose a finding. Only OMNI can label the evidence supporting it.

## Review of the existing paths

| Path | Current implementation | Keep | Change |
|---|---|---|---|
| Dashboard and CLI | [Exploration agent](Backend/agents/exploration_agent.py) calls [Gemini JSON generation](Backend/agents/gemini_requests.py). The live runner and CLI import Gemini configuration and errors. | Action journal, validation, stopping rules, persona projection and partial reports | Move SDK, model lookup, schema conversion, credential lookup and retry translation behind an adapter. Include screenshot analysis in the capability audit. |
| [17A desktop and HTTP](local_mcp/README.md) | Local adapter prompts for a separate Gemini key for approved execution. | Loopback development harness and synthetic tests | Exercise the new turn protocol locally without the key prompt. Keep legacy BYOK explicit and separate. |
| [17B integrated OAuth](Backend/app/mcp_service.py) | Nine local tools. Starting a run creates an approval request with a model name. The approving dashboard tab supplies Gemini credentials. | OAuth, workspace checks, scoped approval, cancellation, status and report links | Bind approval to the client, engineer, plan revision, limits and reasoning mode. Connected runs need no dashboard model or key. Preserve the hosted-mode guard until a dedicated deployment review. |

## Implementation sequence and acceptance gates

### 1. Provider-independent reasoning

First deliver a behavior-preserving Gemini refactor and a deterministic fake. Trace [live dashboard](Backend/app/live.py), [CLI](Backend/explore_website.py), [exploration](Backend/agents/exploration_agent.py) and [screenshot](Backend/agents/persona_agent.py) paths. Start with one decision and one feedback request, then move remaining model calls behind the same boundary.

- Build a typed request with purpose, persona traits, exact user objective, allowed observations, bounded memory and a versioned response schema. Define decisions and feedback separately. Avoid inferring purpose from a field named action. Use standard JSON Schema internally and translate provider dialects inside adapters.
- Return a validated decision or structured feedback plus optional usage and latency. Normalize authorization, unavailable model, rate limit, timeout, unsupported capability and invalid output errors. A failed request must preserve the last known browser state.
- Keep the turn state machine separate from request transport. A dashboard adapter answers inline. A connected assistant may answer in a later tool call. Neither can execute an action directly.
- Generate personas, interpret objectives, inspect capabilities, select checks, capture evidence, verify outcomes and store reports deterministically in OMNI. Exclude inspection results, hidden tests, criteria, target fingerprints, selectors and private execution records from all persona inputs. Preserve equivalent treatment of built-in and custom inputs.
- Gate on identical fixture actions, outcomes and redacted reports for fake and mocked Gemini across CLI and dashboard. Test malformed responses, interruption and concurrent workspace isolation. No live key required.

### 2. Dashboard BYOK

Add provider and compatible model selection in Settings. Implement Gemini first, then OpenAI, Anthropic Claude, DeepSeek and explicitly approved compatible endpoints. Track structured output, vision, usage and model discovery separately. Reject unsupported combinations before opening Chrome. Never silently switch model or provider.

Retain the 30-minute tab-memory lifetime, clear on replacement, removal, sign-out and provider change. Bind each key to one provider and trusted destination. Use HTTPS, a request-scoped backend client and ephemeral run memory. Never put keys in URLs, storage, serialized jobs, prompts, logs, exports, MCP or reports. Do not accept arbitrary provider URLs. Test cancellation, expiry, two simultaneous keys, redacted failures and absence of credential leakage with synthetic markers.

### 3. Connected-assistant MCP

The assistant calls OMNI repeatedly. MCP access alone does not grant OMNI a model API or guarantee autonomous tool calls. A separate provider key is unnecessary only for clients that complete this loop. The user's assistant plan and usage limits still apply.

1. Discover or recommend personas, create a plan and request explicit approval. Show users the plan in the dashboard. Return only the task, persona and safe plan metadata to the reasoning conversation. Keep private checks out of earlier tool results too.
2. After approval, open an isolated browser. Return a short-lived run reference, turn number, bounded visible text and opaque control IDs. Treat site content as untrusted data.
3. The assistant submits one typed action and a brief persona reaction. Check scope, ownership, turn, budget, target freshness and safety before dispatch. Replay the stored result for identical retries. Reject conflicting duplicates. Never repeat an uncertain side effect.
4. Record the action and evidence. Return the next compact observation. Reobserve stale targets. Stop on cancellation, expiry, idle timeout, exhausted budget or a safety boundary. Release browser capacity and retain partial evidence on disconnect.
5. Collect layperson feedback separately. Verify outcomes against the journal and independent browser facts. Provide progress, summary, report questions and scoped links. Never let feedback declare success. Keep cross-run report data out of persona reasoning. Test whether prior chat context compromises persona isolation and disclose that limitation.

Run the protocol through both local harnesses. Test revoked grants, cross-workspace references, repeated calls, hostile page text, reconnects, cancellation and missing feedback. No fallback to OMNI-funded inference. Offer dashboard BYOK explicitly when a client cannot complete the loop.

### 4. Token optimization and benchmark

Measure a baseline before changing prompts. Send only relevant visible controls, concise text, recent outcomes and changes since the last turn. Refresh the compact snapshot after navigation or loss of synchronization. Keep raw HTML, full history and evidence images out of routine requests. Request visual input only for an explicit supported visual task. Deduplicate unchanged observations, bound retries and detect repeated no-progress actions without counting a repeated action as success.

Record per run and purpose the provider/model or reported client, calls, retries, input/output and cached tokens where exposed, elapsed time, browser minutes and evidence bytes. Distinguish measured, estimated and unavailable values. Never count missing assistant usage as zero. Separate user inference expense from OMNI hosting cost. Use dated rates and avoid double-counting cached tokens.

Compare direct prompting, OMNI baseline and optimized OMNI on paired cases. Hold objective wording, persona, model/version, starting state, site fixture, browser tools, safety rules and budgets fixed. Give the direct baseline equivalent browser access without OMNI's planner. Reset data between attempts, randomize order and repeat each case. Include built-in and custom personas, successful tasks, deceptive success messages and impossible tasks. Reserve unseen cases.

Use independent ground truth and blinded human review. Publish counts and denominators, not just percentages. Report completion accuracy, false successes among failed tasks and among declared successes, unknown coverage, persona consistency, supported and useful findings, token use, latency, cost and repeatability across resets. Report interrupted trials separately. Keep simulation distinct from human research.

### 5. Client validation and hosted access

ChatGPT, Claude and Gemini are separate untested targets. For each record product surface, version, date, transport, OAuth callback, consent prompts, supported turn count, timeout, usage visibility, cancellation, isolation, report access and result. A successful SDK test alone cannot establish product support. Mark partial support and any manual continuation explicitly.

Before remote testing, configure trusted HTTPS discovery and callbacks, scoped authorization and revocation, request limits, browser quotas and deployment-safe grant storage. Test access denial and restart behavior in staging. Keep production closed until separately approved. Do not remove the local-only safeguard to simulate deployment.

### 6. Authenticated links and live viewing

Return relevant links alongside useful answers. Watch Live applies to active runs, View Full Report and Inspect Evidence to saved results, Compare Personas to comparable runs and View Project Analytics to accessible projects. Only emit implemented destinations. Resolve opaque IDs after login, preserve the intended destination and recheck workspace membership on every request. Never embed bearer credentials. Test signed-out, wrong-account, deleted resource and expired-session behavior. Authorize live frames separately and stop streaming on revocation.

### 7. Product and business development

MCP supports discovery, recommendations, planning, execution, progress, summaries and report Q&A. The dashboard supports detailed persona editing, live viewing, evidence timelines, full reports, comparisons across personas and versions, historical analytics, projects, teams and billing. Build comparison and analytics after stable run metadata exists.

Treat acquisition through MCP and dashboard retention as hypotheses. Measure consented first runs, completed runs, link opens, repeat use, browser minutes, storage and support cost. Test willingness to pay for execution capacity, retention, analytics and collaboration. Compare revenue with measured infrastructure and operating costs. No assumption of free assistant use, zero marginal cost or proven conversion.
