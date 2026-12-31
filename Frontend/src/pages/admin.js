import { esc, btn } from "../components/ui.js";

export function adminPanel(data) {
  const engineers = data.users.filter(user => user.role === "engineer");
  const metrics = [["Engineers", engineers.length], ["Projects", data.projects],
    ["Evaluations", data.runs], ["Survey responses", data.responses.length]];
  return `<main class="content" style="max-width:1120px;margin:auto;padding:32px">
    <div class="sectionhead"><div class="logo">◒ OMNI</div>${btn("Sign out","logout","ghost")}</div>
    <div class="heading"><div><div class="eyebrow">Administration</div><h1>Admin dashboard</h1>
    <p>Local PostgreSQL · ${esc(data.database)}</p></div></div>
    <div class="grid cols4">${metrics.map(([title,value]) => `<section class="panel stat"><small>${title}</small><strong>${value}</strong></section>`).join("")}</div>
    <section class="panel spacer" id="survey-analytics"></section><section class="panel spacer"><h2>Engineer accounts</h2>
    <p class="muted spacer">Suspension signs the engineer out and prevents new sessions. Running evaluations can finish.</p>
    ${engineers.map(user => `<div class="listrow"><strong>${esc(user.username || user.display_name)}</strong>
    <div class="row"><span class="badge">${user.active ? "Active" : "Suspended"}</span>
    ${btn(user.active ? "Suspend" : "Reactivate",user.active ? "suspend" : "reactivate","ghost",user.username || user.display_name)}</div></div>`).join("")}</section></main>`;
}
