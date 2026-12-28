import { state } from "../state.js";
import { imageUrl } from "../api.js";
import { esc, btn, link, heading, empty, date, steps } from "../components/ui.js";

const exploration = (r) => r.kind === "exploration";
const feedbackCount = (r) => {
  const f = r.persona_feedback || {};
  return (f.overall_impression ? 1 : 0) + ["what_worked_well", "difficult_moments", "suggested_improvements"].reduce((n, key) => n + (f[key]?.length || 0), 0);
};
const reviewDetails = {all_rejected:"No usable persona comments", partially_accepted:"Review partially accepted", accepted:"Reviewed", invalid_response:"Invalid review response", provider_failure:"Provider failure", processing_failure:"Review processing failed"};
const reviewLabel = (value, detail) => reviewDetails[detail] || (value === "completed" ? "Reviewed" : ["partial", "not_completed"].includes(value) ? "Review incomplete" : value === "unavailable" ? "Review unavailable" : value || "Not recorded");
const title = (r) => exploration(r) ? `Browser exploration · ${r.actions_recorded || 0} recorded actions` : r.task || r.id;

export function reportRows(records) {
  return records.length ? records.map((r) => `
    <div class="listrow"><div class="row"><span class="avatar">↗</span><div>
      <h3>${esc(title(r))}</h3><small>${esc(r.persona)} · ${exploration(r) ? feedbackCount(r) : r.findings.length} ${exploration(r) ? "persona comments" : "findings"}
      · ${exploration(r) ? esc(reviewLabel(r.review_status,r.review_disposition)) : r.imported ? "Existing report" : esc(date(r.created_at))}</small>
    ${exploration(r) && r.evidence_incomplete ? '<span class="badge warn">Incomplete evidence</span>' : ""}</div></div><div class="row"><span class="badge">${exploration(r) ? "Exploration" : r.kind === "mobile" ? "Android Calculator" : "Screenshot UX"}</span>${link("View report ↗", `report/${r.id}`)}</div></div>
  `).join("") : empty("No reports in this view. Start an evaluation or choose another filter.");
}

export function reports() {
  return heading("The bigger picture.", "Your saved screenshot evaluations and browser explorations.", link("＋ New exploration", "deck", "primary")) + `
    <section class="panel"><div class="row wrap" style="margin-bottom:20px">
      <input id="reportsearch" aria-label="Search reports" placeholder="Search tasks, personas or findings…" value="${esc(state.search)}">
      <select id="reportfilter" aria-label="Filter by project" style="max-width:240px"><option value="">All reports</option>
        <option value="ungrouped" ${state.projectFilter === "ungrouped" ? "selected" : ""}>Ungrouped reports</option>
        ${state.projects.map((p) => `<option value="${esc(p.id)}" ${state.projectFilter === p.id ? "selected" : ""}>${esc(p.name)}</option>`).join("")}
      </select></div><div id="reportrows">${filteredRows()}</div></section>`;
}

export function filteredRows() {
  const query = state.search.toLowerCase();
  return reportRows(state.reports.filter((r) =>
    JSON.stringify([r.task, r.persona, r.findings, r.id, r.kind]).toLowerCase().includes(query) &&
    (!state.projectFilter || (state.projectFilter === "ungrouped" ? !r.project_id : r.project_id === state.projectFilter))));
}

function claimDetails(r) {
  if (!exploration(r)) return "";
  const cited = new Set(r.findings.flatMap(f => f.observation_ids || []));
  const facts = (r.verified_observations || []).filter(o => o.kind !== "control_observed" || cited.has(o.id));
  return `<section class="spacer"><span class="evidence-label">OBSERVED</span><h2>Verified observations</h2><p class="muted">Narrow facts checked against recorded browser data. Quoted page text is not independently verified website content, and these observations alone do not establish UX defects.</p>
    ${facts.map(o => `<details class="hint spacer" id="observation-${esc(o.id)}"><summary>${esc(o.statement)}</summary><small>${esc(o.classification)} · ${esc(o.id)}</small><p>${esc(o.affected_page)}</p>${(o.limitations || []).map(l => `<p>${esc(l)}</p>`).join("")}</details>`).join("") || empty("No claim-level observations are available for this report.")}
    ${r.execution_limitations?.length ? `<div class="hint warning spacer"><h3>Execution and evidence limitations</h3><p>These are not established defects in the tested website.</p>${r.execution_limitations.map(x => `<p>${esc(x.statement)}</p>`).join("")}</div>` : ""}</section>`;
}

