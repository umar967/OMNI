import { state } from "../state.js";
import { esc, btn, link, heading, landscape } from "../components/ui.js";
const routes = new Map([
  ["gemini", "gemini"], ["gpt", "openai"], ["claude", "anthropic"],
  ["deepseek", "deepseek"], ["mistral", "mistral"],
]);

export function providerForModel(model) {
  const prefix = model.split("-", 1)[0];
  const suffix = model.slice(prefix.length + 1);
  const valid = prefix === "gemini" ? /^[a-z0-9][a-z0-9.-]{0,78}$/ : /^[A-Za-z0-9][A-Za-z0-9._-]{0,78}$/;
  return model.length <= 85 && valid.test(suffix) ? routes.get(prefix) : undefined;
}

export function settings(ready = false, returnPlan = "") {
 const managed = state.health?.managed_ai;
 return heading("Workspace settings","Manage your local profile, appearance and evaluation preferences.") + `
 <div class="settings-grid"><form class="panel" data-form="settings"><h2>Profile &amp; account</h2><label for="displayname">Display name</label><input id="displayname" name="name" required maxlength="80" value="${esc(state.preferences.name)}"><div class="foot"><button class="primary">Save profile</button></div></form>
 <section class="panel"><h2>Appearance</h2><p class="muted spacer">Current theme Â· <span id="current-theme">${esc(state.preferences.theme)}</span></p>${btn("Switch theme","theme","ghost spacer")}<h3 class="spacer">Workspace preferences</h3>${btn(state.preferences.collapsed?"Expand navigation":"Compact navigation","collapse","ghost")} </section>
 <form class="panel" data-form="provider"><h2>Dashboard AI</h2>
 ${managed ? '<p class="hint">OMNI Pilot AI is included. Personal keys and model selection are unavailable during the pilot.</p><fieldset disabled style="border:0;padding:0;min-width:0;opacity:.65">' : '<p class="muted">For dashboard runs, enter a model ID starting with gemini-, gpt-, claude-, deepseek- or mistral- and its matching API key. Connected assistants can run without these settings.</p>'}
 <label for="ai-model">AI Model</label><input id="ai-model" required maxlength="85" spellcheck="false" value="${esc(managed ? state.health.model : state.preferences.model || state.health.model)}">
 <label for="provider-key">API Key</label><input id="provider-key" placeholder="${managed ? 'Managed by OMNI' : 'Paste your API key'}" type="password" autocomplete="off" spellcheck="false">
 <button class="primary spacer">${returnPlan ? "Save and return to plan" : "Save configuration"}</button> <button id="remove-key" type="button" data-action="remove-key" ${ready ? "" : "disabled"}>Remove session key</button>
 ${managed ? '</fieldset>' : `<p id="provider-note" role="status" class="muted spacer">${ready ? "Session configured. Enter a new key to replace it." : "Configure a key for dashboard runs in this tab."} Keys expire 30 minutes after saving or when the tab closes or reloads.</p>`}</form>
 <section class="panel"><h2>Privacy &amp; security</h2><p class="spacer">${managed ? "OMNI sends selected observations to Google Gemini. Google may review or use them to improve its services. Use only synthetic data without personal or confidential information." : "During evaluations, selected observations are sent to your configured provider."}</p><p class="muted spacer">Use authorized staging sites with synthetic data.</p><h3 class="spacer">Local access</h3>${btn("Sign out","logout","ghost spacer")}</section></div>`;
}
function visibility(id, label) {
  return `<button type="button" class="ghost" data-action="visibility" data-id="${id}" data-label="${label}" aria-controls="${id}" aria-pressed="false">Show ${label}</button>`;
}

export function login(page="login") {
  const signup = page !== "login";
  const title = signup ? "Sign up" : "Sign in";
  const password = (id, label) => `<label for="${id}">${label}</label>
    <div class="secret-field"><input id="${id}" required type="password" ${signup ? 'minlength="8"' : ''} maxlength="256" autocomplete="${signup?"new":"current"}-password">
    ${visibility(id, label.toLowerCase())}</div>`;
  return `<main class="auth"><section class="authArt">${landscape}<div class="logo">â—’ OMNI</div><h1>Explore a different perspective.</h1></section>
    <section class="authform" style="overflow:auto"><div class="authinner"><h1>${title}</h1>
    <form data-form="account">
    ${signup ? '<label for="account-name">Username</label><input id="account-name" required maxlength="80" autocomplete="nickname" placeholder="How you want to appear on OMNI">' : ""}
    <label for="account-email">${signup ? "Email" : "Email or Admin"}</label>
    <input id="account-email" type="${signup ? "email" : "text"}" required maxlength="254" autocomplete="username" autocapitalize="none" spellcheck="false">
    ${password("account-password","Password")}
    ${signup ? '<small>Use at least 8 characters for your password.</small>' + password("account-confirm","Confirm password") +
      '<div id="verification" hidden><label for="signup-code">Email verification code</label><input id="signup-code" disabled required inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="one-time-code"></div>' : ""}
    <button class="primary spacer">${signup ? "Send verification code" : title}</button>
    ${signup ? '<button class="ghost spacer" id="resend-code" hidden formnovalidate>Resend code</button>' : ""}
    <p role="status" class="muted spacer" id="account-status"></p></form>
    ${link(signup ? "Sign in" : "Sign up",signup ? "login":"signup","ghost spacer")}</div></section></main>`;
}

export function onboarding() {
  return `<div class="onboard"><div class="logo">â—’ OMNI</div><section class="panel spacer" style="padding:40px"><div class="eyebrow">A place to begin</div><h1>Letâ€™s see through their eyes.</h1><p class="muted spacer">1. Choose one of your actual personas.<br>2. Select a screenshot and review the evaluation criteria.<br>3. Run Gemini analysis and inspect saved findings.</p><div class="foot">${link("Open saved reports", "reports")}${link("Enter workspace â†’", "dashboard", "primary")}</div></section></div>`;
}
