# Could We Transmit the Plans to the Death Star Over Bandcamp?

**Short answer: yes — but only the coordinates, not the blueprints.
Lossless is the safe channel; one mode also survives MP3 320k.**

A four-minute track carries a few dozen bytes this way: a key, a hash, a
seed, a pointer. The plans themselves would need an album, and patience.
The FLAC/WAV download preserves the message bit-exact. Streaming bitrates
destroy it — except differential weak mode, which rides through MP3
320 kbps and is detectable by design. Mode follows the adversary.

## What this is

A proof of concept for hiding a message in the *dynamics and stereo
image* of music — two co-equal channels in one tool —
not in LSBs, not in echo or spread spectrum, but in whether short
windows of the track sit just above or just below an exact amplitude
threshold, or which of two adjacent windows is louder. Selection of
which windows carry message bits is keyed (HMAC-SHA256, key transmitted
out of band) and the remaining windows carry chaff, in the spirit of
Rivest's winnow-and-chaff: an analyst can detect that *something* is
embedded, but without the key the crossings are just noise. Detection
is not decoding.

Three encoding schemes across two channels, one unified tool
(`deathstar.py`):

- **Threshold** — each selected window's peak (or RMS) is nudged to a
  margin above or below a threshold set at the carrier's median window
  statistic. Candidate windows are restricted to a ±3 dB band around
  the threshold so quiet intros are never gain-ridden. The decoder
  searches static gain offsets (±3 dB, CRC as oracle), so level changes
  in distribution don't kill the payload.
- **Differential** — each bit is which of two adjacent windows is
  louder. Candidate pairs (peak ratio within a bound) are forced to a
  target ratio, geometric-mean preserving; an optional guard band
  pushes near-edge pairs outward so the candidate set can't drift
  under gain rides. Gain — static or riding — cancels in the
  comparison. Quieter than threshold, and the weak mode survives
  MP3 320k.

- **Width (Rancor)** — each bit is which of two adjacent windows is
  *wider* (mid/side energy ratio). Side-channel gain envelope, mid
  untouched. Single-band or multiband (log-spaced crossovers, 250 Hz
  floor, order-12 filters): 12 bands converged at ~2,300–3,000
  bits/track, 16 decodes, 20 dead. Guard-band mode survives MP3 320k
  joint stereo (M/S coding stores this channel natively); mono
  fold-down kills it cleanly. A third measured channel, FFT
  amplitude bands (`fftband_probe.py`), scales to 20 bands order-12
  before breaking at 24.

Modes: **weak** (exact fixed margins/ratios, uniform chaff —
trivially detectable, deliberately, codec-proof), **strong**
(distribution-matched magnitudes sampled from the carrier's own
statistics, chaff variants, smoothed gain envelopes with
verify-and-repair), and **stealth** (differential only: no forced
chaff, guard band off, touch-only-flips, payload-only, preserved
magnitudes — classifier AUC ~0.54, near chance, but fragile).

The original single-scheme modules (`dynstego.py`,
`dynstego_differential.py`, `rancor.py`) are kept unchanged for report-level
reproducibility. `deathstar.py` consolidates them with every measured
option exposed.

## Install

Python 3 with NumPy and SciPy only. ffmpeg is optional, for format
conversion and reproducing the codec transforms.

```sh
python3 -m venv .venv
.venv/bin/pip install numpy scipy
.venv/bin/python deathstar.py --help
```

The tool reads and writes WAV. Convert FLAC/MP3/etc. to WAV first
(`ffmpeg -i in.flac in.wav`); encode **after** final mastering and
dither, as the last step — mastering changes dynamics by nature and
destroys embedded payloads (measured, not assumed).

## Presets

Explicit options override preset values individually. Extract with the
same preset/options used to embed.

