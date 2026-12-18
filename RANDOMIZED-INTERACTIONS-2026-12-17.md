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

## Interpretation

The sweep's main lesson is that **framed payload rate, not slot capacity,
is the stealth cost driver**, and album aggregation is where that cost
shows up first. Slot capacity can rise while stealth improves (smaller
windows dilute a fixed payload over more decisions); framed bits/min
cannot rise for free.

### What drives segment AUC

- Multiband segment AUC tracks payload/framed rate strongly
  (Spearman rho 0.69), fill fraction (0.50), chaff fraction (0.50), and
  null level (0.52). Bands (0.04) and order (0.08) barely matter on
  their own: adding bands does not buy stealth, it buys slots that then
  tempt a larger payload.
- Dynamics segment AUC is much flatter: payload/framed rho 0.27, window
  0.20, fill 0.21, chaff lambda -0.07. The strongest correlate is null
  level (0.57) — louder embeds leak more, but null is a proxy, not a
  mechanism. Dynamics tolerates parameter movement that breaks
  multiband, which is why 23/48 dynamics rows were tolerable against
  9/72 multiband rows.
- Matrix embedding helps modestly in the pooled rows (median segment
  0.564 with matrix vs 0.586 without; album 0.738 vs 0.866), consistent
  with matrix embedding reducing touched pairs per framed bit.

### What drives album AUC

Album-5 is the binding constraint, especially for multiband: median
album AUC 0.945 (FFT) / 0.929 (width) against 0.650 for dynamics, at
similar median framed rates. Multiband album AUC rises steeply with
payload (rho 0.74); every multiband row above 42 B payload had median
album AUC 1.000. Dynamics album AUC also rises with payload (rho 0.42)
but from a far lower base, and density 2 is its sweet spot (median
album 0.613 at density 2, 0.793 at density 1, 0.635 at density 4,
where capacity refusal shrinks the embedded subset).

Predictive models agree: segment AUC is partly predictable
(test R2 0.50-0.57) but album AUC is not (R2 0.10-0.33). Album
aggregation amplifies small, configuration-specific per-track leaks
that the parameter vector does not capture. Album numbers must be
measured per configuration; they cannot be interpolated from segment
numbers or from neighbouring parameter points. Null level, by
contrast, is almost deterministic from parameters (R2 0.91-0.97).

### Interactions and nonlinearities

- The largest measured interactions were chaff x payload,
  density x payload, bands x payload, and window x payload: every
  strong interaction involves payload. Parameters mostly matter by
  changing how a given payload is spread, not independently.
- Chaff is non-monotonic. Multiband rows with chaff fraction above 0.3
  had median segment 0.611 / album 1.000 (1/32 tolerable), while
  0.01-0.1 was the best band (0.537 / 0.779). Dynamics chaff lambda
  3-10 was best (0.550 / 0.646); both near-zero and very large lambda
  were worse. Too-uniform statistics become their own signature;
  stealth means matching clean noise, including its messiness.
- Window response is nonlinear and arm-dependent. Dynamics rows at
  win <=25 ms: 9/13 tolerable, median segment 0.543 / album 0.646.
  The 25-50 ms band was worse on album (median 0.786) than either
  smaller or larger windows, but larger windows only look calm because
  framed rate collapses. Multiband rows were all win100 in this sweep,
  so the sweep says nothing about small-window multiband.

### Best configurations and stealth classes

Classes below are provisional (`_p`, segment+album cells only, 2/6
coverage) per `STEALTH-SCORING-2026-12-17.md`, full-embed rows only.

| Arm | A_p | B_p | C_p | D_p | E_p | Max framed at A_p | Max framed at B_p |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dynamics (31 full-embed) | 12 | 6 | 10 | 3 | 0 | 163.2* | 241.7 |
| Multiband (55 full-embed) | 5 | 4 | 26 | 17 | 3 | 66.7 | 117.3 |

*The 163.2 framed bits/min A_p dynamics row is density 1 with 18/18
wrong-key decodes: stealthy but not key-bound, so not a usable
configuration. Excluding density-1 rows, dynamics A_p capacity is
roughly 75-115 framed bits/min in this sweep.

- Best dynamics point, dyn37 (win16.14 ms, density 2, matrix, 111 B,
  241.7 framed bits/min, segment 0.562, album 0.656, null -35.3 dB,
  wrong-key 0) is **B_p**: segment just above the A gate, album inside
  it. It independently corroborates the win15 payload-fill frontier
  (144 B, 308.2 framed bits/min, segment 0.508-0.525, album
  0.522-0.622, A_p) from a randomized direction: near-15 ms windows at
  density 2 with matrix embedding carry ~100+ B/track tolerably.
- Best multiband point, mb23 (FFT12, density 2, chaff fraction 0.014,
  42 B, 117.3 framed bits/min, segment 0.538, album 0.696) is also
  **B_p**, at half dyn37's framed rate, on six carriers. The best
  multiband A_p point reaches only 66.7 framed bits/min. Multiband's
  capacity-at-class is dominated by dynamics at every class in this
  sweep; its segment-stealthy rows are mostly C_p
  (excerpt-stealthy, aggregation-exposed).

### What this means for the win15 settings

1. Win15 dynamics at density 2, matrix+balance+chaff is the right
   neighbourhood, and the sweep found it independently: the best
   randomized dynamics rows cluster at win 12-29 ms, density 2-3,
   fill 0.1-0.5. The measured win15-144 B point sits at the aggressive
   end of that cluster (fill 0.56) and still scored A_p on
   segment+album; dyn37 shows a nearby point with more album margin
   at lower fill.
2. Fill fraction is a useful guardrail: dynamics rows with fill
   <=0.4 were mostly tolerable; above 0.6 none were, in this sweep.
   The win15-144 B fill of 0.56 is therefore near the edge the sweep
   predicts, and its measured album margin (0.622 vs 0.75 budget)
   should not be extrapolated to larger payloads.
3. Chaff should stay near current levels, not escalate: both arms
   show an interior optimum and degradation from excess chaff.
4. Density 2 remains required. Density 1 can look stealthier
   (more slots, lower fill) while silently losing key protection.
5. Multiband/combined channels do not improve capacity-at-class.
   Their failure mode is album aggregation, and no parameter region
   in 72 randomized rows escaped it at useful payload. This matches
   the combined sith+multiband result (D_p, album 0.936).

Remaining bounds: randomized rows are single draws per configuration,
album estimates (especially six-carrier multiband) are noisy,
whole-track/max-segment/transfer/unknown-geometry cells and the CNN
adversary and ABX are unmeasured, so all classes here are provisional.
