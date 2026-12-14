# Differential branch — build + corpus + steganalysis, 2026-12-14

Implementation: `dynstego_differential.py`. Bit = which adjacent 100 ms window
has higher peak. Candidate pairs ratio ≤2 dB (both peaks ≥ −40 dBFS — floor
added after dither test showed quiet-intro pairs at ~3e-5 peak are swamped
by 16-bit LSB), forced geometric-mean-preserving; guard pairs 2–3 dB pushed
to 3 dB same sign. Key selects message pairs density 1/2 of candidates.
Weak: exact ±1 dB ratio, uniform chaff. Strong: distribution-matched ratio
magnitudes sampled from carrier candidate |ratio| ≥0.3 dB, cap 1.8 dB,
Markov chaff P(stay)=0.7, 1 ms gain-envelope smoothing + verify-and-repair
(message signs, candidate set, guard exclusion; loud failure).
Message "Death Star plans!!", key b'rebellion-key'. Sandbox corpus 44.1k float.

## Corpus (all decode bit-exact, weak + strong)

| Track | Capacity bits | Weak null | Strong null | Weak peak | Strong peak |
|---|---|---|---|---|---|
| whitelines-premaster | 629 | −48.7 | −48.1 | −11.08 | −11.08 |
| whitelines-master | 785 | −33.6 | −34.0 | +0.49 | +0.63 |
| digitalghost-master | 304 | −34.6 | −34.4 | −0.51 | −0.11 |
| golden-master | 417 | −35.6 | −34.7 | −0.51 | −0.11 |
| innocente-master | 780 | −33.9 | −32.8 | −0.56 | −0.17 |
| more-master | 404 | −35.6 | −35.5 | −0.51 | −0.11 |
| nightclub-premaster | 268 | −40.1 | −39.7 | −0.68 | −0.68 |
| sabrina-premaster | 342 | −42.7 | −42.1 | −2.82 | −2.82 |

Nulls dBFS. Differential strong is 6–9 dB quieter than threshold strong on
masters (Golden −34.7 vs −28.4; Innocente −32.8 vs −27.6) and ~8.5 dB
quieter on White Lines premaster (−48.1 vs −39.6). Peaks stay ≤0 dBFS on
masters except White Lines master (already +0.29 dBFS carrier).

## Robustness spot-check (White Lines premaster + Golden master)

| Transform | WL weak | WL strong | Golden weak | Golden strong |
|---|---|---|---|---|
| Static gain ±3 dB | PASS | PASS | PASS | PASS |
| Ride ±2 dB/60 s | PASS | PASS | PASS | PASS |
| 16-bit TPDF dither | PASS | PASS | PASS | PASS |
| FLAC | PASS | PASS | PASS | PASS |
| MP3 320k | PASS | PASS | PASS | FAIL |

Surprise: MP3 320 survives in 3 of 4 cells — differential ratio margins
(~1 dB) are large compared to codec peak error at 320k, unlike exact
threshold placement. Lossy survival is bitrate/codec-dependent, not a
guarantee; strong mode's small sampled ratios are the vulnerable ones.

## Steganalysis metrics

Spike = fraction candidate pairs with |ratio| within 0.02 dB of 1.0 dB.
Autocorr = lag-1 autocorrelation of candidate-pair ratio signs.

| Carrier | Clean spike/autocorr | Diff weak | Diff strong | Thresh weak | Thresh strong |
|---|---|---|---|---|---|
| White Lines premaster | 0.022 / −0.057 | 1.000 / −0.006 | 0.029 / 0.274 | 0.502 / 0.090 | 0.025 / 0.005 |
| Golden master | 0.007 / −0.045 | 1.000 / 0.030 | 0.037 / 0.208 | 0.487 / −0.015 | 0.020 / −0.004 |

Weak differential is trivially detectable (every candidate pair at exactly
1.000 dB). Strong differential matches clean spike levels (0.029/0.037 vs
0.022/0.007) — distribution matching works. Note strong sign autocorrelation
(0.27/0.21) overshoots clean (−0.06/−0.05): Markov chaff P(stay)=0.7 is too
sticky for pair-sign statistics; tune toward ~0.5 for this scheme. Threshold
strong autocorr near zero also mismatches its clean crossing autocorr
(measured separately, 0.357) — different statistic, not directly comparable.

## Listenability (Tess ears, 2026-12-14)

Sabrina differential "sounds decent"; Innocente/Golden master differential
"sounds pretty good actually" — vs threshold strong audible even at −39.6
null. Differential is the audibility winner.

## Failures found and fixed during build

- Dither destroyed Golden payload pre-fix: candidate pairs in quiet intro
  (peak ~3e-5) sign-flipped under 16-bit TPDF. Fixed with −40 dBFS pair
  peak floor (capacity cost ~2%: Golden 427→417 bits).
- Strong ratio pool clamped at 0.3 dB created a spike (median |ratio|
  exactly 0.300). Fixed by sampling only pool values ≥0.3 dB.
