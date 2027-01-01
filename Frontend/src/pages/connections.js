import {btn, esc, link} from "../components/ui.js";

const list = items => `<ul>${items.map(t=>`<li>${esc(t)}</li>`).join("")}</ul>`;

export function connections(data, key, model) {
  const r = data.request;
  const run = r?.kind === "run";
  const connected = run && r.model === "connected-assistant";
  const ready = !run || connected || r.model === model;
  return `<div style="max-width:780px;margin:auto;overflow-wrap:anywhere">
    <div class="eyebrow">OMNI · MCP</div><h1>Connected apps</h1>
    ${r ? `<section class="panel spacer"><h2>${run?"Review evaluation":"Allow account access?"}</h2>
      <p>${esc(data.client)}</p>
      ${run ? `<p>Website · ${esc(r.url)}</p><p>Persona · ${esc(r.persona_id)}</p>
        <p>Task · ${esc(r.instructions)}</p><p>Model · ${esc(r.model)} · Up to ${r.max_actions} interactions</p>
        <details><summary>Selected checks</summary>${list(r.checks)}</details>
        <p>Approve only an authorized staging site with synthetic data. ${connected?"The connected assistant receives visible observations and supplies decisions. Its usage limits apply.":"This run uses your model key and may incur charges."}</p>
        ${ready?"":`<p>Configure this model and key in Settings, then return to Connected apps in this tab.</p>${link("Settings","settings")}`}`
        : `<p>Continue only if you initiated this connection. Check that you trust the app listening at ${esc(data.callback)}.</p>
           ${list(r.permissions)}<p>Access lasts up to 30 minutes. Each run requires separate approval.</p>`}
      <div class="row spacer">${btn(run?"Approve and start":"Allow access","connection-approve","primary","",!ready)}
        ${btn("Decline","connection-deny","ghost")}</div></section>` :
      key ? '<p class="hint">This request has expired, was already handled or belongs to another session.</p>' : ""}
    ${data.pending.filter(k=>k!==key).map(k=>`<p>${link("Review pending evaluation","connections/"+k)}</p>`).join("")}
    <h2 class="spacer">Active in this session</h2>
    ${data.grants.map(g=>`<section class="panel spacer"><strong>${esc(data.client)}</strong>
      <p>Expires ${esc(new Date(g.expires*1000).toLocaleTimeString())}</p>${list(g.permissions)}
      ${btn("Revoke access","disconnect","ghost",g.id)}</section>`).join("") || "<p>No connected apps.</p>"}
    <small>Revoking access prevents further requests. Stop an active evaluation on its execution page.</small></div>`;
}
