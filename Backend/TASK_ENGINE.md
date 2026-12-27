# Shared task contract v1

Testing Deck offers starting tasks by method. Select a preset or type a goal. Editing the goal or supplying a custom endpoint converts a preset into a custom task. Review Plan shows capability and verification readiness before dispatch. The browser runner still enforces its permissions, origin, journal and interaction limits.

## Engineer API

Use the ordinary authenticated workspace session and existing workspace mutation header. Planning and validation require no Gemini key.

- GET /api/tasks/schema returns the versioned UniversalTask schema.
- GET /api/tasks/presets returns the available definitions keyed by preset ID.
- POST /api/tasks/validate accepts the same brief as POST /api/plans and returns task_definition and task_readiness without saving a plan. This checks structure and persona compatibility. Uploads, device serials and project access are checked at plan creation. Actual device connectivity and site features remain unknown.
- POST /api/plans accepts the original instructions and optional task_contract, a preset_id, or a task_definition. Conflicting representations are rejected. A preset ID always refers to the original definition. Omit it to customize.

Example custom brief equivalent to the shopping-cart preset

```json
{
  "url": "https://staging.example.org/",
  "persona_id": "first_time_user",
  "task_definition": {
    "schema_version": "1.0",
    "method": "live",
    "contract": {"description": "Add 2 beard oils to the cart"},
    "preconditions": []
  }
}
```

Preconditions are private reminders for the developer. They are not automatically established. The existing task contract defines supported endpoint selectors and limitations. A readiness of ready describes structural compatibility only. Review required flags prerequisites, limitations or unmatched endpoints. Exploratory runs can still gather observations. Blocked profiles cannot start a live run. The Calculator demo rejects unsupported profiles at planning. Screenshot analysis uses descriptive traits only.

## Persona boundary

Public fields are the assigned task, name, description, technical experience, website and domain familiarity, and behavior preferences. Keep rubric text out of those fields. The boundary separates structured fields, not the meaning of arbitrary user-authored prose or text on a website.

The browser persona receives permitted observations and projected history. Private cases, persona criteria, objective ledgers, readiness, expected endpoints and calibration metadata stay outside persona requests. The Calculator feedback prompt uses observed taps and display. The screenshot reviewer is an analyst and cannot establish interactive success. The existing report retains developer checks and independent outcomes.

Live technical analysis is opt-in through Review Plan, the technical_analysis boolean on POST /api/runs, or --technical-analysis on the browser CLI. It uses a separate Gemini generation with the existing retry policy after feedback. Proposed findings still go through claim validation. Standard live runs request only ordinary feedback after the visit. This does not change historical reports.
