# Sith dynamics + multiband width/FFT combined — 2026-12-17

Research branch only (`~/dynstego-adversaries` on bailetaraan; no remote,
cache not committed). Framing: Crypto Privacy Village CFP (expected
March 2027), small messages under maximum adversarial weight. Objective
was to maximise stealth payload/file size by combining the sith dynamics
channel with multiband width/FFT perm+balance+floor arms. Headline
result is a bound, not a near-chance combined system: **the multiband
arms stay near chance in their own domains, but a combined-domain
adversary is dominated by the sith dynamics leak, and 5-track album
aggregation breaks stealth for every config tested (album5 AUC
0.93–1.00).** The best stealth/data point measured is
`sith200_fft18` (median 26 B/track, 6.66 B/min, seg30 combined AUC
0.612–0.640, whole 0.731, album5 0.932) — detectable under album
aggregation, so any CFP claim must be adversary- and aggregation-scoped.

## Method

- Corpus: 18 tracks (6 corpus + 12 repro-corpus), mean duration
  225.7 s (median 214.3 s; `sith200_fft54` mean 224.3 s over its
  17 successful embeds).
- Configs (6 × 18 = 108 jobs, pool 12, sweep wall 10,854 s):
  `sith200_fft18/36/54` = sith dynamics win200 ms (≤8 B, chaff-jitter)
  + FFT12 perm+balance+floor0.02 (18/36/54 B);
  `sith200_width18` = sith win200 + width12 permbal_f002 (18 B);
  `alt_width18` = alternating width / sith win100 joint repair
  (18 + 18 B target); `triple18` = width18 → FFT18 → sith win200 (≤8 B).
- Fresh key per track, fresh random payload per track/arm. Alternating
  joint repair: re-embed failing arms, then sith, up to 4 rounds.
  Golden-master smoke beforehand: all two-arm configs decoded;
  triple FFT arm failed.
- Adversary: combined-domain features concatenated over dynamics
  (100 ms grid), width12 and FFT12 series, clean vs stego, leave-one-
  track-out (LOTO). Seg30 = 30 s segments (126 segments/class; 118 for
  fft54), signaware dim 207 / full dim 300; classifiers logreg / RF /
  ExtraTrees / HGB. Whole-track = logreg LOTO. Album5 = mean whole-track
  logreg score over all 5-track combinations, unpaired. Wrong-geometry
  cell (8-band, order-4 series) was cached only for `sith200_fft18` and
  `sith200_width18`. Wrong-key and 16-bit-quantisation decode checked
  per arm per track.
- Analysis: `sith_multiband_analyze.py`, 1,803 s. Note: run with
  `~/steg-strong-venv/bin/python` (scikit-learn 1.10.0) because
  `~/dynstego-venv` has no sklearn; the sweep itself ran under
  `~/dynstego-venv`. Results: `sith-multiband-results.json`; series
  cache in `cache-sithmb/` (not committed).

## Table A — payload, decode, null, repair, capacity, robustness

Durations are means; payload / B-per-min / framed-bits-per-min / null /
capacity are medians (payload mean in parentheses). Framed bits count
9 B framing overhead per arm. Capacity: dynamics = candidate bits
(median); width/FFT = candidate slots (median).

