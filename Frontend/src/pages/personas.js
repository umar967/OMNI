import { state } from "../state.js";
import { esc, btn, link, heading, empty } from "../components/ui.js";
const identities = {
 first_time_user:["Oliver","First-Time User","Basic"], power_user:["James","Power User","Advanced"],
 low_tech_user:["David","Low-Tech User","Basic"], older_user:["Margaret","Older / Low-Tech User","Basic"],
 low_vision_user:["Anna","Low-Vision User","Moderate"], keyboard_only_user:["Daniel","Keyboard-Only User","Moderate"],
 mobile_user:["Sophia","Mobile User","Moderate"], female_experienced_shopper:["Emma","Female / Experienced Online Shopper","Moderate"],
 male_beginner_shopper:["Noah","Male / Occasional Online Shopper","Basic"]
};
const summaries = {
 female_experienced_shopper:"A regular online shopper who compares product details and looks for clear pricing and predictable navigation.",
 male_beginner_shopper:"An occasional shopper who relies on explicit product names, familiar navigation and confirmation of each choice.",
 first_time_user:"A newcomer to the site who benefits from visible guidance, familiar words and clear next steps.",
 power_user:"An experienced digital user who values efficient navigation and predictable controls.",
 older_user:"A visitor who benefits from legible content, explicit labels and time to review each step.",
 low_tech_user:"A less experienced visitor who relies on plain language and recognizable actions.",
 mobile_user:"A visitor exploring on a small screen who needs readable content and reachable touch targets.",
 keyboard_only_user:"A keyboard user who needs a predictable focus order and clearly indicated controls.",
 low_vision_user:"A visitor who needs legible text, visible focus and clear contrast."
};
export function personas() {
  return (
    heading(
      "A different pair of eyes.",
      "Choose a perspective for your next exploration.",
      link("＋ Create persona", "builder/new", "primary"),
    ) +
    `<div class="grid cols3">${state.personas.map((p) => { const [name, category, confidence] = identities[p.id] || [p.name,"Custom persona",p.technical_skill]; return `<section class="panel personaCard"><div class="persona"><div class="portrait">◈</div><div><h2>${esc(name)}</h2><p>${esc(category)}</p><small>${esc(confidence)} technical confidence</small></div></div><p class="muted spacer">${esc(summaries[p.id] || p.universal_persona?.profile?.description || "Custom perspective defined by the criteria below.")}</p><small>Site familiarity · ${esc((p.universal_persona?.profile?.website_familiarity || "unspecified").replaceAll("_"," "))}</small>${p.persona_validation?.runtime_supported===false ? '<p class="hint">Live execution unavailable for this configuration.</p>' : ""}<div class="tags">${p.criteria.map((c) => `<span class="tag">${esc(c)}</span>`).join("")}</div><div class="foot">${link("Edit persona", `builder/${p.id}`)}${btn("Use in test ↗", "use-persona", "link", p.id)}</div></section>`; }).join("") || empty("No personas yet. Create your first perspective.")}</div>`
  );
}
export function builder(id) {
  let p = state.personas.find((p) => p.id === id) || {
    name: "",
    technical_skill: "moderate",
    goal: "",
    criteria: [],
  };
  return (
    heading(
      id === "new" ? "Shape a perspective." : "Refine a perspective.",
      "Save directly to your backend persona library.",
    ) +
    `<div class="deck"><form class="panel" data-form="persona" data-id="${esc(id)}"><h2>Profile</h2><label for="pname">Name</label><input id="pname" name="name" value="${esc(p.name)}" required maxlength="100"><label for="pskill">Technical confidence</label><select id="pskill" name="technical_skill">${[...new Set([p.technical_skill, ...(state.formSpec?.schema?.$defs?.Profile?.properties?.technical_experience?.enum || ["beginner","intermediate","advanced"])])].map((x) => `<option ${p.technical_skill === x ? "selected" : ""}>${x}</option>`).join("")}</select><h2 class="spacer">Evaluation defaults</h2><label for="pgoal">Primary goal</label><textarea id="pgoal" name="goal" required maxlength="2000">${esc(p.goal)}</textarea><label for="pcriteria">Evaluation criteria · one per line</label><textarea id="pcriteria" name="criteria" required rows="7">${esc(p.criteria.join("\n"))}</textarea><div class="foot">${link("Cancel", "personas")}<button class="primary">Save persona →</button></div></form><aside class="panel" style="align-self:start"><div class="eyebrow">Design for someone</div><h2>People bring context.<br>Testing should too.</h2><p class="muted spacer">Your evaluator uses the name, technical confidence, goal and evaluation criteria stored in each persona.</p><div class="hint spacer">Use one observable criterion per line.</div></aside></div>`
  );
}
