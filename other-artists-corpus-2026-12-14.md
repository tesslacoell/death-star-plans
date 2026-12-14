# Other-artists corpus — 2026-12-14

Corpus-bias check: both schemes on lossless carriers NOT produced by Tess,
from `/Volumes/Music` on exposurekills, native sample rates, originals in
place. Message `Death Star plans!!` (18 B), key `rebellion-key`.
Threshold: peak/max, T = median window peak, candidate band ±3 dB,
density 1/4. Differential: density 1/2 of candidate pairs; weak ratio
1.5 dB (cand 2.5, guard 3.5); strong chaff=tuned (default ratio params).
Pass = payload recovered bit-exact, CRC valid.

| Track | sr | dur | clean peak | median T | thresh cand/cap bits | thresh weak null/peak | thresh strong null/peak | diff cand(r1.5)/cap bits | diff weak1.5 null/peak | MP3 320k | diff strong-tuned null/peak |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Caustic – Buggy | 48k | 213.0s | −1.00 | −1.12 | 1688/422 | PASS −30.6/−0.62 | PASS −28.1/−0.58 | 940/470 | PASS −31.6/−0.25 | PASS | PASS −34.2/−0.10 |
| Heatsync – Continuum | 44.1k | 268.8s | −1.00 | −1.00 | 2176/544 | PASS −31.7/−0.50 | PASS −26.5/−0.34 | 1237/618 | PASS −30.0/−0.25 | PASS | PASS −32.4/−0.10 |
| MALE TEARS – Talk to Me | 44.1k | 255.7s | −0.22 | −0.36 | 1992/498 | PASS −31.3/+0.14 | PASS −28.0/+0.14 | 835/417 | PASS −32.2/+0.50 | PASS | PASS −34.4/+0.64 |
| Neon Funeral – Avolition | 48k | 129.3s | −0.11 | −0.13 | 1226/306 | PASS −32.5/+0.37 | PASS −28.0/+0.41 | 632/316 | PASS −29.5/+0.63 | PASS | PASS −32.5/+0.77 |
| Hyperestis – O Diva | 44.1k | 211.0s | −0.99 | −1.35 | 1596/399 | PASS −31.7/−0.85 | PASS −28.5/−0.63 | 754/377 | PASS −32.6/−0.25 | PASS | PASS −34.7/−0.11 |
| MATT HART – DECIMATE | 44.1k | 263.3s | −0.50 | −0.75 | 2115/528 | PASS −31.1/−0.25 | PASS −29.0/−0.27 | 1144/572 | PASS −31.3/+0.25 | PASS | PASS −33.7/+0.40 |

## Findings

- **Generalizes.** 6/6 other-artist carriers decode bit-exact in all four
  configurations; differential weak ratio 1.5 survives MP3 320k round-trip
  on 6/6. The scheme is not fitted to Tess's mastering signature.
- **Median T clusters −0.13…−1.35 dB** across other engineers' masters —
  same ceiling-dense regime as Tess's masters (−1.02 typical). Threshold
  capacity 306–544 bits, differential 316–618 bits per track.
- **Nulls in family with own-corpus results:** threshold weak −30.6…−32.5,
  threshold strong −26.5…−29.0, differential weak1.5 −29.5…−32.6,
  differential strong-tuned quietest at −32.4…−34.7.
- **Peaks over 0 dBFS appear** where clean peak is already near ceiling
  (MALE TEARS, Neon Funeral, MATT HART differential) — guard-band pushes
  and bit-1 windows exceed 0; float delivery required for those carriers,
  consistent with earlier master findings. Caustic/Heatsync/Hyperestis
  (clean peak ≈ −1 dB) stay under 0 in all modes.
- Differential candidate counts (strong band) 624–1198 pairs; no carrier
  was capacity-starved for an 18-byte payload.
