# Randomized flippable-options interaction sweep — 2026-12-15

**STATUS: run 2026-12-15 on bailetaraan, exactly as
pre-registered** (seed 20261215, 180 combos, 951 jobs, thread
caps 1, `--jobs 6`, 18 carriers = confirm-corpus 6 + repro-corpus
12; no design change). Raw data:
`options-interaction-results.jsonl` (951 rows),
`options-interaction-summary.json` (harness analysis),
`options_interaction_analysis.py` (tables below). Headlines:
clean decodability is near-ceiling under random option flips
(923/924 embedded decode exact); the inert-options prediction
holds; and two bound revisions fall out — `--density-den 1`
removes keyed winnowing so wrong keys decode, and threshold
`--channels mid` survives embed-then-mono-fold. No steganalysis
in this sweep: never claim stealth from these numbers.

Tess's ask (2026-12-15): "at some point we should test random
flippable options to see what interactions are on decodability.
Just to have a wide breadth of data." Capacity is the line: every
combination records capacity bits, and the summary reports median
capacity per option level alongside decodability.

## Pre-registered design (seed 20261215, reproducible)

Harness: `options_interaction_sweep.py` (same directory; imports
`deathstar.py` at commit 269efb9, preset `sith` included). Only
options that exist in the CLI and pass `deathstar.validate()` are
sampled; no invented flags. All 180 sampled combinations validate
clean (checked at design time, no audio compute).

Each combination starts from a preset, then independently flips
each flippable option with probability 0.6 to a uniform level —
so preset × override interactions are measured, and no option is
silently inert-by-construction in the design (see structural
finding 1 for where the code makes some inert anyway).

- **Differential arm:** 96 combos × 6 carriers (3 when sign-chaff
  at win ≤ 50 ms; greedy chaff cost) = 555 jobs on the 6-carrier
  sandbox corpus listing, more carriers per combo sampled from the
  full set when run against the 18-track confirm+repro corpora.
  Preset base {stormtrooper, grandmoff, darthvader, sith}; flips:
  mode {weak,strong,stealth}, win_ms {50,100,200}, density_den
  {1,2,4}, ratio_db {0.75,1.0,1.5,2.0} (cand/guard follow unless
  overridden — they are not flipped independently in this sweep),
  chaff {markov,tuned,carrier,uniform,none}, guard
  {on,off,sampled}, mag_floor {0,0.3}, mag_cap {1.2,1.8,2.5},
  min_peak_db {−50,−40,−30}, touch {all,flips}, payload_only,
  mag_mode {sample,preserve}. The three sign-fix flags
  (`--sign-chaff`, `--codeword-balance`, `--matrix-embedding`)
  are stratified: exactly 12 combos per each of the 8 on/off
  triples.
- **Threshold arm:** 48 combos × 6 carriers = 288 jobs. Preset
  moff; flips: mode {weak,strong}, win_ms, density_den {2,4,8},
  margin_db {0.25,0.5,1.0}, chaff, statistic {peak,rms},
  channels {max,per,mid}, candidate_band_db {1.5,3,6,none},
  max_nudge_db {3.5,6}, touch, payload_only, gain_search_db
  {0,3}. Extract uses the embed-side median thresh_db exactly
  (the recorded-thresh workflow).
- **Width arm:** 36 combos × 3 carriers = 108 jobs. Preset base
  {jabba,bobafett,lukeskywalker}; geometry stratified 18 fixed /
  18 key. Flips: mode, win_ms, density_den, ratio_db
  {0.75,1.0,1.5}, chaff, guard; when geometry=fixed, bands
  {1,4,8,12,12}, floor_hz {200,250,400} (never below 200 Hz),
  order {4,8,12}. Key-geometry derived values are recorded per
  job.

Per job: seeded random 12-byte payload (168 framed bits) and
16-byte key. Capacity refusal at 12 B is recorded, then a 4-byte
payload (104 framed bits) is tried so decodability conditional on
fitting is still measured (flagged). Recorded: capacity bits,
outcome (embedded / refusal / non-convergence / error, with the
exception text), clean exact decode, null dB relative to carrier
RMS, peak dBFS, wrong-key decode (must fail), transform decodes —
static gain +2.5 dB, ride ±2 dB/60 s, mono fold (known-negative
control), MP3 320k on a seeded ~15% subset. Width arm: gain /
mono / wrong-key on all jobs, ride / MP3 on the subset
(multiband decode cost).

