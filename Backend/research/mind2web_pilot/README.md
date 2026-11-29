# Mind2Web offline grounding pilot

This experiment asks which of the supplied elements a demonstrator targeted, given
the task, current pre-action snapshot, demonstrated operation and previous operation.
The separate next-operation baseline receives only the previous operation. Neither
score is evidence of independent task completion, expertise, hesitation or abandonment.

## Provenance and reproduction

Original Mind2Web by Xiang Deng et al., NeurIPS 2023. The authors publish the data
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This directory
contains derived categorical weights and aggregate statistics. Keep unpacked
official test examples offline. The upstream dataset card supplies no dataset
DOI; the paper DOI is [10.48550/arXiv.2306.06070](https://doi.org/10.48550/arXiv.2306.06070).
[Dataset documentation](https://github.com/OSU-NLP-Group/Mind2Web) and
[official file inventory](https://huggingface.co/datasets/osunlp/Mind2Web/tree/main).

The run compared both local SHA-256 values with the publisher's large-file pointers.
The training file's history records the raw_html correction at revision 6314166.
The archive supplied locally is under train/; member paths determine the official
roles. All 15 encrypted members are consumed through EOF using libarchive bsdtar.
No plaintext member is extracted. Compressed test.zip is 567,745,122 bytes;
the JSON streams total 6,107,912,752 bytes. Local train_2.json is 533,477,466 bytes.
evaluation.json records both hashes and member sizes/CRC32. The existing manifest
loader retains its 32 MiB shard limit; the official-array adapter decodes bounded
individual JSON values and emits actions independently of total file or task size.

Run from the repository root using Python 3.11+, the project dependencies and
bsdtar on PATH as tar (Windows includes this executable):

    python -m Backend.research.grounding Backend/research/data/raw/mind2web/train/train_2.json Backend/research/data/raw/mind2web/train/test.zip Backend/research/generated/mind2web_pilot
    python -m unittest Backend.tests.test_grounding

## What the model can see

Task headers carry annotation_id, website, domain, subdomain, confirmed_task and
action_reprs. Action records carry action_uid, operation, raw_html, cleaned_html,
pos_candidates and neg_candidates. Candidate records include snapshot-local backend
IDs, tag and a serialized attributes dictionary; positives may have original/top-level
target flags. The adapter retains candidate sets and matches DOM nodes by backend ID.
Evaluation accepts any listed positive once. Empty positive lists are unresolvable
in the supplied candidate set. All actions, including those cases, count in the main
metrics. Separate counts cover missing DOM context and clean/raw snapshot availability.

Features use the tag, explicit role/type, text from aria_label/aria-label, alt, title
and placeholder, cleaned DOM text, parent tag, parent text, current operation and
previous demonstrated operation. Bounded token-overlap counts run from 0 to 3.
Absent tags/roles/types use a sentinel. DOM-match and label-presence indicators
distinguish missing evidence from an observed zero overlap. DOM text is a proxy;
visual visibility is unknown. The extractor uses neither geometry nor current
action representations, values, annotation flags, candidate order, IDs, domains
or website names as ranking signals. Accessible-name computation is partial.
If cleaned markup cannot be parsed as XML, only attribute features are available.

## Experimental design

Sort training websites by SHA-256 of their names and reserve every fifth entry
(starting with the first) for validation. Fitting and validation use disjoint
websites. No tuning was performed. Each resolvable fit step with negatives
contributes one unit of positive mass and one unit of negative mass, divided
equally within each class. Per-feature add-one-smoothed likelihood ratios are
combined by adding log weights. Correlated features can double-count evidence.
These are relative ranking scores, not calibrated probabilities.

Uniform ties all candidates. Role uses operation-compatible tags or roles.
Text uses the larger task overlap with label or DOM text. DOM uses a fixed
lexicographic order of role compatibility, label presence, DOM presence and
parent-text overlap. Random tie order is integrated analytically for every
method; scoring never rewards an annotation's position in the candidate list.

Top-1 and top-5 are probabilities of at least one accepted target within the
cutoff, averaged over all steps. Resolvable-only top-1 is separately reported.
Sequence is the expected fraction of demonstrations with every target ranked
first, with independent tie-breaking and teacher-forced history. Sequences do
not run a browser. The operation comparator predicts the most common training
operation following the previous demonstrated operation (or START). Divide
correct_operation by actions to obtain accuracy. Official task/website/domain
tests are separate. Each task ID is checked for overlap before scoring. Nested
per_domain results preserve the same denominators.

The artifact registers locally through CalibrationRegistry. It remains provisional
and inactive. Its existing schema path describes action preferences; the actual
supported measurement is target relevance conditional on an operation. Ranker.load
verifies the model digest for offline reuse. No evidence supports persona-specific
parameter changes. No live runner or provider receives this model.

For full training coverage, add train_0.json, train_1.json and train_3.json through
train_10.json (inclusive). The single supplied shard does not identify the contents
of individual missing shards. A minimum subset for a specific website cannot be
established without their membership inventories. The published train directory
lists all eleven filenames. Preserve the current official-test results as already
seen. [Training inventory](https://huggingface.co/datasets/osunlp/Mind2Web/tree/main/data/train)

## Executed results

The supplied files contain 1,441 distinct tasks, 10,018 actions, 133 websites and five broad domains. All snapshots have raw and cleaned HTML. There are 534 steps with no supplied positive. All supplied positive IDs joined to cleaned DOM nodes.

| Partition | Tasks | Actions | Websites | Domains | No positive |
|---|---:|---:|---:|---:|---:|
| fit | 84 | 539 | 27 | 3 | 25 |
| validation | 16 | 101 | 7 | 3 | 10 |
| test_task | 252 | 2094 | 69 | 3 | 119 |
| test_website | 177 | 1373 | 10 | 3 | 59 |
| test_domain | 912 | 5911 | 54 | 2 | 321 |

Expected top-1 / top-5 hit rate, percent of all actions. Ties use exact expectations.

| Partition | Uniform | Role | Text | DOM | Fitted |
|---|---:|---:|---:|---:|---:|
| validation | 0.291 / 1.449 | 9.197 / 23.622 | 0.829 / 5.218 | 10.205 / 23.454 | 16.304 / 38.201 |
| test_task | 0.368 / 1.531 | 5.128 / 14.704 | 1.214 / 4.532 | 5.794 / 14.999 | 9.065 / 24.963 |
| test_website | 0.284 / 1.418 | 6.356 / 17.069 | 1.106 / 5.493 | 6.726 / 17.758 | 9.506 / 25.206 |
| test_domain | 0.372 / 1.726 | 6.736 / 16.539 | 1.533 / 6.087 | 7.146 / 16.834 | 10.409 / 26.892 |

| Partition | Broad domain | Actions | Fitted top-1 | Fitted top-5 |
|---|---|---:|---:|---:|
| validation | Entertainment | 44 | 17.12% | 36.36% |
| validation | Shopping | 27 | 18.52% | 41.05% |
| validation | Travel | 30 | 13.11% | 38.33% |
| test_task | Entertainment | 345 | 11.85% | 24.37% |
| test_task | Shopping | 593 | 7.44% | 23.68% |
| test_task | Travel | 1156 | 9.07% | 25.80% |
| test_website | Entertainment | 323 | 7.59% | 26.20% |
| test_website | Shopping | 500 | 13.09% | 29.85% |
| test_website | Travel | 550 | 7.38% | 20.40% |
| test_domain | Info | 2850 | 12.11% | 25.89% |
| test_domain | Service | 3061 | 8.82% | 27.82% |

| Partition | Operation accuracy | Expected all-target sequence rate |
|---|---:|---:|
| validation | 77.23% | 0% |
| test_task | 85.39% | 0% |
| test_website | 82.01% | 0% |
| test_domain | 84.28% | 0.17132675% |

The learned previous-operation predictor always selects CLICK for observed contexts. Its accuracy equals the majority-action baseline on each scored split. Only 27 of 69 official test_task websites occurred in the actual fit set, so that split mixes new tasks and unseen websites in this run. All official test_website sites and test_domain domains are disjoint from the fit set. The small absolute retrieval rates and near-zero full-sequence scores limit this model to offline benchmarking.
