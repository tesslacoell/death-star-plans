# Reproducibility run, different file set — 2026-12-15

Overnight check on carriers outside the original 8-track corpus:
the 6 other-artists tracks (Caustic, Heatsync, MALE TEARS, Neon
Funeral, Hyperestis, MATT HART — previously used only for
threshold/differential dynamics) plus 6 unused sibling tracks from
the same albums, never embedded before. Originals on exposurekills
`/Volumes/Music`, copies in `~/dynstego/repro-corpus/` on bailetaraan;
all compute on bailetaraan. Payload "Death Star plans!!", key
rebellion-key. Code `reproducibility.py`, raw results
`reproducibility-results.json`. Nulls here are relative
(RMS error / RMS signal, dB) — width/FFT nulls match earlier reports'
convention; dynamics nulls are NOT comparable to the earlier absolute
dBFS figures (relative reads ~10 dB louder on these masters).
MP3: ffmpeg libmp3lame 320k joint stereo, decode at offset 0
(ffmpeg trims encoder delay); lag-aligned decode also failed wherever
offset 0 did. Rides: sinusoidal gain, ±2 dB/60 s and ±6 dB/30 s.

## Pass rates vs original measurements

| config | fresh set (12) | original |
|---|---|---|
| stormtrooper clean | **12/12** | 8/8 own + 6/6 other-artists |
| stormtrooper MP3 320k | **12/12** | 8/8 own + 6/6 other-artists |
| darthvader clean | **12/12** | 8/8 own (stealth AUC 0.541) |
| grandmoff clean | **12/12** | 8/8 own |
| grandmoff ride ±2 dB/60 s | **11/12** | pass (Sabrina/corpus spot checks) |
| grandmoff ride ±6 dB/30 s | **4/12** | pass on the carrier(s) tested |
| bobafett 12-band o12 clean | **12/12** | 6/6 corpus (AUC round) |
| bobafett 12-band o12 MP3 320k | **10/12** | single-band 4/4 joint; 8-band Sabrina pass |
| fftband 16-band o12 clean | **12/12** | 5/6 corpus, 2/2 Golden+Sabrina |
| fftband 16-band o12 MP3 320k | **0/12** | mostly fail (scattered passes at lower counts) |

## Per-track

| track | group | sr/dur | storm cap/null/MP3 | darth cap/null | grand null/ride2/ride6 | bob12 cap/null/MP3 | fft16 cap/null/conv/drift |
|---|---|---|---|---|---|---|---|
| Caustic – Buggy | other | 48k/213s | 450/−20.8/PASS | 422/−31.5 | −23.4/PASS/FAIL | 1993/−28.1/PASS | 2728/−21.7/no/22 |
| Heatsync – Continuum | other | 44.1k/269s | 610/−21.1/PASS | 591/−39.0 | −23.5/PASS/FAIL | 3282/−33.0/PASS | 4648/−29.0/no/2 |
| MALE TEARS – Talk to Me | other | 44.1k/256s | 417/−21.2/PASS | 375/−32.6 | −23.4/PASS/PASS | 2697/−34.1/PASS | 4179/−23.3/no/2 |
| Neon Funeral – Avolition | other | 48k/129s | 315/−21.2/PASS | 311/−40.3 | −24.2/PASS/FAIL | 2156/−31.5/PASS | 3075/−26.0/no/1 |
| Hyperestis – O Diva | other | 44.1k/211s | 375/−21.1/PASS | 344/−30.9 | −23.2/PASS/FAIL | 2172/−35.3/PASS | 3860/−28.6/no/1 |
| MATT HART – DECIMATE | other | 44.1k/263s | 567/−20.7/PASS | 543/−33.2 | −23.1/PASS/PASS | 4020/−37.0/PASS | 5442/−29.6/yes/1 |
| Caustic – Hold That Tiger | unused | 48k/213s | 432/−20.1/PASS | 395/−31.8 | −23.0/PASS/FAIL | 2913/−40.4/FAIL | 3199/−33.1/no/4 |
| Heatsync – Far Beyond | unused | 44.1k/209s | 476/−21.0/PASS | 449/−35.5 | −23.9/PASS/PASS | 3660/−31.2/PASS | 5623/−27.3/no/7 |
| MALE TEARS – Leave it Alone | unused | 44.1k/260s | 444/−21.1/PASS | 394/−32.5 | −23.4/PASS/FAIL | 3200/−33.3/PASS | 4193/−28.7/yes/0 |
| Neon Funeral – High Tech Low Life | unused | 48k/170s | 409/−21.0/PASS | 405/−37.9 | −24.5/FAIL/FAIL | 2664/−32.5/FAIL | 3876/−26.5/no/0 |
| Hyperestis – Safe House | unused | 44.1k/240s | 514/−20.4/PASS | 485/−32.2 | −23.1/PASS/FAIL | 3108/−34.9/PASS | 4741/−28.4/no/3 |
| MATT HART – I AM OVERLORD | unused | 44.1k/250s | 495/−19.9/PASS | 437/−29.0 | −22.1/PASS/PASS | 4101/−34.8/PASS | 4982/−26.6/no/1 |

Clean decode was 12/12 in every config (not repeated per cell).

## Findings

- **Headline claims reproduce.** Stormtrooper MP3 320k 12/12 on
  carriers it had never seen (26/26 across all sets to date),
  darthvader/grandmoff clean 12/12, bobafett-12 clean 12/12,
  fft16 clean 12/12. Nothing is fitted to Tess's mastering signature
  or to the original corpus.
- **Grandmoff ride claim needs bounding.** ±2 dB/60 s: 11/12 (Neon
  Funeral – High Tech Low Life fails). ±6 dB/30 s: only 4/12. The
  earlier "all rides pass" was measured on few carriers; at ±6 dB/30 s
  the ride slope across a 200 ms pair (~0.25 dB) plus candidate-band
  drift breaks most carriers. Ride-proof = ±2 dB/60 s class, not
  arbitrary. Recorded as a correction, not a footnote.
- **Bobafett-12 MP3 is strong but not guaranteed:** 10/12 (Caustic –
  Hold That Tiger, Neon Funeral – High Tech Low Life fail; lag
  alignment does not rescue). Multiband width MP3 survival is
  carrier-dependent where single-band was 4/4.
- **FFT16 clean decode 12/12 here vs 5/6 on own corpus** — the
  Innocente failure is carrier-specific, not a hard frontier; but
  convergence remains rare (2/12 formal), drift 0–22, max gains to
  21 dB, nulls −21.7…−33.1. Decodes, untidily. MP3 0/12 confirms
  FFT bands are a lossless-only channel at jabba forcing.
- Capacities scale as before: dynamics 311–610 bits, bobafett-12
  1,993–4,101, fft16 2,728–5,623 per track on commercial masters.
