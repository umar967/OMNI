# Mapping User Attention pilot

Run from the repository root with the local archive and an output directory:

    python -m Backend.research.mapping PATH_TO_ZIP Backend/research/generated/mapping_pilot

Replace `PATH_TO_ZIP` with the local archive path (relative paths work).
To also check extracted files, append `--extracted PATH_TO_EXTRACTED_DIRECTORY`.
Compare the generated files with this directory's compact reference results.

The optional extracted-directory check compares every file byte-for-byte with the
verified ZIP. The experiment reads the ZIP locally. The output comprises the complete
numeric results, frozen scenario partition and preparation manifest in experiment.json,
a registry-loadable provisional declaration and duration-maps.png. The declaration
hashes the exact experiment bytes. Keep the JSON in its original byte encoding when
copying it. Registration is offline and session-local.

Data attribution: Antonio Martínez-Rojas, Hajo A. Reijers, Andrés Jiménez Ramírez
and José González Enríquez, Mapping User Attention, version 1.0.0,
[Zenodo release](https://zenodo.org/records/8009445), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
OMNI derived normalized coordinates, duration histograms, a smoothed statistical
prior and a diagnostic figure from the supplied fixations.

Source DOI [10.5281/zenodo.8009445](https://doi.org/10.5281/zenodo.8009445).
The original 24,548,918-byte archive is `2023RPAForumWhatAreYouGazingAt.zip`.
Its published MD5 is `b60a7247ad2deace286849cec9a71999`. Its locally computed
SHA-256 is `4eea75dfb1eb047fee0db0a8fe666deb3ae42b48068f51cef0c6730514b77b94`.

The six original JSON keys identify five scenario prefixes. Of 70 coordinate keys
only the 21 in S5_screenshot_0050.jpeg match an input image by full filename.
Preserve the two distinct S1 keys verbatim. No fixation is replicated across
screenshots. All 50 original images decode to 1920 by 1080. The assumed shared
scenario frame has a top-left origin, with u=x/1920 and v=y/1080. One unused
dispersion value is NaN and is represented as null during partitioning.
Checks use finite positions, half-open image bounds, positive durations and
agreement with ms_end minus ms_start. The #events field is a within-fixation
sample count and supplies no extra weight. Only the exact S5 join permits an
image-specific diagnostic. After scoring, all 21 positions coincided with
red-dominant pixels in the publisher's post-filter map (red exceeds green and
blue by at least 64). This derivative checks frame consistency; it provides no
independent ground truth for the tracker or the other screenshots.

S1-S3 supply training mass. Each scenario's 4 by 4 histogram is weighted by
fixation duration, normalized, and given equal weight. Mixing 20% uniform mass
ensures finite scores for unseen bins. The fixed center comparison uses sigma
0.25 in normalized coordinates. S4 and S5 were scored separately with duration-
weighted log2 probability relative to uniform, then averaged equally. No
hyperparameter selection was performed. The two held-out scenario scores are
available in full precision in experiment.json. The scenarios include related
email and CRM tasks and no viewer IDs. This design cannot establish transfer to
new people, independent application families, general browsing, or specific personas.
