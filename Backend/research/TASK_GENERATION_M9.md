# Milestone 9 — Local end-to-end dashboard journeys

Run in a separate process from the repository root with the existing OMNI
environment and Chrome. The benchmark starts local servers and opens Chrome
windows. It prints a unique output directory under research/generated/m9.
Use that directory's basename in the second command.

    python -m Backend.research.benchmark_m9
    python -m Backend.research.m9_gallery <folder-name>

Open index.html in that folder. Keep this directory local. The portable
[summary](benchmark_m9.json) records the actual final run. The gallery and
per-case reports, screenshots and journals are excluded from Git.

## Scope

Three synthetic website flows share one temporary loopback origin. No public
site, real key, account or customer data is required. The runner substitutes
an engineer identity, a temporary file workspace and scripted Gemini transport.
It does not test login, PostgreSQL, live provider quality or human behavior.

The browser uses Settings, the Testing Deck, plan approval, Start Evaluation
and the report viewer. Six briefs use the actual inspection and ranking
endpoints and take the first suggestion. Three exact cart tasks are controls.
The script picks matching labels from permitted observations only. It has
predefined actions and comments, so successful navigation says nothing about
autonomous discovery. A review uses an exact excerpt from the offered catalog.
The fixture checks that the developer-only marker stays out of prompts.

## Recorded results

All nine runs rendered the saved verdict and a simulated comment. Eleven
acknowledged clicks produced 22 before/after PNGs. The five browsing,
comparison, filtering and help scenarios reached their expected fixture
states but had no complete independent verification contract. Two more
cart runs saw the requested final state without proof of every objective.
The inline cart proved a change from empty to one selected item. The wrong
cart showed Ridge Pack instead of Summit Pack and failed verification.

The dashboard retained library provenance when a verification condition
was added to the chosen cart task. Review feedback was classified as a UX
hypothesis. No technical findings were requested. All runs used
provisional_pilot_v1 with no active dataset artifacts.

The benchmark fails on unexpected first choices, missing controls, incorrect
dispatch counts, missing screenshot pairs, unanchored feedback, missing report
text or mismatched outcomes. These are workflow checks. The first choices,
test actions and expected outcomes are authored fixtures.