| config | n ok | avg dur (s) | total payload B | payload B/min | framed bits/min | clean decode (all arms) | null median (dB) | repair rounds med/mean | capacity dyn bits / mb slots | quant16 (all arms) | wrong-key false decodes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| sith200_fft18 | 18/18 | 225.7 | 26 (24.8) | 6.66 | 164.2 | dyn 18/18, fft 17/18, all 17/18 | −33.3 | 1 / 1.61 | 146 / fft 2944 | dyn 5, fft 8, all 4/18 | 0 |
| sith200_fft36 | 18/18 | 225.7 | 44 (42.8) | 11.47 | 241.1 | dyn 18/18, fft 15/18, all 15/18 | −32.5 | 2 / 1.72 | 146 / fft 2944 | dyn 8, fft 9, all 4/18 | 0 |
| sith200_fft54 | 17/18 | 224.3 | 62 (60.9) | 17.06 | 334.4 | dyn 17/17, fft 14/17, all 14/17 | −31.9 | 1 / 1.71 | 146 / fft 2953 | dyn 7, fft 6, all 2/17 | 0 |
| sith200_width18 | 18/18 | 225.7 | 26 (24.8) | 6.66 | 164.2 | dyn 18/18, width 16/18, all 16/18 | −33.4 | 1 / 1.61 | 146 / width 2814 | dyn 7, width 10, all 4/18 | 0 |
| alt_width18 | 18/18 | 225.7 | 36 (35.5) | 9.57 | 210.7 | dyn 18/18, width 17/18, all 17/18 | −30.8 | 0 / 1.11 | 269 / width 2814 | dyn 6, width 11, all 3/18 | 0 |
| triple18 | 18/18 | 225.7 | 44 (42.8) | 11.47 | 261.2 | dyn 18/18, width 3/18, fft 6/18, all 0/18 | −30.9 | 4 / 4.00 | 146 / width 2814, fft 2934 | dyn 9, width 3, fft 3, all 0/18 | 0 |

Notes: dynamics payload was capacity-capped below 8 B on 6/18 win200
tracks (2–7 B; 12 tracks at 8 B); alt win100 reached 18 B on 15/18.
One embed error: `sith200_fft54` on sabrina-premaster
(`ValueError: payload needs 112 bits, capacity 110` in the dynamics
arm), hence n=17 there. Null range across configs −42.7 to −23.2 dB.
Alt joint-repair iterations (width/sith alternations, before the
generic repair loop): median 4, range 1–4.

## Table B — combined-domain adversary AUC (LOTO)

Seg30 columns are logreg/RF/ExtraTrees/HGB. Whole and album5 are
logreg, signaware/full. Wrong-geometry is the 8-band order-4
signaware logreg/RF (n/m = not measured for that config).

| config | seg30 signaware LR/RF/ET/HGB | seg30 full LR/RF/ET/HGB | whole signaware/full | album5 signaware/full | wrong-geometry signaware LR/RF |
|---|---|---|---|---|---|
| sith200_fft18 | 0.612/0.639/0.637/0.640 | 0.617/0.637/0.637/0.631 | 0.731/0.735 | 0.932/0.936 | 0.532/0.541 |
| sith200_fft36 | 0.694/0.682/0.714/0.688 | 0.696/0.708/0.726/0.698 | 0.824/0.824 | 0.987/0.986 | n/m |
| sith200_fft54 | 0.723/0.740/0.741/0.746 | 0.724/0.729/0.745/0.738 | 0.817/0.855 | 0.984/0.996 | n/m |
| sith200_width18 | 0.613/0.613/0.617/0.569 | 0.616/0.602/0.628/0.564 | 0.781/0.765 | 0.977/0.958 | 0.502/0.513 |
| alt_width18 | 0.664/0.670/0.690/0.667 | 0.632/0.688/0.689/0.675 | 0.772/0.772 | 0.971/0.972 | n/m |
| triple18 | 0.753/0.781/0.787/0.761 | 0.748/0.769/0.780/0.763 | 0.898/0.886 | 0.999/1.000 | n/m |

Seg30 signaware logreg cluster-bootstrap 95% CIs: fft18
[0.572, 0.663], fft36 [0.635, 0.775], fft54 [0.666, 0.792], width18
[0.571, 0.673], alt [0.619, 0.721], triple [0.691, 0.833]. Whole-track
CIs are wide at n=18 (e.g. fft18 [0.651, 0.846]).

## Where the leak is: per-domain seg30 / whole signaware logreg

