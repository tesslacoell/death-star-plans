# Could We Transmit the Plans to the Death Star Over Bandcamp?

**Short answer: yes — but only the coordinates, not the blueprints, and only in the lossless download.**

A four-minute track carries a few dozen bytes this way: a key, a hash, a
seed, a pointer. The plans themselves would need an album, and patience.
Streaming destroys the message; the FLAC/WAV download preserves it
bit-exact. Lossy codecs are not a bug in the scheme — they are its
self-destruct mechanism.

## What this is

A proof of concept for hiding a message in the *dynamics* of music —
not in LSBs, not in echo or spread spectrum, but in whether short
windows of the track sit just above or just below an exact amplitude
threshold. Selection of which windows carry message bits is keyed
(HMAC-SHA256, key transmitted out of band) and the remaining windows
carry chaff, in the spirit of Rivest's winnow-and-chaff: an analyst can
detect that *something* is embedded, but without the key the threshold
crossings are just noise.

Two encoding schemes are implemented:

- **Threshold** (`dynstego.py`) — each selected 100 ms window's peak is
  nudged to a margin above or below a threshold set at the carrier's
  median window peak. Candidate windows are restricted to a ±3 dB band
  around the threshold so quiet intros are never gain-ridden. The
  decoder searches static gain offsets (±3 dB, CRC as oracle), so
  level changes in distribution don't kill the payload.
- **Differential** — each bit is which of two adjacent windows is
  louder. Candidate pairs (peak ratio within 2 dB) are forced to a
  ±1 dB ratio; a guard band pushes near-edge pairs out to 3 dB so the
  candidate set can't drift. Gain — static or riding — cancels in the
  comparison. Quieter, more robust, ~20% less capacity.

Both have weak modes (exact fixed margins, uniform chaff — trivially
detectable, deliberately) and strong modes (distribution-matched
margins sampled from the carrier's own statistics, temporally
correlated Markov chaff, smoothed gain envelopes with verify-and-repair).

## How it works

1. Encode **after** final mastering and dither, as the last step.
   Mastering changes dynamics by nature and destroys embedded payloads;
   measured, not assumed.
2. Windows are 100 ms, statistic is window peak (RMS tested; peak wins
   on masters, where the threshold sits at the ceiling).
3. Framing is magic + length + payload + CRC32. Capacity on real
   masters runs 300–800 bits per track depending on scheme and carrier.
4. Decode needs the key and the threshold; everything else is derived
   from the received file.

## Measured results (2026-12-14)

- 8-track corpus (3 premasters, 5 masters), both schemes, weak and
  strong: bit-exact decode everywhere.
- Survives: FLAC, 16-bit TPDF dither, integer clipping, sample-rate
  conversion, static gain (threshold, via search), gain rides
  (differential, ±6 dB/30 s).
- Destroyed by: MP3/AAC/Opus at every bitrate tested, embed-then-master.
- Audibility (mastering engineer's ears): threshold-strong is audible
  to a trained ear though the music survives; differential sounds
  decent on premasters and pretty good on masters.

Full spec, robustness matrix, and corpus results are in this repo.
A paper PDF will follow. Many boffins died to bring us this information.
