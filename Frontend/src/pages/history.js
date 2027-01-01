import { state } from "../state.js";
import { date, empty, esc, heading, link } from "../components/ui.js";

const label = r => r.verdict === "TASK COMPLETED" ? "Completed" :
  r.verdict === "TASK NOT COMPLETED" ? "Not completed" : "Unconfirmed";
const option = (id, name, current) =>
  `<option value="${esc(id)}" ${current === id ? "selected" : ""}>${esc(name)}</option>`;
const description = r => [date(r.created_at), r.persona, r.task].join(" · ");

function breakdown(rows, key) {
  const groups = new Map();
  for (const r of rows) {
    const name = key(r);
    if (!groups.has(name)) groups.set(name, {Completed:0, "Not completed":0, Unconfirmed:0});
    groups.get(name)[label(r)]++;
  }
  return Array.from(groups, ([name, counts]) => `<div class="listrow"><strong>${esc(name)}</strong>
    <span>${counts.Completed} completed · ${counts["Not completed"]} not completed · ${counts.Unconfirmed} unconfirmed</span></div>`).join("");
}

export function historyView(project, first, second) {
  const runs = state.reports.filter(r => r.kind === "exploration");
  const selected = first && runs.find(r => r.id === first);
  if (first && !selected) return empty("Report unavailable.", link("Reports Library", "reports"));
  if (selected) project = selected.project_id || "ungrouped";
  const rows = runs.filter(r => !project || (r.project_id || "ungrouped") === project);
  const header = heading("Exploration history", "Browser sessions grouped by persona and month. Counts describe saved runs only.",
    link("Reports Library", "reports")) + `<label>Project<select id="history-project">
    ${option("", "All projects", project)}${option("ungrouped", "Ungrouped", project)}
    ${state.projects.map(p => option(p.id,p.name,project)).join("")}</select></label>`;
  if (!rows.length) return header + empty("No browser runs in this view.");
  const a = selected || rows[0];
  const matches = rows.filter(r => r.id !== a.id && a.target_id && a.task &&
    r.target_id === a.target_id && r.task === a.task && (r.project_id || "") === (a.project_id || ""));
  const b = matches.find(r => r.id === second) || matches[0];
  const choose = (id, items, chosen) => `<select id="${id}">${items.map(r =>
    option(r.id,description(r),chosen.id)).join("")}</select>`;
  const [before, after] = b && Date.parse(b.created_at) < Date.parse(a.created_at) ? [b,a] : [a,b];
  const card = r => `<article class="panel"><h3>${esc(r.persona)}</h3><small>${esc(date(r.created_at))}</small>
    <p>${esc(r.task)}</p><strong>${label(r)}</strong>
    <p>${r.executed} executed actions · ${r.comment_count} persona comments</p>
    ${r.evidence_incomplete ? '<p class="badge warn">Incomplete evidence</p>' : ""}
    <div class="row wrap">${link("Full report","report/"+r.id)}${link("Evidence","evidence/"+r.id)}</div></article>`;
  return header + `<section class="panel spacer"><h2>Compare runs</h2>
    <label>Reference run${choose("history-first",rows,a)}</label>
    ${b ? `<label>Same project, starting URL and task${choose("history-second",matches,b)}</label>
      <h3 class="spacer">${a.persona === b.persona ? "Before and after" : "Persona comparison"}</h3>
      <div class="grid cols2">${card(before)}${card(after)}</div>
      <p>Change in executed actions from earlier to later run · ${after.executed-before.executed}</p>
      <small>Choose runs from the versions you tested. Dates do not establish a release change or its cause.</small>`
    : card(a) + "<p>Repeat this task at the same URL in this project to compare runs.</p>"}</section>
    <section class="panel spacer"><h2>By persona</h2>${breakdown(rows,r => r.persona || "Unknown")}</section>
    <section class="panel spacer"><h2>Monthly history (UTC)</h2>${breakdown(rows,r =>
      Number.isFinite(Date.parse(r.created_at)) ? new Date(r.created_at).toISOString().slice(0,7) : "Undated")}</section>`;
}