| Preset | Configuration | Use / tradeoff |
|---|---|---|
| `stormtrooper` (default) | differential weak, ratio 1.5 dB, cand 2.5, guard 3.5, density 1/2, 100 ms | Survives MP3 320k (8/8 own corpus, 6/6 other-artist); spike-detectable — the clue trail. Decoder public, key is the puzzle. |
| `darthvader` | differential stealth: chaff none, guard off, touch flips, payload-only, preserve magnitudes, density 1/2 | AUC 0.541 vs magnitude adversary; 0.63–0.69 segment / 0.79–0.82 whole-track vs sign-aware adversary. Quiet nulls; fragile to gain rides and dither. Lossless only. |
| `sith` | darthvader + sign-preservation fixes 3+2+1: compensating chaff, codeword balance, (3,2) matrix embedding | Stealthiest measured vs sign-aware adversary: segment AUC 0.50–0.55 stereo / 0.64–0.67 per-channel, whole-track 0.47–0.52 / 0.53–0.60. Capacity 2/3 of darthvader; `--preset darthvader --sign-chaff --codeword-balance` retains full capacity at slightly higher AUC. Lossless only, fragile. |
| `grandmoff` | differential strong, chaff tuned, guard on, density 1/2 | Survives static ±3 dB and gain rides; detectable (AUC 1.000). |
| `moff` | threshold strong, density 1/4, band ±3 dB, margin 0.5, gain-search ±3 dB | Most bits; stealthiest threshold mode (AUC 0.754); audible to a trained ear. Record the printed `thresh_db` for extract. |
| `jabba` | width weak, uniform chaff, density 1/2 | Detectable, MP3-fragile; multiband `--bands 8 --order 12` cap ~2,100 bits. |
| `bobafett` | width strong, tuned chaff, guard on | Survives MP3 320k joint stereo; multiband `--bands 12 --order 12` cap ~3,000 bits. |
| `lukeskywalker` | width stealth, payload-only touch-flips | AUC 0.570 single-band, 0.514 pooled at 12-band order12; quiet; codec-fragile, mono kills it. Add `--geometry key` for key-derived band geometry. |

```sh
# CTF / MP3-surviving
deathstar.py embed in.wav --preset stormtrooper --key "$KEY" \
  --message 'flag{...}' --out out.wav
deathstar.py extract out.wav --preset stormtrooper --key "$KEY"

# Stealth / grandmoff
deathstar.py embed in.wav --preset darthvader --key "$KEY" \
  --message-file msg.bin --out out.wav
deathstar.py extract out.wav --preset darthvader --key "$KEY" --out msg.bin

# Width channel (Rancor), single- and multiband
deathstar.py embed in.wav --preset bobafett --key "$KEY" \
  --message 'Death Star plans!!' --out out.wav
deathstar.py embed in.wav --preset bobafett --bands 12 --order 12 \
  --key "$KEY" --message-file plans.bin --out out.wav
deathstar.py extract out.wav --preset bobafett --bands 12 --order 12 \
  --key "$KEY"

# Capacity: note the printed thresh_db, pass it back at extract
deathstar.py embed in.wav --preset moff --key "$KEY" \
  --message 'Death Star plans!!' --out out.wav
deathstar.py extract out.wav --preset moff --key "$KEY" \
  --thresh-db -1.0159
```

Embed prints the resolved configuration, moff in bits, framed
size, threshold (threshold scheme), null level and peak. Wrong key or
mismatched options fail CRC and exit non-zero. `--key-file` and
`--message-file` take exact bytes (key file: trailing newline stripped).

## Options

All measured knobs are exposed; `deathstar.py embed --help` is the
full list. Highlights:

- `--scheme {threshold,differential,width}`, `--mode {weak,strong,stealth}`
- Width: `--bands N` (1 = classic rancor; 8/12/16 measured),
  `--geometry key` (key-derived bands 8/10/12, floor 200-400 Hz,
  jittered edges, order 8/12, window 80/100/125 ms),
  `--floor-hz 250` (below untouched), `--order 12` (crossover order;
  order 4 collapses at 12+ bands)
- `--win-ms` — window size (default 100; swept 25–500, see
  `window-size-report-2026-12-14.md`)
- `--density 1/2` / `--density-den 2` — selection density
- Differential: `--ratio-db` (candidate bound = ratio+1 and guard =
  ratio+2 unless `--cand-db`/`--guard-db` override), `--guard
  {on,off,sampled}`, `--chaff {markov,tuned,carrier,none}`,
  `--mag-floor`/`--mag-cap` (strong magnitude sampling; floor 0 =
  untruncated), `--mag-mode {sample,preserve}`, `--touch
  {all,flips}`, `--payload-only`, `--min-peak-db`
- Threshold: `--statistic {peak,rms}`, `--channels {max,per,mid}`,
  `--margin-db`, `--thresh-db` (default median-derived, printed),
  `--candidate-band-db` (default 3, or `none`), `--max-nudge-db`,
  `--gain-search-db`/`--gain-step-db` (decoder; 0 disables search)