function unsupportedClaims(r) {
  const historical = exploration(r) ? r.findings.filter(f => f.version !== "1.0" || f.classification !== "ux_hypothesis") : [];
  const items = [...(r.unsupported_claims || []), ...historical.map(f => ({reason: "Historical assertion: claim-level validation was not run.", proposal: f}))];
  if (exploration(r) && r.experience_summary) items.push({reason: "Unverified historical narrative; the recorded journey above is authoritative.", proposal: r.experience_summary});
  return items.length ? `<details class="hint warning spacer"><summary>Unsupported or unverified assertions (${items.length})</summary><p>Excluded from verified observations and accepted UX hypotheses. Original text is retained for inspection, not endorsed.</p>${items.map(x => `<div class="spacer"><strong>${esc(x.reason)}</strong><pre>${esc(JSON.stringify(x.proposal, null, 2))}</pre></div>`).join("")}</details>` : "";
}

function findings(r) {
  if (exploration(r)) {
    const items = r.findings.filter(f => f.version === "1.0" && f.classification === "ux_hypothesis");
    return items.length ? items.map(f => `<article class="finding">
      <span class="evidence-label interpretation">HYPOTHESIS</span><span class="badge warn">UX hypothesis · Developer review required</span><h3>${esc(f.issue)}</h3>
      <small>${esc(f.category)} · ${esc(f.affected_page)}${f.affected_control_id != null ? ` · control ${esc(f.affected_control_id)}` : ""}</small>
      <p class="spacer"><strong>Recorded symptom</strong></p>${f.observed_symptom.map(x => `<p>${esc(x)}</p>`).join("")}
      <p class="spacer"><strong>Unverified interpretation</strong><br>${esc(f.hypothesis)}</p>
      <p><strong>Potential impact — interpretation, not measurement</strong><br>${esc(f.potential_user_impact)}</p>
      <p><strong>Proposed expected behavior</strong><br>${esc(f.expected_behavior)}</p>
      <h4 class="spacer">Reproduction steps from the recorded run</h4><ol>${f.reproduction_steps.map(x => `<li>Step ${esc(x.step)}: ${esc(x.action)}${x.control ? ` on ${esc(x.control)}` : ""} · ${esc(x.url || "URL unavailable")} · ${esc(x.result)}${x.input_omitted ? " (entered value omitted)" : ""}</li>`).join("")}</ol>
      <p class="spacer"><strong>Supporting observations</strong> ${f.observation_ids.map(id => `<a href="#observation-${esc(id)}" data-capture-ref="observation-${esc(id)}">${esc(id)}</a>`).join(", ")}</p>
      <p><strong>Before/after evidence</strong></p>${f.supporting_evidence.filter(e => e.source === "screenshot").map(e => `<small>Step ${esc(e.step)} ${esc(e.phase)} screenshot: ${esc(e.availability)}<br></small>`).join("")}
      ${btn("Inspect before/after evidence →", "report-tab", "link spacer", "Evidence")}
      <p class="spacer"><strong>Developer recommendation · Suggested improvement — proposed</strong><br>${esc(f.suggested_improvement)}</p>
      <details class="spacer"><summary>Validation scope and limitations</summary><p>Status: ${esc(f.validation_status)}. Semantic accuracy has not been proven.</p>${f.limitations.map(l => `<p>${esc(l)}</p>`).join("")}</details>
    </article>`).join("") : empty(r.review_status === "completed" ? "No supported UX hypotheses were retained in this review. This does not prove the interface has no issues." : "No supported UX hypotheses are available. Review coverage and evidence limitations before drawing conclusions.");
  }
  if (!r.findings.length) return empty("No issues were identified within the recorded evaluation scope.");
  return r.findings.map((f, i) => `<article class="finding"><span class="badge">Unverified model interpretation</span>
    <small>OM-${i + 1} · ${esc(f.category || "Screenshot review")}</small><h3>${esc(f.issue)}</h3>
    <p>${esc(f.explanation || f.potential_persona_impact || "")}</p><p><strong>Model-cited evidence (not claim-validated)</strong><br>${esc(f.evidence)}</p>
    ${btn("Inspect evidence →", "report-tab", "link spacer", "Evidence")}</article>`).join("");
}

