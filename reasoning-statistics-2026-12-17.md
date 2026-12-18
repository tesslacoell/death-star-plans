# Reasoning and statistics — research arm, 2026-12-17

Status: research synthesis, published with the measured results
it consolidates. This is not the paper; it is the reasoning and
statistical record behind the 2026-12-17 adversary results, so
the claims can be audited. Every AUC names its adversary, its
scale (30 s segment, whole track, album), and its bound.
Failures and unmeasured cells are listed with the successes.

Scope: research material only.

**Width/FFT cell landed (2026-12-17, same day):** the width/FFT
all-schemes adversary suite finished after the first draft of
this document. Its final numbers are folded in below as a dated
addendum in the Width/FFT section, the adversary-suite table,
the failures list, and the claim language. No cell in this
document remains pending; unmeasured cells are listed as
unmeasured, not pending.

## Sources

Dated adversary reports from the 2026-12-17 research arm
(adversary synthesis; jitter results; width/FFT
perm+balance+floor real-embed report; classifier/aggregation,
fresh-embed/length/density/processing, and width/FFT
sign-aware/Markov/calibration slices; rich/base/geometry-search/
LLR/processing/transfer/sequential adversary suite and its
sparse-carrier pilot plan; moff/grandmoff, per-channel/mono,
and width/FFT all-schemes reports), plus this repo's README
measured-results sections. The README sections before
2026-12-17 predate these adversary arms; where they disagree,
the dated adversary report governs and the older number is the
weaker-adversary bound. Audio carriers are not in this repo
(see README, "Reproducing the reports"), so exact table values
require the original carriers; parameters and method are as
stated in each section.

## The system in one page

Three measured channels, one keyed-selection idea. Which windows
carry bits is selected by HMAC-SHA256 under a key sent out of
band; unselected candidates carry chaff, in the spirit of
Rivest's winnow-and-chaff. Detection is not decoding: an analyst
may detect that something is embedded while the content stays
key-bound (at selection density >= 1/2; see density-1 failure
below).

| Channel | Bit is | Capacity scale | Stealth status |
|---|---|---|---|
| Dynamics, differential | which of two adjacent ~100 ms windows is louder | median 443 bits/track full capacity, 294 bits sith | stealthiest measured lane (sith stereo) |
| Dynamics, threshold | window statistic above/below a threshold | median ~461-499 bits (moff/moff_mid) | detectable; capacity/robustness lane |
| Width (Rancor), multiband | which adjacent window is wider, per band | 12-band 1,392-3,545 bits | pooled claim failed sign-aware; fixed at 216 bits by perm+balance+floor, drift-fragile |
| FFT amplitude bands | differential sign per frequency band | 12-band 1,603-4,370 bits | same as width; whole-track residual remains |

Presets that matter for the statistics:

- `darthvader`: differential stealth, no sign fixes. The control
  that shows what the sign leak costs.
- `fix32`: darthvader + compensating sign-chaff + codeword
  balance, full capacity.
- `sith`: fix32 + (3,2) matrix embedding, 2/3 capacity. Tess's
  fix order was 3-2-1 (chaff, balance, matrix); capacity is the
  line — the matrix third is spent only where it buys measured
  stealth.
- `stormtrooper` / `bobafett`: codec-robust, detectable by
  design. Their role in the statistics is positive control: if
  they do not score ~1.000, near-chance results elsewhere mean
  nothing. They do (rich seg30 RF/logreg 1.000).
- `moff` / `moff_mid` / `grandmoff`: threshold-capacity and
  ride-robust lanes. Measured detectable below; neither carries
  a stealth claim, so those numbers price robustness, they do
  not refute a claim.

Framing (magic + length + CRC32) costs 72 bits; the standard
test payload is an 18 B message in a 216-bit frame. Encode after
final mastering/dither; embed-then-master destroys payloads
(measured).

## How to read every AUC in this document

1. **Adversary-scoped, always.** "AUC 0.56" is meaningless alone.
   The claim form is "AUC X vs [feature family + classifier] at
   [segment/whole/album scale], leave-one-track-out (LOTO), n
   tracks, payload size". Never "invisible", never blanket
   stealth.
2. **Lower bounds on adversary strength.** Hyperparameters are
   fixed a priori, not tuned on held-out tracks. A tuned, larger,
   or data-rich adversary can only do better. Near-chance here is
   "this adversary, at this n, found little", not safety.
3. **Tracks are the sample size, not segments.** Pooled seg30 AUC
   aggregates ~9 segments per track, but segments within a track
   are correlated. Confidence intervals are track-cluster
   bootstrap (1,000 reps) where reported; whole-track cells are
   6-vs-6 to 18-vs-18 rows and are bounds, not points. Single-cell
   differences under ~0.03 are within null / classifier-order
   noise at n = 14-18 (label-swap nulls: RF sd 0.019-0.056;
   reordering tracks moved one RF cell by 0.03).
4. **Multiplicity.** Many cells were run. Maxima exceed chance by
   selection. Primary cells were pre-registered in the v1 arm
   (rich features, darthvader/sith stereo, RF + HGB); everything
   else is exploratory until replicated. A lone 0.583 among 90
   geometry-guess cells that does not replicate at other payloads
   is noise until shown otherwise — and is reported as such.
5. **Inversion is signal.** AUC materially below 0.5 means the
   embed overshoots a statistic in a consistent direction; a
   sign-flipped scorer is an adversary at roughly 1 - AUC. Width
   whole-track 0.444 and sith-mono HGB album 0.173 are not safety
   margins. Any chaff that restores a statistic *exactly* creates
   a direction-consistent correction an aggregator can exploit.
6. **Paired vs unpaired album.** Paired album AUC (~1.000 nearly
   everywhere at m >= 3) is an oracle-twin adversary holding the
   same tracks clean; pairing removes between-track variance. The
   release-relevant number is unpaired: a 5-track same-config
   album against other clean albums. Both are reported; only the
   unpaired one supports a release-scenario claim.
7. **Selection bias is named, not hidden.** Capacity-failed
   carriers are excluded, so sith cells (17/18 stereo, 16/18
   per-channel, 14/18 mono at 18 B) are biased toward
   higher-capacity, longer carriers. Embed-count differences
   across jitter variants likewise mean slightly different track
   sets per cell.
