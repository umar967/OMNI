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
    connections: "Connected apps",
    feedback: "Feedback",
    settings: "Settings",
  };

import { state } from "../state.js";
import { btn, esc } from "./ui.js";
export function breadcrumb(page) {
  const parent = {project:"projects","project-new":"projects",builder:"personas",report:"reports",plan:"deck",execution:"deck"}[page];
  const parts = [page === "dashboard" ? "Workspace" : '<a href="#dashboard">Workspace</a>'];
  if (parent) parts.push(`<a href="#${parent}">${pageNames[parent]}</a>`);
  parts.push(`<span aria-current="page">${pageNames[page] || (page === "project-new" ? "New project" : "Overview")}</span>`);
  return parts.join(' <span aria-hidden="true">/</span> ');
}
export function layout(body, page) {
  const p = state.preferences;
  const nav = [
    ["dashboard", "◫", "Overview"],
    ["projects", "▦", "Projects"],
    ["deck", "⌁", "Testing Deck"],
    ["personas", "♧", "Persona Library"],
    ["reports", "▤", "Reports Library"],
  ];
  if (state.mcp) nav.push(["connections", "↗", "Connected apps"]);
  return `<div class="shell ${p.collapsed ? "collapsed" : ""}"><aside class="sidebar"><div class="logo"><span class="mark">◒</span><span class="hide">OMNI</span><button type="button" class="rail-toggle" data-action="collapse" aria-expanded="${!p.collapsed}" title="${p.collapsed?"Expand":"Collapse"} sidebar" aria-label="${p.collapsed?"Expand":"Collapse"} sidebar"></button></div><div class="workspace"><span class="avatar">O</span><span class="hide">Personal workspace<br><small>Local evaluation</small></span></div><nav class="nav" aria-label="Primary">${nav.map(([to, i, t]) => btn(`<span class="ico">${i}</span><span class="hide">${t}</span>`, "navigate", page === to || (to === "deck" && ["plan", "execution"].includes(page)) || (to === "reports" && page === "report") || (to === "personas" && page === "builder") ? "active" : "", to)).join("")}</nav><div class="sidebottom"><nav class="nav">${btn('<span class="ico">✎</span><span class="hide">Feedback</span>', "navigate", page === "feedback" ? "active" : "", "feedback")}${btn('<span class="ico">⚙</span><span class="hide">Settings</span>', "navigate", page === "settings" ? "active" : "", "settings")}</nav><div class="profile"><span class="avatar">${esc(p.name[0] || "A")}</span><span class="hide">${esc(p.name)}<br><small>Local workspace</small></span></div></div></aside><main class="main"><header><div class="header-path"><button type="button" class="history-arrow" data-direction="-1" aria-label="Back" title="Back (Alt + Left Arrow)" disabled>←</button><button type="button" class="history-arrow" data-direction="1" aria-label="Forward" title="Forward (Alt + Right Arrow)" disabled>→</button><nav class="crumb" aria-label="Breadcrumb">${breadcrumb(page)}</nav></div><div class="topright">${btn("Sign out","logout","ghost")}${btn(p.theme === "dark" ? "☀ Light" : "☾ Dark", "theme", "icon")}<span class="avatar">${esc(p.name[0] || "A")}</span></div></header><div class="content"><div id="page-view">${body}</div><div class="notice"><span class="pulse"></span>Your personas, screenshots and reports · Stored on this computer.</div></div></main></div>`;
}
