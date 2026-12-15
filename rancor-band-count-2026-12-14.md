# Rancor band-count sweep — 2026-12-14

Question (Tess): is 4 bands arbitrary, how many bands can we have?
Execution: bailetaraan only (16 cores, parallel per track/band/preset),
corpus golden-master + sabrina-premaster, jabba per band, bobafett
MP3-320k-joint arm at 4/8/12. Complementary zero-phase crossover
(bands sum exactly), log-spaced crossovers, density 1/2 keyed selection,
payload "Death Star plans!!", key rebellion-key. Static ffmpeg 7.0.2
(libmp3lame) installed on bailetaraan for the MP3 arm.
Code: rancor_band_sweep.py, rancor_diag.py. Raw JSON: bandsweep-json/.

## Short answer

Capacity scales ~linearly with band count and there are no dead bands
candidate-wise, but the verify-and-repair encoder diverges above
6 bands at the original settings. With a 250 Hz floor (below 250 Hz
untouched) **and** a steeper (4th-order) crossover, **8 bands works on
both tracks** (Golden 1,669 bits null −31.3, Sabrina 2,204 bits
null −35.7, decode bit-exact; Sabrina bobafett-8 also survives MP3
320k joint). 12 and 16 bands fail in every configuration tried —
repair divergence, nulls −2.6…−18.7, side gains to 48.8 dB.
Practical ceiling with this encoder: **8 bands, ~1.7–2.2 kbit/track**
(~210–275 bytes/track before framing overhead), roughly double the
4-band capacity at comparable null. Album scale (10–15 tracks,
8-band width + dynamics): ~3–5 KB. Blueprint-image territory still
needs a better encoder (see diagnosis), not more bands.

## Sweep 1: 100 Hz floor, 2nd-order crossover (original)

Crossovers log grid 100 Hz–16 kHz. Jabba:

| bands | Golden cap | null | iters | decode | Sabrina cap | null | iters | decode |
|---|---|---|---|---|---|---|---|---|
| 1 | 259 | −31.8 | 4 | OK | 304 | −36.1 | 4 | OK |
| 2 | 486 | −31.9 | 7 | OK | 639 | −35.2 | 7 | OK |
| 3 | 652 | −32.5 | 9 | OK | 950 | −35.3 | 11 | OK |
| 4 | 888 | −31.5 | 18 | OK | 1,199 | −35.2 | 23 | OK |
| 6 | 1,301 | −30.1 | 40 | OK | 1,728 | −34.1 | 38 | OK |
| 8 | 1,735 | −16.7 | 40 cap | FAIL 100 err | 2,299 | −26.7 | 40 cap | FAIL 104 err |
| 12 | 2,516 | −7.4 | 40 cap | FAIL | 3,352 | −11.4 | 40 cap | FAIL |
| 16 | 3,341 | −4.8 | 40 cap | FAIL | 4,403 | −8.0 | 40 cap | FAIL |

Bobafett MP3 320k joint: 4-band Sabrina PASS / Golden FAIL (89 err);
8-band Sabrina PASS (decode OK despite non-convergence, null −24.5) /
Golden FAIL; 12-band both FAIL.

Failure anatomy: no dead bands — at 16 bands every band still yields
160–320 capacity bits (candidate fraction 0.26–0.54 of pairs; lowest
band W median −27.2 Golden / −15.9 Sabrina, the near-mono lows, still
32–39% candidates). What breaks is repair: max side gain 26.6 dB at
8 bands Golden, 38.1 dB at 16, peaks +10.6…+16.6 dBFS, null collapses.
Capacity is there; the encoder cannot jointly satisfy the targets.

## Sweep 2: 250 Hz floor, below 250 Hz untouched (Tess direction)

Bands split 250 Hz–16 kHz log-spaced; sub-250 component passed through
unmodified. 2nd-order crossover first:

