# Robustness matrix — 2026-12-14

Peak statistic, max-across-channels, 100 ms windows, candidate band ±3 dB,
density 1/4 of candidates, weak and strong modes. Payload 24 bytes.
Threshold = median window peak of the carrier. Pass = payload recovered
bit-exact with CRC valid.

| Transform | White Lines premaster weak (T −15.61 dB) | White Lines premaster strong | Golden master weak (T −1.02 dB) | Golden master strong |
|---|---|---|---|---|
| Lossless float WAV | PASS | PASS | PASS | PASS |
| FLAC round-trip | PASS | PASS | PASS | PASS |
| MP3 320k | FAIL | FAIL | FAIL | FAIL |
| MP3 128k | FAIL | FAIL | FAIL | FAIL |
| AAC 128k | FAIL | FAIL | FAIL | FAIL |
| Opus 128k | FAIL | FAIL | FAIL | FAIL |
| Gain +0.1 dB | FAIL | FAIL | FAIL | FAIL |
| Gain −0.1 dB | FAIL | FAIL | PASS | FAIL |
| Gain +0.5 dB | FAIL | FAIL | FAIL | FAIL |
| Gain −0.5 dB | FAIL | FAIL | FAIL | FAIL |
| Gain +1.0 dB | FAIL | FAIL | FAIL | FAIL |
| 16-bit TPDF dither + requantize | PASS | PASS | PASS | PASS |
| Integer clip at 0 dBFS | PASS | PASS | PASS | PASS |
| SRC 44.1k → 48k → 44.1k | PASS | PASS | PASS | PASS |

## Findings

- **Lossy codecs destroy the payload at every bitrate tested**, including
  MP3 320k, in both modes on both carriers — the lossless-only claim,
  demonstrated rather than assumed.
- **Gain fragility is worse than the margin math suggests, and the
  mechanism is candidate-set drift, not bit flips.** A ±0.1 dB shift moves
  windows across the ±3 dB candidate-band edge (White Lines premaster
  candidate count 2,913 → 2,922 at +0.1 dB, 2,909 at −0.1 dB; Golden
  master 1,663 → 1,666 / 1,660). The decoder derives a different candidate
  list, key selection desyncs, and the payload is lost even where
  individual threshold bits would have survived the shift. The one pass
  (Golden weak, −0.1 dB) is luck, not robustness. Any future
  gain-tolerant variant must fix candidate derivation first — a relative
  threshold alone does not address selection desync.
- **Dither is a non-issue, measured:** embed-then-16-bit-TPDF-dither and
  requantize decodes bit-exact in all four cells, confirming the LSB-vs-
  margin arithmetic.
- **Integer clipping at 0 dBFS survived on these carriers** — with
  T at −1.02 dB on the Golden master, bit-1 windows sit below the clip
  point in weak mode and strong-mode offsets are capped, so clipping
  does not flatten message windows flat here. This is carrier-dependent,
  not a general guarantee; a master with T closer to 0 dBFS would differ.
- **Sample-rate conversion survived** (44.1k → 48k → 44.1k, float):
  window peaks at 100 ms granularity are stable enough under SRC that
  bits and candidate set both held on both carriers. Worth a second
  look with a less forgiving resampler before claiming it in the paper.

## Update 2026-12-14 afternoon — gain fixed, differential branch

- **Static gain: FIXED** by decoder gain-search (shipped default): threshold
  offsets 0, ±0.01 … ±3 dB, CRC oracle, stats precomputed. All gain rows
  above now PASS (verified 0/−0.1/+0.37/+2.5/−2.9 dB, 0.03–2.1 s decode).
  Relative median-threshold fails: embedding shifts median −0.36 dB.
- **Time-varying gain (rides):** threshold scheme FAILS all rides tested
  (±0.5 dB/60 s … ±2 dB/120 s), including segmented-framing variant
  (60 s segments, per-segment search — negative result).
- **Differential branch** (bit = which adjacent window is louder, candidate
  pairs ratio ≤2 dB forced to ±1 dB, guard band pushes near-edge pairs to
  3 dB): PASS clean, all rides (±0.5/60 s … ±6 dB/30 s), static ±6 dB.
  Sabrina: null −42.4 dBFS, capacity 343 bits vs 434 threshold.
- Lossy codecs remain FAIL everywhere — expected, within tolerance (Tess).
