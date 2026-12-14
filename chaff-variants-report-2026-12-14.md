# Chaff-correlation variants — differential strong, 2026-12-14

Problem: Markov chaff P(stay)=0.7 gave candidate-pair sign autocorrelation
0.16–0.28 vs clean −0.06…−0.005. Three fixes tested (Tess: test all three;
listenability may improve too). All decode bit-exact, msg 18 B, key
rebellion-key. Spike = fraction candidate pairs |ratio| within 0.02 dB of
1.0 dB; autocorr = lag-1 autocorrelation of candidate-pair ratio signs.

| Track | Variant | Cap | Null | Spike (clean) | Autocorr (clean) |
|---|---|---|---|---|---|
| whitelines-premaster | markov (baseline) | 629 | −48.1 | 0.029 (0.022) | 0.274 (−0.058) |
| | 1 tuned Markov | 629 | −48.1 | 0.029 | −0.038 |
| | 2 carrier-sampled | 629 | −48.1 | 0.030 | 0.080 |
| | 3 no forced chaff | 629 | −51.0 | 0.023 | 0.067 |
| golden-master | markov | 417 | −34.7 | 0.037 (0.007) | 0.208 (−0.041) |
| | 1 tuned | 417 | −34.6 | 0.038 | −0.007 |
| | 2 carrier | 417 | −34.6 | 0.034 | 0.005 |
| | 3 none | 417 | −37.6 | 0.020 | 0.086 |
| sabrina-premaster | markov | 342 | −42.1 | 0.018 (0.019) | 0.155 (−0.021) |
| | 1 tuned | 342 | −41.7 | 0.018 | −0.043 |
| | 2 carrier | 342 | −41.6 | 0.018 | 0.052 |
| | 3 none | 342 | −45.1 | 0.019 | 0.066 |
| innocente-master | markov | 780 | −32.8 | 0.025 (0.004) | 0.276 (−0.005) |
| | 1 tuned | 780 | −32.8 | 0.024 | −0.005 |
| | 2 carrier | 780 | −32.9 | 0.024 | −0.033 |
| | 3 none | 780 | −35.8 | 0.014 | 0.070 |

## Findings
- **Variant 1 (tuned Markov) fixes autocorrelation best**: P(stay) set from
  measured clean autocorr, (ac+1)/2 ≈ 0.47–0.50 — signs slightly alternate,
  direction was wrong at 0.7, not just magnitude. Residual |Δac| ≤ 0.034.
- **Variant 3 (no forced chaff) is quietest by ~3 dB null on every track**
  and best spike on masters, but autocorr sits at +0.07 consistently —
  message pairs themselves carry slight correlation; untouched chaff
  doesn't mask it. Listenability candidate (Tess ears to judge).
- Variant 2 (carrier-sampled) middling on both metrics; shuffle destroys
  the correlation it was meant to preserve.
- MP3 320k on Golden: all variants FAIL (strong small sampled ratios;
  chaff choice doesn't change codec survival — consistent with earlier).
- Capacity unchanged across variants.
- Listenability files on Mac: sabrina/innocente `-differential-chaff1/2/3.wav`
  (tuned/carrier/none), native rates, verified decode; native nulls match.
