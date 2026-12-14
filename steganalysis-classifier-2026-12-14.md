# Trained steganalysis classifier — 2026-12-14

Leave-one-track-out logistic regression (numpy implementation, no sklearn in
sandbox) on 30 s segment features from 100 ms window peaks: adjacent-pair
|r| histogram, sign balance/autocorrelation, spike fractions at known ratios
(1.0/1.5/3.0 dB), guard-zone and candidate fractions, window-peak dB stats.
62 segments per class across the 8-track corpus; group CV by track, so the
classifier cannot learn track identity. Adversary knows the algorithm.
Script: `steganalysis_classifier.py`; raw results:
`steganalysis-classifier-results.json`. All differential embeddings verified
decode bit-exact before feature extraction.

## Results (clean vs variant, pooled LOTO AUC; 0.5 = chance)

| Variant | AUC |
|---|---|
| threshold weak | 0.999 |
| threshold strong | 0.754 |
| differential weak 1.0 | 1.000 |
| differential strong, chaff=tuned | 1.000 |
| differential strong, chaff=none | 1.000 |

Per-track AUC is 1.0 on every held-out track for both differential strong
variants. Threshold strong is the stealthiest variant measured, despite its
worse null/audibility — audibility and detectability are different axes.

## Mechanism (feature ablation, differential strong-tuned)

The hand-picked spike metric matched clean, but the classifier finds the
**center hole**: in clean masters/premasters ~40% of adjacent pairs have
|r| < 0.1 dB (ceiling-dense peaks track closely). Embedding forces every
candidate pair to |r| >= 0.3 dB (strong magnitude pool is truncated at
0.3 dB), so that bin collapses to 0.0008 (tuned, all candidates forced) or
0.198 (none, only message pairs forced). Single-feature AUC for the
[0,0.1) bin alone: 0.002 (i.e. 0.998 inverted).

Secondary leaks, same family:
- Guard band: pairs with |r| in (2,3) dB are pushed to exactly 3.0 —
  guard-zone fraction 0.075 clean -> 0.002 embedded; spike@3.0
  0.0025 -> 0.079.
- Magnitude pool truncation/cap reshapes the whole |r| histogram
  (e.g. [1.6,1.8) 0.026 -> 0.092; [0.3,0.5) 0.055 -> 0.173).

Ablations: removing guard features, spike features, or the histogram
individually leaves AUC at 1.000 (tuned) / 0.963-1.000 (none). Only
generic features alone (no histogram/spike/guard/candidate) drop to
0.796 (tuned) / 0.706 (none). The leak is structural, not one feature.

## Interpretation

- Detection of differential embedding, weak or strong, is trivial for a
  trained classifier with algorithm knowledge, even on held-out tracks.
  This does not touch decoding security (key still required; winnow-and-
  chaff content protection unchanged), and matches Tess's stated model
  ("they know it's there but without a key it's still just noise").
- The paper arc "hardened -> steganalysis fails" is **not** supported for
  differential strong as implemented. Threshold strong (AUC 0.754) is
  closer to that claim but still detectable above chance.
- Candidate fixes to test, in expected-value order:
  1. **Lower density** — forcing half of all candidate pairs is what
     empties the center bin; density 1/8-1/16 shrinks the hole at
     capacity cost.
  2. **Magnitude floor below 0.3 dB / untruncated distribution matching**
     — sample target |r| from the full candidate distribution including
     near-zero, accepting sign fragility under transforms (lossless-only
     strong mode can afford smaller margins than MP3-surviving weak).
  3. **Guard-band softening** — push guard pairs to a distribution above
     2 dB instead of exactly 3.0, and/or narrow the guard zone.
  4. **Prefer naturally-matching pairs** — bias selection toward pairs
     whose natural sign already equals the desired bit, so fewer pairs
     are moved at all (selection must remain decoder-derivable).
- Caveats: one embedding (one key/message) per track; segments from one
  embedding are correlated, so segment count overstates independence —
  LOTO by track is the honest unit, and it is 8 tracks. Logistic
  regression on hand-built features is a floor for adversary capability,
  not a ceiling.
