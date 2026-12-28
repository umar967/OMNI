# Milestone 6 — Persona-aware task selection

In Testing Deck, choose live testing, enter a broad brief and choose a persona.
Use **Suggest tasks** for local generation or **Inspect website** for a separate,
authorized Playwright visit. Switch personas to reorder the choices without
revisiting the site. **Use task** selects one goal. Changing personas afterwards
preserves that choice. **Restore brief** returns to the original objective.

## Decision order

1. The task library restricts the candidate set to the developer's scope.
   Specific instructions stay intact. Mobile and screenshot tasks stay outside
   this live website library.
2. Group by starting-page signals, observed before partial before unknown.
   A signal indicates a possible capability. It cannot establish task success,
   topic relevance, or the absence of features on other pages.
3. Within each group, apply the ordered preferences in Backend/task_selection.py.
   Explicit filtering and navigation preferences precede caution, domain
   familiarity, experience and visit frequency. Built-in and custom profiles
   use the same resolver. Unsupported profiles get a warning and no personalized
   order. Names, demographic labels and free-text descriptions have no weight.
4. Preserve Mind2Web pattern support order for ties. The persona rules are
   provisional design choices. Pattern frequency cannot establish preference.

For example, with no inspection, “Test shopping for beard oils” suggests
checking one price for First-Time User and comparing two prices for Power User.
With only the same-currency options signal, comparison leads for both.

## Isolation and reproduction

The dashboard sends a workspace persona ID. On a persona switch it can reuse
signal names from the current draft. Treat these client hints as untrusted.
They only affect the suggestions display. The plan endpoint rebuilds a selected
task by brief and ID. Selection explanations and inspection data stay out of
the plan, verification and persona prompts. Planning requires no model or key.

Run from the repository root with the project environment and Chrome installed.

    python -m unittest Backend.tests.test_task_selection Backend.tests.test_engineer_pilot

These checks establish deterministic behavior on fixtures. Assess recommendation
usefulness with independent developer choices before claiming better task fit.
