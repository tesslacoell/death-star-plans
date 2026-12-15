# FFT amplitude-band dynamics probe — 2026-12-14

Tess idea: per-frequency-band amplitude dynamics instead of whole-file
windows. Execution on bailetaraan (16 cores, 4 workers, shared with the
rancor sharper-filter test). Code `fftband_probe.py`, results JSON in
`~/dynstego/fftband/` on bailetaraan.

## Design

Complementary zero-phase crossover split (Butterworth order 4,
cascaded-residual, sums exactly — the rancor floor250/order4 lesson
applied). Per band per 100 ms window: A = 10log10(E_L + E_R).
Differential bit = which adjacent window is louder in that band.
Candidates |ΔA| ≤ 2 dB forced to ±1.0 dB (jabba-equivalent), uniform
chaff on all candidates, keyed selection density 1/2, framing
magic+len+payload+CRC32, payload "Death Star plans!!", key
rebellion-key. Embedding: per-band gain envelope applied equally to L
and R band components (stereo width preserved), analytic
component-domain initial solve, then verify-and-repair measuring the
re-split summed signal (damping 0.85, tol 0.1 dB, max 30 iters,
candidate-set stability required for "converged").
Modes: floor250 = bands split 250 Hz–16 kHz, below-250 untouched;
full = bands split 20 Hz–16 kHz. Bands 1,2,4,6,8,12,16 log-spaced.
Null = RMS(error)/RMS(signal) dB, same convention as rancor reports.

## Results

| track | mode | bands | cap bits | null dB | conv | decode | drift | MP3 320k | max gain | iters |
|---|---|---:|---:|---:|---|---|---:|---|---:|---:|
| Golden | floor250 | 1 | 373 | −26.0 | yes | OK | 0 | fail 92 err | 1.6 | 3 |
| Golden | floor250 | 2 | 642 | −26.3 | yes | OK | 0 | **pass** | 1.9 | 4 |
| Golden | floor250 | 4 | 1127 | −26.3 | yes | OK | 0 | fail 20 | 2.8 | 7 |
| Golden | floor250 | 6 | 1608 | −26.0 | no | OK | 0 | fail 66 | 9.3 | 30 |
| Golden | floor250 | 8 | 2112 | −25.5 | no | OK | 0 | fail 53 | 6.3 | 30 |
| Golden | floor250 | 12 | 3065 | −20.7 | no | OK | 26 | fail 89 | 17.5 | 30 |
| Golden | floor250 | 16 | 3982 | −11.8 | no | FAIL 94 | 316 | — | 24.9 | 30 |
| Golden | full | 1 | 376 | −23.2 | yes | OK | 0 | **pass** | 1.5 | 2 |
| Golden | full | 2 | 630 | −23.8 | yes | OK | 0 | fail 90 | 1.6 | 6 |
| Golden | full | 4 | 1048 | −24.5 | yes | OK | 0 | fail 87 | 8.6 | 16 |
| Golden | full | 6 | 1463 | −24.0 | no | OK | 0 | fail 116 | 10.8 | 30 |
| Golden | full | 8 | 1897 | −24.1 | no | OK | 0 | fail 105 | 10.2 | 30 |
| Golden | full | 12 | 2763 | −17.4 | no | FAIL 81 | 19 | — | 26.6 | 30 |
| Golden | full | 16 | 3592 | −10.8 | no | FAIL 87 | 77 | — | 29.2 | 30 |
| Sabrina | floor250 | 1 | 328 | −28.7 | yes | OK | 0 | fail 74 | 1.7 | 3 |
| Sabrina | floor250 | 2 | 541 | −28.9 | yes | OK | 0 | fail 46 | 1.7 | 4 |
| Sabrina | floor250 | 4 | 1001 | −28.8 | yes | OK | 0 | fail 75 | 4.6 | 24 |
| Sabrina | floor250 | 6 | 1482 | −28.4 | no | OK | 0 | **pass** | 5.0 | 30 |
| Sabrina | floor250 | 8 | 1925 | −26.6 | no | FAIL 52 | 2 | — | 13.5 | 30 |
| Sabrina | floor250 | 12 | 2880 | −18.0 | no | FAIL 99 | 48 | — | 21.4 | 30 |
| Sabrina | floor250 | 16 | 3781 | −13.1 | no | FAIL 105 | 300 | — | 28.1 | 30 |
| Sabrina | full | 1 | 319 | −24.5 | yes | OK | 0 | fail 43 | 1.5 | 2 |
| Sabrina | full | 2 | 623 | −25.4 | yes | OK | 0 | **pass** | 2.3 | 5 |
| Sabrina | full | 4 | 1073 | −25.4 | yes | OK | 0 | fail 78 | 5.6 | 13 |
| Sabrina | full | 6 | 1567 | −26.2 | no | OK | 0 | fail 113 | 11.5 | 30 |
| Sabrina | full | 8 | 2026 | −20.7 | no | FAIL 49 | 11 | — | 16.9 | 30 |
| Sabrina | full | 12 | 2979 | −18.5 | no | FAIL 72 | 35 | — | 25.8 | 30 |
| Sabrina | full | 16 | 3835 | −12.0 | no | FAIL 94 | 148 | — | 34.3 | 30 |

