# OMNI reasoning and product strategy

17C through 17D implemented locally with isolated client tests, 1 January 2027. New provider transports were tested with mocked replies. Connected turns ran with scripted SDK clients. Hosted client compatibility remains unverified. Use [the roadmap](ROADMAP.md) for release status.

OMNI owns testing methodology, execution, verification and storage. The selected model decides how a persona approaches the user's task and describes the simulated experience. A model can propose a finding. Only OMNI can label the evidence supporting it.

## Review of the existing paths

| Path | Current implementation | Keep | Change |
|---|---|---|---|
| Dashboard and CLI | Shared [reasoning interface](Backend/agents/reasoning.py). Dashboard BYOK uses fixed provider endpoints. | Journal, stopping rules, projections and partial reports | Validate live model capabilities separately. |
| [17A desktop and HTTP](local_mcp/README.md) | Connected assistant turns or legacy Gemini BYOK | Loopback development harness | Validate real clients separately. |
| [17B integrated OAuth](Backend/app/mcp_service.py) | Ten local tools with explicit dashboard approval and a choice of connected turns or Gemini BYOK | Scoped consent and workspace isolation | Keep the hosted guard until [client validation](local_mcp/COMPATIBILITY.md). |

## Implementation sequence and acceptance gates

### 1. Provider-independent reasoning

The [live dashboard](Backend/app/live.py), [CLI](Backend/explore_website.py), [exploration](Backend/agents/exploration_agent.py), [screenshot](Backend/agents/persona_agent.py), saved reviews and calculator use the same provider contract. The [scripted adapter](Backend/tests/test_reasoning.py) exists only in tests. Dashboard settings, key header and CLI defaults still target Gemini.

Version 1 passes a projected prompt, explicit purpose, optional JSON schema and optional screenshot. Persona, task, permitted observation and bounded history are rendered into the prompt before dispatch. Image bytes are allowed only for screenshot requests. The adapter returns a JSON object, optional token counts and elapsed milliseconds. Missing counts stay unknown. Dashboard evaluation reports and CLI browser reports include model_usage with per-turn metadata. A missing count makes its aggregate unknown. Retry counts are separate. No pricing estimate is inferred.

The common boundary checks required response fields and drops extra decision keys. Nested feedback validation and task verification remain separate. A malformed decision ends the run with recorded evidence intact. Provider and model selection are scoped to the execution context. The default adapter is fixed. Run the following from the repository root for focused synthetic parity checks.

```powershell
.\.venv\Scripts\python.exe -m unittest Backend.tests.test_reasoning Backend.tests.test_gemini_requests
```

#### Acceptance criteria

- Build a typed request with purpose, persona traits, exact user objective, allowed observations, bounded memory and a versioned response schema. Define decisions and feedback separately. Avoid inferring purpose from a field named action. Use standard JSON Schema internally and translate provider dialects inside adapters.
- Return a validated decision or structured feedback plus optional usage and latency. Normalize authorization, unavailable model, rate limit, timeout, unsupported capability and invalid output errors. A failed request must preserve the last known browser state.
- Keep the turn state machine separate from request transport. A dashboard adapter answers inline. A connected assistant may answer in a later tool call. Neither can execute an action directly.
- Generate personas, interpret objectives, inspect capabilities, select checks, capture evidence, verify outcomes and store reports deterministically in OMNI. Exclude inspection results, hidden tests, criteria, target fingerprints, selectors and private execution records from all persona inputs. Preserve equivalent treatment of built-in and custom inputs.
- Gate on identical fixture actions, outcomes and redacted reports for fake and mocked Gemini across CLI and dashboard. Test malformed responses, interruption and concurrent workspace isolation. No live key required.

### 2. Dashboard BYOK

Settings takes only the model ID and API key. Infer the provider from the model prefix and reject unknown IDs. A different provider requires a fresh key. MCP defaults to the requesting assistant for each connection. Implement Gemini first, then OpenAI, Anthropic Claude, DeepSeek and explicitly approved compatible endpoints. Track structured output, vision, usage and model discovery separately. Reject unsupported combinations before opening Chrome. Never silently switch model or provider.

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

Offline decision replay, 2027-01-01. Run python -m Backend.research.benchmark_turns with optional tiktoken 0.14.0 and the o200k_base vocabulary. Each scenario uses two profiles and six synthetic snapshots. Inputs include the action schema. The direct baseline is a shorter instruction with equivalent controls and action history. OMNI adds safety, persona and task instructions.

| Fixture | Direct | Previous OMNI | Optimized OMNI |
|---|---:|---:|---:|
| Shopping | 9,390 | 17,070 | 14,242 |
| Episode | 9,158 | 16,838 | 14,130 |
| Returns | 9,158 | 16,838 | 14,130 |
| Total | 27,706 | 50,746 | 42,502 |

Compact JSON and repeated-text removal saved 8,244 tokens (16.2%) on these deliberately repetitive inputs. Direct prompts were smaller. No real decisions, API envelopes, output tokens, live quality or billing were measured in this replay. The wider study below remains pending.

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

MCP supports discovery, recommendations, planning, execution, progress, summaries and report Q&A. The dashboard supports detailed persona editing, live viewing, evidence timelines, full reports, comparisons across personas and versions, historical analytics, projects, teams and billing. Teams and billing remain future work.

Treat acquisition through MCP and dashboard retention as hypotheses. Measure consented first runs, completed runs, link opens, repeat use, browser minutes, storage and support cost. Test willingness to pay for execution capacity, retention, analytics and collaboration. Compare revenue with measured infrastructure and operating costs. No assumption of free assistant use, zero marginal cost or proven conversion.


## 17D local usage

- Open Reports Library → History and comparisons, or open Project analytics. The compact index recomputes objective verdicts from saved history and separates unconfirmed outcomes. Counts reflect browser reports only. Persona grouping uses display names, so identically named profiles are grouped together.
- Choose a reference and comparison from the same project with matching task text and starting URL. A URL digest supports equality without adding query strings to the list. Older sessions without URLs cannot be paired. Select runs from known releases manually. Dates alone cannot establish a release or the cause of a change.
- MCP report summaries link to the report, evidence, comparison and analytics. Active status links to the watch view. Links contain no bearer token and the dashboard resolves resources in the signed-in workspace. Form controls are masked in transient step previews. Visible page text may still contain personal data.
- Local Chrome checks cover signed-out return to comparison, evidence routing, a live frame during a connected turn and second-workspace denial. Run the frontend report checks for comparison matching and escaping. No AWS change is implied.