8. **Feature budgets differ across lanes.** Stereo rich is 653d
   (includes width series, no explicit L/R sign-agreement term);
   mono rich 211d; stereo sign-aware 594d (incl. xchan 34d); mono
   sign-aware 280d. Cross-lane AUC comparisons are
   adversary-scoped, not like-for-like. This asymmetry is itself
   a result: rich features miss the per-channel leak precisely
   because they lack the agreement term (below).

## The core mechanism: sign drag, concentration, aggregation

Three statistical facts explain almost every number that follows.

**Sign drag.** Clean music has a biased candidate sign
distribution (dynamics pair-sign mean positive; width bands
~0.485 positive fraction, FFT bands ~0.52). A framed payload's
ones fraction (0.389 for the standard frame) drags selected-slot
signs away from the carrier bias. Ablation isolates pair-sign
mean as the leaking statistic for darthvader; magnitude, spike,
spectral, boundary, and envelope features stay at chance.
Random payloads (ones ~0.458-0.5) drag less, which is why
darthvader *improves* under fresh material (seg RF 0.683 ->
0.636) and why fixed-message training overstates drag for
encrypted/random payloads.

**Concentration.** A leak diluted over all slots can be invisible
pooled and obvious where the payload actually sits. Width/FFT
band-major slot order puts all 216 slots in bands 1-3; pooled
logistic AUC 0.514-0.548 hid per-band sign balance at 0.675-0.785.
The same logic runs in reverse for fixes: spreading slots
(permutation) dilutes the per-band mean shift below the
classifier's resolution at low fill, and stops helping when fill
is high enough that every band is dragged.

**Aggregation.** A small per-segment score shift, if
direction-consistent across segments and tracks, compounds under
mean-score aggregation: excerpt (1-4 segments) -> full track ->
5-track album is a monotone ladder for every scheme measured.
This is why segment AUC ~0.56 and album AUC ~0.70 are the same
result at two scales, why fresh key/payload per track is
load-bearing (it breaks cross-track consistency of the shift),
and why exact-restoration chaff backfires under aggregation
(overshoot is the most consistent shift of all).

Corollary for fix design: a fix must be judged at album scale,
not segment scale, and a fix that restores a marginal exactly
should randomize its target within clean sampling noise instead.
That corollary motivated both jitter options; only one survived
measurement (below).

## Dynamics: darthvader, fix32, sith

Segment = seg30 LOTO unless noted. 18 carriers (17 for sith
stereo at 18 B).

| Config | Rich RF/HGB | Sign-aware seg | Whole | Album5 unpaired |
|---|---|---|---|---|
| darthvader stereo | 0.675 / 0.686 | 0.63-0.69 (ET 0.687) | 0.79-0.82 | 1.000 |
| fix32 stereo | 0.545 / 0.561 | ET 0.592 | ~0.49-0.60 | 0.821 (ET) |
| sith stereo | 0.542 / 0.539 | ET 0.560 [0.536, 0.592] | 0.47-0.55 | 0.697-0.703 |

- **Sith stereo at ~18-20 B/track is the stealthiest measured
  operating point.** Fresh key/payload per track: seg
  0.510/0.555/0.530 (logreg/RF/HGB), whole RF 0.509. Unknown
  geometry: every guess <= 0.583 seg, combined-guess RF
  0.521-0.543 — geometry secrecy is not load-bearing for the
  differential channel. LLR adversary: 0.514 seg / 0.512 whole.
  Markov: 0.533. Envelope-MLP/ROCKET: 0.47-0.57 at available n
  (data bound, not safety; no trained CNN was run — no torch,
  and 18 tracks cannot support one without cover-source mismatch
  dominating).
- **The album adversary is the residual.** Full-track aggregation
  0.612 (ET); album5 unpaired 0.697. Sequential top-3 aggregation
  lifts track-level to 0.581 vs 0.567 mean (v1). No measured
  config is album-proof; sith buys album 0.821 -> 0.697 against
  fix32 for its 1/3 capacity.
- **fix32 is excerpt-stealthy at full capacity, album-weak.**
  Against a 30 s excerpt adversary its capacity costs ~nothing
  vs sith; length is its lever: seg RF 0.569 (rand18) -> 0.641
  (long36, n=15) -> 0.615 (cap80, median 34 B). Use only when
  capacity forces it and the album adversary is out of scope.
- **Length binds before stealth breaks for sith.** Median sith
  capacity 294 bits (~27 B max payload after framing; short
  carriers ~16 B; range 206-430 bits). 36 B fits only 5/18
  carriers. At cap80 (median 20 B) seg rises mildly, HGB-led
  (0.521/0.562/0.612). Cap ~18-20 B/track, split longer messages
  across carriers, plan capacity per carrier, not by median.
- **Density 1/4 buys nothing.** No AUC gain over 1/2 on the same
  carriers at 8 B, half the capacity (median 146 vs 294 bits),
  fits 11/18 vs 18/18; only the null is ~3 dB quieter. Keep 1/2
  unless the ear/null is the binding constraint and the payload
  is tiny.
- **Processing washes detectability toward chance and kills the
  payload.** Sith after MP3-320 or +-2 dB/60 s gain ride: decode
  0/17, seg AUC <= 0.569. 16-bit TPDF: decode 6/17, AUC
  essentially unprocessed. The channel is fragile, not exposed:
  lossless (float or >=24-bit, no ride, no codec) end to end, or
  pick a robust preset and accept detectability.
- **Classifier-family pattern.** Tree ensembles and raw-feature
  linear models are the real adversary. PCA-compressed
  MLP/SVM/QDA/kNN and GNB are near-blind on all_known seg30 for
  sith (0.50-0.53) — the residual is sparse/local in feature
  space, not a low-dimensional shift — but a focused xchan-only
  MLP revives to 0.700 per-channel. Weak-adversary near-chance
  must never be quoted as stealth. Calibration does not create
  detection (cal-ET <= ET except base per-channel 0.773);
  stacking does not beat its best base learner except xchan
  per-channel, and inverts on sith stereo (0.470) — overshoot
  again.

## Anti-aggregation jitter: chaff modest gain, param off

Both options default OFF; sith preset unchanged. Protocol: sith
stereo, 18 B, seg30 LOTO + album aggregation; rand18 = fresh
key/payload per track (the honest cell), fixed18 = fixed
key/payload.