## Frontier reading

- Capacity scales near-linearly with bands (~250 bits/band/track)
  with no dead bands — amplitude bands have energy everywhere the
  music does, unlike width bands. Candidate fraction falls with
  frequency (Sabrina 6-band floor250: 0.48 low → 0.20 high) but
  never to zero.
- Null is flat with band count through 6–8 bands (−26 Golden,
  −28.5 Sabrina floor250), then collapses at 12 (−18…−21) and
  16 (−11…−13) as repair gains wind up (17–34 dB) — same
  write/measure coupling failure as rancor, arriving later.
- Convergence (tol 0.1 dB + zero drift) holds through 4 bands both
  tracks/modes; 6+ never fully converges in 30 iters, yet decode
  still succeeds through 6 bands both tracks (8 on Golden) —
  payload signs settle before magnitudes/drift do.
- **Working ceiling: 6 bands floor250** (decode both tracks,
  capacity 1,482–1,608 bits, null −26.0/−28.4). 4 bands is the
  converged ceiling. 12/16 fail or decode-by-luck with demolished
  nulls; not usable.
- floor250 beats full-range on null by ~2–4 dB at equal count
  (untouched lows) with similar capacity. Full-range only wins
  nothing measurable.
- MP3 320k: mostly fails (candidate drift + sign erosion);
  passes are scattered (Golden floor250-2, Golden full-1,
  Sabrina floor250-6, Sabrina full-2) — not a reliable codec
  channel at jabba-equivalent forcing. A guard-band (bobafett-
  equivalent) variant is the obvious follow-up, as with rancor.
- Peaks: Golden exceeds 0 dBFS at all counts (master carrier,
  float delivery); 12/16-band peaks +3.8…+11.6 dBFS are repair
  blow-up, not embedding.

## vs rancor width bands

Amplitude bands carry more per band (~250 vs ~200 bits) and the
null is flatter with count, but the null level is louder
(−26…−29 vs rancor jabba −31…−37, lukeskywalker −35…−44) —
amplitude modulation is simply more energetic than width
modulation at equal forcing. Rancor 8-band floor250 order4
(1,669/2,204 bits, null −31.3/−35.7, bobafett MP3 pass) remains
the better capacity channel; FFT-band 6 (1,482/1,608 bits,
null −28.4/−26.0) is a second, independent channel that survives
mono fold-down (width does not) — layering value, not replacement.

## Listenability

Sabrina clean / 6-band floor250 (best) / 8-band floor250 in
`~/Documents/fftband-listenability/` on exposurekills, direct
bailetaraan→Mac copy, md5-verified. Note: 8-band Sabrina does
NOT decode (52 bit errors) — included as the failure-boundary
ear check. Audibility verdict awaits Tess's ears; no claim made.

## Steep-filter fix (order 8 / 12, floor250)

Applying the rancor steep-filter lesson: order 8 (−48 dB/oct) and
order 12 crossovers at 8/12/16 bands.

| track | bands | order | cap | null | conv | decode | drift | MP3 | max gain | iters |
|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|
| Golden | 8 | 8 | 2033 | −26.7 | yes | OK | 0 | fail 54 | 5.3 | 16 |
| Golden | 8 | 12 | 2020 | −26.9 | yes | OK | 1 | fail 96 | 5.7 | 15 |
| Golden | 12 | 8 | 2902 | −26.5 | no | OK | 0 | fail 81 | 6.8 | 30 |
| Golden | 12 | 12 | 2842 | −27.0 | no | OK | 0 | fail 81 | 5.1 | 30 |
| Golden | 16 | 8 | 3713 | −23.7 | no | OK | 6 | fail 93 | 18.1 | 30 |
| Golden | 16 | 12 | 3593 | −26.1 | no | OK | 0 | fail 80 | 14.9 | 30 |
| Sabrina | 8 | 8 | 1882 | −29.0 | yes | OK | 0 | fail 104 | 9.7 | 30 |
| Sabrina | 8 | 12 | 1873 | −29.2 | yes | OK | 0 | fail 48 | 3.6 | 14 |
| Sabrina | 12 | 8 | 2745 | −24.7 | no | OK | 1 | **pass** | 19.2 | 30 |
| Sabrina | 12 | 12 | 2709 | −29.4 | yes | OK | 0 | fail 106 | 6.3 | 20 |
| Sabrina | 16 | 8 | 3613 | −24.3 | no | FAIL 67 | 4 | — | 19.4 | 30 |
| Sabrina | 16 | 12 | 3546 | −28.1 | no | OK | 1 | fail 95 | 13.8 | 30 |

