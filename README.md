# Could We Transmit the Plans to the Death Star Over Bandcamp?

**Short answer: yes — but only the coordinates, not the blueprints.
Lossless is the safe channel; one mode also survives MP3 320k.**

A four-minute track carries a key, a hash, a seed, a pointer —
up to 144 B measured tolerably in the small-window payload-fill grid. The plans themselves would need an album, and patience.

- The FLAC/WAV download preserves the message bit-exact.
- Streaming bitrates destroy it — except differential weak mode, which
  rides through MP3 320 kbps and is detectable by design.
- Mode follows the adversary.

## What this is

A proof of concept for hiding a message in the *dynamics and stereo
image* of music. Not in LSBs, not in echo or spread spectrum — in
whether short windows of the track sit just above or just below an
exact amplitude threshold, or which of two adjacent windows is louder.

Selection of which windows carry message bits is keyed (HMAC-SHA256,
key transmitted out of band). The remaining windows carry chaff, in
the spirit of Rivest's winnow-and-chaff.

The winnow-and-chaff-in-music-files idea dates to about Y2K, from a
conversation with Ted Tso; the Bandcamp title above is a joke from
2025, not the origin of the idea.

An analyst can detect that *something* is embedded. Without the key,
the crossings are just noise. **Detection is not decoding.**

> "I built a stealthy dynamics based steganography method. And the real prize was the validation of a steganography theory I knew nothing about"
> — Tess LaCoell

This was Tess LaCoell's first steganography project. The measured
scaling matched the square-root-law / bag-gain shape from the
literature — dilution first, album aggregation eventually — with
the bounds stated plainly: shape and mechanism validated,
coefficients scheme- and carrier-specific, album prediction
requiring measurement per carrier set.

### Three channels, one tool (`deathstar.py`)

| Channel | Bit is… | Notes |
|---|---|---|
| **Threshold** (dynamics) | Selected window's peak (or RMS) nudged above/below a threshold at the carrier's median window statistic | Candidates restricted to a ±3 dB band around the threshold, so quiet intros are never gain-ridden. Decoder searches static gain offsets (±3 dB, CRC as oracle), so distribution level changes don't kill the payload. |
| **Differential** (dynamics) | Which of two adjacent windows is louder | Candidate pairs (peak ratio within a bound) forced to a target ratio, geometric-mean preserving. Optional guard band pushes near-edge pairs outward so the candidate set can't drift under gain rides. Gain — static or riding — cancels in the comparison. Quieter than threshold; weak mode survives MP3 320k. |
| **Width / Rancor** (stereo image) | Which of two adjacent windows is *wider* (mid/side energy ratio) | Side-channel gain envelope, mid untouched. Single-band or multiband (log-spaced crossovers, 250 Hz floor, order-12 filters): 12 bands converged at ~2,300–3,000 bits/track, 16 decodes, 20 dead. Guard-band mode survives MP3 320k joint stereo (M/S coding stores this channel natively). Mono fold-down kills it cleanly. Sign-preservation fixes (`--sign-chaff`, `--codeword-balance`, `--matrix-embedding`) now available for width multiband. |
| **FFT amplitude bands** | Which adjacent window is louder per frequency band | Complementary zero-phase crossover split (250 Hz floor, order-12), per-band amplitude differential. `--bands 4/8/12/16`, `--fft-channels {max,per,mid}`. Sign-preservation fixes available. `--fft-channels per` processes L/R as independent carriers with key-derived sub-keys. Null is configuration/carrier-dependent; see measured bounds below. |

**Encoding paths:** four — dynamics threshold, dynamics differential, width/Rancor, and FFT amplitude bands.

### Modes