- `--out-format {preserve,float32,float64}` — preserve keeps the input
  dtype and integer output clips at 0 dBFS (warned); float32 is
  recommended for masters whose embedded peaks exceed 0 dBFS.

## Measured results (2026-12-14)

- 8-track own corpus (3 premasters, 5 masters) + 6 other-artist
  lossless carriers: bit-exact decode in every configuration tested;
  the scheme is not fitted to one mastering signature.
- Reproducibility on 12 unseen carriers (2026-12-15,
  `reproducibility-2026-12-15.md`): stormtrooper MP3 320k 12/12,
  darthvader/grandmoff clean 12/12, grandmoff ride ±2 dB/60 s 11/12
  (±6 dB/30 s only 4/12 — ride claim bounded), bobafett 12-band
  clean 12/12 / MP3 10/12, FFT 16-band clean 12/12 / MP3 0/12.
- Full confirmation on 6 new never-embedded masters (2026-12-15,
  `confirmation-2026-12-15.md`, post-mortems included): stormtrooper
  MP3 6/6, bobafett single+12-band MP3 6/6+6/6, stealth width12 AUC
  0.521, darthvader AUC 0.494, key-geometry 12/12, wrong-key 0/18.
  Non-reproductions: embed-then-mono-fold kills dynamics and FFT too
  (0/6, candidate drift); FFT12/16 clean 5/6 on loud
  masters; jabba12 repair fails 1/6 (bobafett/lukeskywalker12 6/6).
- Survives: FLAC, 16-bit TPDF dither, integer clipping (carrier-
  dependent), sample-rate conversion, static gain (threshold via
  search; differential natively), gain rides (differential guarded,
  ±2 dB/60 s class; ±6 dB/30 s carrier-dependent), MP3 320k (differential weak ratio 1.0/1.5 only).
- Destroyed by: mono fold-down after embedding (all channels,
  2026-12-15). Pre-collapsed mono is a first-class carrier instead:
  fold first, then embed — dynamics 6/6 every preset, FFT12 6/6,
  FFT16 5/6, ~85–96% of stereo capacity, darthvader mono AUC 0.503
  (`mono-native-2026-12-15.md`). Width remains stereo-only.
  Per-channel variant (2026-12-15, `per-channel-fft-2026-12-15.md`):
  L and R as independent mono carriers, separate payload/key each —
  FFT 12-band decodes both on 6/6 masters at 1.90x stereo-FFT
  capacity (median 6,618 vs 3,474 bits) at the same null (median
  -27.3 vs -27.1 dB rel), stereo-image perturbation no larger than
  the stereo encode (median |dW| 0.085 vs 0.092 dB); dynamics
  stormtrooper/darthvader per channel 6/6 both at 1.98x/1.96x,
  darthvader AUC 0.499. Forced FFT AUC 1.000 either way.
  AUC verification (2026-12-15, auc-verify-2026-12-15.md):
  darthvader per-channel pooled AUC replicates exactly (0.4993,
  original 6) and holds on 12 independent carriers (0.5098;
  combined 18: 0.5018, decode 18/18) against the |pair-ratio|
  histogram adversary. A sign-balance-aware adversary measures
  0.69 (fixed payload) / 0.585 (random payload/key): ablation
  isolates pair-sign mean as the only leaking statistic --
  clean music has a positive pair-sign bias that payload-bit
  signs drag down. Magnitude/spike/base features stay at chance.
  Stronger steganalysis (2026-12-15, steganalysis-strong-2026-12-15.md):
  random forest / extra trees / gradient boosting over ratio,
  autocorrelation, spectral, boundary-step, and cross-channel
  features, 18 tracks LOTO. Darthvader is detectable against a
  sign-aware adversary in both configurations: 30 s-segment AUC
  0.71-0.76 per-channel, 0.63-0.69 stereo (all features);
  whole-track 0.88-0.96 / 0.79-0.82. Per-channel adds a
  cross-channel sign-agreement leak (0.731 clean -> 0.676) on top
  of sign balance. Spectral, boundary-step, and envelope features
  stay at chance; unknown-geometry guesses degrade to 0.61-0.64
  per-channel but do not protect. "Near chance" holds only against
  magnitude-distribution adversaries.
  Sign-preservation fixes (2026-12-15, sign-fixes-2026-12-15.md),
  in Tess's order 3, 2, 1: compensating chaff flips restoring
  per-block sign statistics, codeword balance (keyed mask density
  chosen to match carrier sign bias; decoder tries all, CRC
  oracle, no capacity or self-correction loss), and (3,2) matrix
  embedding (capacity 2/3). Combined as preset `sith`: segment
  AUC 0.50–0.55 stereo / 0.64–0.67 per-channel, whole-track
  0.47–0.52 / 0.53–0.60 against the same sign-aware adversary, at
  a null no louder than darthvader. Fixes 3+2 alone retain full
  capacity (segment 0.56–0.57 / 0.64–0.66).
  MP3 ≤192k reliably, AAC/Opus, embed-then-master,
  threshold gain rides, strong/stealth under lossy codecs.
