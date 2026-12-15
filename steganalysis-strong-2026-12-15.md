# Stronger steganalysis vs darthvader — 2026-12-15

Question (Tess): darthvader per-channel measured AUC 0.499 against a
|pair-ratio| histogram + logistic adversary. Does that rival strong
steganography — i.e. what happens against the feature sets and
classifiers a stronger adversary might use? Run those tests.

Short answer: **no — against a stronger adversary darthvader is
detectable in both configurations, per-channel worse than stereo.
The signal is not in magnitudes, spectrum, or gain-step traces
(all at chance); it is in pair signs: sign balance within a channel
and, per-channel, sign agreement between channels. Nonlinear
classifiers (random forest / extra trees / gradient boosting)
amplify the leak well past the sign-aware logistic number, and a
whole-track adversary does much better than a 30 s-segment one.**

Primary result (pre-registered before running: all known-geometry
features, 30 s segments, leave-one-track-out, 18 tracks):

| config | logreg | random forest | extra trees | grad. boosting |
|---|---:|---:|---:|---:|
| darthvader per-channel | 0.711 [0.676, 0.750] | **0.759** [0.719, 0.799] | **0.759** [0.717, 0.800] | 0.746 [0.711, 0.781] |
| darthvader stereo | 0.634 [0.610, 0.664] | 0.683 [0.652, 0.720] | **0.685** [0.653, 0.720] | 0.672 [0.641, 0.707] |

CIs are cluster bootstrap over tracks. Label-swap permutation null
for the same setup: mean 0.495–0.496, sd 0.017 (logreg) / 0.040–0.044
(HGB), max of 12 reps 0.527 / 0.599 — the observed values are far
outside the null.

Context: the concurrent verification arm
(`auc-verify-2026-12-15.md`) isolated the first half of this leak —
pair-sign balance vs a sign-aware logistic adversary, AUC ~0.69
per-channel fixed payload / 0.585 random payloads — while this arm
was running. This arm is not a discovery claim for sign balance; it
measures what nonlinear classifiers, cross-channel features,
spectral/boundary/autocorrelation families, unknown-geometry
guesses, whole-track aggregation, and the stereo configuration add.

## Method

All compute on bailetaraan; harness `steganalysis_strong.py`, raw
data `steganalysis-strong-results.json`, feature cache
`~/dynstego/steg-strong-cache` (distinct from the auc_verify run's
files; the two ran concurrently without collision).

Carriers: 18 tracks — 6 confirmation masters + 12 repro-corpus.
Configs, fresh embeds, decode-verified:

- `darthvader_perchan`: independent payloads/keys per channel
  (`Left Death Star!!!` / `Right Death Star!!`), as in the 0.499
  measurement. Decode exact both channels 18/18, null median
  −32.1 dB rel.
- `darthvader_stereo`: one payload (`Death Star plans!!`, key
  `rebellion-key`), identical gains both channels. Decode 18/18,
  null median −33.1.
- Positive controls `stormtrooper_perchan` (16/18 embedded; two
  verify-and-repair refusals dropped, same two as the verify arm)
  and `stormtrooper_stereo` (18/18).

Feature families per 30 s segment (129 segments/class; whole-track
secondary, 18/class), per channel concatenated L+R unless noted:

- **ratio** (198 dims): signed/abs pair-ratio fine histograms,
  moments, quantiles, center-hole and spike fractions,
  candidate/guard fractions, sign balance/runs/autocorrelation,
  sign-vs-magnitude and sign-vs-neighbour conditionals. Known
  geometry: 100 ms windows, peak statistic, embedded pair alignment.
- **autocorr** (166): window peak/RMS envelope autocorrelation
  lags 1–32, diff/second-diff smoothness, modulation spectra of the
  100 ms and 10 ms envelopes (incl. 5 Hz pair-alternation power),
  crest-factor series.
- **spectral** (112): frame centroid/flatness/rolloff, 11 band-energy
  fractions, spectral flux, HF energy, zero-crossing rate.
- **boundary** (84): 1 ms log-RMS and highpassed-energy step sizes
  at the known 100 ms grid (pair-inner vs pair-outer) vs off-grid
  baseline — the gain-step trace.
- **xchan** (34): L/R peak-series correlation, width series,
  pair-sign agreement between channels (overall and on joint
  candidates), candidate overlap, envelope correlation.
