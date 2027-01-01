import { state } from "../state.js";
import { esc, btn, link, heading, landscape } from "../components/ui.js";
export function settings(ready = false, returnPlan = "") {
 return heading("Workspace settings","Manage your local profile, appearance and evaluation preferences.") + `
 <div class="settings-grid"><form class="panel" data-form="settings"><h2>Profile &amp; account</h2><label for="displayname">Display name</label><input id="displayname" name="name" required maxlength="80" value="${esc(state.preferences.name)}"><div class="foot"><button class="primary">Save profile</button></div></form>
 <section class="panel"><h2>Appearance</h2><p class="muted spacer">Current theme Â· <span id="current-theme">${esc(state.preferences.theme)}</span></p>${btn("Switch theme","theme","ghost spacer")}<h3 class="spacer">Workspace preferences</h3>${btn(state.preferences.collapsed?"Expand navigation":"Compact navigation","collapse","ghost")} </section>
 <form class="panel" data-form="provider"><h2>AI provider</h2>
 <label for="ai-provider">Provider</label><select id="ai-provider">${Object.entries({gemini:"Google Gemini",openai:"OpenAI",anthropic:"Anthropic Claude",deepseek:"DeepSeek (text only)",mistral:"Mistral (text only)"}).map(([id,name])=>`<option value="${id}" ${state.preferences.provider===id?"selected":""}>${name}</option>`).join("")}</select>
 <label for="ai-model">AI Model</label><input id="ai-model" required maxlength="85" spellcheck="false" value="${esc(state.preferences.model || state.health.model)}">
 <label for="provider-key">API Key</label><input id="provider-key" placeholder="Paste your provider key" type="password" autocomplete="off" spellcheck="false">
 <button class="primary spacer">${returnPlan ? "Save and return to plan" : "Save configuration"}</button> <button id="remove-key" type="button" data-action="remove-key" ${ready ? "" : "disabled"}>Remove session key</button>
 <p id="provider-note" role="status" class="muted spacer">${ready ? "Session configured. Enter a new key to replace it." : "Configure a provider key for this tab."} Keys expire 30 minutes after saving or when the tab closes or reloads.</p></form>
 <section class="panel"><h2>Privacy &amp; security</h2><p class="spacer">Reports and evidence stay in your local workspace. During evaluations, selected observations are sent to your configured provider.</p><p class="muted spacer">Use authorized staging sites with synthetic data.</p><h3 class="spacer">Local access</h3>${btn("Sign out","logout","ghost spacer")}</section></div>`;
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
