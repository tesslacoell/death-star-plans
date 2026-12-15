# Darthvader per-channel AUC verification — 2026-12-15

Question (Tess): per-channel darthvader measured AUC 0.499 on the six
confirmation masters (`per-channel-fft-2026-12-15.md`). Run another
test to verify it.

Short answer: **the 0.499 verifies against the adversary it was
measured with, on independent carriers — and a stronger adversary
finds a real, mechanistically understood leak the original feature
set could not see. Both halves are the result.**

- Replication (original 6, fresh embeds, no cache): pooled AUC
  **0.4993**, exactly the published 0.499259… — deterministic
  encoder/classifier, nothing drifted.
- Independent carriers (12 repro-corpus tracks, never in the 0.499
  measurement, never embedded per-channel): pooled AUC **0.5098**,
  decode exact both channels 12/12.
- Combined 18 tracks: pooled AUC **0.5018**.
- Stronger adversary (sign/base-aware features, below): AUC
  **0.69** independent / 0.63 replication / 0.69 combined with the
  original fixed payload; **0.585** with per-track random
  payloads/keys. Ablation isolates the leak to one statistic:
  **pair-sign balance**. Everything else is at chance.

## Method

All compute on bailetaraan; harness `auc_verify.py`, raw data
`auc-verify-results.json`. Fresh embeds every run (no cache reuse).

Arms:

- **Replication**: the 6 confirmation masters, same payloads
  (`Left Death Star!!!` / `Right Death Star!!`), keys
  (`rebellion-key-left` / `-right`), and features as
  `per_channel_fft.py`.
- **Independent**: the 12 repro-corpus tracks (6 other-artists +
  6 unused siblings). They were used in the earlier reproducibility
  run for stereo presets, but not in the per-channel AUC measurement
  and never embedded per-channel.
- **Random**: independent set again with per-track random 18-byte
  payloads and keys (seeded by slug), separating an inherent leak
  from a fixed-payload artifact.
- **Positive control**: stormtrooper per-channel on the independent
  set. If the classifier cannot find stormtrooper, a near-chance
  darthvader number means nothing.

Embedding: darthvader differential preset separately into L and R,
each channel decoded back out of the recombined stereo signal;
wrong-key and cross-channel-key controls must fail.

Classifier: leave-one-track-out logistic (L2 = 1.0, same
`train_logreg` as before), 30 s segments, adversary knows the
scheme. Feature sets, concatenated L+R:

- **pooled** — the exact original: |pair-ratio| histogram (10 bins)
  per channel, 20 dims.
- **mbpooled / full** — `multiband_classifier.segment_features`
  applied to the dynamics series per channel (base = window-peak dB,
  delta = pair ratio): finer |ratio| histogram, sign balance and
  sign autocorrelation (lags 1/2/4), |ratio| stats, spike fractions
  at 1.0/3.0 dB, guard-zone and candidate fractions, base-peak
  stats; **full** adds per-series center/spike/candidate fractions.
  74 / 84 dims. This is the feature family the multiband stealth
  AUCs were measured with; dynamics stealth had only been measured
  against it once, stereo, single payload (0.541, 2026-12-14).