Analysis (built into the harness, `--analyze-only`): per arm,
main effects per resolved option level (n, embedded vs
refused/failed, clean/gain/ride/MP3 rates with counts, median
capacity, median null) and two-way interaction cells (n ≥ 24)
ranked by deviation of observed rate from the additive marginal
expectation, with counts. Failures and refusals stay in the
denominators where they belong; nothing is excluded silently.

## Structural findings (from the shipped code, pre-run)

1. **Any sign-fix flag reroutes differential encoding.**
   `diff_encode` sends any of sign_chaff / codeword_balance /
   matrix_embedding to `signfix_encode`, which is preserve-
   magnitude touch-flips always and does not read mode, chaff,
   guard, touch, payload_only, mag_floor, mag_cap, or mag_mode.
   Prediction the sweep will test: with ≥1 sign flag on, those
   seven options have zero effect on capacity/null/decode (except
   through cand_db via ratio_db, win_ms, density_den,
   min_peak_db, which signfix does read). This is the largest
   interaction in the option space and it is structural, not
   statistical. Whether that silence is acceptable CLI behaviour
   (vs. a validate() refusal like the cross-scheme options get)
   is Tess's call — flagged, not changed.
2. **Decoder asymmetry:** sign_chaff alone leaves the decoder
   untouched (diff_decode only reroutes on codeword_balance /
   matrix_embedding), consistent with the sign-fixes report.
3. **Width guard only acts in strong mode** (`guard == "on" and
   mode == "strong"` in width_encode); guard=sampled is inert in
   the width scheme. Prediction: guard × mode interaction cell
   with guard effect only under strong.
4. **Stealth mode pulls in its parameter set** unless overridden
   (resolve_config), so mode=stealth flips interact with every
   STEALTH key not explicitly flipped. The harness records the
   resolved config per job so main effects are computed on
   resolved values, not on what was typed.

## Runbook (main session, bailetaraan only)

```
# copy deathstar.py + options_interaction_sweep.py to bailetaraan
# (distinct dir, e.g. ~/dynstego/options-sweep-2026-12-15/)
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  ~/steg-strong-venv/bin/python options_interaction_sweep.py \
  --jobs 6 \
  --carriers ~/dynstego/confirm-corpus ~/dynstego/repro-corpus \
  --out options-interaction-results.jsonl \
  --summary options-interaction-summary.json
# checkpointed JSONL: rerunning resumes; --analyze-only rebuilds
# the summary from the JSONL.
```

