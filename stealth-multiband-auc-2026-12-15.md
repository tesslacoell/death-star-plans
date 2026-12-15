# Stealth multiband AUC + unknown geometry + key-derived geometry — 2026-12-15

Tess question, after forced multiband measured AUC 1.000 at order 12:
does stealth survive multiband, and does unknown band geometry help?
All compute on bailetaraan. Code: `stealth_multiband_classifier.py`,
results `stealth-multiband-classifier-results.json`.

Methodology identical to `multiband_classifier.py`: leave-one-track-out
logistic regression (numpy, L2=1.0), 30 s segments, pooled 37 features
(per-band Δ histogram pooled across active bands, sign balance/
autocorrelation, spike fractions at forced magnitudes, guard-zone and
candidate fractions, base-series stats) plus a "full" model adding
per-band center/spike/candidate fractions. Corpus: the same 6 tracks
(digitalghost/golden/innocente/more masters, nightclub/sabrina
premasters). Floor 250 Hz, order 12, key `rebellion-key`, payload
"Death Star plans!!" (216 framed bits). Every embedding decode-verified
bit-exact; none dropped (6/6 tracks in every config).

Stealth = lukeskywalker rules: guard-none, touch-only-flips,
payload-only, preserve natural magnitudes (flip sign at natural |Δ|,
floor 0.1 dB), no chaff. Width channel is deathstar.py lukeskywalker
with `--bands 4/8/12 --order 12`. FFT amplitude stealth is the same
rule set implemented on fftband_probe (per-band amplitude differential,
equal L/R gains); it is not yet a deathstar.py preset.

## Stealth multiband AUC (adversary knows geometry)

| config | tracks | AUC pooled | AUC full | spike@1.0 single-feat | capacity bits | null dB (rel) | flips |
|---|---:|---:|---:|---:|---:|---:|---:|
| width stealth 4-band o12 | 6 | 0.529 | 0.553 | 0.524 | 529–1,350 | −47.9…−39.7 | 101–121 |
| width stealth 8-band o12 | 6 | 0.548 | 0.568 | 0.525 | 990–2,482 | −51.7…−44.1 | 91–116 |
| width stealth 12-band o12 | 6 | 0.514 | 0.537 | 0.513 | 1,392–3,545 | −50.7…−46.0 | 100–114 |
| FFT stealth 4-band o12 | 6 | 0.537 | 0.533 | 0.499 | 586–1,659 | −41.8…−35.2 | 104–121 |
| FFT stealth 8-band o12 | 6 | 0.542 | 0.567 | 0.493 | 1,097–2,973 | −44.0…−37.2 | 98–108 |
| FFT stealth 12-band o12 | 6 | 0.528 | 0.535 | 0.520 | 1,603–4,370 | −44.8…−38.6 | 93–118 |
| width jabba 12-band o12 (control) | 6 | 1.000 | 1.000 | 0.989 | 1,392–3,545 | −39.0…−31.0 | — |

**Stealth survives multiband.** Pooled AUC 0.514–0.548 across both
channels and 4/8/12 bands, vs 1.000 for forced modes at the same
geometry and 0.570 for single-band lukeskywalker, 0.541 for darthvader.
Center bin |Δ|<0.1 dB barely moves (width 12-band clean 0.0216 →
embedded 0.0219; jabba control 0.0216 → 0.0000), because touch-only
flips preserve the natural magnitude distribution and no chaff forces
the remaining candidates to a spike magnitude.

Honest bounds:

- Payload is 216 framed bits, band-major slot order: desired slots
  concentrate in the lowest 1–3 active bands (bands_touched recorded
  per track in the results JSON). A payload filling more of the
  1,392–4,370-bit capacity touches more bands and more pairs; AUC at
  full capacity is unmeasured.
- 6-track corpus, 30 s segments: AUC ±~0.03 is noise territory. Claim
  is "near chance, same class as single-band stealth", not a ranking
  among 4/8/12.
- Stealth remains fragile (guard-none: codec/rides/dither kill it, as
  measured single-band). This is the undetectable-but-fragile corner.

## Unknown-geometry adversary

True embedding: 12-band order12 floor250. Adversary extracts features
at wrong geometry and (a) trains+tests LOTO at that wrong geometry,
(b) transfer: trains pooled features at true geometry, tests pooled at
wrong geometry (pooled dimension is geometry-independent).

