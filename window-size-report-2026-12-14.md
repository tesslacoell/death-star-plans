# Window-size sweep — 2026-12-14

100 ms was arbitrary; swept 25/50/100/200/250/500 ms on White Lines
premaster, Golden master, Sabrina premaster, Innocente master.
Payload 7 bytes (128 framed bits), key rebellion-key. Schemes: threshold
weak/strong (peak/max, band ±3 dB, density 1/4), differential weak
ratio 1.5, differential strong tuned, differential stealth
(preserve-flips guard-none). Script window_sweep.py; raw JSON per range.
Classifier: LOTO logistic, 30 s segments, features at the swept window
(4 tracks only — smaller than 8-track runs; AUCs at windows with encode
failures are contaminated by clean fallbacks, flagged *).

## Capacity (bits, range across 4 tracks)
| win | threshold | differential |
|---|---|---|
| 25ms | 1198-2964 | 1752-3250 |
| 50ms | 637-1574 | 769-1593 |
| 100ms | 357-839 | 342-780 |
| 200ms | 210-450 | 169-429 |
| 250ms | 181-365 | 140-354 |
| 500ms | 97-186 | 88-186 |

500 ms cannot carry a 7-byte framed payload on Golden/Sabrina
(capacity 88-100 < 128 bits) — capacity failure, all schemes.

## Decode / robustness
- Threshold weak+strong: bit-exact at every window where capacity fits
  (all except Golden/Sabrina 500 ms).
- Differential weak 1.5 + MP3 320k: PASS all tracks at 100/200/250 ms
  and White Lines/Innocente 500 ms. FAILURES at small windows are
  encoder verify-and-repair non-convergence, not decode: Sabrina 25+50 ms,
  Innocente 50 ms. Golden/White Lines pass 25/50 ms incl. MP3.
- Differential strong tuned + ride ±2 dB/60 s: PASS wherever encode
  converged (Sabrina 25 ms and Innocente 50 ms repair failures; 500 ms
  capacity failures Golden/Sabrina).
- Differential stealth: bit-exact at every window/track where capacity
  fits, including 25 ms — payload-only footprint avoids repair stress.

## Null (dBFS, range across tracks)
| win | thr weak | thr strong | diff weak1.5 | diff strong | diff stealth |
|---|---|---|---|---|---|
| 25 | -41.5..-29.7 | -38.9..-26.7 | -45.8..-30.3 | -48.2..-33.2 | -66.2..-52.1 |
| 50 | -41.7..-30.6 | -39.1..-26.9 | -45.9..-31.9 | -48.3..-34.8 | -61.7..-48.7 |
| 100 | -42.2..-31.9 | -39.6..-27.6 | -45.8..-30.5 | -48.0..-32.8 | -57.6..-47.7 |
| 200 | -42.7..-33.2 | -40.1..-28.3 | -45.7..-30.5 | -48.1..-34.1 | -57.8..-47.4 |
| 250 | -42.8..-33.5 | -40.3..-28.1 | -46.1..-30.5 | -48.0..-33.5 | -54.6..-46.9 |
| 500 | -43.4..-34.1 | -40.8..-30.5 | -45.6..-30.6 | -48.5..-35.0 | -61.1..-52.4 |

Nulls are remarkably window-insensitive for threshold/differential
strong (within ~1-2 dB across 25-500 ms); stealth null improves at
small windows (more candidate pairs, same payload footprint spread
thinner) and at 500 ms on Innocente.

## Classifier AUC (clean vs variant, 4-track LOTO)
| win | diff strong tuned | diff stealth |
|---|---|---|
| 25 | 0.860* | 0.518 |
| 50 | 0.775* | 0.545 |
| 100 | 1.000 | 0.547 |
| 200 | 1.000 | 0.541 |
| 250 | 1.000 | 0.561 |
| 500 | 0.747* | 0.552 |

*contaminated by encode failures falling back to clean features.
Stealth stays near chance at every window. Strong tuned is trivially
detectable at 100-250 ms; lower AUCs at 25/50/500 partly reflect
failures and fewer pairs per segment, not proven stealth.

## Findings
- 100 ms is a good default, not magic: 200-250 ms matches it on
  null/robustness with ~half capacity; 50 ms doubles capacity with
  similar nulls but repair convergence starts failing on some carriers;
  25 ms quadruples capacity, stealth nulls improve ~5-9 dB, but
  differential repair fails more often.
- Window size mainly trades capacity vs encoder convergence, not
  audibility (null) or codec/ride survival where encode succeeds.
- MP3 320k survival (diff weak 1.5) is window-insensitive 25-500 ms
  where encode converges.
- A/B on Mac ~/Documents/dynstego-listenability-detection/:
  sabrina differential strong 50ms (null -41.7), 200ms (-42.2),
  500ms (-40.8, 2-byte payload — 7-byte exceeds capacity), native
  48k, verified decode.