function recommendations(r) {
  if (exploration(r)) {
    const suggestions = r.persona_feedback?.suggested_improvements || [];
    return suggestions.length ? `<section><h2>Developer recommendations</h2>${suggestions.map(i=>`<p>${esc(i.comment)}</p>`).join("")}</section>` : "";
  }
  const items = r.findings.map((f, i) => ({ ...f, number: i + 1 })).filter(f => f.recommendation);
  return items.length ? `<section class="spacer"><h2>Developer recommendations</h2>${items.map(f => `<div class="hint spacer"><strong>OM-${f.number} · ${esc(f.issue)}</strong><p>${esc(f.recommendation)}</p></div>`).join("")}</section>` : "";
}

function feedback(r) {
  const data = r.persona_feedback;
  if (r.review_disposition === "all_rejected" || r.review_disposition === "invalid_response")
    return `<div class="hint warning spacer"><strong>${esc(reviewLabel(r.review_status,r.review_disposition))}</strong><p>${esc(r.review_disposition === "all_rejected" ? "See the recorded visit and review limitations." : r.review_error)}</p></div>`;
  if (!data) return exploration(r) ? `<div class="hint warning spacer"><strong>Persona feedback is unavailable</strong><p>${esc(r.review_error || r.stop_reason || "The model review did not finish.")}</p><p>${r.actions_recorded || 0} actions were recorded. Open Evidence to inspect them. No usability verdict was produced.</p></div>` : "";
  return `<section class="spacer"><span class="evidence-label interpretation">PERSONA INTERPRETATION</span><h2>Persona experience</h2><p class="muted spacer">${esc(r.feedback_note || "AI-inferred reactions from recorded interactions, not measured human feelings.")}</p>
    ${Object.values(data).flat().some(i=>i?.evidence_assessment === "unconfirmed") ? "<p>Some interpretations have no independent confirmation. See the interaction timeline for available records.</p>" : ""}
    ${[["Overall impression", data.overall_impression ? [data.overall_impression] : []], ["What worked well", data.what_worked_well], ["Difficult moments", data.difficult_moments], ["Suggested improvements", data.suggested_improvements]].map(([label, items]) =>
      items?.length ? `<div class="finding"><h3>${label}</h3>${items.map((item) => `<p class="spacer">${esc(item.comment)}</p><small>${item.classification === "ux_hypothesis" ? "Hypothesis — developer review required" : "Historical assertion — unverified"}.${item.steps?.length ? " Steps " + esc(item.steps.join(", ")) : ""} ${esc(item.evidence || "")}${item.evidence_id ? ` · ${esc(item.evidence_id)}` : ""}</small>`).join("")}</div>` : "").join("")}</section>`;
}