| config | dyn seg/whole | width seg/whole | fft seg/whole |
|---|---|---|---|
| sith200_fft18 | 0.646/0.809 | 0.513/0.509 (not embedded) | 0.539/0.565 |
| sith200_fft36 | 0.715/0.907 | 0.499/0.475 (not embedded) | 0.569/0.639 |
| sith200_fft54 | 0.750/0.920 | 0.493/0.429 (not embedded) | 0.596/0.668 |
| sith200_width18 | 0.627/0.728 | 0.563/0.673 | 0.512/0.481 (not embedded) |
| alt_width18 | 0.641/0.701 | 0.619/0.747 | 0.556/0.593 (not embedded) |
| triple18 | 0.755/0.948 | 0.632/0.870 | 0.560/0.673 |

## Interpretation (CFP framing, bounds explicit)

- **Dynamics is the bottleneck, not multiband.** Embedded FFT arm:
  seg 0.539 (18 B) → 0.569 (36 B) → 0.596 (54 B); embedded width arm
  0.563 (18 B, sith200) / 0.619 (alt). Non-embedded domains sit at
  ~0.48–0.56, i.e. no measurable cross-domain spill at seg30. But the
  dynamics domain alone is 0.627–0.755 seg / 0.70–0.95 whole, and the
  combined adversary tracks it. Stacking arms does not hide the sith
  signature; repair re-embeds appear to amplify it (dyn seg rises with
  FFT payload and is worst, 0.755, for triple with 4/4 repair rounds
  on every track).
- **Capacity–stealth frontier (combined seg30, best classifier):**
  26 B/track (6.66 B/min) → 0.612–0.640; 36 B alt (9.57 B/min) →
  0.664–0.690; 44 B fft36 (11.47 B/min) → 0.682–0.714; 62 B fft54
  (17.06 B/min) → 0.723–0.746. No point on this frontier is
  near-chance against the combined adversary; near-chance holds only
  per-domain for the multiband arms and for the wrong-geometry
  adversary (0.50–0.54), i.e. geometry keying works, domain stacking
  does not compensate for dynamics leakage.
- **Album aggregation is the hard bound.** Even the stealthiest
  config (fft18) reaches album5 0.932; all others 0.958–1.000.
  Small-message claims must therefore be scoped to single-track /
  segment adversaries, or the dynamics channel needs a stealth fix
  before album-scale undetectability can be claimed. (Album5 combos
  overlap and are unpaired; treat as an aggregation stress test, not
  independent albums.)
- **Triple stacking fails functionally.** Width→FFT→sith with
  alternating repair never converged: repair exhausted (4 rounds) on
  18/18 tracks, width decoded 3/18, FFT 6/18, all-three 0/18, and it
  is also the most detectable config. Documented as a negative
  result; no fix attempted in this sweep.
- **Decode robustness bounds.** Clean all-arm decode: fft18 17/18,
  width18 16/18, alt 17/18, fft36 15/18, fft54 14/17 — FFT decode
  degrades as payload/repair load grows. 16-bit quantisation is
  destructive: all-arm quant16 decode only 2–4 tracks per two-arm
  config (dynamics arm alone 5–9/18), so delivery must be float /
  lossless-quantisation-controlled as tested; no codec, mono-fold,
  resample or gain-change survival was measured in this sweep.
  Wrong-key false decodes: 0 in every arm and config.
- **What this does not show:** listenability (null median −31 to
  −33 dB is not a listening test), survival under distribution
  transforms, adversaries beyond the feature families/classifiers
  above, or generalisation beyond these 18 tracks (whole-track CIs
  are correspondingly wide).

## Reproduction

```
cd ~/dynstego-adversaries
~/dynstego-venv/bin/python sith_multiband_run.py --jobs 12   # 108 jobs, cache-sithmb/
~/steg-strong-venv/bin/python sith_multiband_analyze.py      # sklearn venv; writes sith-multiband-results.json
```

Files: `sith_multiband_run.py`, `sith_multiband_analyze.py`,
`sith-multiband-results.json`, this report. Cache (`cache-sithmb/`)
and logs are not committed.
