# Methodology of inquiry — from first question to measured bounds

*2026-12-18. This document describes how the research in this
repository was conducted, beginning to end: the origin of the
question, the hypotheses, the system built to test them, the
adversaries built to break it, the measurement protocols, the
sweeps, the scoring system, the interpretation rules, and the
bounds that remain. It is a methods record, not the paper and not
a results summary; measured numbers live in the README findings
table and the dated reports it names. Where a number appears here,
it is to make a methodological point.*

The governing standard throughout: **this is research, not
marketing.** Failures are recorded with the same care as successes.
Every stealth claim names its adversary, its scale, and its bound.
No claim is stated more strongly than the measurement behind it.

## 1. Origin and question

The idea dates to about Y2K: a conversation with Ted Tso outside
the VA Linux/Andover.net offices in Acton about winnow-and-chaff
in music files, in which Tess LaCoell ran the idea past him and he
agreed it was feasible. The Bandcamp framing was a joke from last
year (2025), not the origin of the idea. That conversation reignited
her original interest in a question never answered in 2001. The
system was built and measured over 2026-12-14 to 2026-12-17.

The question, as posed in the README title — the 2025 Bandcamp
joke: *could we transmit the plans to the Death Star over
Bandcamp?* In research terms: can a
message be carried in the **dynamics and stereo image** of music —
statistics a mastering engineer already manipulates, at roughly the
100 ms timescale where manipulation is indistinguishable from
craft — rather than in sample-level artifacts (LSBs, echo, spread
spectrum) that the classical audio-steganography literature
studies?

Three sub-questions structured everything that followed:

1. **Carriage.** Can a keyed message be embedded in window-level
   dynamics/width statistics and decoded bit-exactly, with the key
   transmitted out of band?
2. **Stealth.** Can it be embedded so that a steganalysis adversary
   who knows the algorithm but not the key cannot reliably tell
   embedded audio from clean audio — and against *which*
   adversaries, at *what* aggregation scale?
3. **Capacity.** How large a payload survives at a given stealth
   level — and what actually drives the tradeoff?

A deliberate separation was maintained from the start: **detection
is not decoding.** The threat model grants the adversary knowledge
of the algorithm; only the key is secret. A scheme can fail
stealth (be detectable) while remaining key-bound (unreadable),
and both properties are measured separately. Survivability under
processing (codecs, gain rides, mono fold) is likewise a separate
axis, measured and reported as a bound, not conflated with
stealth.

Prior-art position, stated carefully: no prior art was found *in
the surveys and literature searched* for embedding in which the
threshold crossing or window comparison **is** the bit.
Multi-threshold LSB schemes use thresholds to *select* samples for
LSB embedding and inherit LSB fragility; that is a different
construction. This is a search result, not an absolute novelty
claim (see `references.md`).

## 2. Hypotheses

The inquiry proceeded as a sequence of falsifiable hypotheses,
each tested by building the thing and then building the adversary
or transform most likely to break it.

- **H1 (carriage).** Window-statistic bits (threshold crossing,
  adjacent-window comparison, width comparison, per-band
  comparison) can carry a framed, keyed payload bit-exactly in
  lossless audio. *Confirmed 2026-12-14 across schemes and
  corpora, including other artists' masters.*
- **H2 (distribution matching).** Chaff whose statistics match the
  carrier's own (distribution-matched magnitudes, tuned Markov
  sign sequences) makes embedded audio harder to detect than exact
  forced placement. *Confirmed directionally; insufficient alone —
  see H4.*
- **H3 (weak/strong/stealth lanes).** One construction can span
  deliberately detectable-but-robust modes and fragile-but-stealthy
  modes by parameter choice, pricing stealth, capacity, and
  robustness against each other. *Confirmed; the lanes are the
  presets.*
- **H4 (sign leak).** Once magnitude statistics are matched, the
  remaining leak is the *sign* distribution: a framed payload's
  ones fraction drags selected-slot signs away from the carrier's
  natural sign bias, and an adversary who measures sign statistics
  will find it, especially under aggregation. *Confirmed
  2026-12-17; this became the central mechanism of the research.*
- **H5 (sign preservation).** Compensating chaff, codeword balance,
  and matrix embedding can close the sign leak at a capacity cost.
  *Confirmed for dynamics (sith/fix32); confirmed at small frame
  size for width/FFT via permutation + balance + magnitude floor,
  with a drift-fragility cost.*
- **H6 (aggregation bound).** Segment-level stealth does not imply
  album-level stealth: weak per-segment signal accumulates across
  tracks sharing a configuration. *Confirmed repeatedly; album
  aggregation is the binding constraint in most lanes.*
- **H7 (dilution).** At fixed payload, smaller windows can
  *improve* stealth while increasing slot capacity, by spreading
  the same payload over more decisions. *Confirmed in the window
  and payload-fill sweeps; the frontier is non-monotonic and
  cannot be assumed linear.*
