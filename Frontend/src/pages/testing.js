import { taskVerdict } from "../components/ui.js";
import { state } from "../state.js";
import { imageUrl } from "../api.js";
import {
  esc,
  btn,
  link,
  heading,
  steps,
  empty,
  date,
} from "../components/ui.js";

export function taskSuggestions(library) {
  if (!library) return "";
  const inspection = library.inspection;
  const signals = inspection && Object.entries(inspection.signals).map(([name, count]) =>
    `<span class="tag">${esc(name.replaceAll("_", " "))} · ${esc(count)}</span>`).join("");
  const summary = inspection ? `<div class="hint spacer"><strong>Starting page signals</strong>
    <div class="tags">${signals || "No supported signals detected."}</div>
    <small>Rendered page only. Controls may not work or match your topic. Missing signals stay unknown.
    ${inspection.truncated ? "Inspection truncated." : ""} ${inspection.blocked ? esc(inspection.blocked) + " requests blocked." : ""}</small></div>` : "";
  const selection = library.selection;
  const note = selection?.supported
    ? `<p>Suggested order for ${esc(selection.name)} · Provisional. ${inspection ? "Page signals take priority. " : ""}Your original task stays in this plan. Selecting another task opens a new brief.</p>`
    : "";
  return `${summary}${note}${library.suggestions.map(s =>
    `<div class="hint spacer"><p>${esc(s.instructions)}</p><small>Requires ${esc(s.preconditions.join(", "))}.</small>
    ${s.evidence ? `<small>Page signals: ${esc(s.evidence.status)} · ${esc([
      ...s.evidence.observed.map(k => k.replaceAll("_"," ") + " seen"),
      ...s.evidence.unknown.map(k => k.replaceAll("_"," ") + " unknown")].join(", "))}</small>` : ""}
    <small>Related pattern in ${esc(s.support)} of ${esc(library.sample_size)} Mind2Web ${esc(library.domain === "General" ? "cross-domain" : library.domain)} tasks</small>
    ${s.persona_reasons?.length ? `<small>${esc(s.persona_reasons.join(" "))}</small>` : ""}
    ${btn("Use task", "use-suggestion", "ghost", s.id, selection?.supported === false)}</div>`
  ).join("")}`;
}
function taskLibrary(d) {
  return `<div id="restore-task-brief" class="hint" ${d.library_selection ? "" : "hidden"}>From ${esc(d.library_selection?.objective)}
    ${btn("Restore brief", "restore-brief", "ghost")}</div>
    <div id="task-generator" ${d.library_selection ? "hidden" : ""}><small>Preparing a plan inspects the starting page without clicks or form submissions and ranks tasks for your persona. The persona does not see the inspection.</small>
    <div id="task-suggestions" aria-live="polite"></div></div>`;
}
export function deck() {
  let d = state.draft;
  const mobile = d.method === "mobile";
  const live = (d.method || "live") === "live";
  return (
    steps(0) +
    heading(
      "New exploration",
      "Let your persona use a live website and share its experience.",
    ) +
    `<div class="deck"><form class="panel" data-form="deck"><h2>Exploration brief</h2>${mobile ? `<input type="hidden" name="url" value="Google Calculator"><label for="device-serial">USB device serial</label><input id="device-serial" name="device_serial" required pattern="[A-Za-z0-9_-]+" value="${esc(d.device_serial)}"><small>Use the serial shown by adb devices. Open Google Calculator with an empty formula.</small>` : `<label for="target">Website / page URL</label><input id="target" name="url" type="url" required value="${esc(d.url)}"><small>Use the page where this task starts: a product page for cart testing, a login page for login testing. The persona can follow links within the same website.</small>`}<label for="method">Testing method</label><select id="method" name="method"><option value="live" ${live ? "selected" : ""}>Live persona session</option><option value="screenshot" ${!live && !mobile ? "selected" : ""}>Screenshot review</option><option value="mobile" ${mobile ? "selected" : ""}>App Test · Android Calculator</option></select><label for="instructions">Task or instructions</label>${mobile ? "<small>Enter a calculation such as Multiply 12 by 6. Use two whole numbers up to three digits each.</small>" : `<small>No template required. State the action, target, and when to stop. Example: Add Studio Headphones to the cart, confirm it appears, then stop before checkout.</small>`}<textarea id="instructions" name="instructions" required maxlength="10000">${esc(d.instructions)}</textarea><label for="persona">Choose a perspective</label><select id="persona" name="persona_id" required><option value="">Select a persona</option>${state.personas.filter(p => !mobile || p.universal_persona?.profile?.environment?.device === "mobile").map((p) => `<option value="${esc(p.id)}" ${p.id === d.persona_id ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select>${live ? taskLibrary(d) : ""}${live && state.personas.find(p=>p.id===d.persona_id)?.persona_validation?.runtime_supported===false ? '<p class="hint warning">This profile can be reviewed, but its requested capabilities are unavailable in live sessions.</p>' : ""}${mobile ? "" : live ? `<label for="max-actions">Initial browser interactions</label><input id="max-actions" name="max_actions" type="number" min="1" max="60" required value="${esc(d.max_actions ?? 25)}"><details><summary>Optional observable endpoint</summary><label for="endpoint">Verification condition (JSON)</label><textarea id="endpoint" name="endpoint" placeholder='{"strategy":"product_listing","expected_url":"https://staging.example/products","container_selector":"#catalog","ready_selector":"#catalog.ready","item_selector":".product","name_selector":".name"}'>${esc(d.endpoint)}</textarea><small>Leave empty to record observations with an unknown task outcome.</small></details><small>The session follows your objective and stops at the existing safety boundaries.</small>` : `<label for="screenshot">Screenshot to evaluate</label><select id="screenshot" name="screenshot_id" required><option value="">Choose a screenshot</option>${state.screenshots.map((s) => `<option value="${esc(s.id)}" ${s.id === d.screenshot_id ? "selected" : ""}>${esc(s.name)}</option>`).join("")}</select><div class="row spacer wrap"><label class="upload" for="upload">＋ Upload PNG / JPEG</label><input type="file" id="upload" accept="image/png,image/jpeg" hidden>${btn("Capture this TestLab page ↗", "capture", "ghost")}</div><small>Capture opens real Chrome, takes a screenshot, then closes it. It does not interact with the page.</small>`}<label for="project">Save to project · optional</label><select id="project" name="project_id"><option value="">Keep report ungrouped</option>${state.projects.map((p) => `<option value="${esc(p.id)}" ${p.id === d.project_id ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select><div class="foot"><small>Review cases before the model call.</small><button class="primary" ${state.personas.length ? "" : "disabled"}>Prepare review plan →</button></div></form><aside><section class="panel"><div class="eyebrow">Testing deck</div><h2>Session workflow</h2><p class="muted spacer">The plan uses your task, test method and persona. The persona uses the live page when you start the session. Feedback is based on its recorded actions.</p><div class="hint spacer">AI Model · ${esc(state.health.managed_ai ? state.health.model : state.preferences.model || state.health.model)}</div></section>${!live && d.screenshot_id ? `<section class="panel spacer"><h3>Selected screenshot</h3><img class="screen-preview spacer" src="${imageUrl(d.screenshot_id)}" alt="Selected evidence screenshot"><small>${esc(d.screenshot_id)}</small></section>` : ""}</aside></div>`
  );
}
export function credentialControls(ready) {
  return ready ? '<button class="primary">Start evaluation →</button>'
    : btn("Configure AI in Settings →", "configure-key", "primary");
}
function taskReadiness(plan) {
  const info = plan.task_readiness;
  const automatic = plan.generated_verification?.mode === "automatic";
  if (!info) return "";
  const parsed = info.interpretation;
  const goals = parsed?.goals?.map(g => {
    const details = Object.entries(g.constraints).map(([key, value]) =>
      key === "items" ? value.map(i => [i.quantity, i.product].filter(Boolean).join(" ")).join(", ") :
        [key, Array.isArray(value) ? value.map(v => v.text || v).join(", ") : value].join(" / "));
    return `<li><strong>${esc(g.intent.replaceAll("_", " "))}</strong> · ${esc(g.text)}
      <small>${esc(details.join(" · "))}</small></li>`;
  }).join("");
  return `<div class="hint spacer"><strong>Task readiness / ${esc(info.status.replaceAll("_", " "))}</strong>
    ${goals ? `<details><summary>OMNI’s interpretation · ${parsed.goals.length} objectives</summary><ol>${goals}</ol><small>Check these local rule matches against your instructions. They are private to the review plan.</small></details>` : ""}
    <p>Persona: ${esc(info.persona.replaceAll("_", " "))} · Verification: ${automatic ? "automatic browser checks" : esc(info.verification)} · Calibration: ${esc(info.calibration)}</p>
    ${[...info.reasons, ...(plan.preconditions || [])].map(reason => `<p>${esc(reason)}</p>`).join("")}</div>`;
}

export function plan(keyReady = false) {
  let p = state.plan;
  if (!p)
    return empty("No review plan loaded.", link("Open Testing Deck", "deck"));
  return (
    steps(1) +
    heading(
      "Review the test plan",
      "The persona follows your instructions. OMNI checks the recorded journey against the selected tests. You review subjective checks and any tests you edit.",
      `<span class="badge" id="selected-count">${p.cases.filter((c) => c.selected).length} selected</span>`,
    ) +
    (p.review_only ? '<p class="hint">Review only · Checks generated from your objective and persona. No website visit was made.</p>' : "") +
    taskReadiness(p) +
    (state.relatedTasks && state.relatedTasks.planId === p.id ? `<details class="hint"><summary>Optional related tasks</summary><div id="task-suggestions">${taskSuggestions(state.relatedTasks.library)}</div></details>` : "") +
    `<div class="deck"><section class="panel"><div class="sectionhead"><h2>Test cases</h2>${btn("＋ Add test", "add-case", "ghost")}</div><form id="planform" data-form="plan"><div id="plan-cases">${p.cases.map((c) => `<div class="testcase" data-case="${esc(c.id)}"><input type="checkbox" name="selected" aria-label="Select ${esc(c.title)}" ${c.selected ? "checked" : ""}><div class="casebody"><input name="title" aria-label="Case title" value="${esc(c.title)}" required maxlength="500"><label for="expected-${esc(c.id)}">Expected visible behavior</label><textarea id="expected-${esc(c.id)}" name="expected" required maxlength="2000">${esc(c.expected)}</textarea><small>${[c.priority, c.verification || "Human review", c.evidence].filter(Boolean).map(esc).join(" / ")}</small></div>${btn("×", "remove-case", "icon", c.id)}</div>`).join("")}</div><div class="foot">${link("← Testing Deck", "deck")}<div class="row">${btn("Save plan", "save-plan", "ghost")}</div></div>${p.review_only ? '<p class="hint">Review only. This host cannot inspect or run the site. Prepare a new plan on an authorized runner to evaluate it.</p>' : `${p.method === "live" ? '<label><input type="checkbox" name="authorized" required> I have permission to test this site and will use only synthetic data.</label><label><input type="checkbox" name="technical_analysis"> Include technical analysis after feedback (one additional AI request)</label>' : ""}<div class="foot"><div><span id="plan-credentials">${credentialControls(keyReady)}</span></div></div>`}</form></section><aside class="panel" style="align-self:start"><div class="eyebrow">Persona task</div><h3>${esc(p.persona.name)}</h3><p class="muted spacer">${esc(p.instructions)}</p><div class="tags"><span class="tag">UX</span><span class="tag">${esc(p.method === "mobile" ? "Google Calculator" : p.url)}</span></div>${p.method !== "screenshot" ? "" : `<img class="screen-preview" src="${imageUrl(p.screenshot_id)}" alt="Screenshot to be analyzed">`}<div class="hint spacer">${p.method === "live" ? "Only the task and persona traits guide the visit. The selected checks are kept out of persona feedback. This is a simulated persona experience." : p.method === "mobile" ? "Calculator taps and the final result are recorded on your USB phone." : "Screenshot analysis is separate from persona execution. Selected checks are for developer review."}</div></aside></div>`
  );
}
export function execution() {
  let r = state.run;
  if (!r) return empty("No evaluation selected.", link("Start one", "deck"));
  const watch = globalThis.location?.hash.endsWith("/watch");
  const preview = r.preview && !["completed", "failed"].includes(r.status)
    ? `<section class="spacer"><div class="sectionhead"><h3>Persona browser</h3>${watch ? "" : `<a href="#execution/${encodeURIComponent(r.id)}/watch" target="_blank" rel="noopener">Open in new window ↗</a>`}</div>
       <img alt="Latest view of the hosted browser" style="width:100%;height:auto;border-radius:10px" src="data:image/jpeg;base64,${esc(r.preview)}">
       <small>Read-only preview · Updates between actions</small></section>` : "";
  if (watch && preview) return preview;
  let p = r.plan,
    done = r.status === "completed",
    failed = r.status === "failed";
  return (
    steps(2) +
    heading(
      done
        ? "Your evaluation is complete."
        : failed
          ? "The evaluation needs attention."
          : "Seeing through their eyes.",
      "Live status from your backend. No simulated timers or logs.",
      `<span class="badge ${failed ? "fail" : ""}">${esc(r.status)}</span>`,
    ) +
    `<div class="deck"><section class="panel"><div class="sectionhead"><h2>${done ? "Report ready" : failed ? "Evaluation needs attention" : p.method === "live" ? "Live persona session" : p.method === "mobile" ? "Android Calculator" : "Screenshot analysis"}</h2><span class="badge">${esc(r.stage)}</span></div>${p.method === "mobile" ? "<p>Follow the taps on your phone and in the activity log.</p>" : p.method === "live" ? `<div class="hint spacer">${failed ? "The session stopped. Inspect the activity log and saved report below." : done ? "The persona session has finished. Open the report for its feedback." : "Follow the browser session and activity log below."}</div>` : `<img class="screen-preview evidence-full" src="${imageUrl(p.screenshot_id)}" alt="Actual screenshot submitted for evaluation">`}<p class="muted spacer">${esc(p.method === "mobile" ? "Google Calculator" : p.url)}</p><div class="stage-list spacer">${(p.method === "live" ? ["queued", "preparing", "exploring", "reviewing", "completed"] : ["queued", "preparing", "analyzing", "completed"]).map((s) => `<span class="badge ${r.stage === s ? "warn" : ""}">${s === r.stage ? "● " : ""}${s}</span>`).join("")}</div>${r.error ? `<div class="hint warning spacer" role="alert">${esc(r.error)}${r.retryable ? `<p>Review the saved evidence before starting a new run.</p>${link("Retry from review plan", `plan/${p.id}`, "ghost")}` : ""}</div>` : ""}<div class="foot"><small>${esc(p.persona.name)} · UX</small>${r.report_id ? link("View report →", `report/${r.report_id}`, "primary") : failed ? link("Review plan", `plan/${p.id}`, "primary") : "<small>Waiting for the evaluator…</small>"}</div>${!done && !failed && r.stage !== "reviewing" && p.method !== "screenshot" ? (r.stop_requested ? "<p>Stop requested.</p>" : btn("Stop session", "stop-session", "ghost")) : ""}${preview}${r.task_outcome ? `<section class="hint spacer"><h3>${taskVerdict(r.task_outcome)}</h3><p>${esc(r.task_reason)}</p></section>` : ""}<section class="spacer"><h3>Activity log</h3>${r.model ? `<p>AI Model · ${esc(r.model)}</p>` : ""}<div class="log spacer">${r.logs.map((l) => `<div>${esc(date(l.at))} · ${esc(l.message)}</div>`).join("")}</div></section></section><aside class="panel" style="align-self:start"><h3>Selected review criteria</h3>${p.cases
      .filter((c) => c.selected)
      .map(
        (c) =>
          `<div class="listrow"><small>${esc(c.title)}</small><span class="badge">${done ? "Reviewed" : "Included"}</span></div>`,
      )
      .join(
        "",
      )}<div class="hint spacer">Pilot sessions extend the initial budget by ten interactions while progress continues and cannot currently be paused. You may navigate away and return using the latest evaluation link in Settings.</div></aside></div>`
  );
}
