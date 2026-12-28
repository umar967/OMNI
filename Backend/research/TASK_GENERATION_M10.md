# Milestone 10 — Automatic browser verification

The server reconstructs a selected live library task from its brief and ID,
validates its exact wording and generates a versioned rule for the review
plan. Explicit endpoints take priority. Unsupported templates get a manual
review contract. Custom instructions without a library selection retain the
existing verification path. Historical plans keep their original version.

The local rule builder uses no provider, network or website visit. The
dashboard live runner samples the rendered main region around an existing
click and journals these observations outside the persona projection. The
verification result drives the objective ledger and normal early stopping.
Report reload rechecks the journal. The benchmark checks the scripted
decision and feedback prompts for contract fields, rule text and internal
developer markers. No contract is passed as part of the persona task.

## Supported conditions

- Product or flight price requires a selected card, matching navigation,
  matching heading and a single matching price on the destination.
- Product details require explicit included-item language on the matching page.
- Comparison requires two distinct displayed offers, matching currency and
  the lower price on the selected option. Flights also require route and day
  context. This is a selection check, not proof of mental comparison.
- Filtering requires an upper limit, a newly applied indicator and exactly
  the expected subset of previously visible items.
- Topic browsing requires a matching help link, heading and timing guidance.
- A generated cart goal requires a visible empty cart before an acknowledged
  add, then a single matching item with quantity one on the same page.
- Topic-based video goals require matching title and uninterrupted playback
  progress in one visible native player. Ads or previews cannot reliably be
  distinguished from the requested video by these signals alone.

These are narrow English and DOM conventions. Ambiguous or missing evidence
leaves completion unverified. Text matching cannot establish human understanding,
server persistence, exhaustive results or arbitrary semantic equivalence.
The generated verifier is integrated into dashboard library plans. CLI and
unstructured instructions continue using their existing contracts.

## Paired local rerun

Run from the repository root with Chrome and the project environment.

    python -m Backend.research.benchmark_m9
    python -m Backend.research.m9_gallery <printed-folder-basename>

Use the same nine synthetic journeys, isolated file workspace, scripted
Gemini transport and mock engineer identity described in TASK_GENERATION_M9.md.
The harness compares inputs, clicks, screenshots, feedback and site signals
against [M9](benchmark_m9.json). The [M10 results](benchmark_m10.json) record
the new run. No live provider, production application or user data was used.

| Measure | M9 | M10 |
|---|---:|---:|
| Whole-task verified | 1 | 6 |
| Unverified | 7 | 2 |
| Confirmed failure | 1 | 1 |
| Clicks / action screenshots | 11 / 22 | 11 / 22 |
| Scripted transport calls including reviews | 28 | 23 |
| Reviews rendered | 9 | 9 |

New verified outcomes were backpack price, cheaper flight, accessories,
price range and refund guidance. Both redirect-to-cart scenarios still
lack an initial cart observation. The generated shopping-cart case used
the developer endpoint from M9. The matching final endpoint alone cannot
prove an addition. The wrong-item case still failed, and the inline cart
remained verified. Separate Chrome regressions exercise generated inline
cart and video checks without configured selectors.

These fixtures were used during development. The comparison measures
regression coverage on known interfaces, not accuracy on unseen websites.