Steep filters restore the frontier: 8 bands now converges both
tracks (order12 in 14–15 iters, Sabrina null −29.2), 12 bands
decodes both with flat nulls (Sabrina order12 converged, −29.4;
Sabrina order8 even passes MP3, though gain 19.2 dB), 16 bands
decodes both tracks at order12 (cap 3,546–3,593, null −26.1/−28.1)
where order4 collapsed (−11.8/−13.1, FAIL). Order12 > order8
throughout. Convergence (0.1 dB tol) still not reached at 12/16
except Sabrina-12-order12, but drift ≈ 0 and decode is clean —
signs and candidate set settle, magnitudes lag.
Best converged config: Sabrina 12-band order12 (2,709 bits,
null −29.4). Extension to 20/24/32 bands at order 8/12 follows.

## Extension 20/24/32 bands (order 8/12, floor250)

16 cleared at order12, so extended. Frontier breaks at 20–24:

| track | bands | order | cap | null | decode | drift | max gain |
|---|---:|---:|---:|---:|---|---:|---:|
| Golden | 20 | 12 | 4394 | −25.9 | OK | 4 | 12.0 |
| Golden | 20 | 8 | 4567 | −22.1 | FAIL 98 | 26 | 18.6 |
| Golden | 24 | 12 | 5226 | −22.6 | FAIL 99 | 17 | 23.3 |
| Golden | 24 | 8 | 5440 | −17.6 | FAIL 89 | 100 | 21.0 |
| Golden | 32 | 12 | 6821 | −17.1 | FAIL 107 | 103 | 20.5 |
| Golden | 32 | 8 | 7113 | −12.0 | FAIL 103 | 624 | 22.3 |
| Sabrina | 20 | 12 | 4319 | −26.8 | OK | 6 | 14.3 |
| Sabrina | 20 | 8 | 4420 | −22.6 | OK | 41 | 18.4 |
| Sabrina | 24 | 12 | 5137 | −23.6 | FAIL 78 | 16 | 20.3 |
| Sabrina | 24 | 8 | 5279 | −18.9 | FAIL 108 | 128 | 19.2 |
| Sabrina | 32 | 12 | 6685 | −18.2 | FAIL 97 | 101 | 25.6 |
| Sabrina | 32 | 8 | 6933 | −10.8 | FAIL 96 | 638 | 36.0 |

20 bands order12 decodes both tracks (cap ~4.3–4.4k bits,
null −25.9/−26.8, not converged, drift 4–6). 24+ fails everywhere;
null and drift collapse. **FFT-band frontier: 12 converged /
16 clean-decode / 20 decode-with-drift / 24 dead** (order12).
MP3 failed every extension config that decoded.

## Rancor width extension 20/24/32 (order12, floor250, jabba)

Same extension for the width channel: 16 bands decodes both tracks
(Golden cap 2,944 null −30.8; Sabrina cap 3,841 null −36.6, drift 0,
60 iters, not converged). 20+ fails everywhere: Golden 20 cap 3,657
null −22.2 FAIL 40 err gain 28.3; Sabrina 20 cap 4,735 null −21.9
FAIL 90 gain 36.6; 24 null −14.4/−14.6 FAIL; 32 null +1.9/−8.2 FAIL,
gains to 48.3 dB, peaks to +27 dBFS. Candidate drift stays 0 —
failure is sign errors from repair windup, not slot remap.
**Rancor frontier: 16 decode / 20 dead** (order12), vs FFT-band
20 decode / 24 dead. Amplitude bands scale one step further;
width nulls remain ~8 dB quieter at equal count.

## Compute cost (bailetaraan, Sabrina, single worker)

Microbenchmark split/measure/render, min of 3, machine otherwise
idle (load ~1.5). Per repair iteration ≈ measure + render.

| config | split s | measure s | render s | per-iter s |
|---|---:|---:|---:|---:|
| fftband 6 o4 | 2.01 | 2.18 | 1.05 | 3.24 |
| fftband 12 o12 | 4.94 | 5.44 | 1.88 | 7.32 |
| fftband 16 o12 | 6.98 | 7.18 | 2.42 | 9.60 |
| fftband 20 o12 | 8.56 | 8.69 | 2.94 | 11.63 |
| rancor 8 o4 | 1.31 | 1.49 | 1.29 | 2.78 |
| rancor 16 o12 | 3.48 | 3.66 | 2.32 | 5.98 |