- **unknown geometry**: ratio+autocorr at guessed geometries
  (50/80/125/200 ms windows, 25/50 ms offsets, RMS statistic,
  flipped pair phase) and boundary steps at wrong grid offsets;
  each guess alone, all concatenated (`unk_all`, 2028 dims), and
  known+unknown (`all+unk`, 2622 dims).

Classifiers (scikit-learn 1.10 in an isolated venv; the dynstego
venv has no sklearn): L2 logistic (C=1), random forest (400 trees),
extra trees (400), histogram gradient boosting (300 iters, depth 3).
Leave-one-track-out throughout; pooled AUC reported, per-track
means in the JSON. Primary comparison pre-registered as above;
everything else exploratory — with 248 classifier/feature/config
combinations, maxima exceed chance by selection alone and are
labelled as such below.

## Results by feature family (30 s segments)

AUC pooled, logreg / RF / extra-trees / HGB:

| family | darthvader per-channel | darthvader stereo |
|---|---|---|
| ratio | 0.664 / 0.742 / 0.742 / 0.738 | 0.604 / 0.676 / 0.675 / 0.680 |
| autocorr | 0.533 / 0.517 / 0.528 / 0.503 | 0.527 / 0.525 / 0.520 / 0.515 |
| spectral | 0.501 / 0.503 / 0.503 / 0.495 | 0.501 / 0.501 / 0.504 / 0.502 |
| boundary | 0.503 / 0.502 / 0.505 / 0.507 | 0.506 / 0.499 / 0.509 / 0.505 |
| xchan | 0.740 / 0.746 / 0.756 / 0.734 | 0.565 / 0.537 / 0.533 / 0.512 |
| ratio+autocorr | 0.669 / 0.735 / 0.741 / 0.727 | 0.601 / 0.682 / 0.684 / 0.678 |
| nonratio (spectral+boundary+xchan) | 0.682 / 0.741 / 0.747 / 0.740 | 0.533 / 0.555 / 0.561 / 0.549 |
| all_known | 0.711 / 0.759 / 0.759 / 0.746 | 0.634 / 0.683 / 0.685 / 0.672 |
| unk_all (all geometry guesses) | 0.627 / 0.642 / 0.639 / 0.610 | 0.600 / 0.593 / 0.572 / 0.567 |
| all+unk | 0.724 / 0.769 / 0.761 / 0.751 | 0.642 / 0.660 / 0.667 / 0.665 |

Reading:

- **Signs carry everything.** Ratio features (which include sign
  balance) and xchan (sign agreement) are the only families
  materially above chance. Nonlinear classifiers beat logistic by
  ~0.07 AUC on ratio features in both configs — the leak has
  interaction structure (sign balance conditional on carrier
  statistics) that a linear model only partially uses.
- **xchan is a second, per-channel-specific leak.** Per-channel
  xchan alone: 0.734–0.756, as strong as ratio. Stereo xchan:
  0.512–0.565. Mechanism measured directly (segment means):
  L/R pair-sign agreement clean 0.731 → per-channel 0.676,
  stereo 0.719; agreement on joint candidates 0.663 → 0.600 /
  0.647. Independent L/R sign flips decorrelate the channels;
  identical stereo gains mostly preserve agreement (not exactly —
  per-window gains still move each channel's ratio). Sign balance
  itself: clean +0.065 → per-channel +0.001, stereo +0.025,
  consistent with the verify arm's mechanism (fixed framed payloads
  ~38% ones drag the natural positive sign bias down; per-channel
  forces twice as many signs).
- **Spectral and boundary are at chance for darthvader**
  (0.495–0.509 every classifier, both configs) — and this is not
  feature blindness: the same families score 0.53–0.62 on the
  stormtrooper controls. Darthvader's sparse, magnitude-preserving
  flips leave no measurable spectral or gain-step trace at 30 s
  scale. Autocorrelation/envelope smoothness is marginal
  (0.503–0.533).
- **Unknown geometry degrades but does not protect.** Single wrong
  guesses: 0.49–0.62 per-channel (best: 25 ms offset, 0.569–0.615;
  flipped pair phase 0.551–0.574; RMS statistic 0.552–0.563;
  200 ms windows and wrong-offset boundary at chance). An adversary
  who tries all guesses (`unk_all`) recovers 0.610–0.642
  per-channel / 0.567–0.600 stereo — the sign-bias leak shows
  through mismatched windows. Geometry secrecy is a speed bump,
  not a defense, for this channel. (Contrast forced multiband,
  where wrong geometry degraded AUC 1.000 → 0.611–0.786; here the
  known-geometry number is lower to start with and the floor is
  higher.)