function scope(r) {
  if (!exploration(r)) return `<h2>Evaluation scope</h2>${r.cases?.length ? r.cases.map((c) => `<div class="listrow"><div><h3>${esc(c.title)}</h3><p class="muted">${esc(c.expected)}</p></div><span class="badge">Reviewed</span></div>`).join("") : empty("The original report did not record individual review cases.")}<p class="muted spacer">Screenshot review does not produce a functional pass/fail verdict for each case.</p>`;
  const flows = r.flow_assessments || [];
  return `<h2>Recorded exploration scope</h2><p class="muted spacer">${r.actions_recorded || 0} actions · ${esc(r.stop_reason || "Stop reason not recorded")}</p>
    ${flows.map((f) => `<div class="finding"><span class="badge">${esc(f.status)}</span><h3>${esc(f.flow || f.name)}</h3><p class="muted">${esc(f.explanation)}</p><small>Steps ${esc((f.steps || []).join(", "))}</small></div>`).join("")}
    ${r.coverage?.flows?.length ? `<h3 class="spacer">Configured flow checks</h3>${r.coverage.flows.map((f) => `<div class="listrow"><span>${esc(f.name)}</span><span class="badge">${esc(f.status)}</span></div>`).join("")}` : ""}
    ${r.coverage_gaps?.length ? `<div class="hint spacer"><strong>Coverage gaps</strong>${r.coverage_gaps.map((g) => `<p>${esc(g)}</p>`).join("")}</div>` : ""}`;
}

const elapsed = (value) => typeof value === "number" && Number.isFinite(value) && value >= 0
  ? `${Math.floor(value / 60).toString().padStart(2, "0")}:${Math.floor(value % 60).toString().padStart(2, "0")}` : "Time not recorded";

function perceptionPolicy(r) {
  if (!exploration(r)) return "";
  const p = r.perception_policy;
  if (!p || p.mode === "legacy_unrecorded") return '<p class="hint spacer">Perception policy: not recorded in this historical report.</p>';
  return `<details class="hint spacer"><summary>Persona perception policy · ${esc(p.mode)}</summary>
    <p>Parameter status: ${esc(p.parameter_status)}. No human-data calibration is active.</p>
    <p>Candidate budget: ${esc(p.parameters?.candidate_budget ?? "All observed controls (baseline)")}. Policy rejections: ${esc(p.policy_rejections || 0)}.</p>
    ${p.mixed_policy_history ? '<p class="warning">This history contains different or unrecorded policies; do not treat it as a matched single-mode benchmark.</p>' : ""}
    <pre>${esc(JSON.stringify(p.parameters || {}, null, 2))}</pre>
    ${(p.recorded_decisions || []).map(s => `<p>Step ${esc(s.step)} · ${esc(s.mode)} · ${esc(s.projected_controls ?? "Unknown")} projected / ${esc(s.observed_controls ?? "Unknown")} observed controls · ${esc(s.actionable_controls ?? "Unknown")} permitted targets${s.rejected ? " · decision rejected" : ""}${s.scan_pass != null ? ` · scan pass ${esc(s.scan_pass)} (${s.scan_available ? "more scanning available" : "scanning unavailable or exhausted"})` : ""}${s.text ? ` · text ${esc(s.text.exposed_fragments)} exposed / ${esc(s.text.observed_fragments)} observed · source ${esc(s.text.source_status)}${s.text.partial ? " · text coverage limited" : ""}` : ""}</p>`).join("")}
    ${(p.limitations || []).map(x => `<p>${esc(x)}</p>`).join("")}</details>`;
}

