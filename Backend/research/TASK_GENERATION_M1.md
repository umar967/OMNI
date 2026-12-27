# OMNI task generation • Milestone 1

Research and design at 9e41dce. Only the parser baseline below was run. No new runtime, learned model, provider request, data download or calibration.

## Decision

Build a small, versioned library of everyday goals, populated from authorized fixture facts and ranked by deterministic rules. Keep separate records for what a person wants to accomplish and what OMNI measures. An action trace is one route through an interface. Turning it into a script for the persona would give away the route and undermine discoverability testing.

Start with shopping and information lookup. Keep the existing Calculator grammar as a narrow control. For the first release accept structured objectives and supported English paraphrases. Ask the developer about material ambiguity. General natural-language understanding and globally optimal task selection are outside the evidence.

## Evidence and reuse

| Resource | What is available | Decision |
|---|---|---|
| [Mind2Web card](https://huggingface.co/datasets/osunlp/Mind2Web) and [paper](https://arxiv.org/abs/2306.06070) | Crowdsourced web tasks with annotation_id, website, domain, subdomain, confirmed_task, action_reprs and actions. CC BY 4.0. | Primary local source for intent vocabulary, combinations of constraints and examples of task structure. Attribute Deng et al., NeurIPS 2023, link source and [license](https://creativecommons.org/licenses/by/4.0/), record split, changes and provenance for derivatives. Do not ship raw DOM, copied personal details or site content. |
| [WebLINX card](https://huggingface.co/datasets/McGill-NLP/WebLINX) and [project](https://mcgill-nlp.github.io/weblinx/) | Conversational web demonstrations. Processed fields include demo, turn, utterances, action and action_history. Card specifies CC BY-NC-SA 4.0. | Research reference for how people refine an underspecified request. Keep material out of the distributable library pending rights review. Separate instructor goals from navigation advice. |
| [WebArena](https://github.com/web-arena-x/webarena) and [paper](https://arxiv.org/abs/2307.13854) | Controlled sites, natural-language tasks and programmatic evaluation. Apache-2.0 repository. | Borrow the design of task families and independent end conditions. Preserve benchmark questions for evaluation. OMNI cannot assume backend access to third-party sites. |
| [AndroidWorld](https://github.com/google-research/android_world) and [paper](https://arxiv.org/abs/2405.14573) | Parameterized native app tasks with setup and success checks. Apache-2.0 repository. | Reference for varying fixture values and resetting state. Reimplement only supported black-box checks. Emulator state access does not transfer to the USB runner. |
| [Android in the Wild](https://github.com/google-research/google-research/blob/master/android_in_the_wild/README.md) | Mobile demonstrations, instructions, screens and actions. Some single-step instructions were retrospectively assigned. | Defer. No redistribution decision made. Single-step annotations are poor substitutes for high-level user needs. |

Repository licenses above refer to code. Do not infer rights over bundled sites, images, recordings or third-party content. Only the locally supplied Mind2Web shard was analyzed. No reviewed resource establishes a reliable mapping from OMNI personas to preferred tasks, task frequency, confusion, or an optimal suite. Attention maps cannot supply user goals. See also [GOV.UK usability research guidance](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing) on clear, credible tasks without clues.

## Local baseline

The supplied train_2.json matched the SHA-256 pinned in research/grounding.py. This is a partial training release. Retained the existing website split. Read site IDs to partition the file, then analyzed only fit instructions. The 16 validation tasks and official tests were excluded from scoring. No data fitting.

| Current objectives.stages output after dropping initial website opening | Tasks |
|---|---:|
| All returned stages typed other | 49/84 (58.3%) |
| Mixed known and other | 2/84 (2.4%) |
| No other stage | 33/84 (39.3%) |

Five instructions yielded multiple stages. Across 89 stages there were 53 other, 29 search, 4 detail and 3 video. These are rule matches. A search match can still be incorrect. Unmatched goals can still be attempted. This sample does not measure task quality, persona realism or completion.

Reproduce from the repository root with the local shard and project interpreter.

```python
from collections import Counter
from hashlib import sha256
from pathlib import Path
from Backend.research.grounding import TRAIN, digest
from Backend.research.mind2web_stream import events
from Backend.objectives import stages

path = next(Path('Backend/research/data/raw/mind2web').rglob('train_2.json'))
assert digest(path) == TRAIN
with path.open('rb') as f:
    rows = [m for m, a, _ in events(f) if a is None]
held = set(sorted({r['website'] for r in rows},
                  key=lambda site: sha256(site.encode()).digest())[::5])
plans = [[k for k, _, _ in stages(r['confirmed_task']) if k != 'open']
         for r in rows if r['website'] not in held]
print(len(plans), sum(len(p) > 1 for p in plans))
print(Counter(k for p in plans for k in p))
print(Counter('other only' if set(p) == {'other'} else
              'mixed' if 'other' in p else 'recognized' for p in plans))
```

## Local generation procedure

1. Distinguish **specific goal** from **broad brief**. Preserve every explicit quantity, entity, exclusion, time, comparison and stop condition. If the brief is specific, keep one goal across personas. Do not append unrelated tasks. Show the original text and unparsed spans to the developer. Resolve ambiguities such as total quantity versus additional units before execution.
2. For a broad brief, map phrases to allowed families using normalization, a local synonym dictionary and composable patterns for product, quantity, price, size, negation and comparison. Use developer choices when confidence is insufficient. Never quietly drop an unknown condition.
3. Match families against a developer-supplied capability manifest or read-only observations from the authorized staging fixture. Track present, absent and unknown separately. A missing control on the first page does not prove absence. Do not leak inspected routes, control labels, solutions or future states to the persona. Keep an explicitly requested goal even if a feature is missing and report the limitation.
4. Bind slots to synthetic catalog facts or approved fixture values. A comparison needs at least two eligible items, comparable prices, a defined scope and a tie rule. A cart change needs an initial cart observation. Missing prerequisites mean clarification, conditional review or an unavailable scenario. No automatic account, payment or destructive task creation.
5. Filter unsupported devices and input methods. Use explicit domain familiarity, website familiarity, declared goals and relevant constraints to order optional scenarios. First visit can favor discovery, a returning visitor with seeded history can favor repeat purchase. Technical skill alone does not establish shopping intent. Never infer preferences from age, gender or disability. Keep accommodations separate from intent.
6. Select mandatory goals first. For optional scenarios, repeatedly choose the one covering the most uncovered developer objectives, then prefer stated persona context, observable outcomes, lower estimated effort and stable template ID in that order. Stop at full coverage or the developer's scenario budget. Record exclusions and gaps. This greedy rule is provisional. Compare to exhaustive enumeration on small candidate pools before claiming optimality.
7. Render plain-language goals with authored sentence patterns. Preserve a versioned snapshot of template IDs, inputs, fixture revision, selection reasons and case bindings. Stable content and order matter across providers. Random plan record IDs can differ. Start independent scenarios from separate reset fixtures unless a sequence explicitly requires shared state.

## Example plan

Developer brief — assess choosing a suitable product and managing a cart. Fixture — two or more comparable beard oils, an empty basket and no checkout.

| Context | Persona receives | OMNI keeps private |
|---|---|---|
| New visitor | You want a beard oil for daily use. Put one suitable option in your basket. | Suitability requires an explicit catalog attribute. Compare initial and final count, inspect confirmation cues and preserve retries. |
| Budget constraint explicitly supplied | You need two bottles of the least expensive eligible beard oil. Leave them in your basket. | Check scope, price basis, ties, product identity and quantity. If catalog coverage is unknown, leave the minimum unverified. |
| Returning shopper with seeded prior order | You want another bottle of the beard oil you ordered last time. Leave it in your basket. | Compare against the seeded product. Do not tell the persona which navigation path reveals it. |
| Same specific goal across personas | Put three beard oils in your basket. | Preserve quantity and product scope. Do not insist on three distinct products or force search, detail navigation or a particular control. |

Use the same goal, fixture and start state for controlled persona comparisons. Different optional scenarios are suitable for breadth testing, not for claiming one persona is faster or more successful.

## Boundary changes required before use

- Backend/planning.py currently creates checks from objectives.stages and adds two UX criteria. It does not generate a suite of independent everyday tasks.
- Backend/app/live.py passes review_criteria into decisions and review. Backend/interaction_budget.py adds internal objectives. Backend/persona_engine/resolver.py also exposes criteria through agent_persona. Backend/mobile/dashboard.py passes expected criteria into feedback. Screenshot analysis in Backend/app/server.py includes the checklist. Define separate payloads for ordinary-user experience and expert analysis.
- The persona may receive only task-relevant ordinary-language traits, its current goal, permitted observations and sanitized history. Exclude internal criteria, selectors, oracle values, hidden products, severity labels and technical findings. Offer technical analysis separately after feedback. Preserve existing dispatch guards and independent verification.
- Version the scenario contract with family, required slots, preconditions, persona eligibility, task text, source, safety boundary, private success conditions, evidence needs and unsupported-state handling. A human-only review must never silently become an automatic pass.

## Evaluation proposal

Freeze a developer-annotated fixture suite before tuning rules. Keep website groups, near-duplicate instructions and template families separate across development and test. Use both unseen websites and unseen families. Keep a separate fresh evaluation set for final claims because the Mind2Web pilot previously reported results on official tests. No benchmark answer should enter the persona prompt.

Compare current rules, a fixed domain checklist, goal templates alone, and templates with persona-aware ordering. Measure exact constraint retention, intent and slot accuracy, feasible scenarios per generated plan, relevant goal coverage, redundancy, unsupported automatic checks, ambiguity handling and agreement with exhaustive selection. Include impossible tasks, negative instructions, absent inventory, unsupported personas and legitimate alternate routes.

Proposed hard gates on the frozen regression suite are zero leaked private criteria, zero unauthorized goals, zero changed explicit constraints, identical semantic plans across repeated provider-free runs and no unsupported automatic success. Run paired prompt tests with private sentinel values. Collect independent blinded ratings for everyday plausibility, neutrality and usefulness before claiming realism. Until then report structural coverage only.

Next deliverable — implement the contract, prompt isolation tests and a small authored shopping and lookup library. No additional data acquisition is required to start.