Thread caps are mandatory (a prior run oversubscribed bailetaraan
to load ~46/16). Do not run on the Mac (Femme Fatales set
2026-12-16) and not in the sandbox (Tess's compute policy).
Expected size: 951 jobs at 6 carriers/combo sampling; width
multiband jobs dominate runtime. If runtime threatens the bound,
the width arm can be split out by filtering the JSONL plan —
do not silently shrink the design; record any change here.

## Results (2026-12-15)

### Arm headlines

| Arm | Jobs | Embedded | Clean decode | Gain +2.5 dB | Ride ±2/60 s | Mono fold | MP3 320k (subset) | Capacity med (min–max) | Null med dB rel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| differential | 555 | 536 | 536/536 | 450/536 (0.840) | 26/536 (0.049) | 0/536 | 2/86 | 412 (60–1,792) | −34.95 |
| threshold | 288 | 281 | 280/281 | 220/281 (0.783) | 0/281 | 46/281 | 13/37 | 498 (22–2,520) | −21.46 |
| width | 108 | 107 | 107/107 | 107/107 | 7/16 | 0/107 | 1/16 | 2,130 (113–13,127) | −36.37 |

924/951 embedded; 66 jobs fell back to the 4-byte payload after
12-byte capacity refusal (differential 43, threshold 19, width 4).
Random flips destroy the tuned transform-survival configurations
(differential MP3 2/86, ride 26/536; width MP3 1/16) — survival
is a property of specific option combinations, not of the scheme
in general. That is the breadth-of-data point Tess asked for.

### Failure modes (27 non-embedded + 1 clean-decode failure)

- Capacity below even the 104-bit fallback: differential combos
  006 (×5), 023 (×6), 037 (×4), 086 (×1) — all win 200 ms and/or
  density_den 4, three of four with matrix embedding (capacity
  2/3); threshold 009/010/014/016/029/042 (×1 each, five of six
  on heatsync-far-beyond, capacities 22–65 bits).
- Verify-and-repair non-convergence: differential 007 (×2,
  sith base flipped to mode weak + guard on, sign flags all off),
  083 (×1, density_den 1 + uniform chaff + guard on); threshold
  002 (×1, channels mid + candidate_band none).
- Width 003 ×1: "width self-decode failed after repair"
  (key geometry, 8 bands order 12, win 50, density_den 1).
- One embedded-but-not-clean: threshold-037-heatsync-far-beyond
  (channels per, candidate_band 1.5, max_nudge 3.5). Every other
  embedded job (923/924) decodes bit-exact clean.

### Inert-options prediction: holds

With ≥1 sign-fix flag on (n=483 differential jobs), the eight
options `signfix_encode` ignores show near-zero effect ranges
across resolved levels, versus large ranges with all sign flags
off (n=72). Clean decode is 1.000 at every level in both strata
(ceiling), so the discriminating statistics are null and
transform survival:

| Option | Null-median range, sign-on | Null-median range, sign-off | Ride-rate range, sign-on | Ride-rate range, sign-off |
|---|---:|---:|---:|---:|
| mode | 1.16 dB | 5.31 dB | 0.013 | 0.481 |
| chaff | 0.97 | 8.15 | 0.036 | 0.412 |
| guard | 0.42 | 1.61 | 0.023 | 0.333 |
| touch | 0.04 | 1.05 | 0.018 | 0.726 |
| payload_only | 0.01 | 7.64 | 0.011 | 0.030 |
| mag_floor | 0.37 | 0.08 | 0.029 | 0.078 |
| mag_cap | 0.75 | 1.24 | 0.048 | 0.317 |
| mag_mode | 0.25 | 0.08 | 0.025 | 0.078 |

Residual sign-on ranges are sampling correlation between
independently flipped options (and mode=stealth pulling
ratio/cand_db in `resolve_config`), not encoder reads — the
code path is structural. Options signfix does read still move
things sign-on: win_ms capacity-median range 591 bits,
density_den 603 bits, ratio_db null range 2.64 dB. Verdict:
flipping mode/chaff/guard/touch/payload_only/mag_* while a sign
flag is on silently does nothing. Whether `validate()` should
refuse that (as it refuses cross-scheme options) remains Tess's
call — flagged, not changed.

Cost of the sign-fix reroute itself, same sweep: sign-on
(n=483, embedded 467) ride 10/467 (0.021), MP3 0/74, gain
387/467 (0.829), null median −35.44, capacity median 394;
sign-off (n=72, embedded 69) ride 16/69 (0.232), MP3 2/12,
gain 63/69 (0.913), null median −30.4, capacity median 506.
Preserve-magnitude touch-flips are quiet and fragile, as
measured before; the sweep prices that across the option space.
Per sign triple (sign_chaff, codeword_balance, matrix):
capacity medians 280–425 with matrix on vs 392–632 without
(matrix 2/3 cost visible through flip noise); ride ≤4/72 in
every sign-on triple.

### Bound revision 1: density_den 1 removes the key

Wrong-key decode is not rare in this sweep — it is exact and
structural. Differential density_den 1: wrong key decodes
70/143; density_den 2: 0/310; density_den 4: 0/83. Width
density_den 1: 38/38; density 2/4: 0/69. At density 1 every
candidate is selected, keyed winnowing selects nothing, and the
payload sits in candidate order for anyone. Differential
exceptions are exactly the keyed-mask cases: with
codeword_balance on, wrong key succeeds only 17–22% (the
q=0 plain-mask cases); without it, 17/17 + 18/18 + 18/18.
Threshold never sampled density_den 1 (levels 2/4/8), wrong key
0/281. README's "content stays key-bound in every mode" is
revised: key-bound at density_den ≥ 2; density 1 is a
capacity-for-secrecy trade the encoder must choose knowingly.

### Threshold findings

- **`--channels mid` survives embed-then-mono-fold: 45/45**
  (channels max 1/188, per 0/48). Mid is the mono signal, so
  this is mono-native embedding inside a stereo file. It
  revises the confirmation PM-1 bound: fold-after kills every
  *default* channel; threshold-mid is the measured exception.
  Cost: capacity median 342 vs max 482 / per 948, null −19.31.
- Gain search is the whole static-gain story: gain_search_db 3
  → gain decode 220/221; 0 → 0/60.
- candidate_band_db none: null median −14.28 (vs −24.74 at 1.5),
  peak to +12.11 dBFS (threshold-021, statistic rms), gain
  35/35. Unbounded candidate band buys robustness with loudness
  and peaks; float delivery mandatory.
- statistic rms: MP3 7/7 (small n), null −17.81 vs peak −22.28;
  channels per: MP3 5/6, capacity median 948. Both are
  small-subset signals, recorded as such.
- Threshold ride 0/281 across all flips: no option combination
  sampled makes threshold ride-proof. Consistent with prior
  bounds.

### Width findings

- Guard × mode prediction consistent, at a clean/gain ceiling:
  every mode×guard cell decodes clean and survives gain
  (107/107 both). Null medians: stealth −43.97…−47.10 across
  guard levels (guard inert outside strong, as coded); strong
  guard on −31.39 (n=6) vs off −35.47 (n=15) vs sampled −33.32
  (n=6), confounded by band count.
- Geometry key vs fixed: clean 53/53 vs 54/54, capacity median
  2,717 vs 1,556 (key geometry draws 8–12 bands), null −35.47
  vs −36.8, MP3 subset 1/8 vs 0/8.
- Width transform subset is small (ride/MP3 n=16): ride 7/16,
  MP3 1/16 under random flips. Bobafett's MP3 survival does not
  survive arbitrary option flips (bands/mode/density all move).
- Capacity is the line and width pays it: density_den 1 median
  5,014 bits (but see key bound above), win 50 ms median 7,938,
  12 bands median 3,170 vs 1 band 233. Job cost: median 130 s,
  max 946 s (multiband repair + repeated decode).

### Two-way interactions (harness, n ≥ 24 cells)

Largest deviations from additive expectation are mostly
preset-label artifacts: sign flags were stratified independently
of preset base, so e.g. preset=sith with sign flags flipped off
is not sith. Differential ride: preset sith × touch all
observed 0.333 vs additive 0.144 (n=27) and mode weak × preset
sith 0.333 vs 0.178 (n=33) — these are the sign-off weak/guard
configurations that retain ride survival. Threshold gain:
candidate_band 6.0 × margin 0.5 observed 0.833 vs 0.591 (n=36);
max_nudge 3.5 × payload_only 0.600 vs 0.813 (n=30). Width clean
is at ceiling (all deviations 0.0). Full ranked lists are in
`options-interaction-summary.json`.

### Capacity cost per option level (medians, flip-noise included)

- Differential: win 50/100/200 ms → 814/395/230 bits;
  density_den 1/2/4 → 792/386/170; ratio_db 0.75–2.0 → 374–437
  (flat); matrix triples 280–425 vs non-matrix 392–632.
- Threshold: win 50/100/200 → 1,065/498/226; density_den 2/4/8
  → 913/514/256; channels per/max/mid → 948/482/342.
- Width: bands 1/4/8/12 → 233/988/2,712/3,170; density_den
  1/2/4 → 5,014/1,746/1,555; win 50/100/200 → 7,938/2,250/1,099
  (key-geometry windows 80/125 ms also sampled).

## Reproduction (as run)

```
# bailetaraan, ~/dynstego/options-sweep-2026-12-15/
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  ~/steg-strong-venv/bin/python options_interaction_sweep.py \
  --jobs 6 \
  --carriers ~/dynstego/confirm-corpus ~/dynstego/repro-corpus \
  --out options-interaction-results.jsonl \
  --summary options-interaction-summary.json
~/steg-strong-venv/bin/python options_interaction_analysis.py \
  options-interaction-results.jsonl
```

## Bounds / unmeasured even after the run

- Decodability/null/capacity only; no steganalysis AUC in this
  sweep (the sign-aware adversary numbers live in
  `sign-fixes-2026-12-15.md` / `steganalysis-strong-2026-12-15.md`;
  never claim stealth from this sweep).
- FFT amplitude-band channel (`fftband_probe.py`) is not in
  deathstar.py's CLI and is out of scope here.
- cand_db/guard_db are not flipped independently of ratio_db;
  gain_step_db, thresh_db supply, and out-format are not flipped.
- One payload size primary (12 B) + fallback (4 B); payload-length
  dependence beyond refusal recording is unmeasured.
- Ear verdict unmeasured, as everywhere.