- **Controls validate the pipeline**: stormtrooper ratio/xchan/
  all_known/unk_all AUC 0.97–1.000 in both configs.

## Whole-track adversary

One feature vector per track (18 vs 18, LOTO; dims ≫ n, so treat
magnitudes cautiously — but CIs exclude chance and the mechanism
is the same sign statistics, estimated over ~10× more pairs):

| family | per-channel (logreg/RF/ET/HGB) | stereo |
|---|---|---|
| ratio | 0.840 / 0.920 / 0.932 / 0.972 | 0.775 / 0.824 / 0.830 / 0.781 |
| xchan | 0.923 / 0.836 / 0.864 / 0.866 | 0.599 / 0.574 / 0.582 / 0.580 |
| autocorr | 0.509 / 0.529 / 0.517 / 0.532 | 0.506 / 0.523 / 0.520 / 0.483 |
| boundary | 0.537 / 0.511 / 0.508 / 0.509 | 0.503 / 0.485 / 0.511 / 0.506 |
| all_known | 0.884 / 0.948 / 0.920 / 0.963 | 0.785 / 0.799 / 0.821 / 0.790 |
| unk_all | 0.775 / 0.744 / 0.750 / 0.769 | 0.679 / 0.627 / 0.691 / 0.691 |

Whole-track all_known 95% CIs: per-channel 0.77–1.00 across
classifiers, stereo 0.69–0.93. A realistic adversary has the whole
file; segment-level AUC understates detectability for a
fixed-payload embedding whose sign drag accumulates over the track.

## Bound revision

- **Revised**: darthvader "AUC ~0.5 / statistically invisible"
  holds only against magnitude-distribution adversaries
  (|ratio| histogram: 0.499–0.510, verified independently). Against
  sign-aware adversaries: 30 s-segment AUC **0.71–0.76 per-channel,
  0.63–0.69 stereo** (all features, nonlinear); whole-track
  **0.88–0.96 per-channel, 0.79–0.82 stereo**. Per-channel
  doubling costs stealth twice over: twice the forced signs
  (sign-balance drag) plus a cross-channel decorrelation leak
  stereo mostly avoids.
- **Held**: no spectral, boundary/gain-step, or envelope-smoothness
  leak measured at segment scale; magnitude distribution remains
  invariant by construction. The fix surface is exactly the sign
  statistics — which is good news for fixability: the verify arm's
  directions (selection biased toward pairs whose natural sign
  already matches the bit; key-derived inversion/codeword balance
  matched to carrier sign bias; compensating chaff flips) target
  sign_mean, and per-channel additionally needs sign-agreement
  preservation (e.g. joint L/R selection/flip budgeting). None
  measured yet; each trades capacity or null.
- **Scope**: fixed 18-byte payloads/keys, as in the original 0.499
  measurement. The verify arm showed random payloads/keys reduce
  the logistic sign leak (0.69 → 0.585); how much of the nonlinear/
  xchan/whole-track numbers survive payload randomization is
  unmeasured in this arm and is the obvious next run, together with
  a sign-preserved encoder variant measured against this same
  adversary suite. Payload length dependence (longer payload = more
  forced signs = larger drag) also unmeasured.
- Multiplicity note: 248 combinations were run; the headline
  numbers are the pre-registered primary (all_known seg30) plus
  family-level patterns consistent across all four classifiers, not
  selected maxima. The single largest exploratory value
  (whole-track ratio HGB per-channel, 0.972) should be read with
  its small-n caution above.

## Reproduction

```
# on bailetaraan; corpora ~/dynstego/confirm-corpus, ~/dynstego/repro-corpus
# scikit-learn in isolated venv (dynstego-venv has none):
uv venv ~/steg-strong-venv --python ~/dynstego-venv/bin/python
uv pip install --python ~/steg-strong-venv/bin/python scikit-learn numpy scipy
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  ~/steg-strong-venv/bin/python steganalysis_strong.py
# writes steganalysis-strong-results.json; features cached in
# ~/dynstego/steg-strong-cache (STEG_STRONG_REUSE=1 to reuse).
# Thread caps matter: uncapped, the classifier pool oversubscribes
# (load ~46 on 16 cores observed; results unaffected).
```