- `--chaff-jitter`: sign-chaff targets offset per 30 s block by
  key+carrier-fingerprint-seeded amounts, std 0.4*sqrt(block
  pairs) — inside clean sampling noise, replacing exact
  restoration with a per-block/per-track random target.
  Embed-only, decoder untouched, no capacity cost (median 298
  bits, same as baseline), null 1.3 dB louder (median -33.07 vs
  -34.38 dB; audibility unmeasured).
- `--param-jitter`: per-track density from {0.40..0.50} and
  codeword-balance q offset {-2..+2} grid steps, seeded
  key+fingerprint; decoder grid-searches density x q with CRC
  oracle. Capacity median 298 -> 262 bits (-12%); embed count
  17 -> 16/18 rand, 17 -> 15/18 fixed at 18 B.

Rand18, seg30 pooled / album5 unpaired:

| Variant | Seg range | Album5u range | Album5u RF |
|---|---|---|---|
| sith baseline | 0.510-0.555 | 0.525-0.732 | 0.732 |
| + chaff-jitter | 0.523-0.542 | 0.516-0.656 | 0.656 |
| + param-jitter | 0.512-0.566 | 0.570-0.780 | 0.732 |
| + both | 0.522-0.563 | 0.616-0.755 | 0.673 |

Verdict, as measured:

- **Chaff-jitter alone, fresh material per track: modest album
  gain** (RF 0.732 -> 0.656; logreg/HGB flat-to-better; ET
  slightly worse 0.620 -> 0.648; segment unchanged). Reasonable
  option ON when the album adversary is in scope. Not a fix:
  album5u still ~0.52-0.66 by classifier. Segment CIs overlap
  across variants; differences are directional, not settled.
- **Param-jitter: not worth it; recommend OFF.** Album AUC equal
  or worse alone, combined not additive (both < chaff alone),
  capacity/embed-count cost real. Density/q variation at this
  scale apparently gives the classifier as much structure as it
  removes. Keep the option available, default off.
- **Jitter does not rescue fixed key/payload** (fixed18 + both:
  album5u 0.541-0.808, worse than baseline 0.496-0.708). Fresh
  material per track remains the load-bearing practice;
  carrier-seeded jitter is not a substitute.
- Whole-track trees invert under both-jitter (RF 0.465, ET
  0.445, HGB 0.414): overshoot direction flips rather than
  vanishes at whole-track scale. A sign-aware aggregator could
  exploit the inversion; this bounds the chaff-jitter claim to
  the album cell where it was measured.
- Decode exact on every embedded carrier, all variants; wrong
  key 0 everywhere. Unmeasured: jitter scale sweep (0.4 sigma
  chosen a priori), narrower density grid, q-only jitter,
  per-channel, sparse carriers, audibility ABX.

## Width / FFT: pooled claim fails, perm+balance+floor fix, drift cost

Baseline real 216-bit embeds, order-12, floor 250 Hz, 6-track
corpus. The public pooled-logistic numbers (width12 0.514,
fft12 0.528) do not survive a sign-aware adversary:

| Config | Signbal seg | Sign-aware seg | Whole sign-aware |
|---|---|---|---|
| width12 baseline | 0.675 | 0.679 | 0.944 |
| fft12 baseline | 0.689 | 0.611 | 0.722 |
| fft8 baseline | 0.785 | 0.735 | 0.806 |

Mechanism: sign drag concentrated by band-major order (216 slots
in bands 1-3, ~104-111 flips/track); ablation: signbal
0.675/0.689, everything else 0.49-0.55. Quiet nulls (width
-48.5 dB, fft -42.3 dB) do not imply stealth. Payload scaling
(sim, validated at 216: candidate sign agreement 0.999-1.000):
fill25 sign-aware 0.667/0.724, fill50 0.793/0.836, fill100
0.964/0.981. At fill50 the leak changes character — the 0.1 dB
magnitude floor depletes |delta| < 0.1 and spikes at 0.1
(center-spike ablation 0.851/0.919 sim; sim overstates this
feature at 216, so fill center numbers are upper bounds until a
real fill embed is measured). **Full-capacity stealth is a
detectable embed; the stealth claim only ever held at low fill.**
Cap payload ~216-432 bits (~10-20% of 12-band capacity); treat
>= fill25 as detectable.

Do not port compensating chaff here: it fixes signbal exactly
(0.500) but hurts sign-aware (0.587/0.633; at fill50 width
perm+chaff 0.894 vs perm 0.787) — extra flips decorrelate
cross-band/trend/center statistics. Sith's chaff works in
dynamics because it also restores L/R agreement, the dominant
term there. Fixes do not transfer between channels without
re-measurement; this is the clearest example.

### Perm + balance + floor, real embeds (2026-12-17)

Keyed slot permutation + codeword balance + magnitude floor
0.1 -> 0.02/0, real verify-and-repair embeds at 216 bits,
baseline replication exact (width 0.675/0.679/0.944, fft
0.689/0.611/0.722 reproduced). Seg30 LOTO logreg
(signbal / sign-aware), whole-track sign-aware:

| Variant | Width seg | Width whole | FFT seg | FFT whole |
|---|---|---|---|---|
| baseline | 0.675 / 0.679 | 0.944 | 0.689 / 0.611 | 0.722 |
| perm | 0.552 / 0.524 | 0.694 | 0.520 / 0.512 | 0.694 |
| permbal | 0.503 / 0.494 | 0.444 | 0.503 / 0.540 | 0.611 |
| permbal floor 0.02 | 0.503 / 0.495 | 0.444 | 0.503 / 0.533 | 0.611 |
| permbal floor 0 | 0.503 / 0.495 | 0.444 | 0.503 / 0.533 | 0.611 |

Headline, in claim form: **sign-aware seg30 LOTO AUC ~0.50 width
/ ~0.53 fft at 216 bits** (width 0.679 -> 0.495, whole 0.944 ->
0.444; fft 0.611 -> 0.533, whole residual 0.611). Sign-balance
leak closed (0.503 both). Nonlinear classifiers do not find it
either (sign-aware RF/ET/HGB width 0.469/0.522/0.490, fft
0.496/0.482/0.505). Permutation alone does most of the work;
balance closes signbal and whole-track width (0.444 is inversion
at 6-vs-6, not margin). FFT whole-track 0.611 and width whole
signbal 0.611 remain — aggregation is still the strongest form.
Floor is a no-op at 216 bits (~5.5 tiny flips/track); its value
is at high fill (sim fill50 0.793 -> 0.605 width), real fill
embeds unmeasured. Floor <= 0.02 costs nothing measured here and
removes the center-spike mechanism. Nulls unchanged or slightly
quieter (-49.0 / -42.5 dB). Decode clean 6/6 every
variant/channel except fft-perm 5/6 (one non-convergence in 60
repair iterations on a narrow/sparse carrier; 59/60 jobs
converged).