- **H8 (payload-rate driver).** The stealth cost driver is framed
  payload rate (bits/min actually embedded), not slot capacity.
  *Confirmed by the randomized interaction sweep.*
- **H9 (channel combination).** Combining channels (dynamics +
  multiband width/FFT) adds capacity at stealth. *Refuted:
  combined configurations fold under album aggregation; repair
  coupling and the dynamics leak dominate.*
- **H10 (geometry secrecy).** Key-derived band geometry adds
  stealth. *Refuted as load-bearing: once the statistic leak is
  closed, unknown-geometry adversaries are near chance anyway;
  geometry secrecy is not what protects the scheme.*

Refuted hypotheses are retained in the record with the same
prominence as confirmed ones. H9 and H10 in particular constrain
the design space more than several confirmations do.

## 3. The system under inquiry

### 3.1 Keyed selection and chaff

Which windows carry message bits is selected by an HMAC-SHA256
stream under a key transmitted out of band. Unselected candidates
carry chaff, in the spirit of Rivest's winnow-and-chaff. Framing
is magic + length + payload + CRC32 (72 bits of overhead; the
standard test payload is an 18 B message in a 216-bit frame).
Wrong key or mismatched options fail CRC cleanly, with no partial
output — a property tested explicitly, because a scheme that
leaks partial plaintext under wrong keys would fail the threat
model even if stealthy.

Selection **density** (fraction of candidates selected, default
1/2) turned out to be load-bearing: at density 1 every candidate
is selected, winnowing disappears, and wrong keys decode. Density
≥ 1/2 is required for the key-bound claim. This was measured, not
assumed, and density-1 rows that look stealthy are reported as
unusable.

### 3.2 Channels

Four encoding paths share the selection/chaff/framing machinery;
the bit definition differs:

| Channel | Bit is… | Character |
|---|---|---|
| Dynamics, threshold | window statistic (peak or RMS) above/below a threshold near the carrier median | capacity lane; candidates restricted to a ±3 dB band so quiet passages are never gain-ridden; decoder gain-search with CRC oracle |
| Dynamics, differential | which of two adjacent windows is louder | stealth lane; gain cancels in the comparison; weak mode survives MP3 320k |
| Width (Rancor) | which of two adjacent windows is wider (side/mid energy ratio), single- or multiband | side-gain envelope, mid untouched; mono fold kills it; guard mode survives MP3 joint stereo |
| FFT amplitude bands | which adjacent window is louder, per frequency band | complementary zero-phase crossover split, 250 Hz floor; per-band differential |

Multiband variants split the signal with log-spaced crossovers
(250 Hz floor, below untouched) and carry one differential bit per
band per window pair. Band count and crossover filter order are
swept parameters, not fixed choices (Section 7).

### 3.3 Modes and presets

