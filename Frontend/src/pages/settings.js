import { state } from "../state.js";
import { esc, btn, link, heading, landscape } from "../components/ui.js";
export function settings(ready = false, returnPlan = "") {
 return heading("Workspace settings","Manage your local profile, appearance and evaluation preferences.") + `
 <div class="settings-grid"><form class="panel" data-form="settings"><h2>Profile &amp; account</h2><label for="displayname">Display name</label><input id="displayname" name="name" required maxlength="80" value="${esc(state.preferences.name)}"><div class="foot"><button class="primary">Save profile</button></div></form>
 <section class="panel"><h2>Appearance</h2><p class="muted spacer">Current theme · <span id="current-theme">${esc(state.preferences.theme)}</span></p>${btn("Switch theme","theme","ghost spacer")}<h3 class="spacer">Workspace preferences</h3>${btn(state.preferences.collapsed?"Expand navigation":"Compact navigation","collapse","ghost")} </section>
 <form class="panel" data-form="provider"><h2>Gemini AI</h2>
 <label for="ai-model">AI Model</label><input id="ai-model" placeholder="e.g. gemini-2.5-flash" required pattern="gemini-[a-z0-9][a-z0-9.\\-]{0,78}" maxlength="85" spellcheck="false" value="${esc(state.preferences.model || state.health.model)}">
 <label for="provider-key">API Key</label><input id="provider-key" placeholder="Paste your Gemini API key." type="password" autocomplete="off" spellcheck="false">
 <button class="primary spacer">${returnPlan ? "Save and return to plan" : "Save configuration"}</button> <button id="remove-key" type="button" data-action="remove-key" ${ready ? "" : "disabled"}>Remove session key</button>
 <p id="provider-note" role="status" class="muted spacer">${ready ? "Session configured. Enter a new key to replace it." : "Configure a Gemini key for this tab."} Keys expire 30 minutes after saving or when the tab closes or reloads.</p></form>
 <section class="panel"><h2>Privacy &amp; security</h2><p class="spacer">Reports and evidence stay in your local workspace. During evaluations, selected observations are sent to your configured provider.</p><p class="muted spacer">Use authorized staging sites with synthetic data.</p><h3 class="spacer">Local access</h3>${btn("Sign out","logout","ghost spacer")}</section></div>`;
}
function visibility(id, label) {
  return `<button type="button" class="ghost" data-action="visibility" data-id="${id}" data-label="${label}" aria-controls="${id}" aria-pressed="false">Show ${label}</button>`;
}

export function login(page="login") {
  const setup = page === "setup";
  const signup = page !== "login";
  const title = setup ? "Set up OMNI" : signup ? "Create engineer account" : "Sign in";
  const password = (id, label) => `<label for="${id}">${label}</label>
    <div class="secret-field"><input id="${id}" required type="password" minlength="12" maxlength="256" autocomplete="${signup?"new":"current"}-password">
    ${visibility(id, label.toLowerCase())}</div>`;
  return `<main class="auth"><section class="authArt">${landscape}<div class="logo">◒ OMNI</div><h1>Explore a different perspective.</h1></section>
    <section class="authform" style="overflow:auto"><div class="authinner"><h1>${title}</h1>
    <form data-form="account">
    ${setup ? `<label for="setup-code">Local setup code</label><input id="setup-code" type="password" required autocomplete="off">
    <small>Open .omni-db/setup-code in your OMNI folder.</small>${password("admin-password","Password for Admin")}
    <p class="hint spacer">The engineer below will own all existing projects and reports.</p>` : ""}
    <label for="account-email">${setup ? "Engineer username" : "Username"}</label><input id="account-email" required maxlength="64" autocomplete="username">
    ${password("account-password",setup ? "Engineer password" : "Password")}
    ${signup ? '<small>Use at least 12 characters for each password.</small>' + password("account-confirm","Confirm password") : ""}
    <button class="primary spacer">${title}</button><p role="status" class="muted spacer" id="account-status"></p></form>
    ${setup ? "" : link(signup ? "Sign in" : "Create engineer account",signup ? "login":"signup","ghost spacer")}</div></section></main>`;
}

export function onboarding() {
  return `<div class="onboard"><div class="logo">◒ OMNI</div><section class="panel spacer" style="padding:40px"><div class="eyebrow">A place to begin</div><h1>Let’s see through their eyes.</h1><p class="muted spacer">1. Choose one of your actual personas.<br>2. Select a screenshot and review the evaluation criteria.<br>3. Run Gemini analysis and inspect saved findings.</p><div class="foot">${link("Open saved reports", "reports")}${link("Enter workspace →", "dashboard", "primary")}</div></section></div>`;
}