Wrong geometry (sign-aware seg, baseline -> permbal floor0.02):
every wrong geometry 0.484-0.528 after the fix. Geometry secrecy
was already a speed bump for width (baseline wrong-geometry
<= 0.537 vs true 0.679); for FFT a close guess retained most of
the leak (0.612 vs true 0.611). The fix, not geometry secrecy,
is load-bearing, and it holds under geometry mismatch.

### Cost: permutation makes decode fragile to candidate drift

Decode success /6 after transforms:

| Variant | Width quant16 | Width TPDF16 | FFT quant16 | FFT TPDF16 |
|---|---|---|---|---|
| baseline | 5 | 5 | 6 | 6 |
| perm | 1 | 4 | 4 | 4 |
| permbal | 3 | 4 | 4 | 4 |
| permbal floor0.02 | 3 | 4 | 4 | 5 |
| permbal floor0 | 2 | 4 | 4 | 5 |

Gain -6 dB: 6/6 everywhere (except the non-converged job).
Mechanism: band-major order localizes candidate-set drift
damage; keyed permutation over the whole slot list means one
candidate entering/leaving the selected set reshuffles every
subsequent slot position — bit errors jump from ~2 total (width
baseline quant16) to 65-142 in perm variants. Slot order
scrambled, not margin flips; the balance q-oracle cannot recover
that. Stealth presets were already codec/dither-fragile; perm
trades a chunk of the remaining float/16-bit robustness for
stealth. Adoption needs either drift-tolerant framing (sync/ECC
over slot positions) or an explicit lossless-float-only bound.
Floor 0 vs 0.02 robustness is indistinguishable here.

### Width/FFT all-schemes suite, final numbers (addendum 2026-12-17)

Fresh embeds, 18 tracks (6 confirmation + 12 reproducibility
carriers), 216-bit frame, order 12, floor 250 Hz, density 1/2,
known scheme+geometry, leave-one-track-out, 30 s segments;
whole-track = mean segment score per track. Adversaries:
single-feature candidate sign balance (pooled / first active
band / all-pairs), sign-aware sign-only rich set, and rich
(pooled37 magnitude + sign-aware extras + per-band block);
logreg / RF / HGB. Source: width/FFT all-schemes adversary report and results JSON, 2026-12-17. These are the
shipped band-major presets, **without** perm+balance; they
measure the baseline the permfix arm then fixes at 6 tracks.

Headline AUCs, seg30 pooled / whole-track agg, fresh18:

| Config | Signbal pooled | Signbal band1 | Sign-aware (best noted) | Rich (best noted) | Pooled37 LR |
|---|---|---|---|---|---|
| lukeskywalker1 (n=16) | 0.633 cand | — | LR 0.627/0.738 | LR 0.610/0.684; wholeFeat LR 0.801 | 0.613 |
| lukeskywalker12 (n=18) | 0.535/0.583 | 0.662/0.843 | LR 0.621/0.731; RF 0.623/0.787 | HGB 0.678/0.886; RF 0.639/0.815 | 0.512 |
| fft-stealth8 (n=18) | 0.557/0.602 | 0.750/0.889 | LR 0.733/0.901 | RF 0.728/0.889 | 0.532 |
| fft-stealth12 (n=18) | 0.537/0.565 | 0.716/0.920 | LR 0.702/0.966 | RF 0.704/0.877 | 0.519 |
| fft-stealth16 (n=17) | 0.531/0.571 | 0.747/0.917 | HGB 0.736/0.955; LR 0.726/0.882 | HGB 0.722/0.945 | 0.526 |
| jabba1 / bobafett1 (forced, n=16) | 0.529 / 0.581 cand | — | RF 0.980 / 0.976, whole 1.000 | 1.000/1.000 | — |
| fft-forced8 (n=17) | 0.799/0.986 cand | 0.746/0.924 | RF 0.993/1.000 | 1.000/1.000 | — |

Cached-feature tier (6 tracks, forced multiband embeds already
measured): jabba12, bobafett12, fft-forced12/16 rich seg and
wholeAgg 1.000. Forced presets are detectable by design;
stronger adversaries only confirm the ceiling (~1.0 rich).

Mechanism, now measured at n=17-18 rather than inferred:
stealth payload slots fill band-major, so only band 1
(sometimes 2) is touched (~94-125 flips). A known-geometry
adversary focusing candidate sign balance on band 1 gets seg
0.66-0.75, whole-track 0.84-0.92, while pooled-over-bands
signbal (0.53-0.56 seg) and pooled37 magnitude logistic
(0.51-0.53) stay near chance. That is exactly why the older
pooled width/FFT stealth numbers looked clean: pooling dilutes
the one touched band. FFT stealth leaks more than width at the
same band count (sign-aware ~0.70-0.73 seg, 0.85-0.97 whole
across 8/12/16 bands); more bands do not help stealth because
the payload stays in band 1. Prior 6-track sign-balance numbers
reconcile as band1 cells (width12 band1 0.714/0.972 and fft8
band1 0.790 seg on the 6-track corpus), not pooled cells.

Failures in this suite, kept with the successes: 1-band width
capacity 162-176 bits < 216-bit frame on 2 of 18 tracks (all
three 1-band presets drop them); fft-forced8 decode failure on
one carrier (14 bit errors, repair not converged in 30
iterations); fft-stealth16 decode failure on one carrier (38
bit errors, repair diverged, max gain 33 dB). All other fresh
embeds decode-verified. Whole-track AUCs at n=6 are multiples
of 1/36; the fresh18 whole-track cells are the reliable
aggregation estimate.

Relation to permfix: this suite measures shipped band-major
width/FFT against sign-aware and rich adversaries; permfix
measures the perm+balance+floor fix against the sign-aware
family at 6 tracks (seg ~0.50 width / ~0.53 fft). Rich-adversary
and album cells for permbal remain unmeasured — the fix claim
stays sign-aware-scoped until they exist. Neither perm nor
balance is in the shipped width/FFT encoder today (validate()
rejects sign-fix options for width; the FFT probe has none);
floor is orthogonal to the sign leak.

## Per-channel: shipped sign-aware failure