Measure (re-split + window energies) dominates, ~60–75% of
iteration cost; cost scales near-linearly with band count and
steeply with filter order. FFT-band pays ~2× rancor per iteration
(stereo split vs side-only). Observed encode wall times under
6-way parallel load: fftband 12-o12 Sabrina ~428 s (20 iters),
16-o12 ~15–17 min at 30 iters; rancor multiband 60-iter runs
similarly minutes-scale. Coupling-aware repair (fewer iterations)
is the compute fix as well as the convergence fix.

## Unified tool

Rancor packaged into `deathstar.py` as scheme `width`, presets
jabba/bobafett/lukeskywalker, `--bands/--floor-hz/--order` options;
single-band framing/domains preserved (existing rancor files
decode). Verified round-trips on bailetaraan 8/8: jabba, bobafett,
lukeskywalker single-band (Sabrina, +Golden jabba), jabba 8-band
order12 (cap 2,116), bobafett 12-band order12 (cap 2,987), plus
stormtrooper/darthvader regression. Message exact in all cases.

## Open

Guard-band variant for MP3; coupling-aware repair (same fix as
rancor 12+); multiband stealth variant (guard-none/touch-only) —
forced multiband AUC now measured 1.000 (above); density/target-dB
tradeoff at 6 bands.

## Steganalysis AUC, multiband order12 (2026-12-15)

Tess asked whether AUC of the order-12 multiband configs was measured.
It was not; now it is. Same methodology as the dynamics classifier:
leave-one-track-out logistic regression (numpy, L2=1.0) on 30 s segment
features, adversary knows the algorithm. Corpus: the 6 tracks in
`~/dynstego/corpus` on bailetaraan (42 segments/class where all tracks
decode). Features: pooled across active bands — |delta| histogram
(delta = dW width / dA FFT), sign balance/autocorrelation, spike
fractions at the forced magnitudes (1.0 dB target, 3.0 dB guard),
guard-zone/candidate fractions, base-series stats (37 features,
mirroring the original 36). Secondary "full" model adds per-band
center/spike/candidate fractions. Payload "Death Star plans!!", key
rebellion-key, floor 250 Hz, order 12. Embeddings decode-verified;
tracks whose embedding does not decode are dropped from that config's
LOTO and reported. Code `multiband_classifier.py`, raw results
`multiband-classifier-results.json`. Execution bailetaraan only.

| config | tracks | segs/class | AUC pooled | AUC full | spike@1.0 single-feature AUC |
|---|---:|---:|---:|---:|---:|
| rancor jabba 12-band o12 | 6 | 42 | **1.000** | 1.000 | 0.989 |
| rancor bobafett 12-band o12 | 6 | 42 | **1.000** | 1.000 | 0.980 |
| rancor jabba 16-band o12 | 4 | 26 | **1.000** | 1.000 | 0.999 |
| fftband 12-band o12 | 6 | 42 | **1.000** | 1.000 | 1.000 |
| fftband 16-band o12 | 5 | 30 | **1.000** | 1.000 | 0.986 |

Per-track AUC 1.000 on every held-out track, every config. Mechanism
is the same structural leak as single-band forced presets, now in
every band at once: the center bin |delta| < 0.1 dB collapses from
~0.022 clean to ~0.000 embedded (candidates are forced to +-1.0,
non-candidates sit beyond 2 dB by definition), and the spike at
|delta| = 1.0 dB rises ~2.5-3.3x (e.g. fftband-12: 0.0083 -> 0.0274
of band-pairs). A single hand-picked feature nearly saturates AUC;
the trained classifier is a formality. Multiband forcing is trivially
detectable, exactly like jabba/bobafett single-band (1.000) and
stormtrooper/grandmoff (1.000). Stealth remains the preserve-magnitude
guard-none family only (darthvader 0.541, lukeskywalker 0.570,
single-band); no multiband stealth variant exists yet. Detection does
not imply decoding — key still required, per the threat model.

### 16-band decode is carrier-dependent (new, same run)

12-band order12 decoded 6/6 corpus tracks in both channels
(jabba/bobafett width caps 1,392-3,545 bits, nulls -30.7...-39.0;
fftband caps 1,603-4,370, nulls -27.0...-30.4). 16-band did not:
jabba-16 decoded 4/6 (Innocente and Digital Ghost verify-and-repair
did not converge and self-decode failed; More decoded at null -20.9,
far louder than Golden/Sabrina -30.3/-36.6), fftband-16 decoded 5/6
(Innocente failed, null -28.7). The earlier "16 decodes" frontier was
measured on Golden+Sabrina only; across the corpus 16-band order12 is
a sometimes-frontier, 12-band is the reliable ceiling. Failures
recorded, per research-not-marketing.