- Steganalysis (leave-one-track-out classifier): threshold weak AUC
  0.999, threshold strong 0.754, differential weak/strong 1.000,
  differential stealth (guard-none) 0.541. Multiband order-12
  (2026-12-15): rancor jabba/bobafett 12-band, jabba 16-band, FFT
  12/16-band all AUC 1.000 — forced magnitudes in every band are
  trivially detectable. Stealth multiband (2026-12-15): width
  lukeskywalker 4/8/12-band AUC pooled 0.529/0.548/0.514, FFT
  amplitude stealth 0.537/0.542/0.528 — stealth survives multiband.
  Unknown-geometry adversary: stealth near chance at every wrong
  geometry; jabba degrades to 0.611 (1-band guess) but close guesses
  stay ≥0.967. `--geometry key` derives bands/floor/edges/order/
  window from the key (HMAC geometry-v1) so geometry is part of the
  secret. Detection ≠ decoding; content stays key-bound in every mode.
- Audibility (mastering engineer's ears): threshold-strong is audible
  though the music survives; differential weak sounds like "an
  inferior (not necessarily bad) master"; stealth variants sound
  "pretty good". Not transparent; survivable, with plausible
  deniability as a mediocre master.
- Capacity: roughly 270–800 bits per track at 100 ms depending on
  scheme/carrier; framing (magic+length+CRC32) costs 72 bits.

## Reproducing the reports

Audio carriers are not in this repo (they are commercial masters and
premaster work). Exact table values require the original carriers;
the parameters, message (`Death Star plans!!`, 18 B unless a report
says otherwise) and key (`rebellion-key`) below reproduce the method
on any lossless carrier, and the findings generalize across the
14 carriers tested. Sandbox corpus copies were 44.1 kHz float WAV;
other-artist and listenability runs used native rates in place.

- **Threshold corpus + grandmoffness matrix**
  (`grandmoffness-matrix-2026-12-14.md`):
  `--scheme threshold --mode {weak,strong} --density 1/4
  --candidate-band-db 3 --margin-db 0.5 --chaff markov
  --max-nudge-db {3.5 weak, 6 strong}`; threshold is the printed
  median-derived value. The matrix's gain FAIL rows predate the
  gain-search decoder — reproduce them with `--gain-search-db 0`;
  with the default search those rows PASS. Codec/dither/SRC transforms
  via ffmpeg (e.g. `ffmpeg -i out.wav -b:a 320k out.mp3`, decode back
  to WAV, then extract with the same options).
- **Differential corpus** (`differential-report-2026-12-14.md`):
  `--scheme differential --mode weak --ratio-db 1.0` and
  `--mode strong --chaff markov` (density 1/2, guard on).
- **MP3 hardening** (`mp3-hardening-report-2026-12-14.md`):
  differential weak at `--ratio-db {1.0,1.5,2.0}` (candidate/guard
  bounds follow automatically), ffmpeg MP3 320k/192k round-trip,
  extract at the same ratio. Ratio 1.5 = `--preset stormtrooper`.
- **Chaff variants** (`chaff-variants-report-2026-12-14.md`):
  differential strong with `--chaff {tuned,carrier,none}`;
  `--preset grandmoff` is the tuned variant.
- **Other-artists corpus** (`other-artists-corpus-2026-12-14.md`):
  threshold weak/strong as above; differential `--preset stormtrooper` and
  `--preset grandmoff`.
- **Steganalysis classifier** (`steganalysis-classifier-2026-12-14.md`,
  script `steganalysis_classifier.py`): leave-one-track-out logistic
  regression on 30 s segment features; needs clean + embedded WAVs
  per track (listenability set, not in repo).
- **Detection fixes** (`detection-fixes-report-2026-12-14.md`, script
  `detection_fixes_sweep.py`): variant table maps to options, e.g.
  kitchen guard-none = `--mode strong --chaff none --mag-floor 0
  --guard off --touch flips --payload-only`; preserve-flips
  guard-none adds `--mag-mode preserve` and is `--preset darthvader`.
- **Window size** (`window-size-report-2026-12-14.md`, script
  `window_sweep.py`): `--win-ms {25,50,100,200,250,500}` per scheme;
  100 ms is a good default, not magic.
- **Spec and rulings**: `spec-2026-12-14.md`. **Prior art**:
  `references.md` (Rivest chaffing-and-winnowing is the direct
  ancestor; multi-threshold LSB is the nearest neighbor to
  distinguish from).

## Files

- `deathstar.py` — unified tool: dynamics + width channels (this README's subject)
- `dynstego.py`, `dynstego_differential.py`, `rancor.py` — original modules, unchanged
- `fftband_probe.py`, `profile_encode.py` — FFT amplitude-band channel + encode-cost profile
- `per_channel_fft.py`, `mono_native.py`, `confirmation.py` — per-channel, mono-native, confirmation harnesses with reports/results JSON
- `spec-2026-12-14.md`, `references.md`
- Reports: grandmoffness matrix, differential, MP3 hardening, chaff
  variants, other-artists corpus, steganalysis classifier, detection
  fixes, window size (all `*-2026-12-14.md`), with sweep scripts and
  raw JSON where applicable.

A paper PDF will follow. Many boffins died to bring us this information.

## Examples

Install: `pip install numpy scipy` (Python 3.10+).

Embed a message (stormtrooper preset — survives MP3 320k, detectable):

    python3 deathstar.py embed master.wav --preset stormtrooper \
        --key rebellion-key --message "Death Star plans!!" --out stego.wav

Decode it (same preset, same key — CRC validates, wrong key fails clean):

    python3 deathstar.py extract stego.wav --preset stormtrooper --key rebellion-key
    # Death Star plans!!

Stealth embed (darthvader — near-undetectable, lossless only, fragile):

    python3 deathstar.py embed master.wav --preset darthvader \
        --key rebellion-key --message "Death Star plans!!" --out stego.wav
    python3 deathstar.py extract stego.wav --preset darthvader --key rebellion-key

Ride-proof embed (grandmoff — survives gain rides):

    python3 deathstar.py embed master.wav --preset grandmoff \
        --key rebellion-key --message "Death Star plans!!" --out stego.wav

Capacity embed (moff — threshold strong, gain-search decoder):

    python3 deathstar.py embed master.wav --preset moff \
        --key rebellion-key --message "Death Star plans!!" --out stego.wav
    python3 deathstar.py extract stego.wav --preset moff --key rebellion-key

Custom parameters (any option overrides the preset individually):

    python3 deathstar.py embed master.wav --preset stormtrooper --ratio-db 1.0 \
        --win-ms 50 --key rebellion-key --message-file plans.txt --out stego.wav
    python3 deathstar.py extract stego.wav --preset stormtrooper --ratio-db 1.0 \
        --win-ms 50 --key rebellion-key

Notes: encode AFTER final mastering/dither; lossless delivery except
stormtrooper, which survives MP3 320k. Key travels out of band.

## Channel 2: Rancor (stereo width)

Width is a co-equal channel in `deathstar.py` (scheme `width`,
presets jabba/bobafett/lukeskywalker, `--bands/--floor-hz/--order`);
`rancor.py` is the original single-band module, framing preserved so
existing files decode. It embeds in mid/side width ratio per 100 ms window,
differential sign bit, same keyed selection and winnow-and-chaff.
Presets: `jabba` (weak), `bobafett` (guard on; survives MP3 320k joint
stereo 4/4 — M/S coding stores this channel), `lukeskywalker` (stealth,
classifier AUC 0.570). Capacity 259–480 bits/track single-band.
Mono fold-down kills it cleanly.

### Multiband width (band-count sweep, 2026-12-14)

Splitting width embedding across frequency bands (250 Hz floor, below
untouched) multiplies capacity — up to a measured failure boundary.
This is research, not marketing: failures are recorded with the same
care as successes (`rancor-band-count-2026-12-14.md`, code
`rancor_band_sweep.py` / `rancor_diag.py`).

- Order-2 crossovers fail at ≥8 bands: write/measure basis mismatch —
  time-varying per-band gains leak across crossovers, repair loop winds
  up (gains to 43–49 dB, nulls −3…−17 dBFS, candidate-set drift
  scrambling decoder slot selection). Diagnosis by instrumented
  trajectories and independent code trace.
- Sharper crossovers fix it monotonically (zero-phase filtering doubles
  effective slope; order 12 ≈ 144 dB/oct): **12 bands order-12 clean —
  Golden 2,288 bits (null −33.3), Sabrina 2,987 bits (null −37.1),
  converged, bit-exact, max gain ≤5.1 dB** (12-band decoded 6/6
  corpus tracks, 2026-12-15). 16 bands order-12 decodes bit-exact on
  Golden/Sabrina (Sabrina ~3,841 bits, null −36.6) without formal
  convergence in 60 repair iterations, but only 4/6 across the corpus
  — 16 is carrier-dependent, 12 is the reliable ceiling. Extension: 20/24/32 bands
  order-12 fail everywhere (nulls −22 to +2, gains to 48 dB) —
  rancor frontier is 16 decode / 20 dead.
- Ear verdict (Sabrina 16-band): "isn't bad at all... a little
  psychoacoustic weirdness, but not enough to cause any listenability
  issues."
- Album-scale payload: ~4–7 KB (12-band width + dynamics, 10–15
  tracks), ~5–8 KB at 16-band. A URL, a key, coordinates, a small
  image across an album — blueprint-adjacent, honestly bounded.

Combined with the dynamics channel: potentially many independent
channels in one file (dynamics + width bands), independent keys, each
surviving a different adversary (codec, gain rides, classifier;
mono fold-down after embedding kills every channel as measured
2026-12-15 — see confirmation post-mortem PM-1; pre-collapsed mono
carriers work for dynamics/FFT, see mono-native report).
No single scheme wins everywhere; the system is the portfolio, chosen
by measured failure boundaries.

Reproduction: `rancor_band_sweep.py` (env `RANCOR_ORDER`, floor
options) against the corpus tracks named in the reports; raw sweep
JSON retained with the research files. `deathstar.py --help` documents
every dynamics option and preset; per-report reproduction parameters
are in the report files in this repo.

## Channel 3: FFT amplitude bands

Per-band amplitude dynamics (`fftband_probe.py`, report
`fft-band-probe-2026-12-14.md`): differential sign bit per frequency
band, equal per-channel band gains (width preserved; embed-then-fold
mono survival disproven 2026-12-15, FFT12 fold-after 0/6 — but
fold-first mono-native FFT12 decodes 6/6, FFT16 5/6).
Order-4 ceiling 6 bands; steep order-12 crossovers restore the
frontier — 12 converged (Sabrina 2,709 bits, null −29.4; 6/6 corpus
tracks decode), 16 clean decode Golden/Sabrina (5/6 corpus), 20
decode with candidate drift, 24 dead. Steganalysis AUC at 12/16
bands order-12: 1.000 both (see Measured results).
Nulls louder than width (−26…−29 vs −31…−37); MP3 mostly fails at
weak forcing. Compute profile and unified-tool verification are in
the report.
Per-channel FFT (L/R independent mono carriers, 2026-12-15):
1.90x capacity at equal null, image perturbation no larger than
stereo encode — see `per-channel-fft-2026-12-15.md`.

## Audit

Independent code/spec audit 2026-12-14: spec faithfully implemented,
conclusions valid within measured bounds, no bugs invalidating results,
one overstated capacity claim corrected (and since re-measured upward
by the band-count sweep above). See `audit-opencode-2026-12-14.md`.
Summary: `SUMMARY-2026-12-14.md`.

## Test suite

`deathstar.py selftest FILE.wav [FILE.wav ...] [--quick] [--jobs 8]`
runs all 12 preset/channel configs (dynamics stormtrooper/moff/
grandmoff/darthvader, width jabba/bobafett/lukeskywalker single +
12-band order12, lukeskywalker/bobafett key-derived geometry) on each
carrier with transforms (MP3 320k via ffmpeg if present, mono
fold-down, wrong key, static gain, gain rides) and prints a per-file
matrix plus aggregate pass counts with capacities/nulls. Published
negative results are marked `FAIL*` — a FAIL there confirms the
bound. `--quick` skips the slow 12-band/geometry configs. The FFT
amplitude-band channel lives in `fftband_probe.py` and is not
covered by selftest. `confirmation.py` is the harness behind
`confirmation-2026-12-15.md`.
