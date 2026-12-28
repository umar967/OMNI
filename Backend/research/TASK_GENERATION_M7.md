# Milestone 7 — Offline task selection benchmark

Run from the repository root with the project Python environment, bsdtar available
as tar and the existing local Mind2Web files under Backend/research/data/raw/mind2web.

    python -m Backend.research.benchmark_m7
    python -m unittest Backend.tests.test_benchmark_m7

The first command prints [the aggregate results](benchmark_m7.json). The second
uses compact fixtures and saved counts without the raw dataset. The benchmark
rejects Python socket operations, reads the archive via the existing local tar
reader and never opens sites, calls providers, fits weights or dispatches actions.

## Real instructions

Source: [Mind2Web, Deng et al., NeurIPS 2023](https://huggingface.co/datasets/osunlp/Mind2Web),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Derived intent labels,
paraphrases and statistics are OMNI benchmark material. Raw instructions and
browser records remain local. The script checks SHA-256 for both source files,
the M4 fit sample digest, task IDs and disjoint website sets. No normalized
instruction overlapped an earlier partition. Unseen means held out of task
library construction. The earlier grounding study separately used these splits.
Only confirmed_task enters the planner. Website and domain are for evaluation.

| Official test_website | Tasks | All stages classified | Specific | Clarify | Review flag |
|---|---:|---:|---:|---:|---:|
| Shopping | 63 | 50 | 51 | 12 | 19 |
| Entertainment | 54 | 48 | 49 | 5 | 11 |
| Travel | 60 | 55 | 56 | 4 | 15 |
| Total, 10 sites | 177 | 153 | 156 | 21 | 45 |

Classified means no stage was tagged other. Review is a separate interpreter
flag and can overlap either route. No official semantic accuracy labels were
used. On the 16 train_2 validation objectives from 7 additional websites, 12
were fully classified, 12 routed as specific, 4 as clarify and 6 flagged for
review. Across both splits all 1,158 objective/profile pairs preserved the exact
objective and reproduced identical output. No alternative goals were generated.
The selector returns early on empty candidate lists. Thus six profiles do not
provide six independent measurements of understanding.

The validation rubric was authored for this experiment before scoring.
10/16 had at least one predicted intent in the accepted set. This forgiving
check does not assess all clauses, quantities or constraints. There was no
independent human adjudication. Misses by annotation prefix:

| Prefix | Paraphrased objective | Returned |
|---|---|---|
| 112459f9 | Check in with a confirmation number | browse |
| 36ab5d78 | Locate nearby movie showtimes today | browse |
| 401c4e6f | Rent a car for specified dates | other |
| b7cee0c0 | Retrieve a reservation | other |
| ccf98191 | Add a shirt below a price limit to the cart | other |
| ee22220c | Obtain two free festival tickets | other |

## Ranking experiment

Twelve authored site fixtures supply signals and separately specified feasible
goals. No actual website was inspected. Compare raw library order, page signals
alone and the complete M6 ranking. Each of the first two baselines repeats the
same choice across profiles. The denominator is 72 paired trials on 12 cases.

| First choice feasible | Trials |
|---|---:|
| Library | 18/72 |
| Signals | 66/72 |
| Signals and persona | 65/72 |

The persona policy changed 11 first choices. At least one of the first three
choices was feasible in 72/72. All rankings repeated exactly. The nine cases
with explicit signals passed for every profile. On the three ambiguous cases
the personalized first choice passed 11/18. For example the browser profile
helped on a hidden product catalog but selected an unavailable weekend-browse
task on a hidden fare form. No claim of better human fit follows from this.

Additional exploratory results use **manually broadened** topics from validation,
without site signals. These drop constraints intentionally for illustration
and are never used as replacements for the real objectives.

| Profile | Used Tesla cars, Lexus cars or T-shirts | Durban travel |
|---|---|---|
| First-Time User | Check a price | Check a fare |
| Power User | Compare prices | Compare fares |
| Low-Tech User | Check a price | Check a fare |
| Custom browse-first | Browse | Browse weekend options |
| Custom prefer filters | Narrow by price | Check a fare |
| Custom search-first, avoid filters | Check a price | Check a fare |

Keep this version as a regression benchmark. Future changes informed by these
misses need a fresh blind evaluation for generalization claims. Prioritize
specific intent recognition and developer confirmation when page evidence is
absent. Preserve explicit constraints and the existing persona information boundary.
