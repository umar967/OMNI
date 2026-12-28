# Milestone 11 • Cross-website verification

The paired Chrome benchmark compares the e7cb9d9 verifier with the working tree using the same 21 development fixtures. Two use the local OMNI TestLab React catalog. The rest use authored storefront layouts and state transitions. Expected labels score the final verdict only. A negative means completion must be withheld, including cases with insufficient evidence.

| Run | Verified positives | False completions |
| --- | ---: | ---: |
| Original | 3/9 | 2/12 |
| Updated | 9/9 | 0/12 |
| Additional cases after freezing changes | 4/5 | 0/5 |

See [case verdicts](benchmark_m11.json). Shipping cost and a busy page previously passed. Both now withhold completion. TestLab chair and discounted lamp passed. The extra Blue Vinyl detail page displayed GBP 18 inside a data-price div without a price label. The verifier withheld completion. Keep this miss visible when evaluating future changes. These additional cases were authored for this project and are not a blind external test.

## Reproduction

Use the backend environment with Playwright and Chrome, and a built sibling OMNI-TestLab/dist. Run from the OMNI root. The lab hash in the JSON covers index.html only. Keep all built assets identical across runs.

    python -m Backend.research.benchmark_m11
    python -m Backend.research.benchmark_m11 --additional
    python -m Backend.research.m11_results BASELINE UPDATED ADDITIONAL

Use directory names under Backend/research/generated/m11 as arguments. For BASELINE run the same harness with e7cb9d9 application code in a separate checkout and copy the generated run directory into the comparison tree. The comparison creates index.html and comparison.json in UPDATED. Inspect positive misses even when the harness exits successfully.

The harness intercepts browser requests locally and scripts clicks through perception, target validation and journaling. TestLab starts on the unfiltered catalog with the target scrolled into view. Search input redaction can hide matching product text, so these cases do not evaluate search. This measures evidence recognition given a scripted interaction, not autonomous navigation, mobile support or persona realism. No model receives the answer labels. The separate nine-case dashboard regression uses simulated replies and matched benchmark_m10.json exactly.
