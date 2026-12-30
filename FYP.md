# OMNI | Final Year Project

**Milestone 15A • December 30, 2026 • Private deployment, pilot pending**

## Research question

Can software engineers use a simulated persona to discover reproducible usability problems on an authorized staging site? The primary measure is whether an engineer can reproduce the reported problem and finds it useful. A model saying it completed a task is insufficient evidence.

## What to demonstrate

1. Give a first-time user and a power user the same goal on a synthetic storefront. For example, add two units of a specified product to the cart.
2. Show how the [task engine](Backend/TASK_ENGINE.md) interprets the objective. Keep internal verification conditions out of the persona prompt.
3. Show the [persona profile](Backend/persona_engine/README.md), permitted observations and the action selected through Gemini BYOK. Compare what each persona actually did.
4. Inspect the [action journal](Backend/ACTION_EXECUTION.md) and before/after evidence. A dispatched click alone cannot establish the cart contents.
5. Compare a correct cart with a wrong-quantity cart. Explain the [independent verdict](Backend/TASK_OUTCOMES.md), then distinguish [simulated feedback](Backend/FINDING_VALIDATION.md) from observed events. Ask the engineer to accept, reject or correct the finding.

Use a local fixture until the hosted browser has an authorized target. Record the objective, fixture revision, persona, policy, model, run ID and outcome for each comparison. Keep private evidence outside Git.

## Evidence to date

| Chrome verification study | Correctly verified positive cases | False completions on negative cases |
| --- | ---: | ---: |
| Original verifier | 3/9 | 2/12 |
| Revised verifier, same fixtures | 9/9 | 0/12 |
| Additional cases after changes were frozen | 4/5 | 0/5 |

[Milestone 11 methods and results](Backend/research/TASK_GENERATION_M11.md) · [Case records](Backend/research/benchmark_m11.json)

The additional miss involved a price without a visible price label. These authored fixtures measure verdict correctness under controlled conditions. They cannot establish independent task discovery, human realism or commercial demand. The attention and action-grounding pilots remain provisional and inactive.

## Pilot protocol

Invite up to 30 engineers. Record invitations, participation and repeat use separately. For each participant, obtain permission and use synthetic data. Alternate persona order across paired tasks. Have the engineer assess the outcome against the expected endpoint and review the feedback before revealing the persona label where practical.

| Measure | Calculation | Current result |
| --- | --- | --- |
| Reproducible findings | Unique findings reproduced / unique findings reviewed | Pending |
| Useful feedback | Unique findings accepted / unique findings assessed, excluding duplicates | Pending |
| False completion | Incorrect completion claims / independently negative cases | Pending |
| Coverage | Independently judged outcomes / all attempted runs | Pending |

Report raw counts, missing evidence and unreviewed cases. Separate blocked, interrupted and unverified runs. Do not generalize a convenience sample to all developers.

## Milestone log

| Milestone | Change and evidence | Next experiment |
| --- | --- | --- |
| 11 | Paired browser verification study above | Retain the missed price case |
| 14 | [Controlled local pilot](PILOT_READINESS.md) | Compare hosted and local execution |
| 15A | AWS health and signed-out access checks passed. No hosted persona study yet | Run a supervised paired task after isolation checks |

At every milestone append a dated row with the research question, evidence link, denominator, limitation and next experiment. Record no new experiment explicitly when appropriate. Update [DevOps](DEVOPS.md) and [Technology Venture](TECHNOLOGY_VENTURE.md) in the same change.