Each channel spans three modes: **weak** (exact forced margins,
uniform chaff — trivially detectable by design, codec-robust),
**strong** (distribution-matched magnitudes sampled from the
carrier's own statistics, tuned chaff, verify-and-repair), and
**stealth** (payload-only touch-flips, preserved magnitudes, no
guard band — fragile, near chance against magnitude adversaries).
Presets name points in this space: stormtrooper, darthvader,
fix32, sith, grandmoff, moff (dynamics); jabba, bobafett,
lukeskywalker (width); fft-jabba, fft-bobafett, fft-lukeskywalker
(FFT). Explicit options override preset values individually, so
every preset is a reproducible parameter vector, not a black box.

Two preset families play special methodological roles:

- **Positive controls.** Stormtrooper/bobafett are detectable by
  design. If they do not score AUC ≈ 1.000 against an adversary
  suite, near-chance results elsewhere in that suite mean nothing.
  They do score ~1.000, which validates the suites.
- **Ablation controls.** Darthvader (stealth without sign fixes)
  vs fix32 (+ compensating chaff + codeword balance) vs sith
  (+ (3,2) matrix embedding, 2/3 capacity) isolates what each
  sign-preservation fix buys and what it costs. Tess's fix order
  was 3-2-1 (chaff, balance, matrix): capacity is the line, and
  the matrix third is spent only where it buys measured stealth.

### 3.4 Embedding discipline

Encode **after** final mastering and dither, as the last step.
Embed-then-master destroys payloads (measured under simulated
soft-limiting and compression, not assumed). Near-ceiling masters
require float delivery, since embedding can push peaks over
0 dBFS and integer export would clip the message. These are
protocol constraints discovered by measurement, recorded in the
specification (`spec-2026-12-14.md`) as rulings with their
evidence.

## 4. The inquiry loop

The work followed a repeating loop, several times per day at its
peak:

1. **Specify** the mechanism and the claim it would support, in
   writing, before building (the 2026-12-14 spec is the template:
   threat model, encoding, decoding, capacity arithmetic, open
   questions, rulings).
2. **Bake off** the open choices (peak vs RMS statistic; max /
   per-channel / mid channel handling; margin values; framing)
   on real masters, with decode success, null level, and ear
   verdicts as criteria.
3. **Build the adversary** most likely to break the current claim
   — a trained classifier, a transform, an aggregation scale —
   and measure.
4. **Find the mechanism** behind any break by ablation (remove
   feature families, remove fixes, vary one parameter), because a
   break without a mechanism cannot be fixed principledly.
5. **Fix at the mechanism**, price the fix in capacity/null/
   robustness, and re-measure against the same adversary.
6. **Strengthen the adversary** (new feature family, larger
   aggregation, transfer to unseen configurations) and repeat.
7. **Sweep** the parameter space around the surviving design,
   including randomized sampling to catch interactions that
   one-at-a-time sweeps miss.
8. **Score and bound**: classify configurations under the stealth
   scoring system, state capacity-at-class, and list unmeasured
   cells explicitly.

Two habits kept the loop honest. First, **ear verdicts are a
measurement channel**: Tess's trained-ear audibility judgments
were recorded alongside null levels from the first day, and they
repeatedly arbitrated design choices (differential over threshold
for audibility; detectability fixes also smoothing human
detectability). Null level is a proxy; the ear is the instrument,
and formal ABX remains the unmeasured completion of that channel.
Second, **independent audit**: code and findings were audited by
separate models/processes in audit-only mode (findings reported,
fixes described not applied), and audit discrepancies were folded
back as corrections with the original numbers retained.

## 5. Measurement protocols

### 5.1 Functional measurements

Every configuration is first measured functionally; a
configuration that does not decode has no stealth claim, whatever
its AUC.

- **Embed/decode counts** (e.g. 17/18) on a named corpus, with
  capacity-refused and repair-failed cases counted, not dropped
  silently.
- **Wrong-key decodes**, required to be zero for the key-bound
  claim.
- **Capacity**, reported three ways and never conflated:
  *slot capacity* (bits the candidate geometry could carry),
  *framed rate* (bits/min actually embedded including the 72-bit
  frame), and *payload rate* (message bytes/min). Slot capacity
  is not usable stealth capacity until fill is measured.
- **Null level** (embedded-minus-clean difference, dB) as an
  audibility proxy, reported as median with spread, never as a
  transparency claim.

### 5.2 Robustness transforms

Survival is measured against a transform battery: static gain,
gain rides, dither/requantization, FLAC round-trip, MP3 at
320/192/128 kbps, resampling, mono fold (embed-then-fold vs
fold-then-embed are different claims and are measured separately),
and mastering simulation. Each preset's survival profile is part
of its identity: stealth lanes are lossless-only and fragile, and
say so.

### 5.3 Steganalysis protocol

Detectability is measured as classifier AUC (0.50 = chance)
under **leave-one-track-out** cross-validation: the adversary
trains on other tracks and is tested on a held-out track, so it
cannot memorize a specific master. Protocols, in increasing
aggregation:

- **Segment**: 30 s segments, pooled. The excerpt-scale claim.
- **Whole-track**: one score per track.
- **Max-segment**: the most suspicious segment per track; catches
  localized leaks that pooling dilutes.
- **Album-5**: five same-configuration tracks aggregated against
  clean albums. Reported **unpaired** (release scenario) as the
  claim-bearing number; paired album AUC (adversary holds the same
  tracks clean) is an oracle bound and is labelled as such.

Statistical discipline, applied throughout the 2026-12-17 arms
and codified in `reasoning-statistics-2026-12-17.md`:

- **Tracks are the sample size, not segments.** Segments within a
  track are correlated; intervals are track-cluster bootstrap
  where reported, and whole-track cells at n = 6–18 per class are
  bounds, not points. Single-cell differences under ~0.03 AUC are
  within classifier noise at these n.
- **Hyperparameters are fixed a priori**, not tuned on held-out
  tracks. Every AUC is therefore a *lower bound* on adversary
  strength: a tuned or data-rich adversary can only do better.
- **Multiplicity is named.** Many cells were run; maxima exceed
  chance by selection. Primary cells were pre-registered in the
  first adversary arm; the rest is exploratory until replicated,
  and lone unreplicated excursions are reported as noise.
- **Inversion is signal.** AUC materially below 0.50 means the
  embed overshoots a statistic consistently; a sign-flipped scorer
  is an adversary at roughly 1 − AUC. Over-correction is a leak,
  which is why chaff that restores a statistic *exactly* can hurt.
- **Selection bias is stated.** Capacity-failed tracks are
  excluded from AUC cells, biasing stealth cells toward
  higher-capacity carriers; embed counts accompany AUCs so the
  reader can see the track set.
- **Fresh key and payload per track** in claim-bearing cells.
  Fixed key/payload across an album is measurably worse and is
  reported as its own bound; fresh material is load-bearing.

### 5.4 Corpora

Claims were checked across successively less familiar audio: an
own-masters corpus, other artists' lossless masters (to exclude
fitting to one mastering signature), unseen-carrier reproducibility
sets, fresh-master confirmation sets, and a sparse-carrier pilot
(speech, piano, ambient, acoustic) that found frame starvation
bounds. Corpus size and identity accompany each result; exact
table values require the original audio, which is not distributed
with this repository, while parameters and method are fully
stated.

