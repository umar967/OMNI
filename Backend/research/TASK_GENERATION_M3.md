# Milestone 3 · Local objective interpretation

The rules-en-1 interpreter uses Python's standard library. It needs no account, model, API, dataset access at runtime, or network connection. The existing Gemini-based browser decision and feedback paths are separate. Run the offline regression tests with the project's Python interpreter from the repository root.

```powershell
.\.venv\Scripts\python -m unittest Backend.tests.test_objective_interpreter
.\.venv\Scripts\python -m Backend.research.compare_interpreters
```

The second command uses the local train_2.json shard only. It prints aggregate JSON to compare against [the saved results](interpreter_m3.json). The test for offline operation runs a separate Python process with site packages disabled and socket operations rejected.

## Paired development comparison

The source is [Mind2Web, Deng et al., NeurIPS 2023](https://huggingface.co/datasets/osunlp/Mind2Web), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This experiment derives aggregate statistics from confirmed_task instructions. No original screenshots, participant content or raw task records are distributed here.

The file digest must match the pinned Milestone 4D checksum. Reuse the [Milestone 1](TASK_GENERATION_M1.md) website split by sorting unique websites on the SHA-256 of the site string and holding out every fifth entry starting at zero. Use site metadata for splitting and score only the 84 fit tasks on 27 websites. Leave the 16 validation tasks and the official test archive out of scoring. Both parsers receive the same ordered list. The saved paired sample digest covers sorted annotation ID and instruction pairs. The comparison fails if the baseline counts or expected sample size drift.

| Measurement | Milestone 1 | Milestone 3 |
|---|---:|---:|
| Every returned stage has a known category | 33 (39.3%) | 78 (92.9%) |
| Mixed known and unknown | 2 (2.4%) | 0 |
| Only unknown stages | 49 (58.3%) | 6 (7.1%) |
| More than one returned stage | 5 | 13 |

Exclude automatic initial navigation. Of the 49 previously unknown tasks, 43 became fully categorized. Both mixed tasks became categorized. All 33 previously categorized tasks remained categorized. The new interpreter flagged 28 instructions for review and emitted one or more constraint fields on 19. Repeated runs produced identical interpretations.

**Interpretation limits.** This is development coverage on examples used to refine the rules. In particular, inspection of mixed cases motivated separate list-saving and form-entry rules. A broad browse or search label can cover an incomplete interpretation. Splitting an instruction differently also changes the denominator for stage counts. No independent intent or slot labels were available for this comparison. It cannot measure semantic accuracy, persona validity, execution success or generalization. Do not use the figures as a held-out score.

## Contract and behavior

The plan and validation API expose task_readiness.interpretation. Review Plan displays ordered goals, recognized constraints and reasons for review. The original text is preserved. Each goal includes the source clause, intent, subject, constraints, a one-based reference to the preceding goal when present, and a review reason. Sequence is a conservative ordering assumption, not a proven dependency. Domain hints may overlap. Relative dates remain literal. A price records the original expression, comparison operator, decimal amount as a string and supplied unit. Unqualified bounds remain generic numeric limits. No exchange rates, actual inventory, calendar dates or missing product identities are inferred.

Examples to try in Testing Deck:

- Filter running shoes by size 42 and sort by lowest price.
- Find the return policy and check whether opened items qualify.
- Compare flights from Lahore to Karachi next Friday and find the cheapest nonstop option.
- Find the cheapest black headphones under Rs. 5,000 with Bluetooth 5.3 and add two to my cart.

The last example retains quantity two and flags the missing product reference. It does not declare a cart match. Unknown instructions, sensitive requests and ambiguous conditions can trigger review. Review flags are advisory. Existing execution safeguards remain authoritative. The interpreter never dispatches an action. New unsupported goal types use developer review and cannot independently produce a passing verdict. Archived reports without the interpretation snapshot use the earlier stage decomposition when read from storage.

Current limitations include English phrasing, partial vocabulary, quoted text and punctuation edge cases, implicit references, complex negation scope and missing constraints. For the next measurement, freeze rules and independently annotate intent, constraints, exclusions and dependencies on unseen sites before scoring. Report exact task-level correctness separately from category coverage.
