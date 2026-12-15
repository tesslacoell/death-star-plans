# Sign-preservation fixes for darthvader — 2026-12-15

Question: darthvader preserves |pair-ratio| magnitudes but not
pair-sign statistics. Against a sign-aware adversary it measured
segment AUC 0.71–0.76 per-channel / 0.63–0.69 stereo, whole-track
0.88–0.96 / 0.79–0.82 (`steganalysis-strong-2026-12-15.md`); the
leak is sign balance (clean music's positive pair-sign bias dragged
down by ~38%-ones framed payload signs) plus, per-channel, L/R
sign-agreement decorrelation (0.731 → 0.676). Implement and test
the three fix directions in Tess's order — **3, then 2, then 1** —
and ship the best combination as preset **`sith`** (Tess's name;
the stealthy-AF option).

Short answer: **the fixes work, and they compose. `sith` =
3+2+1 measures segment AUC 0.50–0.55 stereo / 0.64–0.67
per-channel and whole-track 0.47–0.52 / 0.53–0.60 against the
same strong sign-aware adversary, at 2/3 of darthvader's capacity
and a null no louder than darthvader's.** The capacity-retaining
combination 3+2 (`--preset darthvader --sign-chaff
--codeword-balance`) measures 0.56–0.57 / 0.64–0.66 segment,
0.49–0.55 / 0.49–0.64 whole-track, at full capacity. Neither is
"statistically invisible" — per-channel segment AUC ~0.65 is a
real residual — but whole-track detectability, previously the
worst number (0.88–0.96 per-channel), is now near chance.

## The three fixes

**(3) Compensating chaff — first line.** After the payload flips,
flip extra non-payload candidate pairs (magnitude preserved,
candidate set invariant, decoder completely untouched), chosen
greedily per 30 s block to restore per-channel sign_mean, L/R
sign agreement, candidate sign_mean, and sign-transition counts
to the clean carrier's block values. Cost: extra touches (null),
no capacity loss. Median chaff flips: 28 stereo, 92 per-channel
(per-channel must restore two sign means plus agreement).

**(2) Codeword balance / inversion.** XOR the framed bits with a
keyed mask whose density q is chosen from a 17-point grid
(q = 0 plain, q = 1 full inversion, intermediate q partial
inversion) so the embedded ones fraction matches the carrier's
natural positive-sign fraction. Decoder tries all 17 q values;
CRC is the oracle. **No capacity loss, no self-correction loss,
breadth of options unchanged** — inversion/balance is a
deterministic transform the decoder undoes before CRC, exactly
as Tess asked. Chosen q clustered 0.44–1.0 (median ~0.69
per-channel): plain inversion overshoots, partial inversion is
the optimum, as predicted from 38% ones vs ~53% natural positive.

**(1) Sign-matched selection — last resort.** Pure sign-matched
selection (pick pairs whose natural sign already equals the bit)
is not decoder-reproducible: nothing marks which pairs were
picked. The reproducible form is **matrix (syndrome) embedding**:
blocks of 3 selected slots carry 2 payload bits as a Hamming
syndrome, flipping at most 1 slot per block (median flips
112 → 80 stereo). Capacity cost is real: 2/3 of selected slots,
so a 216-bit frame needs 324 slots; 1–2 of 18 carriers could not
fit it at density 1/2 (matrix capacity 202–206 < 216) and are
excluded from fix1/fix321 AUCs, reported as such. (7,3) matrix
coding would need 504 slots — above median capacity, infeasible
at density 1/2; recorded, not run.

## Method

Same 18 carriers (6 confirmation masters + 12 repro-corpus),
payloads, and keys as `steganalysis_strong.py`; harness
`sign_fixes.py`, raw data `sign-fixes-results.json`, feature cache
`~/dynstego/sign-fixes-cache-v2.npz` on bailetaraan. Variants:
base (darthvader), fix3, fix2, fix1, fix32, fix321, each stereo
(one payload, max-statistic lane) and per-channel (independent
payload/key per channel, joint chaff/q choice across channels).
Adversary: identical known-geometry feature families imported
from `steganalysis_strong.py` (ratio + autocorr + spectral +
boundary + xchan = all_known), leave-one-track-out, 30 s segments
and whole track, logistic / random forest / hist-gradient-
boosting. Base replicates the strong arm exactly (segment RF
0.683 stereo / 0.759 per-channel; whole-track RF 0.799 / 0.948),
validating the pipeline. Decode exact on every embedded track
(18/18, or 17/17 and 16/16 where matrix capacity excluded
carriers); wrong key decoded nothing anywhere.

