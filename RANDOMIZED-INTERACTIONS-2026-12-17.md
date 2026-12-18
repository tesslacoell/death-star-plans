# Randomized interaction sweep — 2026-12-17

120 randomized configurations were generated (48 dynamics, 72 multiband);
98 were usable for predictive modelling (68 train / 30 test). Parameters varied
window, density, chaff, payload, bands, order, matrix/balance and channel.
Segment AUC is 30 s leave-one-track-out max-classifier AUC; album-5 is
five-track unpaired aggregation. Tolerable below means segment AUC ≤0.60 and
album-5 AUC ≤0.75. Rows with too few embedded carriers can have degenerate
album values and are not frontier evidence.

## Findings

- Dynamics: 23/48 configurations were tolerable by segment/album AUC.
  Best full-embed tolerable point: dyn37, win16.14 ms, density 2, 111 B,
  18/18 embed/decode, wrong-key 0, 241.7 framed bits/min, segment AUC
  0.562, album-5 0.656, null −35.3 dB.
- Multiband: 9/72 configurations were tolerable. Best tolerable point:
  mb23, FFT12 order12, density 2, 42 B, 6/6 embed/decode, 117.3 framed
  bits/min, segment AUC 0.538, album-5 0.696, null −40.8 dB. Multiband
  rows used six carriers, so album estimates are noisier than dynamics rows.
- Density-1 configurations again lost key protection in some rows; wrong-key
  decodes totalled 113 across the sweep, concentrated where density/keying
  made selection non-secret. Density ≥2 remains required for a key-bound
  claim.
- Predictive models on 98 usable rows: segment AUC test R² 0.50–0.57
  (ridge-quadratic 0.568, HGB 0.535, extra-trees 0.501), album-5 test R²
  0.10–0.33, null test R² 0.91–0.97. Break prevalence was 0.653 overall
  and 0.733 in test; predicted segment AUC classified break with AUC 0.778.
- Strongest permutation importance for segment AUC was framed bits/min,
  then payload/fill/chaff terms. Largest measured interactions were
  chaff×payload, density×payload, bands×payload and window×payload.
  Interactions are real but predictive power is moderate, not a substitute
  for measuring a chosen configuration.

## Bounds

Randomized design, fixed hyperparameters, adversary-scoped AUC lower bounds,
embedded-subset rows, album confidence intervals overlap, no CNN adversary,
null dB is an audibility proxy only. Slot capacity and framed payload are
distinguished in the CSV/JSON. Raw data:
`randomized-interactions-results.json`, `randomized-interactions.csv`.
Graphs: `graphs/randomized-*.png` / `.svg`.