Per-channel (L and R as independent mono carriers) roughly
doubles capacity (FFT per-channel 1.90x stereo, median 6,618 vs
3,474 bits, equal null; dynamics 1.96-1.98x). Capacity is not
stealth:

- Rich adversary alone is misleading: sith_perchan rich seg RF
  0.552 / HGB 0.569 (n=16), fix32_perchan 0.568/0.551 — because
  rich features contain no explicit L/R sign-agreement term.
- **Shipped-embed sign-aware seg is darthvader-level:**
  sith_perchan RF 0.743 / HGB 0.717, fix32_perchan 0.761/0.744
  (darthvader_perchan 0.759-0.764), xchan-only RF 0.748/0.754,
  sign-aware aggregation seg_all 0.85/0.90, album5 unpaired
  0.998/1.000.
- Mechanism, isolated: the shipped encoder applied independently
  per channel runs each lane's chaff objective with the other
  channel duplicated, so the agreement term is inert and L/R
  sign agreement is never restored (0.727 -> 0.681; stereo sith
  preserves 0.732 -> 0.732). Slice-C ablation: xband-agreement
  alone 0.689, all other subfamilies 0.50-0.52. The residual is
  exactly the xchan term.
- Harness joint-lane chaff cells are better but still not
  album-stealthy: sign-aware seg 0.64-0.67, album5 unpaired
  0.949 (sith) / 0.978 (fix32). Matrix coding buys nothing
  per-channel (fix32 vs sith indistinguishable; album 0.978 vs
  0.949).
- Workaround: implement the joint L/R chaff objective plus
  xchan-targeted agreement restoration in the shipped encoder
  before claiming per-channel stealth (unmeasured shipped);
  until then prefer stereo (xchan at chance, 0.49) or mono sith
  for stealth, spend capacity on xchan-targeted joint chaff
  rather than matrix coding, and treat per-channel capacity as
  detectable under sign-aware/album adversaries. The
  shipped-vs-harness gap (seg ~0.74-0.76 vs ~0.64-0.67) is
  itself a result: harness numbers must never be quoted as
  shipped-encoder numbers. This distinction is a standing audit
  check (see companion audit document).

## Mono: fold first, sith_mono is the stealthy lane where it fits

Embed-then-fold kills every default channel (0/6 dynamics and
FFT in confirmation; threshold `--channels mid` is the measured
exception, surviving fold-after 45/45). Fold first, then embed:
pre-collapsed mono is a first-class carrier (~85-96% of stereo
capacity, width remains stereo-only).

- darthvader_mono: rich/sign-aware seg 0.729/0.729 RF, album5
  1.000 — no fixes is per-channel-level exposure in one lane.
- fix32_mono: seg rich 0.580/0.564, sign-aware 0.559/0.578,
  whole ~0.50, but album5 unpaired 0.832-0.837 (rich scores) /
  0.695-0.781 (sign-aware scores).
- **sith_mono (n=14/18; matrix capacity fails on 4 carriers at
  18 B): seg rich RF 0.532, sign-aware 0.518-0.531, whole
  0.56-0.60, album5 0.638 (rich RF) / 0.664 (sign-aware RF)** —
  comparable to sith stereo at the same 18 B/carrier.
- Caution: sith_mono rich HGB inverts (seg 0.456, album5 0.173;
  sign-flipped, a 0.64/0.83 adversary) — direction-consistent
  chaff overshoot at n=14, same failure mode as the stacked
  sith-stereo adversary.
- Operating point: sith_mono <= 18 B with per-carrier capacity
  check (fallback fix32_mono or stereo where it does not fit),
  fresh key/payload per track, split longer payloads. Chaff
  jitter vs mono overshoot is proposed, unmeasured.
- Mono FFT forced embeds are perfectly detectable (AUC 1.000,
  6-track magnitude-histogram adversary); mono-native FFT12
  decodes 6/6, FFT16 5/6. Capacity/decode claims and stealth
  claims for mono FFT must not be conflated.

## moff / grandmoff: detectable, priced

18 tracks, 18 B, fixed key, LOTO, cluster-bootstrap CI95.
Capacity median moff 499 / moff_mid 461 / grandmoff 443 bits;
nulls median -17.6 / -16.3 / -23.4 dB rel — loud, and the
loudness is the leak: single-statistic sign balance is weak
(seg 0.52-0.68), pair-ratio LLR weak-to-moderate (0.47-0.86),
while multivariate rich/sign-aware adversaries reach seg
0.98-1.00 (best seg: moff sign-aware RF 0.982, moff_mid
rich+signaware HGB 0.993, grandmoff rich logreg 0.997) and
album5 unpaired saturates at 1.000 for every config and scorer.
The leak is joint offset/envelope distribution shape at these
nulls, not sign mean alone.

- moff_mid buys mono-fold survival (decode after fold 17/17 vs
  moff 0/17; threshold re-derived from received file 17/17 vs
  16/17) at slightly higher detectability and loudness. That is
  the trade, stated plainly.
- grandmoff is the robust/ride-proof preset, detectable by
  design. Reserve moff/grandmoff for channels where robustness
  or capacity outranks detectability; if detectability matters,
  sith stereo and accept fragility.
- Unmeasured here: random payload/key, lower-density/shorter
  scaling, processing-domain adversaries, tuned/CNN adversaries
  on a larger corpus.

## Adversary suites: what has actually been run