## Results

Segment AUC (all_known, logreg/RF/HGB), whole-track AUC, medians:

### Stereo

| variant | n | seg AUC | whole AUC | null dB rel | capacity | payload flips | chaff flips | Δsign_mean | Δagreement |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| base | 18 | 0.634/0.683/0.674 | 0.785/0.799/0.790 | −33.07 | 443 | 112 | 0 | −0.035 | −0.013 |
| fix3 | 18 | 0.580/0.586/0.563 | 0.619/0.546/0.593 | −31.94 | 443 | 112 | 28 | −0.004 | −0.004 |
| fix2 | 18 | 0.574/0.573/0.552 | 0.585/0.543/0.687 | −33.37 | 443 | 106 | 0 | −0.002 | −0.005 |
| fix1 | 17 | 0.534/0.567/0.566 | 0.542/0.557/0.509 | −35.79 | 298 | 83 | 0 | −0.008 | −0.007 |
| fix32 | 18 | 0.557/0.555/0.566 | 0.551/0.485/0.494 | −33.08 | 443 | 106 | 24 | −0.002 | +0.000 |
| **fix321 = sith** | 17 | **0.502/0.543/0.554** | **0.521/0.522/0.467** | −33.52 | 298 | 80 | 26 | −0.002 | −0.001 |

### Per-channel

| variant | n | seg AUC | whole AUC | null dB rel | capacity/ch | payload flips/ch | chaff flips | Δsign_mean | Δagreement |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| base | 18 | 0.711/0.759/0.746 | 0.884/0.948/0.963 | −32.11 | 424 | 110 | 0 | −0.064 | −0.049 |
| fix3 | 18 | 0.658/0.695/0.678 | 0.664/0.639/0.546 | −31.03 | 424 | 110 | 92 | −0.004 | −0.011 |
| fix2 | 18 | 0.678/0.732/0.705 | 0.742/0.775/0.767 | −32.79 | 424 | 106 | 0 | −0.001 | −0.042 |
| fix1 | 16 | 0.709/0.767/0.732 | 0.748/0.777/0.795 | −34.65 | 301 | 80 | 0 | −0.009 | −0.042 |
| fix32 | 18 | 0.637/0.664/0.657 | 0.644/0.605/0.489 | −32.00 | 424 | 106 | 52 | +0.000 | −0.007 |
| **fix321 = sith** | 16 | **0.636/0.665/0.672** | **0.596/0.533/0.541** | −34.49 | 301 | 79 | 52 | −0.001 | −0.008 |

RF segment 95% CIs (cluster bootstrap): sith stereo
0.543 [0.527, 0.563], per-channel 0.665 [0.623, 0.712];
fix32 stereo 0.555 [0.539, 0.583], per-channel 0.664
[0.633, 0.693]. Whole-track RF CIs include chance for both
combinations in both configurations.

Family detail (RF, segment): the ratio family drops from
0.676/0.742 (base stereo/per-channel) to 0.552/0.566 (sith);
xchan from 0.537/0.746 to 0.526/0.687. Per-channel xchan is the
largest residual leak; stereo xchan was never the problem.

Reading, per fix:

- **Fix 3 alone** restores sign_mean and most of agreement, and
  cuts whole-track AUC hard (per-channel RF 0.948 → 0.639), at
  +1.1 dB null. Segment AUC improves least of the three stereo
  (0.586 RF) — block-level restoration leaves within-block
  conditional structure.
- **Fix 2 alone** is the cheapest stereo win (segment RF 0.573,
  null slightly quieter than base, zero capacity cost) but does
  nothing for per-channel agreement (Δ −0.042, xchan RF 0.740):
  balancing each channel's mean does not re-correlate them.
- **Fix 1 alone** is the quietest (null −35.8/−34.7) and good
  stereo, but per-channel segment AUC is *worse* than base on
  all_known (0.767 RF) because independent matrix flips still
  decorrelate agreement (xchan 0.769) — ratio family improves
  (0.588), xchan does not. Last resort confirmed: it only pays
  inside the combination, where chaff restores agreement.