function experienceSummary(r) {
  if (!exploration(r)) return "";
  const trace = r.journey_summary;
  return `<section class="experience-summary"><div class="sectionhead"><h2>Task outcome and recorded journey</h2><span class="badge">Recorded evidence</span></div>
    ${r.evidence_incomplete ? '<p class="hint warning">Incomplete evidence: inspect the action journal and missing captures in Journey evidence.</p>' : ""}
    <div class="journey-outcome"><div><small>Task completion assessment</small><h3>${esc(r.objective_report?.executive_status || "COMPLETION UNVERIFIED")}</h3></div><div><small>Session ending</small><p>${esc(trace?.stop_reason || r.stop_reason || "Not recorded")}</p></div></div>
    ${r.interaction_budget ? `<details class="hint spacer"><summary>Interaction budget and progress</summary><p>${r.interaction_budget.mode === "fixed_pilot" ? `Fixed pilot limit ${esc(r.interaction_budget.absolute_ceiling)} · Dispatched ${esc(r.interaction_budget.dispatched_interactions)}` : `Initial estimate ${esc(r.interaction_budget.initial_budget)}`} · Extensions ${esc(r.interaction_budget.extension_count)} · Recorded interactions ${esc(r.interaction_budget.total_interactions)} · Browser actions executed ${esc(r.interaction_budget.executed_interactions ?? "Unknown")} · Dispatched total ${esc(r.interaction_budget.dispatched_interactions ?? "Unrecorded")}${r.interaction_budget.absolute_ceiling != null ? " · Absolute ceiling " + esc(r.interaction_budget.absolute_ceiling) : ""}</p>${r.interaction_budget.decisions_generated != null ? `<p>Decisions ${esc(r.interaction_budget.decisions_generated)} · Attempts ${esc(r.interaction_budget.actions_attempted)} · Blocked before dispatch ${esc(r.interaction_budget.blocked_before_dispatch)} · Acknowledged ${esc(r.interaction_budget.actions_acknowledged)} · Independently verified action effects ${esc(r.interaction_budget.independently_verified_actions)}</p>` : ""}<p>Execution: ${esc(r.interaction_budget.execution_status)}</p><p>Completed: ${esc(r.interaction_budget.completed.join(", ") || "None")}</p><p>Remaining: ${esc(r.interaction_budget.remaining.join(", ") || "None")}</p>${r.interaction_budget.extensions.map(e=>`<p>Step ${esc(e.step)} · ${esc(e.reason)}</p>`).join("")}</details>` : ""}
    ${r.persona_stop_statement ? `<p><strong>Persona’s stated reason for stopping</strong> ${esc(r.persona_stop_statement)}</p>` : ""}
    ${r.objective_report ? `<p>${esc(r.objective_report.explanation)}</p><ol>${r.objective_report.objectives.map(o => `<li><strong>${esc(o.expected)}</strong> · ${esc(o.verification_status || o.status)}<p>${esc(o.actual)}</p>${o.source ? `<small>Source: ${esc(o.source)}</small>` : ""}${(o.evidence || []).map(e=>`<p>Step ${esc(e.step)} · ${esc(e.action)} · ${esc(e.execution || "Execution unrecorded")} · ${esc(e.dispatch || "Dispatch unrecorded")} · ${esc(e.after_available ? "Observed changes: " + (e.changed_fields.join(", ") || "none recorded") : "After-observation unavailable")}</p>`).join("")}<small>Reason certainty: ${esc(o.reason_certainty)}${o.steps.length ? " · Journey evidence, steps " + esc(o.steps.join(", ")) : ""}</small></li>`).join("")}</ol>` : ""}
    ${r.persona_feedback?.overall_impression?.classification === "ux_hypothesis" ? `<p><strong>Simulated overall impression</strong> ${esc(r.persona_feedback.overall_impression.comment)}</p>` : ""}
    <p class="spacer">${esc(trace?.text || "No execution summary is available for this report.")}</p>
    ${r.outcome_verification ? `<details class="hint spacer"><summary>Independent browser verification</summary><p>${esc(r.outcome_verification.reason)}</p><p>Execution: ${esc(r.execution_status || "Not recorded")}</p>${(r.outcome_verification.evidence || []).map(e => `<div id="verification-${esc(e.id)}"><small>Evidence ${esc(e.id)} · ${Array.isArray(e.steps) ? `Steps ${esc(e.steps.join(", "))}` : e.step ? `step ${esc(e.step)}` : "endpoint inspection"}</small><pre>${esc(JSON.stringify({at: e.at, conditions: e.conditions ?? e.condition, observed: e.observed}, null, 2))}</pre></div>`).join("")}${(r.outcome_verification.limitations || []).map(x => `<p>${esc(x)}</p>`).join("")}</details>` : ""}</section>`;
}

