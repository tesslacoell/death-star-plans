# Other public methods vs our adversary suite (2026-12-17)

Question (Tess): measure other methods against our testing suite.
No LSB (Tess boundary). Public literature methods only, own
implementations in `other_methods_bench.py`:

- **spread_spectrum** — Cox et al. additive PN, alpha=0.04 of block RMS,
  0.25 s chips, correlation decode, keyed PN.
- **patchwork** — Bender et al. pseudorandom sample pairs, delta=0.05
  global RMS, 2000 pairs per 0.25 s block, keyed positions.
- **echo_hiding** — Gruhl/Bender single echo, alpha=0.15, delays
  0.8/1.6 ms, 0.5 s segments, cepstrum decode. Classic form is keyless.
- **phase_coding** — Bender et al. classic: bits in first-segment
  (32768-sample) bin phases +-pi/2, delta propagated to all segments.
  Keyless, rectangular segments.
- **block_qim** — Chen-Wornell dither modulation on 0.25 s block
  log-RMS, step 0.5 dB, keyed dither.

Protocol identical to chaff/jitter suites: 18 carriers (median 238 s,
mean 230 s), fresh 18 B payload+key per track (sliceB pairing),
216-bit framed payload = 54.4 framed bits/min at median duration.
Adversary: all_known features (ratio/autocorr/spectral/boundary/xchan),
seg30 LOTO logreg/RF/ExtraTrees/HGB, whole-track logreg, album-5
unpaired aggregation from segment scores. Robustness: quant16,
gain -5.7 dB, mono fold, MP3 320/128 (ffmpeg, correlation re-sync
before decode — generous sync bound). Exact decode = CRC frame exact,
no ECC, so 1 bit error fails exact.

## Table-ready results

| method | slot bits/min | seg30 AUC | whole AUC | album5u AUC | null med dB | clean exact | wrong-key |
|---|---|---|---|---|---|---|---|
| spread_spectrum | 240 | 0.785-0.899 | 0.835 | 0.993-1.000 | -34.4 | 18/18 | 0/18 |
| patchwork | 240 | 0.817-0.889 | 0.781 | 0.999-1.000 | -36.9 | 13/18 (biterr med 0, max 3) | 0/18 |
| echo_hiding | 120 | 0.858-0.896 | 0.860 | ~1.000 | -20.0 | 11/18 (biterr med 0, max 12) | keyless |
| phase_coding | ~16384 bits/segment | 0.953-0.964 | 0.880 | 1.000 | -4.4 | 18/18 | keyless |
| block_qim | 240 | 0.712-0.772 | 0.832 | 0.973-0.998 | -41.8 | 18/18 | 0/18 |
| **sith (reference, prior)** | ~82 cap bits/min | **0.510-0.555** | ~0.48-0.61 agg | **0.525-0.732** | -34.4 | 17/17 embedded | 0 |
| **width12 perm+bal (reference, prior)** | 62 framed bits/min | **0.495 sign-aware** | 0.444 | unmeasured | -49.0 | 216-bit frame | 0 |

Robustness exact-decode /18 (bit-error median in results JSON):

| method | quant16 | gain -5.7 dB | mono | MP3 320 | MP3 128 |
|---|---|---|---|---|---|
| spread_spectrum | 12 | 18 | 18 | 16 | 12 |
| patchwork | 13 | 13 | 13 | 8 | 0 |
| echo_hiding | 9 | 11 | 11 | 7 | 0 |
| phase_coding | 15 | 18 | 18 | 15 | 12 |
| block_qim | 10 | 0 | 0 | 9 | 0 |

## Reading

- **None of the five classic methods is stealthy against our suite.**
  Best is block_qim seg 0.712-0.772, then spread_spectrum
  0.785-0.899. Album aggregation is ~0.97-1.00 for all five, vs sith
  0.525-0.732. At comparable null (spread_spectrum -34.4 dB = sith
  -34.4 dB), seg AUC 0.79-0.90 vs sith 0.51-0.56: the stealth gap is
  the sign/balance machinery, not loudness.
- Robustness is the classic methods' home turf: spread_spectrum
  survives gain/mono fully and MP3-128 12/18 exact (biterr med 0),
  where sith decode dies under processing. Pick-two frontier holds:
  classic SS = robust + capacity, detectable; sith = stealth, fragile.
- block_qim is quietest (-41.8 dB) and least detectable of the five,
  but gain/mono/MP3-128 kill it outright (lattice shift; biterr
  216/216 under -5.7 dB gain).
- echo_hiding and phase_coding classic forms are keyless (anyone
  decodes) and loud (-20.0 / -4.4 dB null). Phase capacity is
  nominal only; null makes it a watermark, not stego, at this form.
- Exact-decode counts are CRC-strict with no ECC; several methods sit
  at biterr med 0 with a few tracks at 1-3 errors (patchwork clean
  13/18 exact, max 3 bit errors). ECC would close most of that gap
  at capacity cost; not measured here.

## Bounds

Own implementations at single literature-typical strengths, not
tuned per method and not the best published variants (no psychoacoustic
masking, no ECC, no bipolar/time-spread echo kernels, no audiowmark
FFT-patchwork with convolutional coding, no neural methods —
AudioSeal/WavMark/SilentCipher unmeasured, no torch on bailetaraan).
Strength sweep per method would move each row along its own
null/AUC/robustness frontier; single-point comparison only.
n=18 carriers, LOTO, fixed hyperparams, adversary-scoped lower
bounds, no data-rich CNN adversary. MP3 rows include correlation
re-sync. Phase-coding null reflects classic rectangular-segment
form; windowed variants trade decode reliability (pilot: STFT form
failed clean decode 37-64 bit errors).