- **Combinations compose super-additively on whole-track**:
  fix32 whole-track RF 0.485 stereo / 0.605 per-channel at full
  capacity; sith (fix321) 0.522 / 0.533 at 2/3 capacity and a
  quieter null. Segment AUC: sith ≤ fix32 stereo, equal
  per-channel.

## Tradeoff matrix (per option)

| option | capacity | null cost | decoder change | self-correction | stereo seg/whole RF | per-chan seg/whole RF |
|---|---|---|---|---|---|---|
| darthvader (base) | 1× | — | — | — | 0.683 / 0.799 | 0.759 / 0.948 |
| + fix3 `--sign-chaff` | 1× | +1.1 dB | none | unchanged | 0.586 / 0.546 | 0.695 / 0.639 |
| + fix2 `--codeword-balance` | 1× | ~0 (quieter) | try 17 q, CRC oracle | unchanged | 0.573 / 0.543 | 0.732 / 0.775 |
| + fix1 `--matrix-embedding` | 2/3× | −2.5 dB (quieter) | syndrome decode | unchanged | 0.567 / 0.557 | 0.767 / 0.777 |
| fix32 (3+2) | 1× | ~0 | try 17 q | unchanged | 0.555 / 0.485 | 0.664 / 0.605 |
| **sith (3+2+1)** | **2/3×** | **−0.4 / −2.4 dB** | syndrome + try 17 q | unchanged | **0.543 / 0.522** | **0.665 / 0.533** |

Recommendation encoded in the preset: **`sith` is the stealth
preset** (best or tied-best AUC in both configurations, quietest
combination null); fix32 is the capacity-retaining alternative
when 2/3 capacity does not fit the payload — same flags minus
`--matrix-embedding`. All three flags are individual CLI options
(`--sign-chaff`, `--codeword-balance`, `--matrix-embedding`,
each with a `--no-…` form), differential-scheme only, explicit
options override the preset as usual.

CLI scope bound: `deathstar.py --preset sith` is the stereo-lane
encoder measured above (and mono: agreement term inert). The
per-channel numbers come from the harness's joint two-lane
encoder (joint q and chaff choice across channels); running the
CLI separately on each channel as mono does not jointly restore
agreement and is not the measured per-channel configuration.

## Post-mortem: magnitude-floor leak in the first run

The first full run of this harness measured segment AUC only
0.63–0.71 for the combinations despite sign_mean/agreement
restored to ~0.000/−0.007. Ablation on cached features isolated
it: the |ratio| histogram group, at chance for base (0.495),
measured 0.63–0.65 for every custom-embed variant — one bin,
|ratio| ∈ [0.05, 0.1) dB, single-feature AUC 0.63–0.66. Cause:
the prototype embedder floored flipped-pair magnitude at
0.05 dB, bumping the many tiny-ratio candidate pairs
(~40% of pairs have |ratio| < 0.1 dB) into that bin. Fix:
preserve magnitude exactly (floor 0.005 dB; repair floor
0.02 dB). The rerun is the table above. Lesson recorded:
preserve-magnitude means *exactly* — a 0.05 dB floor is a
histogram spike. This also bounds the earlier darthvader
implementation positively: its exact preservation is why the
magnitude adversary measured 0.499.

## Bounds / unmeasured

- Residual per-channel segment AUC ~0.64–0.67 (xchan-driven) is
  real; sith is stealthier, not invisible. Stereo segment
  0.50–0.55, whole-track near chance both configurations.
- Fixed 18-byte payloads/keys, as in the strong arm. Payload
  length dependence, random payload/key under the fixes, unknown
  geometry, codec/ride/dither robustness of sith (expect
  darthvader-class fragility; matrix slots add candidate-drift
  surface), and ear verdict are unmeasured.
- Matrix capacity excluded 1 stereo / 2 per-channel carriers at
  this payload size; AUCs for fix1/fix321 are on the reduced set.
- Chaff greedy restores block statistics of the *clean* carrier;
  an adversary with the clean original detects everything anyway
  (that is not the threat model).

## Reproduction

```
# on bailetaraan; corpora ~/dynstego/confirm-corpus, ~/dynstego/repro-corpus
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  ~/steg-strong-venv/bin/python sign_fixes.py --jobs 6
# writes sign-fixes-results.json; feature cache
# ~/dynstego/sign-fixes-cache-v2.npz (delete to recompute).
# deathstar.py --preset sith is the shipped encoder.
```
