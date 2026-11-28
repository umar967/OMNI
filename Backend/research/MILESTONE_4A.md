# Milestone 4A — offline dataset preparation

## Access verdict

**Partial inspection only.** Dataset payload files inspected this milestone: zero.
The official Zenodo release is v1, dated 2023-06-06. Its one ZIP is 12,912,746,325
bytes (12.03 GiB). The authors report correcting a calibration error and regenerating
Table 2. Their correction links to the same release and does not specify affected
participants, files or a new checksum. Resolve that correspondence before fitting.
Attribute the creators, cite Jiang et al. (CHI 2023), link CC BY 4.0 and identify
transformations in derivative outputs. [Release](https://zenodo.org/records/8010312)
and [author correction](https://yuejiang-nj.github.io/Publications/2023CHI_UEyes/project_page/main.html).

The authors describe original images, participant/block Gazepoint CSV logs,
per-image metadata (image, category including webpage, block, official train/test),
and derived fixation maps, heatmaps and scanpaths. Source screenshots have to be
measured individually. The experiment used a 1920 by 1200 display, a 60 Hz tracker
and seven-second free viewing. Participant identity is encoded in the log filename.
Exact CSV headers, event uniqueness, dimensions, split membership and presentation
rectangles still require inspection. [Inventory](https://github.com/YueJiang-nj/UEyes-CHI2023)
and [paper](https://yuejiang-nj.github.io/Publications/2023CHI_UEyes/project_page/paper.pdf).

No individually downloadable matched sample was identified in these official
resources. The previous one-byte range preflight and unsuccessful ZIP preview are
documented in [the access ledger](ueyes_b2a_access.json) and
[the earlier audit](../UEYES_STAGE_B2A.md). No new archive requests were made.
Smallest useful delivery: one original webpage image, matching metadata row,
participant/block CSV excerpt, release/checksum provenance and presentation
geometry. Its byte size is unknown. Smallest listed download: the whole ZIP,
plus separate space for selected extracted members. Expanded size remains unknown.

## Running preprocessing

Use the repository Python environment from the root:

    python -m Backend.research.preparation MANIFEST.json fit synthetic

The command writes JSON to stdout. Supply validation or test for other roles.
Use a separate manifest and explicit human argument for reviewed human data.
The ten offline tests include executable minimal manifests and exact fixture
rows. Generate the machine-readable contract with Manifest.model_json_schema().

Place reviewed, role-partitioned UTF-8 CSV or JSON shards beneath the manifest
directory. The manifest records the release identifier, source URL, license,
origin, data kind, relative paths, SHA-256, source membership and reviewed
group IDs. Keep the original release inventory, image hashes, grouping decisions
and any raw-to-shard extraction script alongside it. Human UEyes intake requires the reviewed metadata digest, per-image digests and original category labels. Shard bytes are hashed directly; auxiliary image and metadata digests are declarations from the upstream review. The preparation result
identifies the exact manifest by its canonical SHA-256. The registry can validate
its provisional declaration via CalibrationRegistry.register. This is bookkeeping;
the operator must audit the claimed origin, release, mappings and memberships.

UEyes input requires explicit columns for stimulus, valid flag (0 or 1), and
normalized display X/Y, plus participant and block per shard. For fixation events,
also supply a unique event ID per stimulus and optionally a duration column in
seconds. A raw 60 Hz log with cumulative fixation durations needs upstream
event reconstruction before event intake. Streaming gaze samples remain separate.
Missing durations may be represented by omitting the mapping; missing values in a
mapped duration column exclude that row. Each valid event contributes one count.
Repeated retained event IDs abort event intake. Malformed headers or unidentified
stimuli abort the batch; numeric, validity and geometry exclusions are counted.

For each stimulus, record decoded image dimensions, display dimensions, displayed
rectangle and supporting evidence. For each axis, multiply the normalized tracker
coordinate by display size, subtract the displayed origin and divide by the displayed
size. Multiply by original image size to obtain image pixels. Left/top included,
right/bottom excluded; points outside screen or stimulus are counted separately.
This supports explicit offsets and independent X/Y scale for fully displayed images.
Rotation, cropping, unit conversion, onset alignment and display geometry inference
require upstream review. Arithmetic has been tested with synthetic observations only.

Mind2Web input is the original task-array JSON projection. It retains task and
step identity, CLICK/TYPE/SELECT and the set of annotated positive candidate IDs,
including empty sets. Empty targets remain countable for grounding coverage.
Keep the authors' train/test_task/test_website/test_domain labels, original file
revision and attribution. The dataset is CC BY 4.0; the authors ask users to keep
unpacked test files offline. [Dataset documentation](https://github.com/OSU-NLP-Group/Mind2Web).
Additional datasets need a versioned adapter, input projection and sample-unit
tests; they can reuse membership, checksumming and the artifact contract.

## Evaluation and limits

Use element_features(control, observation['viewport']) to derive normalized box
center, clipped geometric area in CSS pixels squared, viewport share and visible
fraction. Missing geometry has explicit field names. Occlusion and perceptual
salience are unknown. Raster images need aligned regions for a control-ranking
comparison. rank_controls implements area-only and top-left-distance rankings,
with input order breaking ties. Use annotated targets in the offline retention
benchmark. For gaze, baseline_grid produces uniform or center-Gaussian grid
masses. spatial_gain accepts a future strictly positive candidate grid on the
same bins and reports bits per fixation over uniform, averaged within viewer/image,
then by image. Report each baseline on identical events. No empirical score exists yet.

Preparation targets small audited samples; each shard is capped at 32 MiB and
selected result rows are materialized in memory. A full release needs streaming
partition/output and measured memory usage before processing. Split checks operate
within a single frozen release manifest: each group has one role; official test
shards are skipped before opening in fit/validation mode. Family assignments and
undetected near-duplicates require independent review. Participant overlap needs
a separate participant-generalization experiment. Synthetic/human labels and the
expected data kind prevent accidental mixing; a checksum cannot attest authorship.

## Milestone 4B entry criteria

1. Verify the release correction and hashes; obtain one matched sample and inspect
   real headers, flags, event IDs, timestamp units and image dimensions.
2. Independently reconstruct a screen/stimulus overlay. Compare center, corners,
   padding and edge exclusions with author processing across multiple aspect ratios.
3. Freeze a versioned complete manifest, actual event definitions and exclusion counts.
   Audit exact/near-duplicate images, families, participant overlap and official splits.
4. Fit an offline spatial prior on training families only, select grid size,
   smoothing and center width on validation families, then score the frozen test
   set once with per-image uncertainty and counts. Evaluate duration weighting
   separately from event counts.
5. Evaluate grounded action targets separately. Free viewing and successful
   demonstrations alone cannot measure comprehension, expertise, frustration or
   abandonment. Deployment requires a separate evidence and activation decision.
