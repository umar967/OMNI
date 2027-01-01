import { survey, invitation, analytics, surveyCSV } from "./pages/survey.js";

let surveyRows = [], visibleRows = [], engineerCount = 0;
function renderAnalytics(filters) {
  const result = analytics(surveyRows, engineerCount, filters);
  visibleRows = result.visible;
  document.getElementById("survey-analytics").innerHTML = result.html;
}

import { historyView } from "./pages/history.js";
import { connections } from "./pages/connections.js";
import { adminPanel } from "./pages/admin.js";
let identity;
let selectedBrief;
import { api } from "./api.js";
import { state, persist } from "./state.js";
import { toast, empty, link } from "./components/ui.js";
import { layout, breadcrumb } from "./components/layout.js";
import { dashboard } from "./pages/dashboard.js";
import { personas, builder } from "./pages/personas.js";
import { projects, project, projectNew } from "./pages/projects.js";
import { deck, plan, execution, credentialControls } from "./pages/testing.js";
import { reports, report, reportPanel, filteredRows } from "./pages/reports.js";
import { settings, login, onboarding } from "./pages/settings.js";
import { captureScroll } from "./scroll.js";

let page = "dashboard",
  itemId = "",
  poll = null,
  revision = 0;
const $ = (s) => document.querySelector(s);
export function navigate(to) {
  captureDraft();
  captureCases();
  if (to === "deck" && location.hash === "#deck") { state.draft = {}; draw(); return; }
  location.hash = to;
}
const dependencies = {
  analytics: ["projects","reports"], compare: ["projects","reports"],
  dashboard: ["personas","projects","reports"], projects: ["projects","reports"],
  project: ["projects","reports"], reports: ["projects","reports"], report: ["projects"],
  personas: ["personas"], builder: ["personas"], deck: ["personas","projects","health","screenshots"],
  settings: ["health"], plan: ["health"],
};
const lists = new Map();
async function loadList(key) {
  const cached = lists.get(key);
  if (cached && (cached.pending || Date.now() - cached.time < 15000)) return cached.pending;
  const entry = {};
  lists.set(key, entry);
  entry.pending = api(key === "reports" ? "/reports?compact=true" : "/"+key).then(value => {
    if (lists.get(key) === entry) state[key] = value;
    entry.time = Date.now();
  }).catch(error => {
    if (lists.get(key) === entry) lists.delete(key);
    throw error;
  }).finally(() => { entry.pending = null; });
  return entry.pending;
}
// Private to this document. Only the nonsecret model preference is persisted.
const sessionLifetime = 30 * 60 * 1000;
let credentials = null;
let expiryTimer;
function clearCredentials() {
  credentials = null;
  clearTimeout(expiryTimer);
  const input = $("#provider-key");
  if (input) input.value = "";
  if ($("#provider-note")) $("#provider-note").textContent = "Configure a provider key for this tab.";
  if ($("#remove-key")) $("#remove-key").disabled = true;
  if ($("#plan-credentials")) $("#plan-credentials").innerHTML = credentialControls(false);
}
function sessionCredentials() {
  // Timers may be suspended in a background tab. Check again at dispatch.
  if (credentials && Date.now() >= credentials.expiresAt) clearCredentials();
  return credentials;
}
const approvedInspections = new Set();
window.addEventListener("pagehide", () => {
  approvedInspections.clear();
  clearCredentials();
});
function draw({ preserveScroll = true } = {}) {
  const restoreScroll = preserveScroll ? captureScroll($("#app")) : null;
  document.body.classList.toggle("dark", state.preferences.theme === "dark");
  const views = {
    dashboard,
    projects,
    project: () => project(itemId),
    "project-new": projectNew,
    personas,
    builder: () => builder(itemId),
    deck,
    plan: () => plan(Boolean(sessionCredentials())),
    execution,
    reports,
    analytics: () => historyView(itemId),
    compare: () => historyView(null,itemId,location.hash.split("/")[2]),
    report,
    connections: () => connections(state.connections, itemId, sessionCredentials()?.model),
    feedback: () => survey(state.survey),
    settings: () => settings(Boolean(sessionCredentials()), itemId),
  };
  if (["login","signup","forgot","verify"].includes(page)) $("#app").innerHTML = login(page);
  else if (page === "onboarding") $("#app").innerHTML = onboarding();
  else {
    const invite = state.survey?.invite && (page === "dashboard" || (page === "execution" && state.run?.status === "completed"));
    const content = (invite ? invitation() : "") + (views[page] || dashboard)();
    const view = $("#page-view");
    if (view) {
      view.innerHTML = content;
      $(".crumb").innerHTML = breadcrumb(page);
      const section = {plan:"deck",execution:"deck",report:"reports",analytics:"reports",compare:"reports",builder:"personas"}[page] || page;
      document.querySelectorAll(".sidebar [data-action=navigate]").forEach(button => {
        button.classList.toggle("active", button.dataset.id === section);
      });
    } else $("#app").innerHTML = layout(content, page);
  }
  syncArrows();
  restoreScroll?.();
  if (!preserveScroll) {
    $(".content")?.classList.add("page-enter");
  }
}
let entry = history.state?.omniHistory || {group: crypto.randomUUID(), index: 0};
history.replaceState({...history.state, omniHistory: entry}, "");
function canMove(direction) {
  const last = Number(sessionStorage.getItem("omni:history:" + entry.group));
  return direction < 0 ? entry.index > 0 : entry.index < last;
}
function syncArrows() {
  for (const button of document.querySelectorAll(".history-arrow"))
    button.disabled = !canMove(Number(button.dataset.direction));
}
document.addEventListener("click", event => {
  const button = event.target.closest(".history-arrow");
  if (button && !button.disabled) history.go(Number(button.dataset.direction));
});
document.addEventListener("keydown", event => {
  if (!event.altKey || event.ctrlKey || event.shiftKey || event.metaKey || event.defaultPrevented ||
      event.target.isContentEditable || event.target.closest?.("input, textarea, select, [role=textbox]")) return;
  const direction = {ArrowLeft:-1, ArrowRight:1}[event.key];
  if (direction && $(".history-arrow")) {
    event.preventDefault();
    if (!event.repeat && canMove(direction)) history.go(direction);
  }
});
async function route() {
  if (history.state?.omniHistory) entry = history.state.omniHistory;
  else {
    entry = {group:entry.group, index:entry.index + 1};
    history.replaceState({...history.state, omniHistory:entry}, "");
    sessionStorage.setItem("omni:history:" + entry.group, String(entry.index));
  }
  syncArrows();
  clearTimeout(poll);
  let rev = ++revision;
  [page, itemId] = location.hash.slice(1).split("/");
  const evidenceLink = page === "evidence";
  if (evidenceLink) page = "report";
  page ||= "dashboard";
  if (!identity.role) {
    if (dashboardLink(location.hash)) sessionStorage.setItem("omni:return",location.hash);
    if (page === "connections" && /^[A-Za-z0-9_-]{20,100}$/.test(itemId || "")) sessionStorage.setItem("omni:connect",itemId);
    page = page === "signup" ? "signup" : "login";
    history.replaceState(history.state, "", "#" + page);
    $("#app").innerHTML = login(page);
    return;
  }
  if (identity.role === "admin") {
    history.replaceState(history.state, "", "#admin");
    try {
      const [overview, responses] = await Promise.all([api("/admin/overview"),api("/admin/surveys")]);
      surveyRows = responses;
      engineerCount = overview.users.filter(u=>u.role==="engineer").length;
      $("#app").innerHTML = adminPanel({...overview,responses});
      renderAnalytics();
    } catch (error) {
      $("#app").textContent = error.message;
    }
    return;
  }
  if (["login","signup","setup","admin","verify","forgot"].includes(page)) {
    page = "dashboard";
    history.replaceState(history.state, "", "#dashboard");
  }
  try {
    const loading = setTimeout(() => {
      if (rev !== revision) return;
      const container = $("#page-view") || $("#app");
      container.innerHTML = '<p class="hint" role="status">Loading pageâ€¦</p>';
    }, 100);
    try {
      await Promise.all((dependencies[page] || []).map(loadList));
      if (rev !== revision) return;
      if (page === "connections") {
        const data = await api("/connections?key="+encodeURIComponent(itemId || ""));
        if (rev !== revision) return;
        state.connections = data;
      }
      if (page === "feedback" || (page === "dashboard" && state.reports.length >= 3)) {
        const info = page === "feedback" ? await api("/survey") : await api("/survey").catch(()=>null);
        if (rev !== revision) return;
        state.survey = info;
      }
      if (page === "deck") {
        state.draft = selectedBrief || {};
        selectedBrief = undefined;
      }
      if (page === "deck" && itemId?.startsWith("persona-")) state.draft.persona_id = itemId.slice(8);
      if (page === "deck" && itemId) {
        let p = state.projects.find((p) => p.id === itemId);
        if (p) state.draft = { ...state.draft, url: p.url, project_id: p.id };
        // Consume the explicit launch selection once. Reload opens a new brief.
        history.replaceState(history.state, "", "#deck");
        itemId = "";
      }
      if (page === "builder" && !state.formSpec) state.formSpec = await api("/personas/form-spec");
      if (page === "plan") {
        const planData = await api(`/plans/${encodeURIComponent(itemId)}`);
        if (rev !== revision) return;
        state.plan = planData;
      }
      if (page === "execution") {
        const run = await api(`/runs/${encodeURIComponent(itemId)}`);
        if (rev !== revision) return;
        state.run = run;
        if (run.report_id) lists.delete("reports");
        if (run.status === "completed") {
          const info = await api("/survey").catch(()=>null);
          if (rev !== revision) return;
          state.survey = info;
        }
        state.lastRun = itemId;
        localStorage.setItem("omni:last-run", itemId);
      }
      if (page === "report") {
        const reportData = await api(`/reports/${encodeURIComponent(itemId)}`);
        if (rev !== revision) return;
        state.report = reportData;
        state.evidence = [];
        state.evidenceStatus = state.report.has_history ? "pending" : "ready";
        state.reportTab = "Overview";
      }
      if (rev !== revision) return;
    } finally { clearTimeout(loading); }
    draw({ preserveScroll: false });
    window.scrollTo(0, 0);
    if (evidenceLink) document.querySelector('[data-action="report-tab"][data-id="Evidence"]')?.click();
    if (page === "execution") schedulePoll();
  } catch (error) {
    if (rev !== revision) return;
    $("#app").innerHTML = layout(
      empty(error.message, link("Back to overview", "dashboard")),
      page,
    );
    syncArrows();
  }
}
async function suggestTasks(inspect, inspection) {
  captureDraft();

  const {instructions: objective, method, url, persona_id} = state.draft;
  if (inspect && !$("#target").reportValidity()) return;
  if (!inspect && !objective?.trim()) throw new Error("Enter a testing objective first.");

  if (inspect) {
    const site = new URL(url);
    if (!["http:", "https:"].includes(site.protocol) || site.username || site.password)
      throw new Error("Enter a website address without credentials.");
    if (!approvedInspections.has(site.origin)) {
      if (!window.confirm(`Inspect ${site.origin}?\n\nConfirm that you have permission to test this site and will use only synthetic data. This approval lasts until you refresh, close this tab or sign out.`)) return;
      approvedInspections.add(site.origin);
    }
  }
  const panel = $("#task-suggestions");
  delete state.draft._suggestions;
  panel.replaceChildren();
  let result;
  try {
    result = inspect
    ? await api("/tasks/inspect", {method:"POST", body:{objective:objective?.trim() ? objective : null, url, authorized:true, persona_id:persona_id || null}})
    : await api("/tasks/suggest", {method:"POST", body:{
        objective, method, persona_id:persona_id || null,
        observed_signals:inspection ? Object.keys(inspection.signals) : undefined
      }});
  } catch (error) {
    if (!inspect || ![403, 502].includes(error.status)) throw error;
    if (!panel.isConnected) return;
    const message = error.status === 403 ? "This host restricts website inspection." : "The starting page could not be inspected.";
    try {
      result = await api("/tasks/suggest", {method:"POST", body:{objective, method, persona_id}});
    } catch (fallback) {
      if (fallback.status !== 403) throw fallback;
      throw new Error(message + " Task suggestions are also disabled here.");
    }
    result.inspectionNotice = message;
  }
  if (!panel?.isConnected || $("#instructions").value !== objective || $("#target").value !== url || $("#persona").value !== persona_id) return;
  if (inspection) result.inspection = inspection;
  state.draft._suggestions = result;

  return result;
}

