const read = (key, fallback) => {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
};
localStorage.removeItem?.("omni:draft");
export const state = {
  preferences: read("omni:preferences", {
    name: "Alex",
    theme: "dark",
    collapsed: false,
  }),
  health: null,
  personas: [],
  projects: [],
  reports: [],
  screenshots: [],
  draft: {},
  plan: null,
  run: null,
  report: null,
  evidence: [],
  reportTab: "Overview",
  search: "",
  projectFilter: "",
  busy: false,
};
export function persist() {
  localStorage.setItem("omni:preferences", JSON.stringify(state.preferences));

}