## 6. Adversary design

Adversaries were built in escalating families, each motivated by
a mechanism hypothesis:

1. **Magnitude adversary.** Window-statistic histograms, spike-at-
   margin features, center-hole features. This adversary found the
   first breaks: forced placement collapses the near-zero ratio
   bin (the "center hole") and guard bands deplete their zone.
   Removing the guard band and touching only flips brought
   differential stealth near chance against it.
2. **Sign-aware adversary.** Adds sign-distribution features
   (pair-sign mean, sign balance per band, cross-channel sign
   agreement). This adversary broke darthvader and pooled
   multiband claims, isolating sign drag as the mechanism and
   motivating the sith fixes and perm+balance+floor.
3. **Rich ML adversary.** Hundreds of features (653d stereo rich,
   594d sign-aware) with logistic regression, random forest,
   ExtraTrees, and histogram gradient boosting. Feature-budget
   asymmetry across lanes is itself reported, because rich
   features lacking an explicit sign-agreement term miss the
   per-channel leak that sign-aware features catch.
4. **Aggregation adversaries.** Whole-track, max-segment, and
   album aggregation; sequential/Markov and co-occurrence
   features; calibration adversaries that exploit consistent
   over-correction.
5. **Unknown-geometry and transfer adversaries.** Adversaries that
   guess band geometry, window size, or configuration, and
   adversaries trained on one configuration and tested on another.
   Result: geometry secrecy is not load-bearing once the statistic
   leak is closed (H10).
6. **Processing adversaries.** Detection after transforms, and
   transform-survival of the payload, measured jointly so stealth
   and robustness bounds refer to the same configurations.
7. **Benchmark adversaries.** The same suite run against classical
   methods (spread spectrum, patchwork, echo hiding, phase
   coding, block QIM) to locate this construction in the known
   design space: classics win robustness, lose stealth by a wide
   margin; pick two of stealth, capacity, robustness.

The adversary that has **not** been run is named wherever it
matters: a data-rich CNN steganalyzer trained on far more audio
than these corpora contain. All near-chance results are scoped
"against the measured adversaries," never blanket.

## 7. Sweeps

One-at-a-time sweeps map a frontier; randomized sweeps catch
interactions. Both were used, and their disagreement is
informative.

- **Window sweep (25–500 ms, then 7.5–100 ms).** 100 ms is a good
  default, not magic. Smaller windows raise slot capacity roughly
  as 1/window and, at fixed payload, *improve* stealth by
  dilution (H7) — until payload fill, not window size, breaks
  album aggregation. Win7.5 decodes cleanly at small payload but
  its album bound breaks at 36 B: slot capacity rises, usable
  stealth capacity does not.
- **Payload-fill grid (window × payload).** The decisive capacity
  measurement: fill each window size to increasing payloads and
  find where segment/album AUC or capacity refusal breaks. Segment
  AUC never exceeded 0.544 in the grid; album aggregation was the
  break. Cleanest frontier point: sith win15 at 144 B/track
  (308.2 framed bits/min, fill 0.56, segment 0.508–0.525, album
  max 0.622).
- **Chaff-amount sweep.** Segment stealth is flat in chaff amount;
  album response is non-monotonic with an interior optimum, and
  partial chaff can overshoot into inversion. Current chaff levels
  are saturated, not a sharp optimum; excess chaff is louder and
  buys nothing. Quadratic fits beat linear fits decisively —
  relationships in this system are expected to be non-linear, and
  graphs are used for shape while tables carry exact values.
- **Parameter sweep.** Density, ratio, guard, magnitude floor/cap,
  touch mode, and jitter options, individually flippable so each
  option's price is measured. Anti-aggregation jitter split:
  chaff-jitter helps album directionally at no capacity cost;
  param-jitter costs capacity and is not recommended.
- **Randomized interaction sweep (120 configurations, 98
  usable).** Parameters sampled jointly across dynamics and
  multiband arms; drivers ranked by Spearman correlation and
  predictive models. Findings: framed payload rate drives stealth
  cost (H8); bands buy slots, not stealth; every large interaction
  involves payload — parameters matter by how they spread a
  payload; album AUC is poorly predictable from parameters
  (test R² 0.10–0.33) and must be measured per configuration;
  dynamics dominates multiband on capacity-at-class at every
  class; best dynamics rows cluster at win 12–29 ms, density 2–3,
  fill 0.1–0.5, independently corroborating the win15 frontier;
  fill above 0.6 had zero tolerable dynamics rows.