| true embedding | adversary geometry | AUC pooled (train+test wrong) | AUC full | AUC transfer (train true → test wrong) |
|---|---|---:|---:|---:|
| width stealth 12 | 1 band | 0.485 | 0.485 | 0.505 |
| width stealth 12 | 8-band o4 | 0.501 | 0.497 | 0.510 |
| width stealth 12 | 12-band o4 | 0.495 | 0.515 | 0.518 |
| width stealth 12 | 12-band o12 floor100 | 0.512 | 0.532 | 0.502 |
| width stealth 12 | 16-band o12 | 0.505 | 0.515 | 0.492 |
| FFT stealth 12 | 1 band | 0.484 | 0.485 | 0.503 |
| FFT stealth 12 | 8-band o4 | 0.512 | 0.496 | 0.522 |
| FFT stealth 12 | 12-band o4 | 0.526 | 0.535 | 0.529 |
| FFT stealth 12 | 12-band o12 floor100 | 0.516 | 0.523 | 0.536 |
| FFT stealth 12 | 16-band o12 | 0.507 | 0.516 | 0.518 |
| width jabba 12 (control) | 1 band | 0.611 | 0.609 | 0.528 |
| width jabba 12 (control) | 8-band o4 | 0.786 | 0.815 | 0.512 |
| width jabba 12 (control) | 12-band o4 | 1.000 | 1.000 | 0.743 |
| width jabba 12 (control) | 12-band o12 floor100 | 0.967 | 0.982 | 0.641 |
| width jabba 12 (control) | 16-band o12 | 0.973 | 0.988 | 0.646 |

Reading: stealth is near chance at every adversary geometry including
the true one, so geometry secrecy adds nothing measurable there — it
was already undetectable. For forced jabba, wrong geometry degrades
detection (1.000 → 0.611 at 1 band, 0.786 at 8-band o4) but does not
eliminate it when the adversary guesses close (12-band o4 still 1.000
train+test wrong; floor100/16-band ≥0.967). Transfer (train true, test
wrong) degrades jabba more (0.512–0.743). Geometry secrecy is a real
but partial defense for detectable modes; the stealth modes don't
need it. That motivated implementing it anyway: defense in depth, and
it raises the adversary's search space for any future statistic.

## Key-derived geometry in deathstar.py (`--geometry key`)

Implemented 2026-12-15, width channel:

- Seed: HMAC-SHA256(key, `geometry-v1`), deterministic PRNG stream.
- bands ∈ {8, 10, 12}; floor log-uniform 200–400 Hz, below-floor
  component untouched — nothing below 200 Hz is ever modulated above
  4 bands (also enforced for fixed geometry: `--bands > 4` requires
  `--floor-hz >= 200`).
- Interior log edges jittered ±15% multiplicative, projected onto
  min successive-edge ratio 1.25 (floor and 16 kHz top included).
- Crossover order ∈ {8, 12}; window ∈ {80, 100, 125} ms.
- Explicit `--bands/--floor-hz/--order/--win-ms` override individual
  derived values (overriding bands or floor drops jittered edges to
  plain log-spaced). Same key re-derives identical geometry at
  extract; no geometry parameters travel with the file.
- Derivation constraints verified over 2,000 keys (bands/order/window
  near-uniform over the 18 combinations, floor in range, edge ratios
  ≥1.25). Example: `rebellion-key` → 10 bands, floor 377.0 Hz,
  order 8, 100 ms.
- Round-trip verified on bailetaraan: lukeskywalker `--geometry key`
  embed/extract exact on digitalghost-master (capacity 1,235 bits)
  and golden-master (1,985 bits); wrong key fails cleanly
  (DECODE FAILED, exit 1) on both. API round-trips on
  digitalghost-master across derived geometries: lukeskywalker 6/6
  keys (8–12 bands, floor 223–382 Hz, order 8/12, window 80–125 ms,
  capacity 772–1,714 bits, null −50.0…−45.3 dB rel, wrong key → None
  every time), jabba 1/1, bobafett 3/4 — bobafett with `geo-key-2`
  (8 bands, floor 312 Hz, order 12, 80 ms, jittered edges) failed
  verify-and-repair convergence/self-decode, while the fixed-geometry
  equivalent (plain log edges, same bands/floor/order/window) passed.
  Guard+tuned-chaff repair at some jittered geometries is a measured
  failure boundary; stealth geometry round-tripped every key tried.

```
deathstar.py embed in.wav --preset lukeskywalker --geometry key \
  --key K --message '...' --out out.wav
deathstar.py extract out.wav --preset lukeskywalker --geometry key --key K
```

Unmeasured: AUC of key-geometry embeddings themselves (expected same
class as fixed-geometry stealth by the unknown-geometry table, since
the adversary's best fixed guess is a wrong geometry), MP3/ride
survival at derived geometries, FFT-channel key geometry (FFT stealth
is still probe code, not in deathstar.py).