function captureDraft() {
  const form = $('[data-form="deck"]');
  if (!form) return;
  const values = Object.fromEntries(new FormData(form));
  state.draft = {
    ...state.draft,
    ...values,
    project_id: values.project_id || null,

  };
}
function captureCases() {
  const form = $("#planform");
  if (!form || !state.plan) return;
  state.plan.cases = [...form.querySelectorAll("[data-case]")].map((el) => ({
    ...state.plan.cases.find((c) => c.id === el.dataset.case),
    id: el.dataset.case,
    title: el.querySelector("[name=title]").value,
    expected: el.querySelector("[name=expected]").value,
    selected: el.querySelector("[name=selected]").checked,
  }));
}
function updateCases() {
  const template = document.createElement("template");
  template.innerHTML = plan(Boolean(sessionCredentials()));
  $("#plan-cases").replaceWith(template.content.querySelector("#plan-cases"));
  $("#selected-count").textContent = template.content.querySelector("#selected-count").textContent;
}
async function savePlan() {
  captureCases();
  state.plan = await api(`/plans/${state.plan.id}`, {
    method: "PUT",
    body: { cases: state.plan.cases },
  });
}
function schedulePoll() {
  if (!state.run || ["completed", "failed"].includes(state.run.status)) return;
  const id = state.run.id;
  poll = setTimeout(async () => {
    if (page !== "execution" || itemId !== id) return;
    try {
      const cursor = state.run.revision ? "?since=" + encodeURIComponent(state.run.revision) : "";
      const run = await api(`/runs/${id}${cursor}`);
      if (page !== "execution" || itemId !== id) return;
      if (run.unchanged) return schedulePoll();
      state.run = run;
      if (run.report_id) lists.delete("reports");
      if (run.status === "completed") {
        const info = await api("/survey").catch(()=>null);
        if (page !== "execution" || itemId !== id) return;
        state.survey = info;
      }
      draw();
      schedulePoll();
    } catch (e) {
      toast(e.message);
      schedulePoll();
    }
  }, document.hidden ? 6000 : 1200);
}
async function busy(action) {
  if (state.busy) return;
  state.busy = true;
  let overlay = document.createElement("div");
  overlay.className = "busy";
  overlay.setAttribute("role", "status");
  overlay.textContent = "Workingâ€¦";
  document.body.append(overlay);
  try {
    await action();
  } catch (error) {
    toast(error.message);
  } finally {
    state.busy = false;
    overlay.remove();
  }
}
document.addEventListener("click", (event) => {
  const captureLink = event.target.closest("[data-capture-ref]");
  if (captureLink) {
    event.preventDefault();
    const target = document.getElementById(captureLink.dataset.captureRef);
    const disclosure = target?.closest("details");
    if (disclosure) disclosure.open = true;
    target?.scrollIntoView({ block: "center" });
    target?.setAttribute("tabindex", "-1");
    target?.focus({ preventScroll: true });
    return;
  }
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const action = button.dataset.action,
    id = button.dataset.id;
  switch (action) {
    case "use-suggestion": {
      captureDraft();
      const draft = state.draft;
      const library = draft._suggestions;
      const choice = library?.suggestions.find(s => s.id === id);
      if (!choice || library.objective !== draft.instructions || draft.method !== "live") break;
      draft.instructions = choice.instructions;
      draft.library_selection = {objective: library.objective, id};
      selectedBrief = draft;
      navigate("deck");
      break;
    }
    case "restore-brief":
      captureDraft();
      state.draft.instructions = state.draft.library_selection.objective;
      delete state.draft.library_selection;
      delete state.draft.endpoint;
      draw();
      break;
    case "disconnect":
      busy(async () => {
        await api("/connections/"+encodeURIComponent(id)+"/revoke",{method:"POST"});
        state.connections = await api("/connections");
        draw();
      });
      break;
    case "connection-approve":
    case "connection-deny":
      busy(async () => {
        const approve = action === "connection-approve";
        const run = state.connections.request.kind === "run";
        const credentials = sessionCredentials();
        const needsKey = run && state.connections.request.model !== "connected-assistant";
        if (needsKey && approve && credentials?.model !== state.connections.request.model)
          throw new Error("Configure the requested model and key in Settings first.");
        const response = await api("/connections/"+encodeURIComponent(itemId),{
          method:"POST",body:{approve},geminiKey:needsKey && approve ? credentials.key : undefined});
        if (response.redirect) location.replace(response.redirect);
        else navigate(response.run_id ? "execution/"+response.run_id : "connections");
      });
      break;
    case "dismiss-survey":
      state.survey.invite = false;
      button.closest("section").remove();
      api("/survey/dismiss", {method:"POST"}).catch(() => {
        toast("Couldnâ€™t save your preference. This reminder may return when you refresh.");
      });
      break;
    case "survey-csv": {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([surveyCSV(visibleRows)], {type:"text/csv;charset=utf-8"}));
      a.download = "omni-pilot-feedback.csv";
      a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),1000);
      break;
    }
    case "logout":
      approvedInspections.clear();
      clearCredentials();
      busy(async () => {
        await api("/auth/logout", {method:"POST"});
        localStorage.removeItem("omni:last-run");
        localStorage.setItem("omni:session-change", crypto.randomUUID());
        location.reload();
      });
      break;
    case "suspend":
    case "reactivate":
      busy(async () => {
        await api("/admin/access", {method:"POST", body:{username:id, active:action === "reactivate"}});
        await route();
      });
      break;
    case "navigate":
      navigate(id);
      break;
    case "remove-key":
      clearCredentials();
      toast("Session key removed.");
      break;
    case "configure-key":
      busy(async () => {
        await savePlan();
        navigate("settings/" + state.plan.id);
      });
      break;
    case "visibility": {
      const field = document.getElementById(id);
      const show = field.type === "password";
      field.type = show ? "text" : "password";
      button.textContent = (show ? "Hide " : "Show ") + button.dataset.label;
      button.setAttribute("aria-pressed", String(show));
      break;
    }
    case "theme":
    case "collapse": {
      const prefs = state.preferences;
      if (action === "theme") prefs.theme = prefs.theme === "dark" ? "light" : "dark";
      else prefs.collapsed = !prefs.collapsed;
      persist();
      document.body.classList.toggle("dark", prefs.theme === "dark");
      $(".shell").classList.toggle("collapsed", prefs.collapsed);
      const rail = $(".rail-toggle");
      rail.title = (prefs.collapsed ? "Expand" : "Collapse") + " sidebar";
      rail.setAttribute("aria-expanded", String(!prefs.collapsed));
      rail.setAttribute("aria-label", rail.title);
      const theme = $("header [data-action=theme]");
      theme.textContent = prefs.theme === "dark" ? "â˜€ Light" : "â˜¾ Dark";
      theme.setAttribute("aria-label",theme.textContent);
      if (page === "settings") {
        $("#current-theme").textContent = prefs.theme;
        const compact = $(".settings-grid [data-action=collapse]");
        compact.textContent = prefs.collapsed ? "Expand navigation" : "Compact navigation";
        compact.setAttribute("aria-label", compact.textContent);
      }
      break;
    }
    case "use-persona":
      navigate("deck/persona-"+id);
      break;
    case "add-case":
      captureCases();
      state.plan.cases.push({
        id: crypto.randomUUID(),
        title: "New review criterion",
        expected: "Describe the evidence you expect to see.",
        selected: true,
      });
      updateCases();
      break;
    case "remove-case":
      captureCases();
      state.plan.cases = state.plan.cases.filter((c) => c.id !== id);
      updateCases();
      break;
    case "stop-session":
      busy(async () => {
        await api(`/runs/${state.run.id}/stop`, {method:"POST"});
        toast("Stop requested.");
      });
      break;
    case "save-plan":
      busy(async () => {
        await savePlan();
        toast("Plan saved to the backend.");
      });
      break;
    case "report-tab":
      state.reportTab = id;
      $("#report-panel").innerHTML = reportPanel(state.report);
      document.querySelectorAll(".tabs [data-action=report-tab]").forEach(tab => {
        tab.className = tab.dataset.id === id ? "primary" : "ghost";
      });
      if (id === "Evidence" && ["pending","error"].includes(state.evidenceStatus)) {
        const rev = revision;
        state.evidenceStatus = "loading";
        api(`/reports/${encodeURIComponent(itemId)}/evidence`).then(rows => {
          if (rev !== revision) return;
          state.evidence = rows;
          state.evidenceStatus = "ready";
        }).catch(() => {
          if (rev === revision) state.evidenceStatus = "error";
        }).finally(() => {
          if (rev === revision && state.reportTab === "Evidence") $("#report-panel").innerHTML = reportPanel(state.report);
        });
      }
      break;
    case "export-report": {
      let a = document.createElement("a");
      const url = URL.createObjectURL(
        new Blob([JSON.stringify(state.report, null, 2)], {
          type: "application/json",
        }),
      );
      a.href = url;
      a.download = `OMNI-${state.report.id}.json`;
      a.click();
      URL.revokeObjectURL(url);
      break;
    }
    case "capture":
      captureDraft();
      busy(async () => {
        const image = await api("/capture", {
          method: "POST",
          body: { url: state.draft.url, name: "TestLab capture" },
        });
        state.draft.screenshot_id = image.id;
        persist();
        lists.delete("screenshots");
      await loadList("screenshots");
        draw();
        toast("Real Chrome screenshot captured. Review it before evaluation.");
      });
      break;
  }
});
document.addEventListener("submit", (event) => {
  const form = event.target.closest("[data-form]");
  if (!form) return;
  event.preventDefault();
  const type = form.dataset.form;
  const values = Object.fromEntries(new FormData(form));
  busy(async () => {
    switch (type) {
      case "account":
        try {
          const code = form.querySelector("#signup-code");
          const result = await api("/auth/" + page, {method:"POST",body:{
            username:$("#account-email").value.trim(), password:$("#account-password").value,
            ...(code && !code.disabled && event.submitter?.id !== "resend-code" ? {code:code.value} : {}),
            ...(page === "signup" ? {display_name:$("#account-name").value.trim()} : {})
          }});
          if (result.verification_required) {
            form.querySelector("#verification").hidden = false;
            form.querySelector("#resend-code").hidden = false;
            form.querySelector("button.primary").textContent = "Verify and sign up";
            form.querySelector("#account-status").textContent = "Check your email for a six-digit code. It expires in 10 minutes.";
            code.disabled = false;
            code.value = "";
            code.focus();
            return;
          }
          localStorage.setItem("omni:session-change", crypto.randomUUID());
          location.reload();
        } catch (error) {
          $("#account-status").textContent = error.message;
        }
        break;
      case "provider":
        const model = $("#ai-model").value.trim();
        // Whitespace is outside the credential alphabet and may wrap a copied key.
        const supplied = $("#provider-key").value.replace(/\s+/gu, "");
        const provider = $("#ai-provider").value;
        const prefix = {gemini:"gemini-",openai:"gpt-",anthropic:"claude-",deepseek:"deepseek-",mistral:"mistral-"}[provider];
        const activeKey = sessionCredentials();
        const keyForSession = supplied || (activeKey?.provider === provider && activeKey.key);
        if (!keyForSession) throw new Error("Enter your API key to configure this session.");
        if (!model.startsWith(prefix) || !/^[A-Za-z0-9][A-Za-z0-9._-]{0,78}$/.test(model.slice(prefix.length)) || model === keyForSession)
          throw new Error("Enter the model ID for the selected provider.");
        clearTimeout(expiryTimer);
        credentials = {key: keyForSession, provider, model, expiresAt: Date.now() + sessionLifetime};
        state.preferences.provider = provider;
        expiryTimer = setTimeout(clearCredentials, sessionLifetime);
        state.preferences.model = model;
        persist();
        $("#provider-key").value = "";
        $("#provider-note").textContent = "Configuration saved for 30 minutes in this tab. Your provider checks access when you start an evaluation.";
        $("#remove-key").disabled = false;
        if (itemId) navigate("plan/" + itemId);
        break;
      case "deck":
        captureDraft();
        const condition = document.querySelector("#endpoint")?.value.trim();
        let task_contract;
        if (condition && state.draft.method === "live") {
          try { task_contract = {description:state.draft.instructions, endpoint:JSON.parse(condition)}; }
          catch { throw new Error("The verification condition must be valid JSON."); }
        }
        if (state.draft.method === "live" && !state.draft._suggestions) {
          const ranked = await suggestTasks(true);
          if (!ranked || !form.isConnected) return;
        }
        const {endpoint, _suggestions, ...brief} = state.draft;
        if (brief.method !== "mobile") delete brief.device_serial;
        state.plan = await api("/plans", { method: "POST", body: {...brief, task_contract} });
        state.relatedTasks = !condition && !brief.library_selection && _suggestions?.suggestions.length
          ? {planId:state.plan.id, library:_suggestions} : null;
        navigate(`plan/${state.plan.id}`);
        break;
      case "survey-filter":
        renderAnalytics(values);
        break;
      case "survey": {
        for (const field of ["overall","ease","realism","usefulness","recommend"]) values[field] = Number(values[field]);
        values.monthly_pkr = values.monthly_pkr && values.pay !== "No" ? Number(values.monthly_pkr) : null;
        await api("/survey", {method:"POST", body:values});
        state.survey = await api("/survey");
        if (page === "feedback") {
          draw({preserveScroll:false});
          toast("Thank you for your feedback.");
        }
        break;
      }
      case "plan":
        if (state.plan.review_only) throw new Error("This plan is for review only.");
        if (state.health?.provider !== "gemini") {
          throw new Error("This backend does not support Gemini BYOK evaluations. Restart OMNI with start.ps1 from the current checkout, then reopen the review plan.");
        }
        await savePlan();
        const active = sessionCredentials();
        if (!active) {
          navigate("settings/" + state.plan.id);
          break;
        }
        state.run = await api("/runs", {
          method: "POST",
          geminiKey: active.key, provider:active.provider,
          body: { plan_id: state.plan.id, authorized: values.authorized === "on", provider:active.provider, model: active.model, ...(values.technical_analysis ? {technical_analysis: true} : {}) },
        });
        navigate(`execution/${state.run.id}`);
        break;
      case "persona": {
        let body = {
          ...values,
          criteria: values.criteria
            .split("\n")
            .map((s) => s.trim())
            .filter(Boolean),
        };
        await api(
          form.dataset.id === "new"
            ? "/personas"
            : `/personas/${form.dataset.id}`,
          { method: form.dataset.id === "new" ? "POST" : "PUT", body },
        );
        lists.delete("personas");
        navigate("personas");
        toast("Persona saved.");
        break;
      }
      case "project": {
        let p = await api("/projects", { method: "POST", body: values });
        lists.delete("projects");
        navigate(`project/${p.id}`);
        toast("Project created.");
        break;
      }
      case "settings":
        state.preferences.name = values.name.trim() || identity.username;
        localStorage.setItem("omni:name:" + identity.username, state.preferences.name);
        persist();
        $(".profile .hide").firstChild.textContent = state.preferences.name;
        document.querySelectorAll(".profile .avatar,header .avatar").forEach(el => el.textContent = state.preferences.name[0]);
        toast("Preferences saved.");
        break;
      case "welcome":
        state.preferences.name = values.name.trim() || identity.username;
        localStorage.setItem("omni:name:" + identity.username, state.preferences.name);
        persist();
        navigate("onboarding");
        break;
    }
  });
});
document.addEventListener("change", (event) => {
  if (event.target.id === "history-project") return navigate("analytics/"+event.target.value);
  if (event.target.id === "history-first") return navigate("compare/"+event.target.value);
  if (event.target.id === "history-second") return navigate("compare/"+$("#history-first").value+"/"+event.target.value);
  if (event.target.id === "ai-provider") {
    clearCredentials();
    $("#ai-model").value = "";
    $("#ai-model").focus();
  }
  if (event.target.name === "pay" && event.target.form?.dataset.form === "survey") {
    const hidden = !event.target.value || event.target.value === "No";
    $("#monthly-price").hidden = hidden;
    if (hidden) event.target.form.elements.monthly_pkr.value = "";
  }
  if (event.target.id === "persona" && state.draft._suggestions?.suggestions.length) {
    captureDraft();
    const previous = state.draft._suggestions;
    delete state.draft._suggestions;
    draw();
    if (!state.draft.library_selection) busy(() => suggestTasks(false, previous.inspection));
    return;
  }
  if (event.target.id === "method") {
    delete state.draft.library_selection;
    delete state.draft._suggestions;
  }
  if (event.target.id === "method" || event.target.id === "screenshot" || event.target.id === "persona") {
    captureDraft();
    draw();
  }
  if (event.target.id === "reportfilter") {
    state.projectFilter = event.target.value;
    $("#reportrows").innerHTML = filteredRows();
  }
  if (event.target.id === "upload") {
    const file = event.target.files[0];
    if (!file) return;
    captureDraft();
    if (file.size > 10 * 1024 * 1024)
      return toast("Use an image smaller than 10 MB.");
    busy(async () => {
      const data = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.onerror = () => reject(new Error("Cannot read this image."));
        reader.readAsDataURL(file);
      });
      const image = await api("/screenshots", {
        method: "POST",
        body: { name: file.name, data },
      });
      state.draft.screenshot_id = image.id;
      persist();
      lists.delete("screenshots");
      await loadList("screenshots");
      draw();
      toast("Screenshot uploaded.");
    });
  }
});
document.addEventListener("input", (event) => {
  if (["instructions", "endpoint", "target"].includes(event.target.id)) {
    // Adding an independent endpoint keeps the chosen library task and its prerequisites.
    if (event.target.id !== "endpoint") delete state.draft.library_selection;
    if (event.target.id !== "endpoint") {
      delete state.draft._suggestions;
      $("#task-suggestions")?.replaceChildren();
    }
    if ($("#task-suggestions")) $("#task-suggestions").hidden = !!$("#endpoint")?.value.trim();
    if ($("#restore-task-brief")) $("#restore-task-brief").hidden = !state.draft.library_selection;
    if ($("#task-generator")) $("#task-generator").hidden = !!state.draft.library_selection;
  }
  if (["account-password","account-confirm"].includes(event.target.id) && $("#account-confirm")) {
    $("#account-confirm").setCustomValidity($("#account-password").value === $("#account-confirm").value ? "" : "Passwords must match.");
  }
  if (event.target.id === "reportsearch") {
    state.search = event.target.value;
    $("#reportrows").innerHTML = filteredRows();
  }
  if (page === "deck") captureDraft();
  if (page === "plan") {
    captureCases();
    const count = $("#selected-count");
    if (count)
      count.textContent = `${state.plan.cases.filter((c) => c.selected).length} selected`;
  }
});
state.lastRun = localStorage.getItem("omni:last-run");
window.addEventListener("storage", event => {
  if (event.key === "omni:session-change") location.reload();
});
window.addEventListener("pageshow", event => {
  if (event.persisted) location.reload();
});
function dashboardLink(hash) {
  return /^#(analytics(?:\/[A-Za-z0-9_-]+)?|compare\/[A-Za-z0-9_-]+(?:\/[A-Za-z0-9_-]+)?|execution\/[A-Za-z0-9_-]+(?:\/watch)?|(?:report|evidence)\/[A-Za-z0-9_-]+)$/.test(hash) && hash.length < 150;
}
api("/auth/session").then(user => {
  identity = user;
  state.mcp = user.mcp;
  if (user.role) {
    const target = sessionStorage.getItem("omni:return");
    sessionStorage.removeItem("omni:return");
    if (user.role === "engineer" && dashboardLink(target) && ["#login","#signup"].includes(location.hash))
      history.replaceState(history.state,"",target);
    const pending = sessionStorage.getItem("omni:connect");
    sessionStorage.removeItem("omni:connect");
    if (pending && state.mcp && /^[A-Za-z0-9_-]{20,100}$/.test(pending))
      history.replaceState(history.state,"","#connections/"+pending);
  }
  if (user.username) {
    const saved = localStorage.getItem("omni:name:" + user.username);
    state.preferences.name = [saved, user.display_name, user.username.split("@")[0]]
      .find(name => name && !name.includes("@"));
    window.setInterval(async () => {
      try {
        const current = await api("/auth/session");
        if (current.username !== user.username || current.role !== user.role) location.reload();
      } catch { /* API access is checked independently on every request. */ }
    }, 60000);
  }
  window.addEventListener("hashchange", route);
  route();
}).catch(error => { $("#app").textContent = error.message; });