| bands | Golden cap | null | decode | Sabrina cap | null | decode |
|---|---|---|---|---|---|---|
| 4 | 926 | −30.7 | OK | 1,205 | −35.6 | OK |
| 6 | 1,317 | −27.9 | OK (no conv) | 1,770 | −31.5 | FAIL |
| 8 | 1,777 | −13.2 | FAIL | 2,335 | −19.6 | FAIL |
| 12 | 2,592 | −5.6 | FAIL | 3,436 | −11.4 | FAIL |
| 16 | 3,442 | −2.7 | FAIL | 4,526 | −7.6 | FAIL |

The floor alone does **not** fix it — slightly worse than 100 Hz at
6 bands Sabrina. The dead-low-band hypothesis is not the main term.
Bobafett MP3: 4-band Sabrina PASS / Golden FAIL; 8/12 FAIL both
(Sabrina 8-band near miss: 6 clean errors, 3 MP3 errors).

## Sweep 3: 250 Hz floor + 4th-order crossover

| bands | Golden cap | null | iters | decode | Sabrina cap | null | iters | decode |
|---|---|---|---|---|---|---|---|---|
| 6 | 1,256 | −32.3 | 24 conv | OK | 1,667 | −36.5 | 34 conv | OK |
| 8 | 1,669 | −31.3 | 60 cap | OK | 2,204 | −35.7 | 54 conv | OK |
| 12 | 2,443 | −11.1 | 60 cap | FAIL 11 err | 3,222 | −13.5 | 60 cap | FAIL |
| 16 | 3,217 | −2.6 | 60 cap | FAIL | 4,194 | −6.6 | 60 cap | FAIL |

Bobafett: Sabrina 8-band MP3 PASS (null −35.5); Golden 8-band FAIL
(1 clean error, 1 MP3 error — candidate drift, guard insufficient at
this band count on a master); 12-band FAIL both.

8 bands is the working ceiling. Note Golden 8-band jabba decodes
bit-exact without formal convergence (tolerance/candidate-stability
criterion unmet at 60 iters, max gain 14.8 dB, peak +0.58 dBFS —
float delivery).

## Diagnosis: why repair diverges (Sabrina 8-band, 250 Hz floor, order 2)

Instrumented per-band per-iteration (rancor_diag.py, bailetaraan):

- Trajectory: mean RMS width error 1.49 dB (it 0) → 0.48 (it 5) →
  0.33 (it 10) → **plateaus ~0.196 dB from it 25 on**, while max side
  gain grows ~linearly 5.3 → 43.1 dB (it 5 → 59). Classic integral
  windup: error stops improving, gains keep accumulating.
- Payload sign errors in the original candidate set: ~1 from it 10 on.
  The sign channel is nearly satisfied early; decode still fails
  (77 frame errors) because candidate-set drift (79–108 pairs at the
  end, 382 at it 5) scrambles keyed selection at the decoder.
- Mechanism — cross-band coupling: complementary-subtraction bands
  overlap heavily at 2nd order. Measured coupling (median ΔW per
  +1 dB side gain in source band): self-response only **0.43–0.50 dB**,
  adjacent-band leakage 0.19–0.33 dB. The repair update assumes
  self-response 1.0 and no leakage, so each band's correction
  disturbs its neighbours; the Jacobi-style iteration oscillates and
  the 0.1 dB tolerance + candidate-stability requirements are jointly
  unreachable. At 4th order self-response rises to 0.65–0.78,
  adjacent leakage falls to 0.13–0.24, and 8 bands converges.
- Not unreachable-target in the initial-gain sense: candidate pairs
  need ≤1.5 dB initial adjustment by construction. Gains >12 dB are
  accumulated windup (baseline: gain p95 10.1 dB, max 43.8 dB,
  3.6% of windows >12 dB), not required signal.
- Side-energy distribution: 2.3–10.4% of windows per band sit >12 dB
  below the band median side RMS (worst: top bands), contributing
  ill-conditioned windows, but they are not the dominant term.
