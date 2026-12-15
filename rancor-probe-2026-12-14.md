# RANCOR probe — stereo-image steganography, 2026-12-14

Full keyed scheme built on the nap-probe channel (`rancor-feasibility-probe-2026-12-14.md`).
Code: `rancor.py` (goal files; copy at `~/Documents/rancor.py` on exposurekills).
Raw results: `rancor-probe-results.json`, `rancor-classifier-results.json`.
Nothing pushed anywhere — separate project, Tess decides.

## Scheme

- Channel: width W = 10·log10(E_side/E_mid) per 100 ms window. Differential
  bit = which adjacent window of a pair is wider (ΔW = W_a − W_b sign).
- Candidates: |ΔW| ≤ 2 dB, both windows above a gain-invariant floor (mid RMS
  within 40 dB of track median, side within 50 dB). The floor was forced by
  White Lines: digital-silence windows have side = 0, W undefined, unscalable —
  first encode failed verify-and-repair convergence there.
- Keyed selection density 1/2 of candidates (HMAC-SHA256), framing
  magic "RC1" + len + payload + CRC32 (216 bits for "Death Star plans!!"),
  key `rebellion-key`.
- Embedding: per-window side-channel gain, split across the pair, 10 ms
  raised-cosine crossfades on window boundaries, mid untouched.
  Verify-and-repair iterates on measured ΔW (3–5 iters single-band), also
  restoring candidate-set drift from envelope bleed.
- Presets: **jabba** = candidates forced ±1.0 dB (variant ±0.5), uniform chaff
  fills all candidates, no guard. **bobafett** = jabba + guard (2 < |ΔW| ≤ 3
  pushed to 3 dB same-sign) + tuned-Markov chaff. **lukeskywalker** =
  guard-none, touch-only-flips, payload-only, preserve natural |ΔW|
  (floor 0.1 dB).

## Natural width statistics

| Track | Median W | W p10–p90 | Median \|ΔW\| | Cand ≤2 dB | Guard 2–3 | \|ΔW\|<0.1 | Sign autocorr |
|---|---|---|---|---|---|---|---|
| Golden master | −7.13 | −14.01…−3.51 | 1.85 | 53.3% | 17.3% | 3.7% | −0.226 |
| Sabrina premaster | −10.06 | −14.94…−4.33 | 2.06 | 49.1% | 16.8% | 2.6% | −0.236 |
| Innocente master | −12.41 | −16.83…−3.58 | 1.90 | 52.5% | 15.7% | 3.6% | −0.173 |
| White Lines premaster | −12.14 | −18.10…−7.75 | 1.96 | 50.9% | 17.4% | 3.7% | −0.166 |

Center hole barely exists: only 2.6–3.7% of natural pairs within 0.1 dB
(dynamics: ~40%). W autocorr 0.64–0.72; ΔW sign autocorr negative.

## Capacity / null / decode (clean, all bit-exact)

| Track | Capacity (bits) | Candidates | jabba-1.0 null | jabba-0.5 null | bobafett null | lukeskywalker null (touched pairs) |
|---|---|---|---|---|---|---|
| Golden | 259 | 519 | −31.6 | −33.4 | −31.3 | −35.1 (103) |
| Sabrina | 304 | 609 | −36.0 | −37.8 | −35.9 | −40.4 (97) |
| Innocente | 480 | 961 | −36.9 | −38.7 | −36.6 | −44.2 (96) |
| White Lines | 411 | 823 | −36.5 | −38.3 | −36.3 | −41.6 (113) |

Capacity comparable to differential dynamics. Nulls are LOUDER than dynamics
at every preset: side energy is a large fraction of signal, so width nudges
cost more waveform than peak nudges. Lukeskywalker −35…−44 vs darthvader
−47…−52. Golden jabba/bobafett peak +0.14 dBFS, lukeskywalker +0.01 — float
delivery again on near-ceiling masters. Max side gain 1.5 dB (jabba/bobafett),
~2.0 dB (lukeskywalker flips).

## Robustness (PASS = framed decode bit-exact; FAIL shows payload bit errors/216)

| Transform | jabba-1.0 | jabba-0.5 | bobafett | lukeskywalker |
|---|---|---|---|---|
| Clean / FLAC / 16-bit TPDF dither | 4/4 | 4/4 | 4/4 | 4/4 |
| Static ±6 dB | 4/4 | 4/4 | 4/4 | 4/4 |
| Ride ±2 dB/60 s sine | 4/4 | 3/4 | 4/4 | 3/4 |
| MP3 320k joint stereo | 0/4 | 0/4 | **4/4** | 0/4 |
| MP3 320k forced stereo | 0/4 | 0/4 | 3/4 | 0/4 |
| SRC 44.1→48→44.1 | 4/4 | 4/4 | 4/4 | 4/4 |
| Mono fold-down | 0/4 | 0/4 | 0/4 | 0/4 |