| Mode | How | Tradeoff |
|---|---|---|
| **weak** | Exact fixed margins/ratios, uniform chaff | Trivially detectable — deliberately. Codec-proof. |
| **strong** | Distribution-matched magnitudes sampled from the carrier's own statistics, chaff variants, smoothed gain envelopes with verify-and-repair | More robust, still detectable in differential/width form. |
| **stealth** | Differential only: no forced chaff, guard band off, touch-only-flips, payload-only, preserved magnitudes | Classifier AUC ~0.54 vs magnitude adversary, near chance — but fragile. Sign-aware adversary does better; see [Steganalysis](#steganalysis). |

The original single-scheme modules (`dynstego.py`,
`dynstego_differential.py`, `rancor.py`) are kept unchanged for
report-level reproducibility. `deathstar.py` consolidates them with
every measured option exposed.

## Install

Python 3.10+ with NumPy and SciPy only. ffmpeg is optional, for format
conversion and reproducing the codec transforms.

```sh
python3 -m venv .venv
.venv/bin/pip install numpy scipy
.venv/bin/python deathstar.py --help
```

The tool reads and writes WAV. Convert FLAC/MP3/etc. to WAV first
(`ffmpeg -i in.flac in.wav`).

Encode **after** final mastering and dither, as the last step.
Mastering changes dynamics by nature and destroys embedded payloads
(measured, not assumed).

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
| `fft-jabba` | FFT weak, uniform chaff, bands 1 | Detectable; FFT multiband channel. |
| `fft-bobafett` | FFT strong, tuned chaff, guard on, bands 12 | Survives static gain; ~2,961 bits/track at 100ms. |
| `fft-lukeskywalker` | FFT stealth, payload-only touch-flips, bands 12 | Add `--sign-chaff --codeword-balance` for sign-preservation fixes (perm+balance+floor0.02). |
| `fft-lukeskywalker-per` | FFT stealth per-channel (L/R), bands 12 | L and R carry the same framed payload redundantly with key-derived sub-keys; not double capacity. |

### Examples

```sh
# CTF / MP3-surviving (stormtrooper)
python3 deathstar.py embed master.wav --preset stormtrooper \
  --key rebellion-key --message "Death Star plans!!" --out stego.wav
python3 deathstar.py extract stego.wav --preset stormtrooper \
  --key rebellion-key
# Death Star plans!!

# Stealth (darthvader — lossless only, fragile)
python3 deathstar.py embed master.wav --preset darthvader \
  --key rebellion-key --message-file msg.bin --out stego.wav
python3 deathstar.py extract stego.wav --preset darthvader \
  --key rebellion-key --out msg.bin

# Ride-proof (grandmoff — survives gain rides)
python3 deathstar.py embed master.wav --preset grandmoff \
  --key rebellion-key --message "Death Star plans!!" --out stego.wav

# Width channel (Rancor), single- and multiband
python3 deathstar.py embed master.wav --preset bobafett \
  --key rebellion-key --message "Death Star plans!!" --out stego.wav
python3 deathstar.py embed master.wav --preset bobafett \
  --bands 12 --order 12 --key rebellion-key \
  --message-file plans.bin --out stego.wav
python3 deathstar.py extract stego.wav --preset bobafett \
  --bands 12 --order 12 --key rebellion-key

# Capacity (moff): note the printed thresh_db, pass it back at extract
python3 deathstar.py embed master.wav --preset moff \
  --key rebellion-key --message "Death Star plans!!" --out stego.wav
python3 deathstar.py extract stego.wav --preset moff \
  --key rebellion-key --thresh-db -1.0159

# Custom parameters (any option overrides the preset individually)
python3 deathstar.py embed master.wav --preset stormtrooper \
  --ratio-db 1.0 --win-ms 50 --key rebellion-key \
  --message-file plans.txt --out stego.wav
python3 deathstar.py extract stego.wav --preset stormtrooper \
  --ratio-db 1.0 --win-ms 50 --key rebellion-key
```

Embed prints the resolved configuration, capacity in bits, framed
size, threshold (threshold scheme), null level and peak.

Wrong key or mismatched options fail CRC and exit non-zero — clean
failure, no partial output. `--key-file` and `--message-file` take
exact bytes (key file: trailing newline stripped).

## Options

All measured knobs are exposed; `deathstar.py embed --help` is the
full list. Highlights, by group:

**General**

- `--scheme {threshold,differential,width,fft}`
- `--mode {weak,strong,stealth}`
- `--win-ms` — window size (default 100; swept 25–500, see
  `window-size-report-2026-12-14.md`)
- `--density 1/2` / `--density-den 2` — selection density.
  **Density 1 removes keyed winnowing**: every candidate is
  selected and wrong keys decode (measured 2026-12-15, see
  options sweep below). Capacity-for-secrecy trade, choose knowingly
- `--out-format {preserve,float32,float64}` — preserve keeps the input
  dtype and integer output clips at 0 dBFS (warned); float32 is
  recommended for masters whose embedded peaks exceed 0 dBFS

**Differential**

- `--ratio-db` (candidate bound = ratio+1 and guard = ratio+2 unless
  `--cand-db`/`--guard-db` override)
- `--guard {on,off,sampled}`
- `--chaff {markov,tuned,carrier,none}`
- `--mag-floor`/`--mag-cap` (strong magnitude sampling; floor 0 =
  untruncated), `--mag-mode {sample,preserve}`
- `--touch {all,flips}`, `--payload-only`, `--min-peak-db`
- Sign-preservation fixes, individually flippable: `--sign-chaff`,
  `--codeword-balance`, `--matrix-embedding` (each with `--no-…`;
  all three together are preset `sith`)
- Anti-aggregation jitter, individually flippable, **both default
  OFF** (presets unchanged; measured 2026-12-17, see below):
  `--chaff-jitter` (sign-chaff targets offset per 30 s block
  within clean sampling noise, key+carrier seeded; embed-only,
  requires `--sign-chaff`) and `--param-jitter` (per-track
  density 0.40–0.50 + codeword-balance q offset, key+carrier
  seeded; decoder grid-searches, CRC oracle; mean capacity
  −10%). Recommendation as measured: chaff-jitter reasonable ON
  when the album adversary is in scope; param-jitter OFF.

**Threshold**

- `--statistic {peak,rms}`, `--channels {max,per,mid}`
- `--margin-db`, `--thresh-db` (default median-derived, printed)
- `--candidate-band-db` (default 3, or `none`), `--max-nudge-db`
- `--gain-search-db`/`--gain-step-db` (decoder; 0 disables search)

**Width**

- `--bands N` (1 = classic rancor; 8/12/16 measured)
- `--geometry key` (key-derived bands 8/10/12, floor 200-400 Hz,
  jittered edges, order 8/12, window 80/100/125 ms)
- `--floor-hz 250` (below untouched)
- `--order 12` (crossover order; order 4 collapses at 12+ bands)
- Sign-preservation fixes (`--sign-chaff`, `--codeword-balance`,
  `--matrix-embedding`) now available for width multiband; adds
  keyed slot permutation + codeword balance + magnitude floor 0.02,
  reducing sign-aware AUC at the cost of quant16 decode robustness.

**FFT**

- `--bands N` (4/8/12/16 measured; 1 = single-band)
- `--floor-hz 250` (below untouched)
- `--order 12` (crossover order)
- `--fft-channels {max,per,mid}` — max=combined mono (default),
  per=L/R independent carriers with key-derived sub-keys,
  mid=mid/side processing
- Sign-preservation fixes (`--sign-chaff`, `--codeword-balance`,
  `--matrix-embedding`) available; same perm+balance+floor0.02
  mechanism as width. Null is configuration/carrier-dependent; see measured bounds below.

## Measured results

This is research, not marketing: failures are recorded with the same
care as successes, and every claim below names its adversary and its
bound. Reports are dated; numbers are from the report named.

How the inquiry was conducted, beginning to end — origin,
hypotheses, adversary design, measurement protocols, sweeps,
scoring, interpretation rules, and bounds:
[`METHODOLOGY-OF-INQUIRY-2026-12-18.md`](METHODOLOGY-OF-INQUIRY-2026-12-18.md).

### Corpus decode

- 8-track own corpus (3 premasters, 5 masters) + 6 other-artist
  lossless carriers: bit-exact decode in every configuration tested
  (2026-12-14). The scheme is not fitted to one mastering signature.
- Capacity: roughly 270–800 bits per track at 100 ms depending on
  scheme/carrier. Framing (magic+length+CRC32) costs 72 bits.

### Reproducibility on unseen carriers (2026-12-15)

12 unseen carriers (`reproducibility-2026-12-15.md`):

| Config | Result |
|---|---|
| stormtrooper, MP3 320k | 12/12 |
| darthvader, clean | 12/12 |
| grandmoff, clean | 12/12 |
| grandmoff, ride ±2 dB/60 s | 11/12 |
| grandmoff, ride ±6 dB/30 s | 4/12 — ride claim bounded |
| bobafett 12-band, clean / MP3 | 12/12 / 10/12 |
| FFT 16-band, clean / MP3 | 12/12 / 0/12 |

### Full confirmation on fresh masters (2026-12-15)

6 new never-embedded masters (`confirmation-2026-12-15.md`,
post-mortems included):

- stormtrooper MP3 6/6
- bobafett single + 12-band MP3 6/6 + 6/6
- stealth width12 AUC 0.521; darthvader AUC 0.494
- key-geometry 12/12; wrong-key 0/18

Non-reproductions, with post-mortems in the report:

- Embed-then-mono-fold kills dynamics and FFT too (0/6, candidate drift).
- FFT12/16 clean 5/6 on loud masters.
- jabba12 repair fails 1/6 (bobafett/lukeskywalker12 6/6).

### Survives / destroyed by

**Survives:**

- FLAC; 16-bit TPDF dither; integer clipping (carrier-dependent);
  sample-rate conversion
- Static gain (threshold via search; differential natively)
- Gain rides (differential guarded, ±2 dB/60 s class;
  ±6 dB/30 s carrier-dependent)
- MP3 320k (differential weak ratio 1.0/1.5 only; width guard-band
  joint stereo)

**Destroyed by:**

- Mono fold-down *after* embedding — all default channels
  (2026-12-15); measured exception: threshold `--channels mid`
  survives fold-after 45/45 (options sweep below)
- MP3 ≤192k reliably; AAC/Opus
- Embed-then-master
- Threshold gain rides
- Strong/stealth under lossy codecs

### Mono: fold first, then embed (2026-12-15)

Pre-collapsed mono is a first-class carrier (`mono-native-2026-12-15.md`).
Fold first, then embed:

- Dynamics 6/6 every preset; FFT12 6/6; FFT16 5/6
- ~85–96% of stereo capacity
- darthvader mono AUC 0.503
- Width remains stereo-only

Mono only kills the payload when the fold happens after embedding.

### Per-channel: L and R as independent carriers (2026-12-15)

L and R as independent mono carriers, separate payload/key each
(`per-channel-fft-2026-12-15.md`):

- FFT 12-band decodes both channels on 6/6 masters
- 1.90x stereo-FFT capacity (median 6,618 vs 3,474 bits) at the
  same null (median -27.3 vs -27.1 dB rel)
- Stereo-image perturbation no larger than the stereo encode
  (median |dW| 0.085 vs 0.092 dB)
- Dynamics stormtrooper/darthvader per channel 6/6 both, at
  1.98x/1.96x capacity; darthvader AUC 0.499 vs magnitude adversary
- Forced FFT AUC 1.000 either way

### Randomized flippable-options sweep (2026-12-15)

180 randomized option combinations × 18 carriers = 951 jobs,
pre-registered seed 20261215
(`options-interaction-sweep-2026-12-15.md`, raw JSONL + summary
in repo). Options are flippable; this measures what each flip
affects. No steganalysis in this sweep — no stealth claims from it.

| Arm | Embedded | Clean | Gain | Ride | Mono | MP3 subset | Capacity med | Null med |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| differential | 536/555 | 536/536 | 450/536 | 26/536 | 0/536 | 2/86 | 412 | −34.95 |
| threshold | 281/288 | 280/281 | 220/281 | 0/281 | 46/281 | 13/37 | 498 | −21.46 |
| width | 107/108 | 107/107 | 107/107 | 7/16 | 0/107 | 1/16 | 2,130 | −36.37 |

- Clean decodability is near-ceiling under random flips
  (923/924 embedded exact); failures are capacity refusals at
  win 200 ms / density_den 4 / matrix embedding, plus 4
  non-convergences and 1 width self-decode failure.
- Transform survival is configuration-specific, not scheme-wide:
  random flips collapse differential MP3 to 2/86 and ride to
  26/536, width MP3 to 1/16.
- **Inert options, measured:** with any sign-fix flag on,
  mode/chaff/guard/touch/payload_only/mag_floor/mag_cap/mag_mode
  are silently ignored by the signfix encoder (null-median
  effect ranges ≤1.16 dB sign-on vs up to 8.15 dB sign-off;
  ride-rate ranges ≤0.048 vs up to 0.726). Sign-on cost overall:
  ride 10/467 vs sign-off 16/69, null −35.44 vs −30.4.
- **Density 1 removes the key:** wrong-key decode differential
  70/143 and width 38/38 at `--density-den 1`, 0 at density ≥ 2
  (codeword-balance mask partially excepted, 17–22%).
- **Threshold `--channels mid` survives embed-then-mono-fold
  45/45** (max 1/188, per 0/48) at capacity median 342.
  Gain search is threshold's whole static-gain story
  (220/221 with search, 0/60 without); candidate_band none is
  loud (null −14.28, peaks to +12.11 dBFS).
- Width guard acts only in strong mode, as coded; clean/gain
  at ceiling in every mode×guard cell. Key geometry capacity
  median 2,717 vs fixed 1,556.

### Steganalysis

Never claim stealth without naming the adversary. Two adversary
classes have been measured, and they give different answers.

**Magnitude-distribution adversary** (leave-one-track-out logistic
classifier, |pair-ratio| histogram features):

| Config | AUC |
|---|---|
| threshold weak | 0.999 |
| threshold strong | 0.754 |
| differential weak / strong | 1.000 |
| differential stealth (guard-none) | 0.541 |
| darthvader per-channel (verified) | 0.4993 replication (original 6); 0.5098 on 12 independent carriers; combined 18: 0.5018, decode 18/18 |
| rancor jabba/bobafett 12-band, jabba 16-band, FFT 12/16-band (order-12, 2026-12-15) | 1.000 — forced magnitudes in every band are trivially detectable |
| width lukeskywalker stealth 4/8/12-band (pooled) | 0.529 / 0.548 / 0.514 |
| FFT amplitude stealth 4/8/12-band | 0.537 / 0.542 / 0.528 |

Stealth survives multiband against this adversary
(`stealth-multiband-auc-2026-12-15.md`, `auc-verify-2026-12-15.md`).

**Sign-aware adversary** (2026-12-15,
`steganalysis-strong-2026-12-15.md`): random forest / extra trees /
gradient boosting over ratio, autocorrelation, spectral,
boundary-step, and cross-channel features, 18 tracks LOTO.

- Darthvader is detectable in both configurations:
  30 s-segment AUC 0.71-0.76 per-channel, 0.63-0.69 stereo
  (all features); whole-track 0.88-0.96 / 0.79-0.82.
- Mechanism (`auc-verify-2026-12-15.md`): ablation isolates
  pair-sign mean as the only leaking statistic. Clean music has a
  positive pair-sign bias that payload-bit signs drag down.
  Sign-balance-aware AUC 0.69 (fixed payload) / 0.585 (random
  payload/key). Magnitude/spike/base features stay at chance.
- Per-channel adds a cross-channel sign-agreement leak
  (0.731 clean -> 0.676) on top of sign balance.
- Spectral, boundary-step, and envelope features stay at chance.
- Unknown-geometry guesses degrade to 0.61-0.64 per-channel but
  do not protect. Against the magnitude adversary, stealth stays
  near chance at every wrong geometry; jabba degrades to 0.611
  (1-band guess) but close guesses stay ≥0.967.

"Near chance" holds only against magnitude-distribution adversaries.

**Sign-preservation fixes** (2026-12-15, `sign-fixes-2026-12-15.md`),
in Tess's order 3, 2, 1:

1. **Compensating chaff** — flips restoring per-block sign statistics.
2. **Codeword balance** — keyed mask density chosen to match carrier
   sign bias; decoder tries all, CRC oracle. No capacity or
   self-correction loss.
3. **(3,2) matrix embedding** — capacity 2/3.

Combined as preset `sith`, against the same sign-aware adversary:

- Segment AUC 0.50–0.55 stereo / 0.64–0.67 per-channel
- Whole-track 0.47–0.52 / 0.53–0.60
- Null no louder than darthvader
- Fixes 3+2 alone retain full capacity (segment 0.56–0.57 / 0.64–0.66)

Per-channel segment residual (~0.65, cross-channel) is real:
sith is stealthier, not invisible. **Superseded for per-channel
as shipped (2026-12-17):** those per-channel cells came from
harness embeds with joint-lane chaff; shipped-encoder
per-channel embeds measure sign-aware seg 0.743/0.761 and album
0.998/1.000 — see the 2026-12-17 section below. Harness numbers
must never be quoted as shipped-encoder numbers.

`--geometry key` derives bands/floor/edges/order/window from the key
(HMAC geometry-v1), so geometry is part of the secret.

Detection ≠ decoding; content stays key-bound at
`--density-den` ≥ 2 (density 1 removes winnowing — see below).

### Stronger adversaries (2026-12-17)

Rich (SRM-style co-occurrence/Markov/conditional), sign-aware,
geometry-search, calibration, envelope-ML, LLR, processing,
transfer, and album-aggregation adversaries, plus fresh-embed
all-schemes suites for moff/grandmoff, per-channel/mono, and
width/FFT. Full reasoning, statistics, failures, and claim
language: `reasoning-statistics-2026-12-17.md`. Headlines,
adversary-scoped (seg = 30 s segment LOTO AUC unless noted):

**Dynamics: sith / fix32.** Sith stereo at ~18–20 B/track,
fresh key/payload per track, lossless, is the stealthiest
measured operating point: sign-aware seg ET 0.560, rich
RF/HGB 0.542/0.539, whole 0.47–0.55 — but album5 unpaired
aggregation is the residual adversary at 0.697–0.703. No
measured config is album-proof. Fix32 (chaff + balance, full
capacity) is excerpt-stealthy (rich 0.545/0.561, sign-aware ET
0.592) and album-weak (0.821); length is its lever (seg RF
0.569 at 18 B → 0.641 at 36 B). Darthvader (no fixes) album
1.000. Processing (MP3-320, gain ride) washes detectability
toward chance and kills the payload (decode 0/17): fragile,
not exposed. Density 1/4 buys no stealth over 1/2.

**Anti-aggregation jitter (new options, default OFF).**
`--chaff-jitter` alone, fresh material per track: modest album
gain (album5 unpaired RF 0.732 → 0.656), segment unchanged, no
capacity cost, null ~1.3 dB louder. Reasonable ON when the
album adversary is in scope; not a fix. `--param-jitter`:
album equal or worse, capacity −12% median, fewer embeds fit —
**not worth it, recommend OFF**. Jitter does not rescue fixed
key/payload reuse; fresh material per track remains
load-bearing. Whole-track trees invert under both-jitter
(0.414–0.465): overshoot flips direction rather than vanishing,
which bounds the chaff-jitter claim to the album cell measured.

**Width/FFT: pooled claim fails sign-aware; perm+balance+floor
fix, drift cost.** The pooled-logistic stealth numbers above
(width12 0.514, fft12 0.528) do not survive per-band sign-aware
adversaries. Fresh 18-track all-schemes suite, shipped
band-major presets at 216 bits: lukeskywalker12 sign-aware LR
seg 0.621 / whole 0.731, rich HGB 0.678/0.886, band-1 candidate
sign balance 0.662/0.843, while pooled sign balance (0.535) and
pooled magnitude logistic (0.512) stay near chance — pooling
dilutes the one touched band, because band-major slot order
concentrates ~94–125 flips in band 1. FFT stealth leaks more:
fft-stealth8/12/16 sign-aware ~0.70–0.73 seg, 0.85–0.97 whole;
more bands do not help, the payload stays in band 1. Forced
width/FFT (jabba/bobafett, fft-forced 8/12/16): rich AUC
~0.989–1.000 seg, 1.000 whole — detectable by design.
Failures: 1-band width capacity 162–176 bits < 216-bit frame
on 2/18 tracks; one fft-forced8 and one fft-stealth16 decode
failure (repair non-convergence/divergence).

The fix, measured in real embeds at 216 bits (6 tracks):
keyed cross-band slot permutation + codeword balance +
magnitude floor ≤0.02 takes sign-aware seg width12
0.679 → 0.495 (whole 0.944 → 0.444, an inversion at 6-vs-6,
not margin) and fft12 0.611 → 0.533 (whole residual 0.611);
sign balance closed at 0.503 both. Permutation alone does most
of the work. Cost: permutation makes decode fragile to
candidate drift — quant16 decode width 5/6 → 3/6, fft 6/6 →
4/6 — so adoption needs drift-tolerant framing or an explicit
lossless-float-only bound. Perm/balance are not yet shipped
width/FFT options; rich/album cells for the fix are unmeasured,
so the fix claim stays sign-aware-scoped. Payload cap
~216–432 bits; ≥25% fill is detectable (simulation, validated
at 216 bits), full-capacity fill 0.964/0.981. Album-scale
kilobyte arithmetic elsewhere in this README is a capacity
statement at detectable fill, not a stealth statement.

**Per-channel as shipped: sign-aware failure.** Per-channel
roughly doubles capacity (~1.9x) and is not stealthy as
shipped: sith/fix32 per-channel sign-aware seg 0.743/0.761
(darthvader-level), album5 unpaired 0.998/1.000, even though
the rich adversary alone reads 0.55–0.57 (its features have no
L/R sign-agreement term). Mechanism: the shipped encoder run
independently per channel duplicates the other channel in each
lane's chaff objective, so the agreement term is inert and L/R
sign agreement is never restored. Harness joint-lane cells
(seg 0.64–0.67, album 0.949/0.978) are better but still not
album-stealthy, and are not shipped numbers. Until a joint
L/R chaff objective ships and is measured shipped, prefer
stereo or mono sith for stealth; treat per-channel as a
capacity lane. Mono fold-first: sith_mono seg 0.518–0.532,
album 0.638/0.664, comparable to sith stereo where it fits
(14/18 carriers at 18 B); rich HGB inverts (album 0.173 —
signal, not stealth).

**moff / grandmoff: detectable, priced.** Threshold-capacity
and ride-robust lanes, no stealth claim: rich/sign-aware seg
0.98–1.00, album5 unpaired 1.000 for moff, moff_mid, and
grandmoff. moff_mid buys mono-fold survival (17/17 vs 0/17)
at slightly higher detectability. Reserve them for channels
where robustness or capacity outranks detectability.

**Sparse carriers: no results.** Speech/piano/ambient/acoustic
carriers are unmeasured; a pilot design (per-class clean sign
statistics, capacity refusal rate as a primary outcome, LOTO
by recording, repair-convergence and audibility accounting)
is in the reasoning document. No stealth claim for sparse
carriers until it exists. Likewise unmeasured: trained CNN
adversary (corpus bound, not evidence of safety), decoy
payloads, book keys, audibility ABX.

**Pick two:** no measured config is stealthy + codec-robust +
high-capacity. Stealth message at the win100 baseline: sith
stereo (or sith_mono where it fits), fresh key/payload,
≤ ~20 B/track, lossless, album ~0.70 (~0.66 RF with
chaff-jitter). Small-window payload fill changes that bound:
win15 carried 144 B/track tolerably against the measured
segment/album adversaries below; audibility ABX and a
data-rich CNN adversary remain unmeasured. Capacity message:
fix32 stereo, excerpt-scoped adversary only. Robust message:
stormtrooper/bobafett/grandmoff class, detectable by design.

### Stealth scoring

Stealth is scored by the worst measured adversary, never by average AUC.
Each configuration gets a folded-AUC vector
`V=(segment, whole-track, max-segment, album-5, transfer, unknown-geometry)`;
AUC below 0.50 is folded (`AUC*=max(AUC,1-AUC)`) because systematic
inversion is signal. Normalized risk is `r_i=(2*AUC*_i-1)/b_i` with
Class B budgets segment 0.60, whole/max/transfer/geometry 0.65, album 0.75;
composite `SRI=100*max(r_i)+5*mean(min(r_i,2))`, lower better, with the mean
only as a tie-break. Classes: **A** album-stealth, **B** tolerable stealth,
**C** excerpt-stealth/album-exposed, **D** detectable, **E** exposed.
Missing cells make the class provisional (`A_p`, `B_p`, ...); capacity is
reported as framed capacity-at-class, and null/ABX audibility stays separate.

Examples: sith stereo baseline is **Class B, Complete coverage** at
~18 B/track (album 0.732 is binding); win15 sith at 144 B is
**Class A_p** on measured segment/album cells (0.525/0.622, 308.2 framed
bits/min, SRI 50.6) but whole/max/transfer/geometry and ABX are missing
for that row; the win15 fill suite below now supplies complete 6/6
vectors for the other A_p schemes. Best complete-coverage Class A point
is fix32 win15 at 144 B (308.2 framed bits/min, SRI 61.1, 18/18).
Sith+FFT18 combined is **Class D_p** (segment 0.640, album 0.936).
Full formula, gates, coverage rules, capacity-at-class, and
classification of reported variants: `STEALTH-SCORING-2026-12-17.md`.

#### Best in class (measured, 2026-12-17)

Best framed payload rate per stealth class. Provisional (`_p`) rows are
embedded-subset or incomplete-coverage measurements and are listed
separately from complete-coverage rows; slot capacity is never used.

| Class | Best complete coverage | SRI | Best provisional | SRI |
|---|---|---:|---|---:|
| **A** | fix32 win15, 144 B/track, 308.2 framed bits/min, 18/18, 6/6 | 61.1 | sith win15, 144 B, 308.2 framed bits/min, 2/6 sparse | 50.6 |
| **B** | darthvader win15, 216 B/track, 453.3 framed bits/min, 18/18, 6/6 | 93.6 | fix32 win15, 288 B, 583.5 framed bits/min, 16/18 subset, 6/6 cells | 99.2 |
| **C** | fix32_perchan win15, 288 B/track, 616.4 framed bits/min, 18/18, 6/6 | 157.7 | darthvader win15, 288 B, 583.5 framed bits/min, 16/18 subset | 119.0 |
| **D** | fix32_perchan / darthvader_perchan win15, 432 B/track, 906.5 framed bits/min, 18/18, 6/6 | 165.7 / 200.0 | fix32_perchan win15, 576 B, 1167.0 framed bits/min, 16/18 subset | 191.3 |
| **E** | none complete at tested payloads | — | darthvader_perchan win15, 576 B, 1167.0 framed bits/min, 16/18 subset, album 0.988 | 215.0 |

Capacity-vs-stealth frontier and best-by-class graphs:
`graphs/capacity-vs-stealth.png` / `.svg`,
`graphs/class-frontier.png` / `.svg`, plotted points
`graphs/capacity-stealth-points.csv`, generator
`make_capacity_stealth_graphs.py`. Hollow markers are provisional;
SRI is measured-cells-only, missing cells are never imputed, and
ABX/CNN adversary remain unmeasured.

### Findings table (2026-12-17, updated)

This is the readable summary table. AUC 0.50 is chance. Segment AUC
is 30 s leave-one-track-out unless a row says otherwise; album-5 is
five-track aggregation. Capacity is slot capacity unless a row says
framed payload. Stealth claims are adversary-scoped, never blanket.

#### Sith dynamics

| Sith configuration | Segment AUC | Album-5 AUC | Median capacity | Usable payload | Embed fit | Cost / verdict |
|---|---:|---:|---:|---:|---:|---|
| Baseline, fresh key/payload | 0.510–0.555 | 0.525–0.732 | 298 bits | ~18 B | 17/18 | Stealthiest baseline |
| + chaff-jitter | 0.523–0.542 | 0.516–0.656 | 298 bits | ~18 B | 17/18 | No capacity cost; null ~1.3 dB louder; best album option |
| + param-jitter | 0.512–0.566 | 0.570–0.780 | 262 bits | ~18 B, tighter | 16/18 | ~12% capacity loss; recommend off |
| + both jitters, random | 0.522–0.563 | 0.616–0.755 | ~262 bits class | ~18 B, tighter | 16/18 | Not additive; worse than chaff alone |
| + both jitters, fixed key/payload | Worse than fixed baseline | Up to 0.808 | ~262 bits class | ~18 B | 15/18 | Fresh material is load-bearing |
| Rich/sign-aware adversaries | 0.539–0.560 | 0.697 | 298 bits class | ~18–20 B cap | 17/18 class | Holds excerpt-scale, lossless only |
| Max-segment adversary | 0.607 max-segment | — | 298 bits class | ~18–20 B cap | — | Aggregation is main bound |
| Density 1/4 | No AUC gain | — | ~149 bits | ~9 B class | Half capacity | Keep density 1/2 |
| Longer payload | Up to ~0.612 segment | Worse aggregation | Carrier-dependent | 36 B | 5/18 | Cap ~18–20 B/track |
| Chaff amount: none | 0.516–0.550 | 0.574–0.775 | 298 bits; 82.2 bits/min | 18 B | 17/17 embedded | Balance+matrix carry segment stealth |
| Chaff amount: ~9% of current | 0.514–0.537 | 0.568–0.703 | 298 bits; 82.2 bits/min | 18 B | 17/17 embedded | As good as current within noise |
| Chaff amount: current | 0.510–0.555 | 0.525–0.732 | 298 bits; 82.2 bits/min | 18 B | 17/17 embedded | Not a sharp optimum |
| Chaff amount: above current | 0.511–0.567 | 0.512–0.776 | 298 bits; 82.2 bits/min | 18 B | 17/17 embedded | Saturated; louder, no stealth to buy |
| Window 50 ms | 0.517–0.533 | 0.550–0.651 | 579 bits; 168.6 bits/min | 18 B tested | 18/18 | Slot capacity doubles at base stealth |
| Window 25 ms | 0.502–0.523 | 0.503–0.618 | 1,288 bits; 333.2 bits/min | 72 B filled tolerably | 18/18 at 72 B | 144 B capacity-refused on 7/18 |
| Window 15 ms | 0.500–0.514 at 18 B; 0.508–0.525 at 144 B | 0.495–0.550 at 18 B; 0.522–0.622 at 144 B | 2,174 bits; 543.8 slot bits/min; 308.2 framed bits/min at 144 B | 144 B filled tolerably | 18/18 | Cleanest small-window frontier point; ABX unmeasured |

Chaff sweep detail: `CHAFF-SWEEP-2026-12-17.md`. Parameter and
window detail: `PARAM-SWEEP-2026-12-17.md` and
`WINDOW-BREAK-2026-12-17.md`. Smaller windows improve slot
capacity, AUC, and null at fixed 18 B. Payload fill was then
measured directly (`PAYLOAD-FILL-2026-12-17.md`): segment
stealth did not break in the tested grid (max AUC 0.544);
album aggregation was the break. Tolerable here means segment
max-classifier AUC ≤0.60 and album-5 unpaired AUC ≤0.75,
known geometry, 18 carriers, median duration 238.3 s,
fresh payload+key/track, density 2, matrix+balance+chaff.
Wrong-key decodes were 0 in every payload-fill cell.

| Payload-fill variant | Embed/decode | Framed bits/min | Fill | Segment AUC | Album-5 AUC | Null median | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| win7.5, 18 B | 18/18 | 54.4 | 0.05 | 0.504–0.518 | 0.522–0.605 | −45.1 dB | Tolerable |
| win7.5, 36 B | 18/18 | 90.7 | 0.09 | 0.506–0.529 | 0.525–0.759 | −41.8 dB | Album break |
| win10, 72 B | 18/18 | 163.2 | 0.21 | 0.503–0.515 | 0.523–0.605 | −37.8 dB | Tolerable |
| win10, 144 B | 18/18 | 308.2 | 0.39 | 0.522–0.543 | 0.583–0.733 | −35.3 dB | Tolerable, album nearer threshold |
| win15, 72 B | 18/18 | 163.2 | 0.30 | 0.513–0.518 | 0.539–0.607 | −37.0 dB | Tolerable |
| win15, 144 B | 18/18 | 308.2 | 0.56 | 0.508–0.525 | 0.522–0.622 | −34.1 dB | Tolerable; cleanest frontier point |
| win25, 72 B | 18/18 | 163.2 | 0.50 | 0.507–0.529 | 0.551–0.637 | −34.9 dB | Tolerable |
| win25, 144 B | 11/18 | 287.2 on embedded subset | 0.90 | 0.511–0.522 | 0.539–0.602 | −32.4 dB | Capacity refusal, not AUC break |
| win35, 72 B | 17/18 | 161.8 | 0.74 | 0.493–0.513 | 0.498–0.594 | −33.5 dB | Tolerable on embedded subset |

Capacity/min in the full report is slot capacity; framed
bits/min and fill are the filled payload. Null is an
audibility proxy only, not ABX. AUCs are embedded-subset,
leave-one-track-out, fixed-hyperparameter, adversary-scoped
lower bounds; album confidence intervals overlap and no CNN
adversary was measured. Graph: payload-fill small-windows figure (PNG/SVG).

#### Multiband width/FFT

| Configuration | Segment sign-aware AUC | Whole-track AUC | Capacity tested | Usable payload | Decode | Cost / verdict |
|---|---:|---:|---:|---:|---|---|
| Width12 baseline | 0.679 | 0.944 | 216-bit frame | ~18 B class | Clean baseline | Band-major sign leak |
| Width12 perm+balance+floor | 0.495 | 0.444 | 216-bit frame | ~18 B class | 59/60 overall clean; quant16 width 3/6 | Near chance; drift-fragile |
| FFT12 baseline | 0.611 | 0.722 | 216-bit frame | ~18 B class | Clean baseline | Sign leak |
| FFT12 perm+balance+floor | 0.533 | 0.611 | 216-bit frame | ~18 B class | Quant16 FFT 4/6 | Near chance; drift-fragile |
| Wrong geometry after fix | 0.484–0.528 | — | 216-bit frame | ~18 B class | — | Fix load-bearing, not geometry secrecy |
| Width12 + compensating chaff f=1.0 (sim) | 0.525–0.559 | 0.556 | 216-bit frame | ~18 B class | Sim 6/6 | Album5 0.805/0.862; chaff hurts width |
| FFT12 + compensating chaff f=1.0 (sim) | 0.448–0.539 | 0.611 | 216-bit frame | ~18 B class | Sim 6/6 | Album5 0.749/0.725; no clear win |

Multiband chaff rows are series simulation validated at zero chaff,
not real embeds; null/audibility for chaff rows is unmeasured.
Keep multiband compensating chaff at zero.

#### Filter-order sweep (multiband)

Real perm+balance+floor0.02 embeds, 216-bit frame, width/FFT x
bands 8/12 x Butterworth orders 2/4/6/8/10/12/16, 6 carriers.
Classes per `STEALTH-SCORING-2026-12-17.md` (worst folded AUC,
coverage S/W/A = 3/6 Partial, provisional). Full 28-config table:
`FILTER-ORDER-2026-12-17.md`, data `filter-order-results.json` /
`filter-order.csv`, graph `graphs/filter-order.png` (SVG beside it).

The break is functional first: order 2 fails everywhere (0-2/6
decode, null -11 to -31 dB); bands8 recovers at o4, width12 at o6,
fft12 at o8, with non-monotonic 5/6 dips (width12-o8, fft8-o12).
Above threshold, segment stealth is roughly flat in order (usable
worst-folded S mostly 0.52-0.59; width8-o16 exception 0.610,
Class D_p) and album-5 cells swing non-monotonically at n=6
(5-of-6 resampling noise dominates any order trend). Null improves
to the mid orders then plateaus; slot capacity falls slightly as
order rises. Class counts: A_p 3/28, B_p 11/28, C_p 10/28, D_p 4/28,
all A_p/B_p rows at 6/6 clean decode.

| Family | Lowest 6/6 order | Best-SRI usable | S / W / A folded | Null med | Slot bits/min |
|---|---|---|---|---:|---:|
| width8 | o4 (B_p) | o4 B_p, SRI 83.2 | 0.539 / 0.528 / 0.702 | -46.3 dB | 491 |
| width12 | o6 (A_p) | o12 A_p, SRI 45.7 | 0.531 / 0.556 / 0.610 | -49.3 dB | 664 |
| fft8 | o4 (B_p) | o10 B_p, SRI 70.1 | 0.535 / 0.583 / 0.669 | -40.6 dB | 466 |
| fft12 | o8 (A_p) | o8 A_p, SRI 47.9 | 0.545 / 0.556 / 0.614 | -42.3 dB | 682 |

Order 12 is not a stealth optimum by itself: width12-o12 is the
best measured point while fft12-o12 is C_p (album 0.756). Album
cells here are sign-aware-logreg only, 5-of-6 resamples, folded
inversions flagged in the report; no CNN/ABX/transfer cells.
Quant16 survival is channel-shaped: fft8 4-6/6, width12 2-3/6.

#### Sith + multiband combined

Average track duration was 225.7 s (median 214.3 s). Combined-domain
adversary features were concatenated across dynamics, width12, and
FFT12. The multiband arms stayed near chance in their own domains;
the dynamics leak dominated combined and album AUC.

| Configuration | Median payload | Payload/min | Framed bits/min | Segment combined AUC | Whole AUC | Album-5 AUC | Clean all-arm decode | Null median |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| sith200 + FFT18 | 26 B | 6.66 B/min | 164.2 | 0.612–0.640 | 0.731/0.735 | 0.932/0.936 | 17/18 | −33.3 dB |
| sith200 + FFT36 | 44 B | 11.47 B/min | 241.1 | 0.682–0.714 | 0.824/0.824 | 0.987/0.986 | 15/18 | −32.5 dB |
| sith200 + FFT54 | 62 B | 17.06 B/min | 334.4 | 0.723–0.746 | 0.817/0.855 | 0.984/0.996 | 14/17 | −31.9 dB |
| sith200 + width18 | 26 B | 6.66 B/min | 164.2 | 0.569–0.617 | 0.781/0.765 | 0.977/0.958 | 16/18 | −33.4 dB |
| Alternating width18 + sith18 | 36 B | 9.57 B/min | 210.7 | 0.664–0.690 | 0.772/0.772 | 0.971/0.972 | 17/18 | −30.8 dB |
| Triple width+FFT+sith | 44 B target | 11.47 B/min | 261.2 | 0.753–0.787 | 0.898/0.886 | 0.999/1.000 | 0/18 | −30.9 dB |

Wrong-key false decodes were 0 in every arm/config. Sixteen-bit
quantisation was destructive: all-arm decode only 2–4 tracks per
two-arm config. Triple stacking never converged. Full method,
per-domain leak table, confidence intervals, and bounds:
`sith-multiband-report-2026-12-17.md`.

**Combined verdict:** stacking arms does not maximise stealth data
per file under a combined-domain/album adversary. It raises payload
and detectability together. Near-chance holds per-domain for
multiband and for wrong-geometry adversaries (0.50–0.54), not for
the combined system at album scale.

#### Other public methods against the same adversary suite

Own implementations at single literature-typical strengths, 18
carriers, fresh 18 B payload/key, no LSB methods. Full bounds:
`OTHER-METHODS-BENCHMARK-2026-12-17.md`.

| Method | Slot bits/min | Segment AUC | Whole AUC | Album-5 AUC | Null median | Clean exact |
|---|---:|---:|---:|---:|---:|---:|
| Spread spectrum | 240 | 0.785–0.899 | 0.835 | 0.993–1.000 | −34.4 dB | 18/18 |
| Patchwork | 240 | 0.817–0.889 | 0.781 | 0.999–1.000 | −36.9 dB | 13/18 |
| Echo hiding | 120 | 0.858–0.896 | 0.860 | ~1.000 | −20.0 dB | 11/18 |
| Phase coding | ~16,384 bits/segment | 0.953–0.964 | 0.880 | 1.000 | −4.4 dB | 18/18 |
| Block QIM | 240 | 0.712–0.772 | 0.832 | 0.973–0.998 | −41.8 dB | 18/18 |
| Sith reference | ~82 capacity bits/min | 0.510–0.555 | ~0.48–0.61 aggregation | 0.525–0.732 | −34.4 dB | 17/17 embedded |
| Width12 perm+balance reference | 62 framed bits/min | 0.495 sign-aware | 0.444 | Unmeasured | −49.0 dB | 216-bit frame |

Classic methods win robustness in several cells; none is stealthy
against this suite. Pick two still holds: stealth, capacity,
robustness.

Graphs and nonlinear fits for the parameter interactions are in
`GRAPHS-2026-12-17.md`, including the payload-fill
small-windows figure (PNG/SVG) from the
completed payload-fill table. Slot capacity and framed payload
are distinguished there; filled stealth capacity is measured
in `PAYLOAD-FILL-2026-12-17.md`, not inferred from slot
capacity.

#### Parabolic / general equations

AUC vs framed rate is smooth and near-parabolic within a fixed
scheme (win15 darthvader segment quadratic R²=0.993, LOO RMSE
0.003; album power-law R²=0.964, LOO 0.022), and window/chaff
show saturating/interior-optimum shapes. Across randomized
profiles the equations do **not** predict album AUC or stealth
class (album PI90 ≈ ±0.17, exact-class LOO ≤51%): screen with
equations, certify by measurement. Full equations, coefficients,
R²/residuals, cross-validation and prediction intervals:
`PARABOLIC-EQUATIONS-2026-12-18.md`, graph
`graphs/parabolic-fits.png`.
Tess LaCoell saw and called the relationship and its ±2 SD
predictability before the per-file calibration test; held-out
coverage was 68.0% within ±1 SD and 95.9% within ±2 SD.
Per-file tolerance: excess segment AUC grows as ~sqrt(framed rate)
per file too (beta 0.48-0.68), but a new file lands in a band, not
on the curve: LOCO RMSE 0.059-0.074, PI90 +/-0.10-0.12, residual
SD sigma(x)=sqrt(0.021^2+(0.0032*sqrt(x))^2) calibrating at
68.0%/95.9% within 1/2 SD. Duration is the consistent residual
driver; carrier-feature alpha prediction mostly fails out-of-sample.
Graphs: `graphs/percarrier-curves.png`,
`graphs/percarrier-pred-vs-meas.png`,
`graphs/percarrier-residual-sd.png`.


Prospective test (2026-12-18): equations/SD locked before measuring
win15 darthvader/fix32/sith at 36-216 B on 6 held-out corpus
carriers. Segment MAE 0.013 AUC, but SD coverage failed:
5/12 within +/-1 SD segment, 2/11 album; album MAE 0.097,
measured above prediction in 9/11 cells; exact class 2/12.
LOO SD bands do not transfer across carrier sets (album-5 here
was 5-of-6 resampling vs 5-of-18 in fitting). Equations screen,
measurements certify; prospective album SD is ~0.10 AUC, not
0.022-0.036. Full report: PROSPECTIVE-VALIDATION-2026-12-18.md, graph graphs/prospective-pred-vs-meas.png.

Widened bands: album locked SD x ~4 restores nominal 68/95
coverage (72.7% / 100% at k=4) but is wider than a stealth class;
segment has no single widening factor (per-scheme k 0.52-8.86).
Bias-corrected prospective sigma ~0.014 segment / ~0.082 album.
Coefficient shift with album above segment in 11/11 cells remains
inside bag-gain/square-root-law shape bounds.

#### Future work: minimum-deflection sender (untested)

**Hypothesis only -- not implemented, not measured.** A future
minimum-deflection sender would assign per-frame/bin statistical
distortion costs `rho_i` and route payload with syndrome-trellis or
polar codes to minimize total deflection, rather than optimizing
psychoacoustic masking alone. Low cost would go to spectrally flat,
phase-chaotic, dense transient material; high cost to predictable
tonal/smooth frames; near-infinite cost to silence, decay tails, and
sparse passages. Stereo costs would be coupled, with terms for
time-domain residual/Markov statistics, mel-cepstral derivatives,
phase/sub-band correlation, and spectrogram texture. Allocation would
use a bag horizon long enough to wait for high-entropy material but
capped so payload does not cluster into a local anomaly.

This is plausible against measured data -- framed rate drove AUC,
dilution helped, album aggregation bound stealth, per-file
coefficients varied, sparse carriers were frame-starved, per-channel
fills leaked more, and excess chaff hurt -- but it is bounded by
unmeasured MFCC/CNN adversaries, unmeasured ABX, possible
detector-cost overfitting, and possible max-segment clustering.
Success would mean lower coefficient/alpha and higher
capacity-at-class at the same framed bits/min on held-out carriers,
not a repeal of square-root-law shape. Detail:
`METHODOLOGY-OF-INQUIRY-2026-12-18.md` section 10.1 and
`PARABOLIC-EQUATIONS-2026-12-18.md`.

#### Randomized interaction sweep

120 randomized configurations (48 dynamics, 72 multiband); 98 usable for
predictive modelling. Tolerable means segment AUC ≤0.60 and album-5 AUC
≤0.75. Dynamics: 23/48 tolerable; best full-embed point dyn37
(win16.14 ms, density 2, 111 B, 18/18 decode, wrong-key 0, 241.7 framed
bits/min, segment 0.562, album 0.656, null −35.3 dB). Multiband: 9/72
tolerable; best mb23 (FFT12 order12, density 2, 42 B, 6/6 decode, 117.3
framed bits/min, segment 0.538, album 0.696, null −40.8 dB; six-carrier
rows, noisier album estimates). Density-1 rows again lost key protection
in places (113 wrong-key decodes across the sweep); density ≥2 remains
required for a key-bound claim. Predictive segment-AUC test R² was
0.50–0.57, album R² 0.10–0.33, null R² 0.91–0.97: interactions are real
and partly predictable, not a substitute for measuring a chosen config.
Interpretation: framed payload rate, not slot capacity, is the stealth
cost driver, and album aggregation is where it shows first. Multiband
segment/album AUC track payload strongly (Spearman 0.69/0.74) while
bands/order barely matter; dynamics is far flatter (0.27/0.42) and
tolerates parameter movement that breaks multiband. Chaff has an
interior optimum in both arms — excess chaff degrades stealth. Album
AUC is poorly predictable from parameters (test R2 0.10-0.33) and must
be measured per configuration. Provisional stealth classes
(segment+album only): dynamics 12 A_p / 6 B_p of 31 full-embed rows,
max 241.7 framed bits/min at B_p (dyn37, win16.14 ms, density 2,
111 B); multiband 5 A_p / 4 B_p of 55, max 117.3 at B_p — dynamics
dominates capacity-at-class at every class, and multiband's failure
mode is album aggregation. The best randomized dynamics rows cluster
at win 12-29 ms, density 2-3, fill 0.1-0.5, independently
corroborating the win15 frontier; fill above ~0.6 had no tolerable
dynamics rows, so win15-144 B (fill 0.56) is near the predicted edge
and should not be extrapolated upward.
Full report/data/graphs: `RANDOMIZED-INTERACTIONS-2026-12-17.md`,
`randomized-interactions-results.json`, `randomized-interactions.csv`.

#### Prior-scheme window retest

Prior schemes retested at 15/25/100 ms windows, 18 carriers, fresh
18 B payload + key per track, known-geometry rich/sign-aware
adversaries. Classes are worst-adversary provisional (`_p`, 3/6
coverage: segment/whole/album-5; max-segment, transfer, and
unknown-geometry missing), per `STEALTH-SCORING-2026-12-17.md`.
Small windows rescue several schemes at fixed 18 B: darthvader,
fix32, sith, lukeskywalker1, and per-channel variants reach A_p at
win15 (segment 0.507-0.521, album-5 0.540-0.594); fix32/sith/
lukeskywalker1 also reach A_p at win25. At win100 only fix32 and
sith stay tolerable (B_p); darthvader/lukeskywalker1 are D_p and
per-channel/classic methods E_p. Robust/capacity presets
(stormtrooper, grandmoff, moff, moff_mid, jabba1, bobafett1) stay
E_p at every window. Bounds: mono rows duplicated mono to identical
stereo channels (AUC 1.000 is a channel-identity artifact, not the
fold-first mono result); classic small-window rows mostly failed
decode (spread 0/18 win15, echo 1/18, patchwork 0/18 embed), phase
coding wrong-key decoded throughout, and block QIM (A_p win15,
18/18 decode) had 0 quant16/gain/mono survival. Wrong-key was 0
for all dynamics/width schemes. ABX and CNN adversary unmeasured.
Full table/report/data: `WINDOW-RETEST-2026-12-17.md`,
`window-retest-results.json`, `window-retest-summary.csv`.

#### Win15 payload-fill adversaries (full vector)

The win15 A_p schemes from the window retest (darthvader, fix32,
lukeskywalker1, and per-channel variants) payload-filled against the
full stealth vector V=(segment, whole, max-segment, album-5, transfer,
unknown-geometry), 18 carriers, fresh payload+key/track, wrong-key 0
throughout. Single-lane payloads 18-288 B; per-channel totals
36-576 B split across lanes.

Capacity at class: darthvader A to 72 B (163.2 framed bits/min),
B to 216 B (453.3, SRI 93.6), C_p at 288 B on a 16/18 subset.
Fix32 A to 144 B (308.2, SRI 61.1) — non-monotonic: B at 72 B
(album 0.671), A at 144 B (album 0.648), C at 216 B (whole-track
0.699), B_p at 288 B on a 16/18 subset (583.5 framed bits/min);
the subset row is not a complete-coverage capacity claim.
Lukeskywalker1 A_p to 72 B (164.6, 17/18 subset), C_p at 144 B
(album 0.784, unknown-geometry 0.636), D_p at 288 B (10/18 subset).
Per-channel lanes fill worse than single-lane at equal total payload:
darthvader/fix32 per-channel A only at 36 B, B at 72 B, C at 144 B,
D at 288-432 B, E_p/D_p at 576 B subsets; sith_perchan A to 72 B
(181.3), B at 144 B (326.3, SRI 88.2), D at 288 B. Transfer and
unknown-geometry cells stay near chance (worst 0.696/0.769, both at
exposed payloads) — aggregation (album/max-segment/whole) is the
binding adversary, not geometry secrecy. Nulls at A/B points run
-41 to -31 dB; audibility ABX and data-rich CNN adversary remain
unmeasured, survivability was not measured in this suite.
Full grid/report/data: `WIN15-FILL-2026-12-17.md`,
`win15-fill-results.json`, `win15-fill-scored.json`,
`win15-fill-summary.csv`.

### Audibility

Mastering engineer's ears:

- Threshold-strong is audible, though the music survives.
- Differential weak sounds like "an inferior (not necessarily bad)
  master".
- Stealth variants sound "pretty good".

Not transparent; survivable, with plausible deniability as a
mediocre master.

## Channel 2: Rancor (stereo width)

Width is a co-equal channel in `deathstar.py` (scheme `width`,
presets jabba/bobafett/lukeskywalker, `--bands/--floor-hz/--order`).
`rancor.py` is the original single-band module, framing preserved so
existing files decode.

It embeds in mid/side width ratio per 100 ms window: differential
sign bit, same keyed selection and winnow-and-chaff.

| Preset | Mode | Measured |
|---|---|---|
| `jabba` | weak | Detectable, MP3-fragile |
| `bobafett` | guard on | Survives MP3 320k joint stereo 4/4 — M/S coding stores this channel |
| `lukeskywalker` | stealth | Classifier AUC 0.570 single-band |

Capacity 259–480 bits/track single-band. Mono fold-down kills it cleanly.

### Multiband width (band-count sweep, 2026-12-14)

Splitting width embedding across frequency bands (250 Hz floor, below
untouched) multiplies capacity — up to a measured failure boundary
(`rancor-band-count-2026-12-14.md`, code `rancor_band_sweep.py` /
`rancor_diag.py`).

- **Order-2 crossovers fail at ≥8 bands:** write/measure basis
  mismatch — time-varying per-band gains leak across crossovers,
  repair loop winds up (gains to 43–49 dB, nulls −3…−17 dBFS,
  candidate-set drift scrambling decoder slot selection). Diagnosis
  by instrumented trajectories and independent code trace.
- **Sharper crossovers fix it monotonically** (zero-phase filtering
  doubles effective slope; order 12 ≈ 144 dB/oct):
  - **12 bands order-12 clean** — Golden 2,288 bits (null −33.3),
    Sabrina 2,987 bits (null −37.1), converged, bit-exact,
    max gain ≤5.1 dB. 12-band decoded 6/6 corpus tracks (2026-12-15).
  - **16 bands order-12** decodes bit-exact on Golden/Sabrina
    (Sabrina ~3,841 bits, null −36.6) without formal convergence in
    60 repair iterations, but only 4/6 across the corpus —
    16 is carrier-dependent, 12 is the reliable ceiling.
  - **20/24/32 bands order-12 fail everywhere** (nulls −22 to +2,
    gains to 48 dB) — rancor frontier is 16 decode / 20 dead.
- **Ear verdict** (Sabrina 16-band): "isn't bad at all... a little
  psychoacoustic weirdness, but not enough to cause any listenability
  issues."
- **Album-scale payload:** ~4–7 KB (12-band width + dynamics,
  10–15 tracks), ~5–8 KB at 16-band. A URL, a key, coordinates, a
  small image across an album — blueprint-adjacent, honestly bounded.

Combined with the dynamics channel, there are potentially many
independent channels in one file (dynamics + width bands), with
independent keys, each surviving a different adversary (codec, gain
rides, classifier). Mono fold-down after embedding kills every
channel as measured 2026-12-15 (confirmation post-mortem PM-1);
pre-collapsed mono carriers work for dynamics/FFT (mono-native report).

No single scheme wins everywhere. The system is the portfolio, chosen
by measured failure boundaries.

Reproduction: `rancor_band_sweep.py` (env `RANCOR_ORDER`, floor
options) against the corpus tracks named in the reports.

## Channel 3: FFT amplitude bands

Per-band amplitude dynamics (`fftband_probe.py`, report
`fft-band-probe-2026-12-14.md`): differential sign bit per frequency
band, equal per-channel band gains (width preserved).

Mono, honestly: embed-then-fold survival was disproven 2026-12-15
(FFT12 fold-after 0/6), but fold-first mono-native FFT12 decodes
6/6, FFT16 5/6.

| Bands (order-12 unless noted) | Result |
|---|---|
| 6 (order-4 ceiling) | Decodes; order-4 ceiling is 6 bands |
| 12 | Converged — Sabrina 2,709 bits, null −29.4; 6/6 corpus tracks decode |
| 16 | Clean decode Golden/Sabrina; 5/6 corpus |
| 20 | Decode with candidate drift |
| 24 | Dead |

- Steganalysis AUC at 12/16 bands order-12: 1.000 both
  (see [Steganalysis](#steganalysis)).
- Nulls louder than width (−26…−29 vs −31…−37).
- MP3 mostly fails at weak forcing.
- Per-channel FFT (L/R independent mono carriers, 2026-12-15):
  1.90x capacity at equal null, image perturbation no larger than
  stereo encode — see `per-channel-fft-2026-12-15.md`.

Compute profile and unified-tool verification are in the report.

## Reproducing the reports

Exact table values require the original audio (commercial masters
and premaster work, not included here).

The parameters, message (`Death Star plans!!`, 18 B unless a report
says otherwise) and key (`rebellion-key`) below reproduce the method
on any lossless carrier. The findings generalize across the
14 carriers tested.

Corpus copies were 44.1 kHz float WAV; other-artist runs used
native rates.

| Report | Reproduction parameters |
|---|---|
| Threshold corpus + robustness matrix (`robustness-matrix-2026-12-14.md`) | `--scheme threshold --mode {weak,strong} --density 1/4 --candidate-band-db 3 --margin-db 0.5 --chaff markov --max-nudge-db {3.5 weak, 6 strong}`; threshold is the printed median-derived value. The matrix's gain FAIL rows predate the gain-search decoder — reproduce them with `--gain-search-db 0`; with the default search those rows PASS. Codec/dither/SRC transforms via ffmpeg (e.g. `ffmpeg -i out.wav -b:a 320k out.mp3`, decode back to WAV, then extract with the same options). |
| Differential corpus (`differential-report-2026-12-14.md`) | `--scheme differential --mode weak --ratio-db 1.0` and `--mode strong --chaff markov` (density 1/2, guard on). |
| MP3 hardening (`mp3-hardening-report-2026-12-14.md`) | Differential weak at `--ratio-db {1.0,1.5,2.0}` (candidate/guard bounds follow automatically), ffmpeg MP3 320k/192k round-trip, extract at the same ratio. Ratio 1.5 = `--preset stormtrooper`. |
| Chaff variants (`chaff-variants-report-2026-12-14.md`) | Differential strong with `--chaff {tuned,carrier,none}`; `--preset grandmoff` is the tuned variant. |
| Other-artists corpus (`other-artists-corpus-2026-12-14.md`) | Threshold weak/strong as above; differential `--preset stormtrooper` and `--preset grandmoff`. |
| Steganalysis classifier (`steganalysis-classifier-2026-12-14.md`, script `steganalysis_classifier.py`) | Leave-one-track-out logistic regression on 30 s segment features; needs clean + embedded WAVs per track (not in repo). |
| Detection fixes (`detection-fixes-report-2026-12-14.md`, script `detection_fixes_sweep.py`) | Variant table maps to options, e.g. kitchen guard-none = `--mode strong --chaff none --mag-floor 0 --guard off --touch flips --payload-only`; preserve-flips guard-none adds `--mag-mode preserve` and is `--preset darthvader`. |
| Window size (`window-size-report-2026-12-14.md`, script `window_sweep.py`) | `--win-ms {25,50,100,200,250,500}` per scheme; 100 ms is a good default, not magic. |
| Spec and rulings | `spec-2026-12-14.md` |
| Prior art | `references.md` (Rivest chaffing-and-winnowing is the direct ancestor; multi-threshold LSB is the nearest neighbor to distinguish from). No prior art found in surveys/literature searched for this combination. |

## Test suite

```sh
deathstar.py selftest FILE.wav [FILE.wav ...] [--quick] [--jobs 8]
```

Runs all 12 preset/channel configs on each carrier:

- dynamics stormtrooper/moff/grandmoff/darthvader
- width jabba/bobafett/lukeskywalker, single + 12-band order12
- lukeskywalker/bobafett key-derived geometry

Transforms: MP3 320k via ffmpeg if present, mono fold-down, wrong
key, static gain, gain rides. Prints a per-file matrix plus aggregate
pass counts with capacities/nulls.

Published negative results are marked `FAIL*` — a FAIL there confirms
the bound. `--quick` skips the slow 12-band/geometry configs.

The FFT amplitude-band channel lives in `fftband_probe.py` and is not
covered by selftest. `confirmation.py` is the harness behind
`confirmation-2026-12-15.md`.

## Audit

Independent code/spec audit 2026-12-14 (`audit-opencode-2026-12-14.md`):

- Spec faithfully implemented.
- Conclusions valid within measured bounds.
- No bugs invalidating results.
- One overstated capacity claim corrected (and since re-measured
  upward by the band-count sweep above).

Summary: `SUMMARY-2026-12-14.md`.

Research-arm audit 2026-12-17 (`audit-opencode-research-2026-12-17.md`):
multiple models, independently, audit-only — no code or document
changes, findings reported with suggested fixes described, not
applied. Reasoning and statistics behind the 2026-12-17 results:
`reasoning-statistics-2026-12-17.md`.

## Files

- `deathstar.py` — unified tool: dynamics + width channels
  (this README's subject)
- `dynstego.py`, `dynstego_differential.py`, `rancor.py` — original
  modules, unchanged
- `fftband_probe.py`, `profile_encode.py` — FFT amplitude-band channel
  + encode-cost profile
- `per_channel_fft.py`, `mono_native.py`, `confirmation.py` —
  per-channel, mono-native, confirmation harnesses, with
  reports/results JSON
- `sign_fixes.py`, `auc_verify.py`, `steganalysis_strong.py` —
  sign-preservation fixes, AUC verification, stronger-steganalysis
  harnesses, with reports/results JSON
- `options_interaction_sweep.py`, `options_interaction_analysis.py` —
  randomized flippable-options sweep (180 combos, 951 jobs) +
  analysis, with report, raw JSONL, and summary JSON
- `reasoning-statistics-2026-12-17.md` — reasoning/statistics
  synthesis for the 2026-12-17 adversary arms (sith/fix32,
  jitter, width/FFT all-schemes + perm+balance+floor,
  per-channel shipped failure, moff/grandmoff, sparse-carrier
  pilot design, failures and claim language)
- `audit-opencode-research-2026-12-17.md` — independent
  multi-model audit note (audit-only) for the research arm
- `CHAFF-SWEEP-2026-12-17.md`, `OTHER-METHODS-BENCHMARK-2026-12-17.md`,
  `PARAM-SWEEP-2026-12-17.md`, `WINDOW-BREAK-2026-12-17.md`,
  `sith-multiband-report-2026-12-17.md`, `PAYLOAD-FILL-2026-12-17.md`,
  `GRAPHS-2026-12-17.md`, `WINDOW-RETEST-2026-12-17.md`
  — late 2026-12-17 adversary/capacity reports, with harnesses,
  raw results JSON, and frontier figures
- `METHODOLOGY-OF-INQUIRY-2026-12-18.md` — methodology of inquiry,
  beginning to end
- `spec-2026-12-14.md`, `references.md`
- Reports: robustness matrix, differential, MP3 hardening, chaff
  variants, other-artists corpus, steganalysis classifier, detection
  fixes, window size (all `*-2026-12-14.md`); reproducibility,
  confirmation, mono-native, per-channel FFT, AUC verification,
  stronger steganalysis, sign fixes, stealth multiband,
  options-interaction sweep (all `*-2026-12-15.md`), with sweep
  scripts and raw JSON where applicable.

A paper PDF will follow. Many boffins died to bring us this information.

### OpenCode code/findings audit (2026-12-17)

FFT amplitude-band embed/extract is now in `deathstar.py` (`--scheme fft`,
presets `fft-jabba`, `fft-bobafett`, `fft-lukeskywalker`,
`fft-lukeskywalker-per`), and sign-preservation options are accepted for
width multiband. Audit fix: combined/mid FFT mode originally duplicated
the encoded mono signal into both channels, destroying stereo and giving
nulls as loud as about −8 dB on a stereo carrier; it now adds only the
embed delta to each channel, preserving side signal exactly. Per-channel
FFT is redundant L/R carriage of the same framed payload, not double
capacity. New FFT presets are **unscored** under
`STEALTH-SCORING-2026-12-17.md` until worst-adversary segment/album/
whole/max-segment/transfer/unknown-geometry cells are measured; embed/
decode success and null alone do not establish a stealth class.
Incomplete suites are not reported as findings. Detail:
`OPENCODE-REVIEW-2026-12-17.md`.

## License

BSD 3-Clause License — see [LICENSE](LICENSE). Third-party libraries and dependencies remain under their own respective licenses.
