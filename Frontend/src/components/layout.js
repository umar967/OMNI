export const pageNames = {
    dashboard: "Overview",
    projects: "Projects",
    project: "Project details",
    deck: "Testing Deck",
    plan: "Test Plan Review",
    execution: "Execution Monitor",
    personas: "Persona Library",
    builder: "Persona Builder",
    reports: "Reports Library",
    report: "Report Viewer",
    settings: "Settings",
  };

import { state } from "../state.js";
import { btn, esc } from "./ui.js";
export function layout(body, page) {
  const p = state.preferences;
  const nav = [
    ["dashboard", "◫", "Overview"],
    ["projects", "▦", "Projects"],
    ["deck", "⌁", "Testing Deck"],
    ["personas", "♧", "Persona Library"],
    ["reports", "▤", "Reports Library"],
  ];
  return `<div class="shell ${p.collapsed ? "collapsed" : ""}"><aside class="sidebar"><div class="logo"><span class="mark">◒</span><span class="hide">OMNI</span><button type="button" class="rail-toggle" data-action="collapse" aria-expanded="${!p.collapsed}" title="${p.collapsed?"Expand":"Collapse"} sidebar" aria-label="${p.collapsed?"Expand":"Collapse"} sidebar"></button></div><div class="workspace"><span class="avatar">O</span><span class="hide">Personal workspace<br><small>Local evaluation</small></span></div><nav class="nav" aria-label="Primary">${nav.map(([to, i, t]) => btn(`<span class="ico">${i}</span><span class="hide">${t}</span>`, "navigate", page === to || (to === "deck" && ["plan", "execution"].includes(page)) || (to === "reports" && page === "report") || (to === "personas" && page === "builder") ? "active" : "", to)).join("")}</nav><div class="sidebottom"><nav class="nav">${btn('<span class="ico">⚙</span><span class="hide">Settings</span>', "navigate", page === "settings" ? "active" : "", "settings")}</nav><div class="profile"><span class="avatar">${esc(p.name[0] || "A")}</span><span class="hide">${esc(p.name)}<br><small>Local workspace</small></span></div></div></aside><main class="main"><header><div class="crumb">Workspace <span style="margin:0 12px">/</span> <span id="page-name">${pageNames[page] || "Overview"}</span></div><div class="topright"><span class="pill">Local workspace</span>${btn(p.theme === "dark" ? "☀ Light" : "☾ Dark", "theme", "icon")}<span class="avatar">${esc(p.name[0] || "A")}</span></div></header><div class="content"><div id="page-view">${body}</div><div class="notice"><span class="pulse"></span>Your personas, screenshots and reports · Stored on this computer.</div></div></main></div>`;
}
