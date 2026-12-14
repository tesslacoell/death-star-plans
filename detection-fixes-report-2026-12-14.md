# Detection fixes sweep — differential strong, 2026-12-14

Same classifier/method as steganalysis-classifier-2026-12-14.md (leave-one-
track-out logistic regression, 30 s segment features, 8-track corpus).
Payload for sweep: 7 bytes (128 framed bits) so density 1/4 fits all tracks.
Density 1/8 capacity is 67-196 bits and 1/16 is 33-98 bits; framing alone is
72 bits, so 1/8+ cannot carry a framed payload on most tracks. Note density
only shrinks footprint with chaff=none/payload-only; tuned chaff forces all
candidates regardless of density. Script: detection_fixes_sweep.py; raw:
detection-fixes-results.json. All variants decode bit-exact 8/8.

| Variant | AUC | mean null | center bin | spike@3 |
|---|---|---|---|---|
| baseline tuned d2 floor0.3 | 1.000 | -37.6 | 0.001 | 0.086 |
| none d2 | 1.000 | -40.6 | 0.192 | 0.086 |
| none d4 | 0.999 | -43.4 | 0.287 | 0.086 |
| none floor0.15 | 0.999 | -41.1 | 0.192 | 0.086 |
| none floor0.05 | 0.982 | -41.7 | 0.247 | 0.086 |
| none untruncated | 0.986 | -43.7 | 0.389 | 0.086 |
| tuned floor0.05 | 1.000 | -38.7 | 0.107 | 0.086 |
| none guard-sampled | 0.998 | -39.8 | 0.192 | 0.002 |
| none guard-none | 0.963 | -40.7 | 0.203 | 0.002 |
| none touch-flips-only | 0.998 | -42.0 | 0.291 | 0.086 |
| kitchen d2 (none+floor.05+guard-sampled+flips+payload-only) | 0.876 | -45.2 | 0.373 | 0.002 |
| kitchen d4 | 0.897 | -45.4 | 0.372 | 0.002 |
| kitchen untruncated | 0.872 | -46.0 | 0.393 | 0.002 |
| kitchen guard-none | 0.548 | -50.5 | 0.404 | 0.002 |
| preserve-flips guard-sampled | 0.857 | -45.5 | 0.389 | 0.002 |
| preserve-flips guard-none | 0.541 | -49.3 | 0.400 | 0.002 |

Clean center bin mean 0.400 (masters ~0.52-0.69, premasters 0.03-0.05).

## Findings

- Single fixes barely move AUC (0.96-1.00). The guard band is the dominant
  leak once center hole is partially filled: removing it entirely (with
  kitchen/preserve combos) drops AUC to 0.54-0.55, near chance (0.5) and
  well below threshold strong 0.754. Guard-sampled softening alone is not
  enough (0.86-0.88 in combos) — guard-zone depletion remains.
- Touch-only-flips (prefer naturally-matching pairs: leave pairs whose
  natural sign already equals desired bit untouched; decoder-derivable
  because selection is unchanged) + payload-only forcing shrinks footprint
  to ~half the payload pairs and improves null ~5-13 dB.
- Preserve-flips (flip sign, keep natural |ratio|) preserves histogram.
- Cost: stealth variants are fragile. Preserve-guard-none and kitchen-
  sampled fail most gain rides (0.5-6 dB) and 16-bit dither on Golden
  (small/near-zero magnitudes erased; no guard band to stop candidate
  drift). Stealth vs robustness trade directly, again: guard band buys
  ride survival at detectability cost.
- Capacity unchanged by fixes except density: d2 268-785 bits, d4 134-392.

## A/B listenability

New directory on Mac: ~/Documents/dynstego-listenability-detection/
Sabrina premaster + Innocente master x clean / baseline-tuned /
kitchen-sampled / preserve-guard-none, native rates, verified decode.
Nulls: Sabrina -41.5 / -46.6 / -52.3; Innocente -32.8 / -43.3 / -47.8.