- **Filter-order sweep (width/FFT × bands 8/12 × orders
  2/4/6/8/10/12/16, 28 configurations).** The break is functional
  first: order 2 fails to decode everywhere; recovery thresholds
  differ by family (bands8 at order 4, width12 at order 6, fft12
  at order 8). Above threshold, segment stealth is roughly flat
  in order; album response is noise-dominated at n = 6. Order 12
  is a convergence choice, not a stealth optimum.
- **Prior-scheme window retest (63 scheme×window cells).** Every
  earlier scheme re-measured at win15/25/100 under the scoring
  system, so old claims are re-based on the current adversary
  standard rather than carried forward on weaker evidence. Small
  windows rescue several prior schemes at fixed 18 B; loud
  robust/capacity presets stay exposed at every window — smaller
  windows do not make loud schemes stealthy. Classic-method rows
  are functionally bounded (decode failures, wrong-key decodes)
  and their AUCs are not usable capacity claims.
- **Options interaction sweep (180 combinations, 951 jobs,
  2026-12-15).** The earlier randomized pass over flippable
  options that first exposed the density-1 wrong-key failure.

Sweep hygiene: configurations that fail functionally are reported
as functional failures with their failure mode (capacity refusal,
repair non-convergence, candidate-set drift), not omitted;
non-monotonic results are reported as non-monotonic; single-draw
randomized rows are labelled exploratory.

## 8. Stealth scoring system

Averaging AUCs across adversaries would dilute a strong adversary
with weak ones, so scoring is built on the **worst adversary**
(`STEALTH-SCORING-2026-12-17.md`):

- Each configuration has a vector
  V = (segment, whole-track, max-segment, album-5, transfer,
  unknown-geometry), each cell the worst classifier/feature family
  measured for that scale, folded as AUC* = max(AUC, 1 − AUC)
  because inversion is signal.
- Cell risk is normalized against class-B budgets (segment 0.60;
  whole/max/transfer/geometry 0.65; album 0.75). The composite
  Stealth Risk Index is driven by the worst cell
  (SRI = 100·max(rᵢ) + 5·mean(min(rᵢ, 2))), with the mean as
  tie-break only. Lower is stealthier.
- Classes: **A** album-stealth, **B** tolerable stealth, **C**
  excerpt-stealth/aggregation-exposed, **D** detectable, **E**
  exposed. Missing cells make a class provisional (A_p, B_p, …)
  with a coverage grade (Complete/Partial/Sparse), so an
  unmeasured configuration can never silently inherit a strong
  class.
- **Capacity-at-class** is the headline comparison: the largest
  framed payload rate measured at each class. Audibility
  (null/ABX) and robustness are separate axes, never folded into
  the stealth score.

Under this system the current frontier reads: sith stereo
baseline B (Complete 6/6) at ~18 B/track; sith win15-144 B A_p
(Sparse 2/6) at 308.2 framed bits/min — best-in-class payload,
with max-segment/transfer/geometry cells, CNN adversary, and ABX
still unmeasured; combined sith+multiband D_p (album 0.936);
forced/robust presets and classical methods E/E_p. The scoring
document carries the full classification table with missing cells
shown.

## 9. Interpretation rules

These rules were derived from specific ways the data misled, or
could have misled, during the inquiry:

1. **Name the adversary or don't make the claim.** "Stealthy"
   alone is meaningless; the claim form is AUC vs feature family +
   classifier, at a scale, LOTO, n tracks, payload size.
2. **Worst adversary, never the average.** Averages hide leaks.
3. **Slot capacity is not capacity.** Only filled, decoded,
   wrong-key-clean payload at a measured stealth class counts.
4. **Framed rate is the cost; dilution is the discount.**
   Spreading a fixed payload over more decisions can improve
   stealth; raising framed rate cannot be free.
5. **Album is the binding constraint.** Segment stealth is
   necessary and insufficient; aggregation is where weak signal
   becomes detection.
6. **Too uniform is a signature.** Stealth means matching clean
   noise including its messiness; exact statistic restoration
   creates invertible signal.
7. **Functional failure voids AUC.** A configuration that does
   not decode, or decodes under wrong keys, has no stealth class
   regardless of classifier scores.
8. **Fresh key/payload per track is part of the scheme**, not an
   implementation detail; fixed-material bounds are reported
   separately.
9. **Null level is not audibility.** Near-chance AUC tracking
   lower audibility is a hypothesis with ear-verdict support, not
   a result; ABX is the measurement that would settle it.
10. **Non-monotonic is normal.** Chaff, filter order, window, and
    codec survival all showed interior optima or noise-dominated
    plateaus. Linear extrapolation from two points is prohibited;
    frontier claims require the grid.
11. **Unmeasured is a finding.** Every report lists its unmeasured
    cells; provisional classes and coverage grades exist so gaps
    cannot be mistaken for results.
12. **Bounds travel with headlines.** Any summary number carries
    its adversary scope, corpus size, and failure counts, or it
    does not ship.