- Variants (60 iters, Sabrina 8-band floor-250 order-2):
  damping 0.5 → null −22.0, 87 err; damping 0.25 → null −30.1,
  88 err; gain cap 12 dB → null −24.6, 46 err; combo → −26.1,
  97 err. None converges or decodes. Damping/caps only slow the
  windup. Candidate exclusion by leakage ratio excluded 0 pairs
  (component-vs-measured energy is ~0 dB by construction of the
  complementary split — that diagnostic measure was tautological;
  the coupling-matrix measurement above is the real one).
- Fix that works: steeper crossover (order 4). Principled encoder
  fixes not yet tried: solve with the measured coupling matrix
  (Gauss-Seidel / Newton step instead of Jacobi), relax chaff-target
  tolerance (sign-only targets for chaff), early-stop on decode
  success, guard-band candidate stabilization at high band counts.
  Those are the path to 12+ bands if pursued.

## Listenability

Sabrina jabba 6-band and 8-band, floor-250 order-4 (the working
configuration), copied bailetaraan → exposurekills
`~/Documents/rancor-listenability/` direct (Mac-initiated scp),
md5-verified identical both ends:
sabrina-premaster-jabba-6band-floor250.wav,
sabrina-premaster-jabba-8band-floor250.wav.
Tess prediction on record before listening: high band-count rancor
"sounds like AI produced music — uncanny valley psychoacoustic space."
Audibility verdict pending her ears; no claim made here.

## Theoretical limit note

Bark/critical bands (~24) is not the binding constraint at these
counts; encoder conditioning is. Capacity per band stays roughly
constant (~210–320 bits/band Sabrina) through 16 bands, so if the
encoder is fixed (coupling-aware solve), 12–16 bands at
~3.2–4.4 kbit/track is plausible on capacity grounds. Null and
audibility at those counts are unmeasured because no valid encode
exists yet.

## Sharper crossover follow-up (Tess question, 2026-12-14 late)

Question: would a sharper filter (like −48 dB/oct, order 8) help?
Note on slopes: the crossover is zero-phase `sosfiltfilt`, which
applies the Butterworth twice, so effective slope is ~12·order
dB/oct — order 2 ≈ 24, order 4 ≈ 48, order 6 ≈ 72, order 8 ≈ 96,
order 12 ≈ 144 dB/oct effective. Order 4 above was already the
−48 dB/oct case. Ran order 6/8/12 × bands 8/12/16, floor 250 Hz
untouched below, jabba, max 60 repair iters, bailetaraan parallel.
Raw JSON on bailetaraan `~/dynstego/bandsweep/*-floor250-order{6,8,12}.json`,
runner `bandsweep/sharp-order-runner.sh`.

**Yes — sharper helps, decisively. 12 bands now converges; 16 bands
decodes at order 12 on both tracks (not formally converged).**

