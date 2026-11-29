# FiWI external evaluation of the frozen Mapping pilot

## Reproduction and provenance

From the repository root, run with a local ZIP and a fresh output directory:

    python -m Backend.research.fiwi "PATH/TO/[3]-FiWI.zip" Backend/research/generated/fiwi
    python -m unittest Backend.tests.test_fiwi

The local extracted directory was Backend/research/data/raw/[3]-FiWI. The original
217,776,719-byte ZIP was in Downloads. All 746 extracted files matched their ZIP
members byte for byte. The evaluator checks the official MD5 and every member CRC
before reading inputs. Archive MD5 afa0e238a37688d9e51620a02e77df78.
Local SHA-256 5aa873842011137ffcd5649fb891cba56d7004aff0ee909aea53535d6a3fa03d.
The source is the FiWI part of *Website Screenshot to Eye-Gaze*, Universität Stuttgart,
2022, based on Shen and Zhao's FiWI. DaRUS lists CC BY 4.0 for this release.
The example figure combines resized previews of supplied screenshots and derived
gaze renders with OMNI predictions. [Release and attribution](https://doi.org/10.18419/DARUS-3251)
and [license](https://creativecommons.org/licenses/by/4.0/).

## Observations and geometry

Each of 149 stems joins one screenshot, RGB pureheat layer, RGB overlay, grayscale
image mask and grayscale text mask. Four image masks use the bare stem. The only
additional file is Readme.md. There are zero MATLAB files, fixation tables, viewer
identifiers, original category assignments or discrete fixation maps. The available
coordinate system is the raster (top-left origin). Tracker units, individual events,
durations and presentation transforms cannot be recovered from these files.

All 298 label images measure 1360 by 768. Of the screenshots, 87 share those
dimensions, 61 are 1366 by 768, and imdb_hc is 1200 by 750. The latter 62 are
excluded because the release documents no crop, padding or resizing transform
that explains their alignment. Matching size and exact stem support raster comparison
for the other 87 but do not independently validate tracker geometry. Screenshots
and label rasters retain their native aspect ratio. We partition each axis into
four contiguous intervals, with row zero at the top. Lower-resolution content masks
use the same relative bins after an aspect check (within one rounded pixel in height).
Only the previews are resized, proportionally.

## Endpoint and independent comparisons

Model source is commit 961e517. The loader requires the committed experiment hash
f1566c60a082c9c918a19a8e30a53c332ccb08b9fc8643e439904aac445e3644
and agreement with the existing declaration before reading the 16 probability masses.
All eligible FiWI images are external evaluation cases. There is no fitting, model
selection or activation. The source records task-driven administrative scenarios;
FiWI records free viewing. These conditions measure different kinds of attention.

Pureheat is a rendered color PNG. No invertible color-to-density legend was supplied.
The endpoint is the spatial **footprint of the published rendering**: a pixel is
occupied if any RGB channel is nonzero. Dim rendered tails count. For each bin,
measure the occupied fraction and normalize the 16 values to sum to one. This
cannot establish individual fixation accuracy, dwell time or calibrated gaze density.
No NSS or AUC-Judd without discrete fixation points; no density KL without validated
ground-truth mass. We compare Pearson correlation (CC) and histogram intersection
(sum of the binwise minima). Flat predictors have undefined CC. Both metrics are
computed per screenshot, then averaged with equal screenshot weight.

Uniform assigns equal mass to each bin. Center uses the original center width
(0.25) and grid. Area uses the sum of the text- and image-mask occupied fractions
in each bin, normalized across bins. Overlap contributes twice. It is a content
area baseline; interactive controls are unavailable. Mask-based categories below
are exploratory: text or pictorial requires more than twice the other mask's area;
otherwise mixed, with no content recorded as unknown. These groups depend on the
publisher's mask quality. Official FiWI category comparisons remain unavailable.

| Mask group | Pages | Mapping CC / intersection | Uniform intersection | Center CC / intersection | Area CC / intersection |
|---|---:|---:|---:|---:|---:|
| Text | 30 | .1810 / .5760 | .7897 | .6582 / .7760 | .4715 / .7081 |
| Pictorial | 17 | .0918 / .5556 | .7867 | .6695 / .7761 | .5120 / .6939 |
| Mixed | 40 | .2236 / .5763 | .7864 | .6124 / .7639 | .3037 / .6696 |
| All | 87 | .1831 / .5722 | .7876 | .6394 / .7704 | .4023 / .6876 |

The frozen prior scored below the center and area baselines on both footprint
metrics in every group. Uniform had the largest mean intersection. The binary
endpoint favors broad coverage and discards color magnitude. The 62 exclusions
may bias the sample. Related websites can recur; these are descriptive page means.
No participant-level uncertainty or persona-specific inference is supported.

Full per-page metrics, counts of defined scores, excluded stems, artifact identity
and example IDs are in evaluation.json. The figure uses the alphabetically first
eligible page of each derived group. For the next milestone obtain a documented
exact-stem category mapping, original numerical fixation coordinates or validated
scalar saliency maps, and presentation geometry for unmatched frames. Freeze a
point/density evaluation protocol before scoring; retain this cohort as already seen.