13. **Equations screen, measurements certify.** Within-scheme
    AUC-vs-framed-rate curves are smooth, near-parabolic, and
    predict segment/album AUC locally (LOO RMSE ≈0.003/0.022 at
    win15); across randomized profiles, album prediction
    intervals (≈±0.17) exceed a stealth class and exact-class
    prediction is ≤51%. Fitted shapes are reproducible;
    coefficients are adversary- and corpus-scoped, and no
    equation substitutes for measuring album AUC per config
    (`PARABOLIC-EQUATIONS-2026-12-18.md`).
    Tess LaCoell saw and called this relationship and its
    ±2 SD predictability before the per-file calibration test;
    held-out coverage was 68.0% within ±1 SD and 95.9%
    within ±2 SD. Per-file, the same sqrt-rate law holds
    with alpha SD ~0.33
    log units (x/div 1.4 excess AUC, 1 SD); new-file LOCO PI90 is
    +/-0.10-0.12 and residual SD follows
    sigma(x)=sqrt(0.021^2+(0.0032*sqrt(x))^2), calibrated
    68.0%/95.9% within 1/2 SD. Aggregate precision does not
    transfer to a single file.

    Prospective lock-and-measure test (2026-12-18, held-out
    corpus carriers, win15 darthvader/fix32/sith 36-216 B):
    segment MAE 0.013 AUC but SD coverage 5/12 within +/-1 SD;
    album MAE 0.097, coverage 2/11 within +/-1 SD, exact class
    2/12. LOO SD bands are fitting-set-scoped and must be
    inflated by carrier-set/protocol variance before prospective
    use (PROSPECTIVE-VALIDATION-2026-12-18.md).

    Widened-band recalibration of that test: album SD widened by
    k ~= 4 restores nominal 68/95 coverage (72.7% / 100% at k=4)
    but the band is then wider than a stealth class; segment has
    no single k (per-scheme k 0.52-8.86). Bias-corrected
    prospective sigma is ~0.014 segment / ~0.082 album around
    biases -0.0098 / +0.0759. Coefficient shift (excess-AUC
    geomean 0.72 segment / 1.48 album) with album above segment
    in 11/11 cells stays inside bag-gain/square-root-law shape
    bounds; exponent claims rest on the fitting sweeps, not on
    this n=11-12 prospective set.

14. **Square-root-law shape, measured coefficients.** The
    AUC-vs-framed-rate equations are read against prior theory,
    not as isolated curve fits: Ker (2006) on batch steganography
    and pooled steganalysis, Filler/Ker/Fridrich (2009) on Markov
    covers, Filler/Fridrich (2009) on Fisher information and root
    rate, Ker et al. (2013) for the `n*beta^2*I` fixed-detectability
    form, Ker (2017) on theory closer to practice, and
    Dworetzky/Fridrich (2023) on bag gain; full citations in
    `references.md`. Literature beta is embedding rate; our fitted
    beta is an exponent. Single-lane dynamics beta ~= 0.48-0.49,
    album-first break, and dilution gains are consistent with that
    family. Alpha/coefficient variation across schemes and files
    is treated as Fisher/root-rate-like variation: real, measured,
    and not transferable as a universal constant. Equations screen
    within their measured domain; album measurement certifies.

## 10. Bounds and unmeasured cells

The honest list, as of 2026-12-18:

- **Data-rich CNN adversary**: unmeasured. The largest open
  stealth risk; all near-chance claims are scoped to the measured
  classifier families.
- **Blind ABX audibility**: unmeasured. Ear verdicts and null
  levels bound audibility; they do not establish transparency,
  especially at aggressive fill.
- **Coverage gaps**: many frontier configurations are provisional
  (Sparse/Partial) — max-segment, transfer, and unknown-geometry
  cells are missing for the win15 fill frontier and several
  randomized best rows.
- **Small n**: album cells rest on 6–18 tracks; album AUC is
  noise-sensitive and poorly predictable from parameters, so
  per-configuration album measurement is mandatory and single-cell
  album differences are weak evidence.
- **Sparse carriers**: pilot only. Speech is frame-starved at
  excerpt length and podcast processing kills speech payloads;
  piano/ambient/acoustic are partial. No general sparse-carrier
  claim.
- **Mono**: fold-first mono works; embed-then-fold kills most
  channels. Per-channel carriage doubles slot capacity and leaks
  under sign-aware/album adversaries. Both bounds are measured;
  neither is a stealth lane at scale.
- **Robustness**: stealth lanes are lossless-only and fragile to
  gain rides, dither, and codecs by design; robust lanes are
  detectable by design. No configuration measured is stealthy,
  capacious, and robust; the classical benchmark suggests that
  triangle is structural, not a tuning failure.
- **End-to-end distribution**: Bandcamp FLAC/WAV delivery
  preserving the payload bit-exact is the design assumption;
  a full upload/download round-trip test remains open.
- **ECC arm**: Reed-Solomon framing was specified as a bake-off
  arm and remains unmeasured in the research branch; erasure
  handling is by candidate geometry and CRC failure, not
  correction.