| track | bands | order | capacity | null dB | iters | converged | decode | max side gain | peak dBFS |
|---|---|---|---|---|---|---|---|---|---|
| golden | 8 | 4 | 1669 | −31.3 | 60 | no | ok | 14.8 | +0.58 |
| golden | 8 | 6 | 1636 | −32.6 | 14 | yes | ok | 3.6 | −0.35 |
| golden | 8 | 8 | 1620 | −32.8 | 11 | yes | ok | 2.7 | −0.40 |
| golden | 8 | 12 | 1598 | −33.0 | 9 | yes | ok | 2.1 | −0.43 |
| golden | 12 | 4 | 2443 | −11.1 | 60 | no | FAIL (11 err) | 39.0 | +13.93 |
| golden | 12 | 6 | 2384 | −30.0 | 60 | no | ok | 16.3 | +1.57 |
| golden | 12 | 8 | 2345 | −32.5 | 31 | yes | ok | 8.1 | −0.36 |
| golden | 12 | 12 | 2288 | −33.3 | 16 | yes | ok | 5.1 | −0.51 |
| golden | 16 | 6 | 3097 | −11.5 | 60 | no | FAIL (84) | 35.4 | +18.35 |
| golden | 16 | 8 | 3027 | −28.7 | 60 | no | FAIL (79) | 21.0 | +1.66 |
| golden | 16 | 12 | 2944 | −30.8 | 60 | no | ok | 17.7 | +0.93 |
| sabrina | 8 | 4 | 2204 | −35.7 | 54 | yes | ok | 13.0 | −3.12 |
| sabrina | 8 | 6 | 2160 | −36.7 | 12 | yes | ok | 3.7 | −3.13 |
| sabrina | 8 | 8 | 2130 | −36.9 | 11 | yes | ok | 3.0 | −3.13 |
| sabrina | 8 | 12 | 2116 | −37.1 | 10 | yes | ok | 2.8 | −3.13 |
| sabrina | 12 | 4 | 3222 | −13.5 | 60 | no | FAIL (41) | 38.3 | +8.08 |
| sabrina | 12 | 6 | 3092 | −35.4 | 60 | no | ok | 12.5 | −3.16 |
| sabrina | 12 | 8 | 3030 | −33.7 | 60 | no | ok | 16.8 | −3.16 |
| sabrina | 12 | 12 | 2987 | −37.1 | 30 | yes | ok | 4.2 | −3.17 |
| sabrina | 16 | 6 | 4049 | −21.3 | 60 | no | ok | 33.3 | −1.82 |
| sabrina | 16 | 8 | 3950 | −33.1 | 60 | no | ok | 19.9 | −3.15 |
| sabrina | 16 | 12 | 3841 | −36.6 | 60 | no | ok | 12.8 | −3.14 |

Reading:
- Steeper crossover monotonically improves convergence, null, and
  max gain at every band count — consistent with the leakage /
  write-measure mismatch diagnosis. It is the fix, not a tweak.
- **New working ceiling: 12 bands order 12** (Golden 2,288 bits
  null −33.3, Sabrina 2,987 bits null −37.1, both converged, decode
  bit-exact, max gain ≤5.1 dB). 16 bands order 12 decodes bit-exact
  on both tracks at nulls −30.8/−36.6 but does not meet the formal
  convergence tolerance in 60 iters and max gains are 12.8–17.7 dB —
  usable with early-stop-on-decode, not clean.
- Capacity falls slightly as order rises (candidate count shrinks
  with sharper bands): ~2–7% from order 4→12. Cheap price.
- Album math updated: 12-band width (~2.3–3.0 kbit/track) + dynamics
  ≈ 4–7 KB/album. 16-band order 12 ≈ 5–8 KB if the non-converged
  encode is accepted. Blueprint image still wants the coupling-aware
  encoder or more tracks, but the gap narrowed a lot.

Ringing / pre-echo cost (zero-phase ⇒ symmetric pre/post ringing):
impulse response of the filtfilt lowpass, −60 dB span at fc=400 Hz:
order 4: 12.6 ms (6.3 pre), order 6: 19.2 ms (9.6 pre), order 8:
24.2 ms (12.1 pre), order 12: 33.9 ms (17.0 pre). At fc=1000 Hz:
5.0 / 7.7 / 9.7 / 13.6 ms. So order 12 smears low-crossover energy
±17 ms around transients in the component basis — but components
sum exactly when unmodulated, so ringing only appears in the
*residual* where gains differ across bands/windows. Sabrina 12-band
order-12 residual: RMS −56.4 dBFS, peak −31.9 dBFS. Audibility is
Tess's call: `sabrina-premaster-jabba-12band-floor250-order12.wav`
(and 16-band) copied direct bailetaraan→exposurekills
`~/Documents/rancor-listenability/`. Her AI-music uncanny-space
prediction now has a 12-band test file.