| Suite | Features / method | Headline bound |
|---|---|---|
| Magnitude distribution | LOTO logistic, \|pair-ratio\| histograms | stealth near chance (darthvader 0.541; width12 0.514; fft12 0.528); forced modes 1.000. Weakest adversary; superseded. |
| Sign-aware (all_known) | ratio + autocorr + spectral + boundary + xchan, RF/ET/HGB/logreg | darthvader 0.63-0.69 stereo seg; sith ET 0.560; width/fft baseline 0.679/0.611, permfix 0.495/0.533 |
| Rich (SRM-style) | co-occurrence/Markov/conditional, 653d stereo | sith 0.542/0.539; darthvader 0.675/0.686; perchan shipped leak missed (no agreement term); moff/grandmoff 0.93-1.00 |
| New classifier families | ET, AdaBoost, cal-ET, stacked, MLP, SVM, LDA, QDA, kNN, GNB on cached features | trees + raw linear are the adversary; PCA families near-blind on all_known; stacked inverts on sith |
| Geometry search / unknown geometry | guessed window/offset/statistic/phase, combined | sith guesses <= 0.583, combined RF 0.521-0.543; width/fft permfix wrong-geometry 0.484-0.528 |
| Markov / transition | 2x2 transitions, runs, autocorr, principled LLR | width/fft 0.51-0.60; dynamics matches signbal; sith neutralizes it |
| Calibration | median-filter delta/residual; random-chaff self-calibration | ~baseline, sometimes better (darthvader perchan 0.771 vs 0.731); self-calibration weak |
| Envelope-ML | MLP / ROCKET-lite on seg sequences | chance 0.47-0.57 at n=6-18; trained CNN not run (no torch, n bound) |
| LLR (pair-ratio counts) | principled likelihood ratio | sith 0.514; moff 0.722, moff_mid 0.835, grandmoff 0.609 seg |
| Processing | MP3-320/128, quant16, resample, EQ shelf, loudnorm, calibration variants | sith stays <= ~0.57 seg and payload dies; stormtrooper stays ~1.000 |
| Transfer / cover mismatch | train config A / cover set A, test B | sith transfer 0.49-0.57; darthvader transfers to perchan 0.74 |
| Aggregation | mean/max/top-k seg scores, track, album3/5/9 paired+unpaired, sequential | the residual adversary everywhere except sith lanes (album5u table below) |
| Width/FFT all-schemes (fresh18) | signbal pooled/band1, sign-aware, rich, pooled37 | lukeskywalker12 sign-aware LR 0.621/0.731, rich HGB 0.678/0.886; fft-stealth8/12/16 sign-aware ~0.70-0.73 seg, 0.85-0.97 whole; forced rich ~1.000; pooled37 0.51-0.53 |

Album5 unpaired, best measured scores, the single most honest
summary table in the research arm:

| Scheme | Album5 unpaired |
|---|---|
| sith_mono | 0.64-0.66 |
| sith_stereo (chaff-jitter, RF) | 0.656 |
| sith_stereo | 0.697-0.703 |
| fix32_stereo | 0.821 |
| fix32_mono | 0.832-0.837 |
| sith/fix32 perchan, shipped sign-aware | 0.998 / 1.000 |
| darthvader perchan / mono, moff, moff_mid, grandmoff | 1.000 |

## Capacity / stealth bounds, consolidated

- **Stealth message:** sith stereo (or sith_mono where it fits),
  fresh key/payload per track, <= ~18-20 B/track, lossless path.
  Seg ~0.56, album5 ~0.70 (0.656 RF with chaff-jitter). Split
  longer messages across carriers; per-carrier capacity check.
- **Capacity message:** fix32 stereo, full capacity, accept seg
  ~0.59-0.64 (length-dependent), album ~0.82. Excerpt-scoped
  adversary only.
- **Width/FFT capacity channels:** thousands of bits available,
  stealth only after perm+balance+floor<=0.02 and payload-capped
  ~216-432 bits, lossless-float bound unless drift-tolerant
  framing is built. >= fill25 detectable (sim); fill100
  0.964/0.981. Album aggregation for permbal unmeasured.
- **Per-channel:** ~1.9x capacity, detectable as shipped under
  sign-aware/album adversaries. Capacity lane, not stealth lane,
  until joint L/R chaff ships and is measured shipped.
- **Robust/codec message:** stormtrooper/bobafett/grandmoff
  class, detectable by design. MP3-320 survival and stealth do
  not co-occur in any measured config.
- **Pick two:** no measured config is stealthy + codec-robust +
  high-capacity. Album-scale payload arithmetic from the public
  README (~4-7 KB over 10-15 tracks at 12-band width + dynamics)
  is a capacity statement at detectable fill, not a stealth
  statement; at stealth caps (<= ~20 B dynamics or <= ~432 bits
  width/FFT per track) an album carries hundreds of bytes, not
  kilobytes. Coordinates, keys, hashes, pointers — not blueprints.
- Density 1 removes keyed winnowing: wrong keys decode
  (differential 70/143, width 38/38 at density-den 1; 0 at
  density >= 2, codeword-balance mask partially excepted
  17-22%). Density is a secrecy parameter, not just capacity.

## Sparse carriers: pilot design, no results yet

No sparse-carrier measurement exists in the sources. Slice C
skipped sparse carriers (no sparse features/corpus ready);
per-channel/mono bounds list them as unmeasured; the v1 plan
queues a speech/piano/ambient/acoustic pilot corpus under
sign-aware + rich adversaries in phase 2. Anything below is
design reasoning, not a result.

Why sparse carriers are a distinct statistical regime, and the
pilot must not just reuse dense-music settings:

- Candidate supply: silence, decays, and sparse transients mean
  fewer candidate pairs near threshold/ratio bounds; sith at a
  216-bit frame may not fit short sparse excerpts at all (the
  plan flags the longer-carrier / larger-window decision as a
  prerequisite). Capacity refusal rate is a primary outcome, not
  an exclusion to hide — report fits alongside AUC, or selection
  bias will flatter the result exactly as in the sith cells.
- Sign bias and agreement structure differ by source class
  (speech pauses, piano decay, ambient wash). The chaff/balance
  targets estimated on dense mastered music cannot be assumed;
  per-class clean sign statistics must be measured first, and
  LOTO must hold out by source/recording, not just by excerpt,
  or cover-source mismatch will dominate the AUC.
- Repair convergence is already the weak point on narrow/sparse
  carriers in width/FFT (fft-perm non-convergence; high-band
  slots on sparse spectra). Pilot must record convergence
  iterations, candidate/selection drift on clean decode, and
  quant16/TPDF decode survival per class, not only AUC.
- Audibility risk is higher where the carrier is quiet: null dB
  relative to a sparse carrier understates audibility in gaps.
  Ear verdict / ABX is unmeasured everywhere so far; sparse
  pilot is where that gap matters most.
- Pilot shape (proposed): per-class corpus
  with clean-statistics pass first; sith stereo + permbal
  width12 at 216 bits where capacity fits, refusal rate
  reported; sign-aware + rich seg30 LOTO by recording; album
  aggregation within class; positive control (stormtrooper)
  per class to prove the adversary can see anything at all in
  that regime. No stealth claim for sparse carriers until that
  exists.

## Decoy and book-key reasoning (unmeasured; design analysis)

No decoy-payload or book-key embed is measured in the sources.
The following is reasoning to be audited, labelled as such, so
that neither idea is later quoted as a result.