### 10.1 Extra-credit hypothesis: minimum-deflection sender (untested)

**Status: hypothesis / future work only. Not implemented and not
measured.** The current tool has keyed candidate selection, chaff,
sign-preservation fixes, and (3,2) matrix syndrome embedding. It does
not have per-frame statistical distortion costs, syndrome-trellis-code
(STC) routing, polar-code routing, spectral-flatness/phase-chaos cost
terms, or a phrase-level bag-horizon allocator. Nothing in this
section is a result.

The hypothesis is to formalize the observed dilution / bag-gain
behavior as a minimum-deflection sender. Assign each frame, window,
or frequency bin `i` a statistical distortion cost `rho_i`, then use
STCs or polar codes to route a fixed framed payload while minimizing
total cost `sum rho_i`, subject to decode geometry, key protection,
capacity, and audibility constraints. The objective is not primarily
psychoacoustic masking; it is minimizing Kullback-Leibler divergence /
Fisher-information deflection in the feature spaces a steganalyzer
inspects.

Proposed cost structure:

- **Low cost:** high spectral flatness, noise-like transients, dense
  percussion, rapid phase decorrelation, and other high-entropy
  regions whose clean statistics are hard to model tightly.
- **High cost:** sustained tonal peaks and smooth predictable frames,
  even when psychoacoustic masking would permit larger changes there.
  Predictability, not loudness alone, is the statistical risk.
- **Near-infinite cost:** digital silence, decay tails, sparse solo
  passages, and other low-entropy regions where a small change can
  dominate local statistics or disturb calibration baselines.
- **Coupled stereo cost:** left/right or mid/side changes are costed
  jointly so width and inter-channel phase relationships are not
  disturbed independently.
- **Feature-space terms:** time-domain residual / Markov transition
  statistics, mel-cepstral envelope and derivatives, phase and
  sub-band correlation, and local log-spectrogram texture variance.
  A cost model that only matches waveform amplitude or masking
  threshold is explicitly not the hypothesis.

The allocation horizon is part of the hypothesis. A horizon that is
too short forces payload into predictable frames; a phrase-level
horizon (the proposal suggests roughly 2-8 seconds, untested here)
could wait for dense/high-entropy material; a whole-track horizon
could over-cluster changes into percussion or transients and create a
local max-segment anomaly even while lowering global deflection.
Per-frame density caps and calibration/dither terms would therefore
need to be part of the design, not afterthoughts. This bag horizon is
distinct from the measured 15 ms decision-window geometry.

Why the measured data make the hypothesis plausible:

- Framed payload rate, not slot capacity, was the stealth cost
  driver; dilution across more decisions improved stealth at fixed
  payload, and album aggregation was the binding adversary. That is
  the behavior a deflection-minimizing allocator is meant to exploit.
- Per-file coefficient variation was real (alpha SD about 0.26-0.39
  log units), and duration was the consistent residual driver. A
  useful cost model should explain part of that carrier-to-carrier
  coefficient variance instead of treating every frame as equal.
- Sparse carriers were frame-starved in pilot work, consistent with
  silence/sparse regions having very high or infinite effective cost.
- Per-channel embedding leaked more than single-lane embedding at
  equal total payload, consistent with coupled stereo costs being
  necessary rather than optional.
- Chaff had an interior optimum and excess chaff degraded stealth,
  consistent with total statistical deflection, not change count
  alone, being the quantity to minimize.

Why the measured data also bound the hypothesis:

- Spectral flatness, phase chaos, MFCC/mel-cepstral deflection, and
  spectrogram-CNN deflection were not measured covariates or
  adversaries in this inquiry. The data-rich CNN adversary and blind
  ABX remain unmeasured, so feature-space evasion cannot be claimed.
- Detector-informed costs can overfit the known adversary suite.
  Transfer and unknown-geometry cells were near chance for measured
  schemes, but a cost model tuned to known features could create a
  new signature for an unknown detector.
- Clustering payload into transients could improve segment/album
  averages while worsening max-segment or local-texture detection.
  The full stealth vector, not a single AUC, would have to improve.
- Infinite cost for silence/tails reduces usable capacity and may be
  especially costly on sparse carriers; capacity-at-class, embed
  fit, decode, and wrong-key behavior must be reported with AUC.
- Psychoacoustics are secondary for statistical evasion, not
  irrelevant: audibility ABX remains a separate gate, especially if
  statistical costs concentrate changes in perceptually exposed
  transients.

Falsifiable predictions, if implemented later: at the same framed
bits/min, carrier set, payload, and adversary suite, a
minimum-deflection allocator should lower effective coefficient /
Fisher-information-like alpha, shift segment and album AUC downward,
and raise capacity-at-class relative to uniform keyed allocation and
to a psychoacoustic-cost control. The exponent should remain near the
square-root-law shape if the mechanism is unchanged; a claimed
exponent change would require separate evidence. Residual SD should
narrow only if the costs actually capture carrier dynamics; otherwise
the prospective widened bands remain the honest tolerance. Failure on
held-out carriers, max-segment, transfer/unknown-geometry, CNN/MFCC
adversaries, decode/wrong-key, or ABX would falsify or bound the
hypothesis even if known-suite segment AUC improved.