Uncertainty: 95% CI by cluster bootstrap over tracks (resample
held-out tracks' LOTO scores, 4000 reps); segments within a track
are correlated, so track is the resampling unit.

## Results

| arm | decode both | pooled AUC [95% CI] | mbpooled | full AUC [95% CI] |
|---|---|---:|---:|---:|
| replication 6 | 6/6 | **0.4993** [0.491, 0.518] | 0.6351 | 0.6299 [0.610, 0.649] |
| independent 12 | 12/12 | **0.5098** [0.497, 0.527] | 0.6914 | 0.6875 [0.659, 0.720] |
| independent, other-artists 6 | 6/6 | 0.4921 [0.483, 0.504] | 0.6120 | 0.6091 [0.566, 0.676] |
| independent, unused 6 | 6/6 | 0.5122 [0.503, 0.533] | 0.6440 | 0.6477 [0.616, 0.698] |
| independent 12, random payload/key | 12/12 | 0.5026 [0.494, 0.513] | 0.5844 | 0.5845 [0.554, 0.615] |
| combined 18 | 18/18 | **0.5018** [0.498, 0.508] | 0.6899 | 0.6895 [0.665, 0.720] |
| stormtrooper control, independent | 10/12 | 1.000 | 1.000 | 1.000 |

Wrong-key and cross-channel-key failed on every darthvader payload
in every arm. Capacity (total, both channels): replication median
1,039 bits (695–1,258), null median −34.34 dB rel — matching the
original report; independent median 809 (619–1,142), null median
−31.05. Segments: 45 replication, 84 independent.

Stormtrooper control: AUC 1.000 on the 10/12 tracks that embedded;
Heatsync – Far Beyond and MATT HART – DECIMATE refused loudly
(verify-and-repair non-convergence in one channel) and were dropped
from the control AUC, recorded here rather than silently. The
classifier can plainly find a forced-magnitude embedding on these
carriers; darthvader's near-chance pooled score is not classifier
blindness in general.

### Independent set, per track (darthvader, fixed payload)

| track | capacity total | null dB rel | segments | pooled AUC | full AUC |
|---|---:|---:|---:|---:|---:|
| caustic-buggy | 819 | −30.82 | 7 | 0.480 | 0.806 |
| heatsync-continuum | 1142 | −38.81 | 8 | 0.562 | 0.680 |
| male-tears-talk-to-me | 701 | −31.28 | 8 | 0.500 | 0.781 |
| neon-funeral-avolition | 619 | −40.73 | 4 | 0.469 | 0.906 |
| hyperestis-o-diva | 639 | −30.61 | 7 | 0.510 | 0.694 |
| matt-hart-decimate | 1041 | −30.77 | 8 | 0.492 | 0.641 |
| caustic-hold-that-tiger | 747 | −29.02 | 7 | 0.531 | 0.724 |
| heatsync-far-beyond | 868 | −33.95 | 6 | 0.472 | 0.583 |
| male-tears-leave-it-alone | 723 | −31.58 | 8 | 0.602 | 0.688 |
| neon-funeral-high-tech-low-life | 799 | −36.17 | 5 | 0.500 | 0.680 |
| hyperestis-safe-house | 928 | −30.48 | 8 | 0.508 | 0.656 |
| matt-hart-i-am-overlord | 828 | −28.45 | 8 | 0.508 | 0.656 |

## Where the stronger adversary's signal lives: ablation

Feature-group ablation on mbpooled (per-channel groups, L+R
concatenated), LOTO AUC:

| feature group | replication 6 | independent 12 | independent random | combined 18 |
|---|---:|---:|---:|---:|
| hist (\|ratio\|) | 0.496 | 0.507 | 0.500 | 0.499 |
| sign (mean + autocorr) | 0.681 | 0.711 | 0.577 | 0.705 |
| sign_mean only | 0.685 | 0.719 | 0.608 | 0.711 |
| sign autocorr only | 0.553 | 0.520 | 0.526 | 0.517 |
| \|ratio\| stats | 0.501 | 0.503 | 0.498 | 0.501 |
| spikes/guard/candidate | 0.508 | 0.506 | 0.506 | 0.498 |
| base-peak stats | 0.519 | 0.504 | 0.501 | 0.509 |
| all but sign | 0.504 | 0.504 | 0.498 | 0.500 |
| all but base | 0.678 | 0.680 | 0.578 | 0.684 |

One statistic carries everything: **sign_mean**, the mean pair sign
per 30 s segment. Remove sign features and the stronger adversary
is back at chance (0.498–0.504); sign_mean alone beats the full
84-dim model.

Mechanism, measured directly (segment sign_mean, mean over
segments × channels):

| set | clean | embedded |
|---|---:|---:|
| replication 6 | +0.040 | −0.015 |
| independent 12 | +0.079 | +0.008 |
| independent 12, random payload/key | +0.079 | +0.044 |

Clean music has a positive pair-sign bias: the first 100 ms window
of a pair is louder than the second more often than chance
(+0.04…+0.08 segment mean). Darthvader preserves |ratio| magnitudes
— that is why the histogram adversary is blind — but payload-only
touch-flips set the sign of ~216 selected pairs per channel to the
framed payload bits. The fixed framed payloads are only ~38% ones
(82/216 and 81/216), so embedding drags sign_mean down by
~0.055–0.071, consistently across tracks; a LOTO classifier learns
"sign_mean lower than this carrier's peers ⇒ embedded." Random
payloads (framed bits nearer balanced) drag it down less
(~0.035) and the AUC falls to 0.585, but does not vanish: any
payload whose bit balance differs from the carrier's natural sign
bias leaks through sign_mean, and per-channel embedding doubles
the number of forced signs versus stereo darthvader (whose
sign-aware AUC was 0.541 with a single 216-bit payload).

## Bound revision

- **Verified**: against the |pair-ratio| histogram adversary,
  darthvader per-channel is at chance on independent carriers
  (0.510, 12 tracks; 0.502 combined 18), decode exact 18/18,
  capacity and nulls as published. The 0.499 was not a fluke of
  the six confirmation masters.
- **Revised**: "statistically invisible" needs the adversary named.
  Against a sign-balance-aware adversary, per-channel darthvader
  measures AUC ~0.69 with a fixed low-ones payload, ~0.585 with
  random payloads/keys. The leak is sign_mean only; magnitude,
  spike, candidate, base-peak, and sign-autocorrelation features
  remain at chance.
- Fix directions, untested: bias pair selection toward pairs whose
  natural sign already matches the desired bit (fewer flips, sign
  mean preserved by construction); choose a key-derived bit
  inversion / codeword balance matched to the carrier's natural
  sign bias; or restore sign_mean with compensating chaff flips
  outside the payload pairs. Each trades capacity or null; none is
  measured yet.
- Scope: this bound is for dynamics darthvader per-channel.
  Width/FFT stealth AUCs were already measured with the sign-aware
  feature family (0.514–0.568); whether stereo/mono darthvader
  sign-aware AUCs (single payload) sit near the 0.541 measured
  2026-12-14 on these carriers is unmeasured in this run.

## Reproduction

```
# on bailetaraan; corpora ~/dynstego/confirm-corpus, ~/dynstego/repro-corpus
~/dynstego-venv/bin/python auc_verify.py
# writes auc-verify-results.json; fresh embeds, ~3 min wall
```