**Decoy payloads.** Chaff is already the decoy layer at flip
level: unselected candidates carry noise so selection is
key-bound. A decoy *payload* (a second framed message under a
second key, revealed under pressure while the real payload stays
hidden) is a different claim and inherits hard constraints from
the measurements above:

- Detection is conceded. A decoy only helps against an adversary
  who has already detected embedding and can compel key
  disclosure; it does nothing against the steganalysis numbers
  in this document, and total flips are additive — two payloads
  drag sign statistics roughly like one payload of summed length,
  so album AUC should be expected to worsen, not improve. Length
  is the measured lever; a decoy spends it.
- Slot collision and joint statistics: two keyed selections over
  one candidate set overlap by chance; the encoder must resolve
  collisions without creating a detectable joint pattern, and
  chaff/balance objectives must be satisfied for the *sum* of
  both payloads plus chaff. Per-payload balance does not imply
  joint balance.
- Plausible deniability is bounded by capacity accounting: if
  detected flip statistics imply ~2x the revealed payload's
  footprint, the decoy fails arithmetically. Any decoy design
  needs a measured flip-count/sign-drag budget consistent with
  the revealed payload alone — which likely means the real
  payload rides inside the decoy's statistical footprint, at
  severe capacity cost.
- CRC is an oracle for the correct key, not authentication and
  not deniability: wrong keys fail cleanly, which is exactly
  what lets a compelled-disclosure adversary verify the decoy
  key works — and keep asking. Nothing measured here speaks to
  that adversary; do not claim otherwise.
- Minimum measurement before any decoy claim: joint-embed
  sign-aware + album AUC vs single-payload at equal total length
  and at equal revealed length; collision-resolution audit;
  flip-budget accounting. Until then: unmeasured.

**Book keys.** Deriving the selection key from a shared text
(book, passage, edition) instead of transmitting a key out of
band changes the secrecy accounting, not the embedding
statistics:

- Entropy is in the choice, not the text length. A book key's
  guessing space is (which work, which edition, which passage,
  which canonicalization) — a dictionary an adversary can
  enumerate if the scheme is known, unlike a random key. HMAC
  key derivation does not create entropy; it only spreads what
  is there. Known-message / re-embedding adversary (queued in
  the v1 plan as phase 2: embed a known payload with candidate
  keys, compare flip patterns) is the relevant attack, and book
  keys shrink its search space to a booklist.
- Canonicalization is a correctness and secrecy surface:
  whitespace, punctuation, encoding, edition differences must
  derive bit-identical keys for sender/receiver while not
  collapsing distinct choices into one key. Domain separation is
  mandatory if one book key derives selection, geometry,
  balance mask, permutation, and jitter seeds — each derivation
  needs its own HMAC domain label (as perm/balance already use
  separate domains), or correlations between derived streams
  become a new leak channel.
- Key reuse across an album is already measured harmful in
  effect (fixed key/payload album cells; fresh material is
  load-bearing). A book key reused per track reintroduces that
  consistency unless per-track derivation (book key + track
  nonce, nonce transmitted or derived from carrier fingerprint)
  restores freshness — and fingerprint-derived nonces must be
  audited for the same overshoot/consistency failure as jitter.
- Density-1 and geometry-key lessons apply unchanged: whatever
  the key source, density >= 1/2 for winnowing secrecy, geometry
  secrecy is a speed bump not a load-bearing wall.
- Minimum measurement before any book-key claim: dictionary-size
  accounting for a stated booklist/passage scheme; re-embedding
  key-guessing simulation at that dictionary size; per-track
  derivation album AUC. Until then: unmeasured, and a random
  out-of-band key remains the measured configuration.

## Failures and unmeasured cells (the honest list)

Measured failures, kept with the successes:

- Pooled-logistic width/FFT stealth claim: failed sign-aware.
- Per-channel fixes as shipped: failed sign-aware/album
  (agreement term inert).
- Param-jitter: album equal-or-worse, capacity cost; OFF.
- Density 1/4: no stealth gain. Density 1: key removal.
- Compensating chaff in width/FFT: hurts sign-aware.
- Embed-then-mono-fold: kills all default channels.
  Embed-then-master, MP3 <= 192k, AAC/Opus, threshold gain
  rides, strong/stealth under lossy codecs: payload destroyed.
- Sith/fix32 under MP3-320 or gain ride: decode 0/17-0/18.
- Permutation drift fragility: quant16 decode width 5/6 -> 3/6
  (permbal), fft 6/6 -> 4/6.
- moff/grandmoff/moff_mid: detectable 0.98-1.00, album 1.000.
- Grandmoff ride claim bounded: +-6 dB/30 s ride 4/12 on unseen
  carriers. FFT12/16 clean 5/6 on loud masters; jabba12 repair
  fails 1/6 (confirmation non-reproductions, post-mortems in the
  public report).
- Chaff overshoot inversions: stacked sith stereo 0.470,
  sith_mono HGB album 0.173, width permbal whole 0.444,
  both-jitter whole trees 0.414-0.465.

Unmeasured (proposed, not claimed):

- Width/FFT permbal under rich adversary and album aggregation
  (permfix measured sign-aware seg/whole at 6 tracks only);
  shipped width/FFT has no perm/balance options yet.
- Data-rich CNN / spectrogram adversary (needs corpus >> 18
  tracks and cover-source control). Envelope-ML chance at
  available n is a corpus bound, not evidence of safety.
- Sparse carriers (pilot design above; no corpus/results).
- Album aggregation for width/FFT permbal; random key/payload
  permbal cells; real fill embeds and real floor-at-fill;
  drift-tolerant framing.
- Joint L/R xchan chaff in the shipped per-channel encoder;
  chaff-jitter scale sweep and q-only jitter; jitter on
  per-channel/mono/sparse.
- Audibility ABX everywhere (ear verdicts and null dB are the
  only proxies; threshold-strong audible, differential weak an
  inferior master, stealth pretty good — public README).
- Decoy payloads; book keys; re-embedding/known-message
  key-guessing adversary; adversary holding the clean original
  (detects everything; explicitly not the threat model).
- Other-artist / other-genre generalization of the 2026-12-17
  adversary numbers (corpora are 18 dynamics / 6 width-FFT
  carriers from the same mastering world; public decode
  generalization to other artists does not transfer stealth
  numbers automatically).

## Next measurements, priority order

