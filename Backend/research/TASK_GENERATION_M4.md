# Milestone 4 • Local task library

In Testing Deck select a live website, enter a broad objective and click **Suggest tasks**. Read the prerequisites and choose one suggestion. **Restore brief** returns to the original text. Editing a suggestion converts it to a custom goal. Review Plan still uses the shared task and persona validators. Suggestions neither start an evaluation nor change the current verification condition. Clear a custom endpoint before switching goals.

The generator can run by itself from the repository root with site packages disabled. It uses the bundled pattern counts and Python standard library. No server, model, key, raw dataset or internet connection is needed.

```powershell
.\.venv\Scripts\python -S -m Backend.task_library "Test shopping for beard oils"
.\.venv\Scripts\python -S -m Backend.task_library "Evaluate video playback for cricket"
.\.venv\Scripts\python -S -m Backend.task_library "Test flight search for Lahore"
```

The dashboard calls the same function through the existing authenticated local OMNI service. POST /api/tasks/suggest takes objective and method. This route does not save plans. To select a candidate, send its instructions and a library_selection object containing objective and id with the usual /api/plans request. The server reconstructs the selection and prerequisites, rejects mismatches, and attaches the pattern and inventory version to the plan and live report. The persona receives only the selected task through the usual public projection. Prerequisites and counts are for the developer.

## Evidence

Source: [Deng et al., Mind2Web, NeurIPS 2023](https://huggingface.co/datasets/osunlp/Mind2Web), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). OMNI transformed the training instructions into aggregate counts. See [inventory](../task_patterns.json) for provenance and fingerprints. No demonstration text, participant details, browser records or screenshots are bundled in this inventory.

Use the same 84 development tasks on 27 sites as [Milestone 3](TASK_GENERATION_M3.md). The other 16 training-shard tasks only contribute website identifiers to splitting. No official test archive is needed. For each task, count each interpreter intent, adjacent intent pair and constraint key at most once within its source domain. The script checks the input digest and previous comparison before emitting counts.

| Domain | Development tasks | Authored templates | Example pattern | Tasks containing pattern |
|---|---:|---:|---|---:|
| Shopping | 14 | 7 | Search | 6 |
| Entertainment | 33 | 6 | Video playback | 3 |
| Travel | 37 | 5 | Ranking preference | 7 |

Each template is a human-readable goal written for OMNI. Each declares one evidence pattern. The brief selects a domain and eligible families first. Only positive-support patterns qualify. Rank by descending number of related tasks within that domain, then by stable ID. Narrower objectives such as product comparison, return policy or video playback exclude unrelated families. One demonstration can contribute to several patterns. A count is evidence for a related structure only. It does not establish the frequency of this exact user goal, optimality or suitability for a specific persona.

## Reproduction and limits

```powershell
.\.venv\Scripts\python -m Backend.research.build_task_library
.\.venv\Scripts\python -m unittest Backend.tests.test_task_library
```

The build command prints aggregate JSON for review. Compare it with Backend/task_patterns.json. The runtime never rebuilds it automatically. The checked inventory reproduced exactly. On the same 84 development instructions, the generator kept 78 specific and flagged 6 for clarification, with all original strings preserved and zero replacements. This is a preservation check. There are no relevance or realism labels in that comparison.

English broad briefs support optional short shopping categories, video topics and flight destinations. Travel examples currently focus on flights. The library intentionally avoids generating purchases, payments, new accounts, reservations and social actions. Unsupported briefs and specific constraints should be entered as custom tasks. Screenshot and Calculator modes retain existing presets. A suggested open-ended goal may require human verification. The library does not inspect the site or infer user preferences. Developers must confirm that each suggested scenario is feasible and authorized. Future evaluation should measure relevance and feasibility with independent judgments and unseen sites.