function evidence(r) {
  if (!exploration(r)) return `<h2>Evaluation screenshot</h2>${r.screenshot_id ? `<a href="${imageUrl(r.screenshot_id)}" target="_blank" rel="noopener"><img class="screen-preview evidence-full spacer" src="${imageUrl(r.screenshot_id)}" alt="Original evaluation screenshot"></a>` : empty("No screenshot was associated with this report.")}`;
  const seen = new Map();
  return `<h2>Persona journey evidence</h2><p class="muted spacer">Recorded screens in execution order. Timestamps are elapsed session time, not human task time. Identical captures reference the earlier image; missing evidence stays visible.</p>
    <div class="journey-timeline">${!state.evidence.length ? empty("No interaction trace is available for this run.") : state.evidence.map(row => {
      const issues = (r.findings || []).map((f, i) => ({...f, number: i + 1})).filter(f => f.steps?.includes(row.step));
      const objectives = (r.objective_report?.objectives || []).filter(o => o.steps?.includes(row.step));
      const captures = ["before", "after"].map(phase => {
        const src = row.screenshots?.[phase];
        const meta = row.capture_metadata?.[phase] || {};
        const title = meta.title || row[phase]?.title || row[phase]?.url || "Page title not recorded";
        if (!src) return `<div class="hint spacer">${phase === "before" ? "Before" : "After"} capture unavailable. This state cannot be reconstructed.</div>`;
        const existing = meta.sha256 && seen.get(meta.sha256);
        const id = `capture-${row.step}-${phase}`;
        if (meta.sha256 && !existing) seen.set(meta.sha256, {id, step: row.step, phase});
        const figure = `<figure class="journey-capture" id="${id}"><figcaption><strong>${esc(title)}</strong><small>${phase === "before" ? "Before action" : "After action"} · ${elapsed(meta.elapsed_seconds)} · ${esc(row[phase]?.url || meta.url || "URL not recorded")}</small></figcaption>
          ${existing ? `<p class="hint">Identical to step ${esc(existing.step)} (${existing.phase}). <a href="#${existing.id}" data-capture-ref="${existing.id}">View earlier capture ↑</a></p>` : `<a href="${esc(src)}" target="_blank" rel="noopener"><img class="screen-preview evidence-full" src="${esc(src)}" alt="Step ${esc(row.step)}, ${phase} ${esc(row.action)}: ${esc(title)}" loading="lazy"></a>`}
          ${meta.ready === false ? `<div class="hint warning spacer">Capture readiness was incomplete: ${esc(meta.pending_images ?? "unknown")} visible images unresolved${meta.busy ? "; loading indicators remained" : ""}${meta.fonts_ready === false ? "; fonts were still loading" : ""}. This is an evidence limitation, not a confirmed website issue.</div>` : !Object.hasOwn(meta, "ready") ? `<small>Loading readiness was not recorded for this capture.</small>` : ""}</figure>`;
              return phase === "before" && row !== state.evidence[0] ? `<details class="spacer"><summary>Inspect state before this action</summary>${figure}</details>` : figure;
      }).join("");
      return `<article class="journey-step"><div class="journey-step-heading"><span class="journey-number">${esc(row.step)}</span><div><h3>${esc(row.action || "Recorded interaction")}${row.target_label ? ` · ${esc(row.target_label)}` : ""}</h3><small>${elapsed(row.elapsed_seconds)} · ${esc(row.result || "Result not recorded")}</small></div></div>
        <small>Action status: ${esc(row.action_status || "Legacy — dispatch not recorded")} · Dispatch: ${esc(row.dispatch_state || "Not recorded")}</small>
        <small>Target ${esc(row.target_id ?? "unrecorded")} · Identity ${esc(row.target_identity || "unrecorded")} · Validation ${esc(row.validation_result || "unrecorded")}</small>
        ${row.recovery_decision ? `<p>${esc(row.recovery_decision)}</p>` : ""}
        ${objectives.map(o => `<p><small>Linked objective · ${esc(o.expected)} · ${esc(o.verification_status || o.status)}</small></p>`).join("")}
        ${row.evidence_gaps?.length ? `<div class="hint warning spacer"><strong>Incomplete evidence</strong>${row.evidence_gaps.map(g => `<p>${esc(g)}</p>`).join("")}</div>` : ""}
        ${row.experience_note ? `<p><strong>Simulated experience:</strong> ${esc(row.experience_note)}</p>` : ""}
        ${row.reason ? `<p class="muted spacer"><strong>Agent's stated intention:</strong> ${esc(row.reason)}</p>` : ""}
        ${issues.length ? `<div class="hint spacer"><strong>Associated candidate issues</strong>${issues.map(f => `<p>OM-${f.number} · ${esc(f.issue)} <span class="badge">${f.classification === "ux_hypothesis" ? "Hypothesis — unverified" : "Historical assertion — unverified"}</span></p>`).join("")}</div>` : ""}
        ${captures}</article>`;
    }).join("")}</div>`;
}

