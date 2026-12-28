# Milestone 8 — Offline planning comparison

Run from the repository root with the existing local Mind2Web files and bsdtar
available as tar. The benchmark rejects Python socket calls, uses the pinned
local archive reader and prints [aggregate JSON](benchmark_m8.json). It does
not call a model, open a browser, train parameters or dispatch tasks.

    python -m Backend.research.benchmark_m8
    python -m unittest Backend.tests.test_benchmark_m8

Source: [Mind2Web by Deng et al., NeurIPS 2023](https://huggingface.co/datasets/osunlp/Mind2Web),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Derived labels,
topic briefs, paraphrases and statistics are OMNI transformations.

## Method

The M7 code path uses rules-en-1, task-library-1 and persona-selection-1.
Its replay must reproduce the saved M7 counts, labels and controlled rankings.
The new versions use the same pool of 84 development examples for pattern
frequencies. General help tasks use pooled search, browse and lookup frequencies,
not help-specific observations. Existing versioned plans keep their wording.

The 16 validation tasks informed the changes. The 177 test_website objectives
are repeat measurements. The official test_task partition was new to the task
planner, although an earlier action grounding experiment used the same archive.
Checks cover source SHA-256, fit digest, unique annotation IDs and normalized
text overlap with previous partitions and within test_task. No tasks were
excluded. Paraphrases can still overlap. Website novelty is measured separately.

| Fully classified objectives | M7 | M8 |
|---|---:|---:|
| Known validation | 12/16 | 16/16 |
| Replayed test_website | 153/177 | 156/177 |
| Fresh test_task | 201/252 | 205/252 |
| Fresh subset on 35 previously unused sites | 101/125 | 102/125 |
| Fresh entertainment | 54/65 | 54/65 |
| Fresh shopping | 52/68 | 54/68 |
| Fresh travel | 95/119 | 97/119 |

Fully classified means no stage returned other. Four fresh objectives gained
coverage and none lost it. Clarification routes fell from 39 to 37 and review
flags increased from 81 to 86. A specific task can still require review.
All 1,512 fresh objective/profile pairs preserved the objective and repeated
exactly. No fresh objective generated alternatives. These are 252 independent
inputs, not 1,512 independent measurements of understanding.

For a separate semantic check, take the first 20 fresh IDs in SHA-256 order.
The author assigned acceptable main intents after reading the instructions
before inspecting comparative outputs. At least one returned intent must
match. This is a limited, non-independent rubric, not full constraint accuracy
or proof of task completion. Both versions scored 17/20. Both missed prefixes
181e41bd (navigation misread as form entry), 38093911 (rating), a29533ef
(report retrieval). The older development rubric rose from 10 to 16 of 16.
Avoid treating that improvement as a generalization estimate.

## Recommendations

The same 12 authored site fixtures and six profiles produced 65/72 feasible
first choices before and 66/72 after. Signals alone also scored 66/72.
Top-three feasibility was 72/72 for both. When every candidate has unknown
evidence, M8 warns the developer and favors discovery within the objective.
It cannot tell what is behind a menu. No inspection results enter persona prompts.

The JSON also compares nine manually broadened briefs without page signals.
Five use topics from the fresh sample. No specific task is automatically
rewritten into these broader goals. For groceries, First-Time User checks
a price, Power User compares, Low-Tech User checks included details, and
custom browse, filter and search profiles browse, narrow by price and check
a price respectively. Profile rules remain provisional. Neither the fixtures
nor Mind2Web supply human ratings of personalized recommendations.

The grammar handles common English forms, not every order or locale.
Calendar and place extraction are literal heuristics. Ambiguous constraints
and sensitive actions require independent review. Preserve these splits for
regression, and reserve fresh examples for future accuracy claims.