1. Width/FFT permbal rich-adversary cells at fresh18 scale,
   beside the sign-aware permfix cells and the band-major
   all-schemes baseline above.
2. Width/FFT permbal album aggregation + random key/payload
   cells; real fill25/fill50 embeds with floor 0.02 (decode,
   null, sign-aware) to replace sim upper bounds.
3. Drift-tolerant framing for permuted slots, or formalize the
   lossless-float-only bound in preset documentation.
4. Shipped joint L/R xchan chaff for per-channel, measured on
   shipped embeds (not harness) at seg + album scale.
5. Chaff-jitter scale sweep + q-only jitter, same protocol;
   jitter on sith_mono vs its HGB inversion.
6. Sparse-carrier pilot per design above (clean statistics and
   refusal rates first).
7. Larger, cover-controlled corpus decision from Tess before
   any CNN adversary number is attempted.
8. Decoy/book-key only if directed: dictionary accounting
   and joint-embed measurement first, claims after.

## Claim language this document supports

Supported, with adversary and bound named: "sith stereo, fresh
key/payload, <= ~20 B/track, lossless: seg30 AUC ~0.56 vs
sign-aware ET, album5 unpaired ~0.70 (~0.66 RF with
chaff-jitter)"; "width/FFT perm+balance+floor0.02 at 216 bits:
sign-aware seg30 ~0.50/~0.53, drift-fragile to quantization";
"per-channel as shipped is detectable sign-aware/album";
"moff/grandmoff detectable, album 1.000"; "no measured config
is stealthy + codec-robust + high-capacity".

Also supported: "shipped band-major width/FFT stealth presets
are detectable sign-aware/rich at 216 bits (lukeskywalker12
sign-aware LR seg 0.621, whole 0.731; fft-stealth sign-aware
~0.70-0.73 seg); pooled/magnitude near-chance numbers do not
survive a per-band sign-aware adversary; forced width/FFT rich
AUC ~1.000".

Not supported: "invisible", "undetectable", any sparse-carrier,
decoy, book-key, or CNN-adversary number, any width/FFT permbal
rich/album number (unmeasured), any per-channel stealth claim
cells, any album claim from paired numbers, any stealth claim
from magnitude-only or PCA-family adversaries alone.


## Addendum: chaff, parameters, other methods, sith+multiband

Late 2026-12-17 measurements, verified in committed reports:
`CHAFF-SWEEP-2026-12-17.md`,
`OTHER-METHODS-BENCHMARK-2026-12-17.md`,
`PARAM-SWEEP-2026-12-17.md`, `WINDOW-BREAK-2026-12-17.md`,
`sith-multiband-report-2026-12-17.md`, and
`GRAPHS-2026-12-17.md`. The README findings table is the readable
summary; this addendum records interpretation and bounds.

### Chaff amount

Sith segment stealth is flat across chaff amount: no chaff
0.516–0.550, ~9% of current 0.514–0.537, current 0.510–0.555,
above-current saturated 0.511–0.567. Album aggregation is noisy
and non-monotonic: no chaff 0.574–0.775, ~9% 0.568–0.703,
current 0.525–0.732, above 0.512–0.776. Capacity is identical
(298 bits median, 82.2 bits/min); chaff is embed-only. Current
chaff is not a sharp optimum, and above-current buys nothing.

Multiband compensating chaff is different: width album5 worsens
monotonically in simulation (0.362/0.332 at zero to 0.805/0.862
at f=1.0); FFT shows no clear win. Keep multiband chaff zero.
Multiband chaff rows are simulation, not real embeds.

### Window and parameter frontier

At fixed 18 B, smaller sith windows increase slot capacity and
improve measured AUC/null: win50 579 bits, 168.6 bits/min,
segment 0.517–0.533, album 0.550–0.651; win25 1,288 bits,
333.2 bits/min, segment 0.502–0.523, album 0.503–0.618; win15
2,174 bits, 543.8 bits/min, segment 0.500–0.514, album
0.0.495–0.550. That was slot capacity at fixed framed payload
(54.4 framed bits/min). Payload fill was then measured
directly: segment AUC never exceeded 0.544 in the
win7.5–win35 × 18–144 B grid; album-5 aggregation was the
break. Win15-144B was the cleanest frontier point (18/18
decode, 308.2 framed bits/min, fill 0.56, segment
0.508–0.525, album 0.522–0.622, null −34.1 dB). Win10-144B
also stayed tolerable (album max 0.733); win7.5 exceeded the
album threshold at 36 B and above despite low fill; win25/35
broke first on capacity refusal. Wrong-key decodes were 0.
Bounds: known geometry, embedded-subset AUCs, LOTO fixed
hyperparameters, album CIs overlap, no CNN adversary, null
is not ABX. Full table: `PAYLOAD-FILL-2026-12-17.md`.

Density 1 raises slot capacity but costs key protection in
single-band sith variants (wrong-key decodes measured) and can
worsen album AUC. Matrix removal raises capacity with segment
AUC still tolerable in some cells, but album bounds narrow.
Parameter claims must name window, density, matrix state, payload
fill, and aggregation adversary.

### Sith + multiband

Combined-domain stacking is a negative result for maximising
stealth data/file. Best measured point, sith200+FFT18: median
26 B/track, 6.66 B/min, 164.2 framed bits/min, segment combined
AUC 0.612–0.640, whole 0.731/0.735, album5 0.932/0.936, clean
all-arm decode 17/18, null −33.3 dB, average duration 225.7 s.
Larger payloads raise AUC monotonically; triple stacking never
converged (all-arm decode 0/18, album5 0.999/1.000). Per-domain
multiband remains near chance; dynamics leak dominates combined
adversary. Wrong-key false decodes 0. Quant16 all-arm decode
2–4 tracks per two-arm config.

Claim supported: multiband perm+balance is near-chance in its
own domain at capped payload; stacking it with sith dynamics
does not preserve near-chance combined/album stealth. Claim not
supported: combined stealth capacity at 26–62 B/track under
album aggregation.

### Other public methods

Against the same adversary suite, classic spread spectrum,
patchwork, echo hiding, phase coding, and block QIM measured
segment AUC 0.712–0.964 and album5 ~0.97–1.00 at single
literature-typical strengths. Their robustness cells are stronger
in places, especially spread spectrum under gain/mono/MP3.
This supports the pick-two frontier, not a universal ranking:
methods were not strength-swept or tuned, neural methods were
unmeasured, and exact decode had no ECC.