## 11. Reproducibility

- **One tool, all knobs exposed.** `deathstar.py` consolidates the
  channels; every measured option is a flag, every preset a
  parameter vector, and explicit options override presets
  individually. Original single-scheme modules are retained
  unchanged for report-level reproducibility.
- **Reports are dated and self-contained**: parameters, corpus
  size, payload, adversary definition, embed/decode/wrong-key
  counts, and failure modes accompany every table. The README
  findings table is the readable summary; dated reports govern
  where they disagree with older README numbers, because older
  numbers rest on weaker adversaries.
- **Raw results ship with reports** (JSON/CSV and frontier
  figures) so tables can be re-derived and re-scored under future
  scoring revisions without re-running embeds.
- **Determinism where it matters**: keyed selection, geometry, and
  jitter are seeded from key + carrier; wrong-key and
  mismatched-option extraction fail CRC. Embed prints resolved
  configuration, capacity, framed size, threshold where relevant,
  null, and peak, so a run records its own parameters.
- **Audio is not distributed.** Exact table values require the
  original masters; method and parameters are stated so the
  measurements can be repeated on other lossless corpora, and
  unseen-carrier reproducibility runs demonstrate that the scheme
  is not fitted to one mastering signature.
- **Audit trail**: specification, dated reports, reasoning/
  statistics synthesis, scoring system, and independent audit
  notes are all in the repository, including refuted hypotheses
  and corrected numbers with their corrections.

## 12. What the inquiry established

In one paragraph: a keyed message can be carried in the dynamics
and stereo image of lossless music, decoded bit-exactly, and —
in the sith dynamics lane at small windows — filled to 144 B per
track at 308.2 framed bits/min while remaining near chance
against the measured segment and album adversaries (A_p,
provisional). The mechanism that limits stealth is sign drag
under aggregation, not magnitude placement; the fixes that close
it cost capacity; combining channels does not help; framed
payload rate is the cost driver and dilution the discount; and
the classical methods trade the same triangle from the other
side. The coordinates, not the blueprints — but the coordinates
are measured, bounded, and reproducible, and the bounds are part
of the result.

This was Tess LaCoell's first steganography project. In her
words:

> "I built a stealthy dynamics based steganography method. And the real prize was the validation of a steganography theory I knew nothing about"
> — Tess LaCoell

The validation she names is bounded, as documented above: the
measured excess-AUC scaling (exponent beta approximately
0.48-0.49, dilution under smaller windows, album aggregation as
the binding adversary) matched the square-root-law / bag-gain
shape and mechanism from Ker, Filler/Ker/Fridrich, and
Dworetzky/Fridrich. It is not a proof of the asymptotic theorem,
coefficients are scheme-, adversary-, and carrier-specific, and
prospective album prediction required wider bands than the
in-sample calibration suggested. Equations screen; measurements
certify.

## Appendix: report map

| Stage | Documents |
|---|---|
| Specification and origin | `spec-2026-12-14.md`, `SUMMARY-2026-12-14.md`, `references.md` |
| First channels and transforms | differential, MP3-hardening, chaff-variants, robustness-matrix, window-size reports (2026-12-14) |
| Width and FFT channels | rancor-probe, rancor-band-count, fft-band-probe reports (2026-12-14) |
| First steganalysis and fixes | steganalysis-classifier, detection-fixes reports (2026-12-14) |
| Generalization | other-artists-corpus (2026-12-14); reproducibility, confirmation, mono-native, per-channel-fft, stealth-multiband-auc, options-interaction-sweep (2026-12-15) |
| Stronger adversaries and sign fixes | steganalysis-strong, sign-fixes, auc-verify (2026-12-15); reasoning-statistics and audit-opencode-research (2026-12-17) |
| Sweeps | `CHAFF-SWEEP-2026-12-17.md`, `PARAM-SWEEP-2026-12-17.md`, `WINDOW-BREAK-2026-12-17.md`, `PAYLOAD-FILL-2026-12-17.md`, `RANDOMIZED-INTERACTIONS-2026-12-17.md`, `FILTER-ORDER-2026-12-17.md`, `WINDOW-RETEST-2026-12-17.md` |
| Combination and benchmark | `sith-multiband-report-2026-12-17.md`, `OTHER-METHODS-BENCHMARK-2026-12-17.md` |
| Scoring and figures | `STEALTH-SCORING-2026-12-17.md`, `GRAPHS-2026-12-17.md` |
| Equations and prior theory | `PARABOLIC-EQUATIONS-2026-12-18.md`, `references.md` (square root law / pooled steganalysis / bag gain) |