Failure anatomy:

- **MP3 without guard = candidate-set drift, not bit flips.** Jabba candidate
  counts drift by only +1…+9 pairs under MP3, but keyed selection over a
  shifted candidate list scrambles everything: 44–92/216 bit errors. The raw
  channel survives MP3 (nap probe: 0–6 errors at density 1); the *selection*
  doesn't. Same disease as threshold-scheme gain fragility, same cure family.
- **Guard band is the cure.** Bobafett MP3 joint-stereo 4/4 bit-exact,
  forced-stereo 3/4 (Golden fails, 7/216 errors, candidates 519→522).
  Joint stereo preserves width better than forced stereo — M/S coding is
  literally storing this channel.
- Lukeskywalker MP3 fails everywhere (21–95 errors); Sabrina 21 errors with
  candidate count unchanged = pure sign flips on preserved small magnitudes.
- Ride failures (White Lines jabba-0.5, lukeskywalker; 74–77 errors) are
  floor-validity drift: one pair crosses the relative floor under the ride,
  candidate count +1, selection scrambles. Jabba-1.0/bobafett ride-proof 4/4.
- Mono: candidates = 0 (side identically zero, floor excludes all), decode
  returns None cleanly. Channel death as predicted, no garbage output.

## Steganalysis (LOTO logistic, 30 s segments, ΔW features, 4 tracks)

| Config | AUC pooled | Per-track range |
|---|---|---|
| jabba-1.0 | 1.000 | 1.000 all |
| jabba-0.5 | 1.000 | 1.000 all |
| bobafett | 1.000 | 1.000 all |
| lukeskywalker | **0.570** | 0.547–0.667 |

Forced-target presets spike at ±1.0/±0.5/3.0 dB — trivially detectable, as
designed. Lukeskywalker near chance (0.57; darthvader was 0.541 on 8 tracks),
helped by the missing center hole: preserve-magnitude flips barely move the
|ΔW| distribution. Small sample (36 segments/track-class) — indicative, not
settled.

## Multiband variant (jabba-style, 4 bands, Golden + Sabrina)

Bands <200 / 200–2k / 2k–8k / >8k via complementary zero-phase LR4-ish
crossover (lo = LP, hi = rest − lo; bands sum to original exactly).
Bit per band per pair, density 1/2 keyed selection per band.

| Track | Capacity | Per-band candidates | Null | Peak | Repair iters |
|---|---|---|---|---|---|
| Golden | 877 | 330/548/538/338 | −31.6 | −0.18 | 12 |
| Sabrina | 1115 | 478/670/649/435 | −35.4 | −3.15 | 27 (damped) |

Both decode bit-exact clean. Capacity 3.4–3.7× single-band at essentially
the same null as single-band jabba. Costs: band interaction makes repair
oscillate (Sabrina needed 0.7 damping, 27 iters; first attempt did not
converge in 15), max side gain up to 4.2 dB (Golden low band) / 7.4 dB
(Sabrina low band — quiet low-frequency side). Low band W median −25.8
(Golden) / −15.5 (Sabrina): lows are near-mono, candidate fraction only
35–39%. Mid bands are the wide ones (W median −3.3…−7.6, candidates 51–56%).
Robustness/detection of multiband untested.

## Listenability files

`~/Documents/rancor-listenability/` on exposurekills (NEW dir, separate from
dynstego): Sabrina (48 kHz native) + Golden (44.1 kHz) × clean / jabba /
lukeskywalker, float32 WAV, decode verified after write on the Mac.
Audibility = image wobble, unmeasured — Tess's ears required, no claim made.

## Read

- Feasible as a full scheme, not just a channel. The joke survives contact
  with keyed selection — provided the guard band comes along (bobafett).
- Tradeoff triangle mirrors Death Star: jabba detectable + codec-fragile
  (selection drift), bobafett detectable + MP3-proof, lukeskywalker
  near-undetectable (AUC 0.57) + fragile. No preset is both stealthy and
  robust yet; guard-sampled / distribution-matched magnitudes are the
  obvious next arm, as they were for dynamics.
- Nulls louder than dynamics across the board; whether image wobble is more
  or less audible than dynamics wobble at these nulls is the open empirical
  question sitting in the listenability dir.
- Adversary is anything that touches the image: mono fold-down (total),
  wideners/narrowers, M/S processing, playback-chain stereo processing.
  Gain, dither, SRC, FLAC, rides (guarded) are non-events.
- Layering note: width channel is independent of dynamics channel (mid
  untouched here, peaks barely moved there) — a combined embed is plausible
  and untested.