export function reportPanel(r) {
  return `${state.reportTab === "Overview" ? `${experienceSummary(r)}${feedback(r)}${perceptionPolicy(r)}${claimDetails(r)}<h2 class="spacer">${exploration(r) ? "Potential UX issues" : "Model observations"}</h2>${exploration(r) && !r.findings.length && r.persona_feedback?.difficult_moments?.length ? r.persona_feedback.difficult_moments.map(i=>`<p>Simulated persona difficulty · ${esc(i.comment)}</p>`).join("") : findings(r)}${recommendations(r)}${unsupportedClaims(r)}` : state.reportTab === "Review cases" ? scope(r) : ["loading","pending"].includes(state.evidenceStatus) ? '<p role="status">Loading interaction evidence…</p>' : state.evidenceStatus === "error" ? empty("Evidence could not be loaded.", btn("Retry","report-tab","ghost","Evidence")) : evidence(r)}
    ${r.limitations?.length ? `<details class="hint spacer"><summary>Limitations and unverified observations</summary>${r.limitations.map((v) => `<p>${esc(v)}</p>`).join("")}</details>` : ""}`;
}

export function report() {
  const r = state.report;
  if (!r) return empty("Report not found.", link("Reports Library", "reports"));
  if (r.kind === "mobile") return heading("Android Calculator report", r.task, link("Reports Library", "reports")) +
    `${caseResults(r)}<section class="panel"><h2>${esc(r.conclusion)}</h2><p>${esc(r.persona)} · Google Calculator</p><h3>Acknowledged taps</h3><p>${esc(r.taps.join(" → ") || "None recorded")}</p><h3>Simulated persona feedback</h3><p>${esc(r.feedback || "No feedback recorded.")}</p><p>${esc(r.limitation || "")}</p><p>${esc(r.cleanup_warning || "")}</p></section>`;
  const severity = { High: 0, Medium: 0, Low: 0 };
  r.findings.forEach((f) => severity[f.severity] = (severity[f.severity] || 0) + 1);
  const metrics = exploration(r)
    ? [["Interactions performed", r.actions_executed ?? r.actions_recorded ?? 0],
       ["Persona comments", feedbackCount(r)],
       ["What worked well", r.persona_feedback?.what_worked_well?.length || 0],
       ["Suggested improvements", r.persona_feedback?.suggested_improvements?.length || 0]]
    : [["Recorded findings", r.findings.length], ["High", severity.High], ["Medium", severity.Medium], ["Low", severity.Low]];
  const project = state.projects.find((p) => p.id === r.project_id);
  const intro = exploration(r)
    ? "Saved browser exploration. Persona feedback and candidate observations are AI inferences, not measured human experiences or proof of whole-site coverage."
    : r.imported ? "Existing screenshot report. Missing URL, model, screenshot association and run timestamp remain unassigned."
    : "Saved screenshot evaluation. Findings are model observations, not confirmed functional test results.";
  return steps(3) + heading(exploration(r) ? "Exploration report" : r.task || "Evaluation report", `${r.persona} · ${r.method || "Screenshot UX evaluation"}`, btn("↓ Export report JSON", "export-report", "ghost")) + `
    <section class="report-intro panel"><div class="eyebrow">Executive summary</div><h2>${esc(r.task || "Evaluation summary")}</h2><p>${intro}</p><strong class="evidence-label">${esc(r.objective_report?.executive_status || "COMPLETION UNVERIFIED")}</strong></section>${caseResults(r)}<h2 class="spacer">Testing overview</h2><div class="grid cols4 spacer">${metrics.map(([label, count]) => `<div class="panel stat"><small>${label}</small><strong>${esc(count)}</strong></div>`).join("")}</div>
    <div class="tabs spacer">${(exploration(r) ? [["Experience & findings", "Overview"], ["Evidence and interaction timeline", "Evidence"]] : [["Overview", "Overview"], ["Review cases", "Review cases"], ["Evidence", "Evidence"]]).map(([label, key]) => btn(label, "report-tab", key === state.reportTab ? "primary" : "ghost", key)).join("")}</div>
    <div class="deck"><section class="panel" id="report-panel">${reportPanel(r)}</section>
    <aside class="panel" style="align-self:start"><div class="eyebrow">Selected persona</div><h3>${esc(r.persona)}</h3>
      ${[["Goal", r.task || "Not recorded"], ["Technical familiarity", r.persona_snapshot?.technical_skill || r.persona_snapshot?.technical_level || "Not recorded"], ["URL", r.url || "Not recorded"], ["Mode", exploration(r) ? "Browser exploration" : r.kind === "mobile" ? "Android Calculator" : "Screenshot UX"], ["Review", exploration(r) ? reviewLabel(r.review_status,r.review_disposition) : "Screenshot analysis"], ["Project", project?.name || "Ungrouped"], ["Model", r.model || "Not recorded"], ["Run date", r.imported ? "Not recorded" : date(r.created_at)]].map(([label, value]) => `<div class="listrow"><small>${label}</small><span class="context-value">${esc(value)}</span></div>`).join("")}
      <form data-form="engineer-feedback"><h3>Engineer feedback</h3><label>Finding<select name="finding_index"><option value="">Report overall</option>${r.findings.map((f,i)=>`<option value="${i}">${esc(f.issue || "Finding "+(i+1))}</option>`).join("")}</select></label><label>Assessment<select name="disposition">${Object.entries({comment:"Comment",accepted:"Accept finding",rejected:"Reject finding",duplicate:"Duplicate",incorrect:"Incorrect observation",missed:"Missed issue"}).map(([v,label])=>`<option value="${v}">${label}</option>`).join("")}</select></label><label>Engineer-assessed severity<select name="severity"><option value="">Unassessed</option><option>Low</option><option>Medium</option><option>High</option></select></label><label>Comment<textarea name="comment" maxlength="2000"></textarea></label><button class="primary">Save feedback</button></form>
      ${(r.engineer_feedback || []).map(f=>`<p>${esc(f.disposition)} · ${esc(f.finding || "Report")} ${esc(f.comment)}${f.severity ? " · Severity: "+esc(f.severity) : ""}</p>`).join("")}
      ${link("← Reports Library", "reports", "ghost spacer")}${project ? link("Open project ↗", `project/${project.id}`, "ghost spacer") : ""}
    </aside></div>`;
}

function caseResults(report) {
  if (!Array.isArray(report.case_results) || !report.case_results.length) return "";
  return `<section class="panel spacer"><h2>Selected checks</h2>${report.case_results.map(c =>
    `<details><summary><strong>${esc(c.status)}</strong> / ${esc(c.title)}</summary>
    <p>Expected: ${esc(c.expected)}</p><p>${esc(c.reason)}</p>
    ${c.steps?.length ? `<small>Steps: ${esc(c.steps.join(", "))}</small>` : ""}</details>`
  ).join("")}</section>`;
}
