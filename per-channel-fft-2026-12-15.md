# Per-channel FFT/dynamics embedding — 2026-12-15

Question (Tess): mono-native embedding works when the fold happens before
embedding. Can L and R instead each be treated as an independent mono
carrier — separate payload and key per channel — and what does that do
to capacity, null, stereo image, and detectability?

Short answer: **yes. FFT 12-band per channel decodes both independent
payloads on 6/6 carriers at 1.90× the stereo-FFT capacity, at the same
null, with stereo-image perturbation no larger than the stereo FFT
encode itself. Per-channel dynamics does the same at 1.96–1.98×.**

## Method

Carriers: the six confirmation masters (Catch, Hearts, Midnight Ride,
Psyop, What It Sounds Like, Betty X Velvet Mind), 44.1 kHz stereo.
All compute on bailetaraan; harness `per_channel_fft.py`, raw data
`per-channel-fft-results.json`.

- FFT: 12 bands, order-12 crossover, 250 Hz floor untouched below,
  jabba-equivalent forcing (`fftband_probe.py`), embedded separately
  into L and R as one-channel signals, recombined, each channel decoded
  back out of the stereo file. Independent 18-byte payloads
  (`Left Death Star!!!` / `Right Death Star!!`) and keys
  (`rebellion-key-left` / `rebellion-key-right`). Fresh paired
  stereo-FFT encode (equal L/R band gains, payload
  `Death Star plans!!`, key `rebellion-key`) as control.
- Dynamics: stormtrooper and darthvader differential presets embedded
  per channel with the same independent payloads/keys; stereo capacity
  and null comparison from `mono-native-results.json` (same carriers).
- Controls: wrong key and cross-channel key (decode L with R's
  key/payload and vice versa) must fail.
- Stereo image: 100 ms windows, width statistic
  W = 10log10(E_side/E_mid) over windows whose mid energy is within
  40 dB of the median window; median/p90 |ΔW|, overall L/R correlation
  change, per-window |Δcorr|, overall side/mid energy ratio change.
- AUC spot: leave-one-track-out logistic, 30 s segments, adversary
  knows scheme/geometry; per-channel features concatenated L+R
  (FFT pooled/full band features; dynamics |pair-ratio| histogram).

## FFT 12-band per channel vs stereo

| track | cap L | cap R | cap total | cap stereo | ratio | decode L/R | decode stereo | null pair | null stereo |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| Catch | 4,704 | 4,730 | 9,434 | 4,961 | 1.902 | exact/exact | FAIL (30 bit err) | −26.70 | −26.58 |
| Hearts | 3,589 | 3,613 | 7,202 | 3,789 | 1.901 | exact/exact | exact | −30.22 | −30.06 |
| Midnight Ride | 3,873 | 3,870 | 7,743 | 4,093 | 1.892 | exact/exact | exact | −27.83 | −27.71 |
| Psyop | 2,795 | 2,662 | 5,457 | 2,848 | 1.916 | exact/exact | exact | −28.91 | −28.88 |
| What It Sounds Like | 3,059 | 2,974 | 6,033 | 3,158 | 1.910 | exact/exact | exact | −26.49 | −26.57 |
| Velvet Mind | 2,907 | 2,729 | 5,636 | 2,960 | 1.904 | exact/exact | exact | −24.64 | −24.59 |
| **median** | | | **6,618** | **3,474** | **1.903** | **6/6 both** | **5/6** | **−27.26** | **−27.15** |

Nulls are relative dB. Wrong-key and cross-channel-key decodes failed
on all 12 channel payloads. Gross capacity is ~680–1,180 bytes/track
(median ~827) before framing/ECC overhead.

Why 1.90× and not 2×: each single channel carries ~95% of the stereo
encode's capacity — the stereo statistic sums L+R band energies, which
yields a slightly higher candidate fraction than either channel alone.

Bounds, recorded: formal repair convergence is rare (both channels
converged only on Hearts, 1/6; decode was still bit-exact everywhere,
candidate drift up to 15 on Midnight Ride L). Per-channel peaks reach
+1.26 dBFS (Catch) — float delivery, as with near-ceiling masters
generally. Max side gains 4.3–14.3 dB per channel.

## Stereo-image impact (FFT)

Per-channel embedding does not perturb the image more than the
equal-gain stereo encode does:

| metric (median over 6, range) | per-channel FFT | stereo FFT |
|---|---|---|
| median \|ΔW\| per track | 0.085 dB (0.073–0.110) | 0.092 dB (0.071–0.109) |
| p90 \|ΔW\| per track | 0.241 dB (0.234–0.382) | 0.291 dB (0.254–0.328) |
| median \|Δcorr\| per window | 0.0034 (0.0019–0.0049) | 0.0038 (0.0018–0.0060) |
| overall correlation change | −0.0007…−0.0021 | −0.0006…−0.0016 |
| overall side/mid change | +0.014…+0.049 dB | +0.014…+0.032 dB |

Median W shifts +0.010…+0.041 dB (very slightly wider). Outlier
windows exist: max |ΔW| reaches 24.6 dB (Catch) and 23.0 dB
(Midnight Ride) in windows where side energy is near zero and the
ratio is numerically volatile; median/p90 are the robust summary.
Ear verdict unmeasured — no listenability files rendered this round.

## Dynamics per channel

| preset | decode both | cap total (median, range) | ratio vs stereo | null median (stereo) | AUC |
|---|---|---|---|---|---|
| stormtrooper | 6/6 | 1,081 (757–1,302) | 1.976 | −20.88 (−20.96) | 1.000 |
| darthvader | 6/6 | 1,039 (695–1,258) | 1.961 | −34.34 (−33.65) | **0.499** |

Wrong-key and cross-channel-key failed everywhere. Stealth survives
per-channel doubling: darthvader AUC 0.499 concatenated L+R, vs 0.494
stereo / 0.503 mono-native.

Image: stormtrooper per-channel median |ΔW| 0.030 dB, p90 0.575 dB,
overall correlation −0.0053…−0.0072, side/mid +0.076…+0.280 dB.
Darthvader median |ΔW| 0.000 dB (most windows untouched), p90
0.0019 dB median across tracks (Velvet Mind 0.314 dB), correlation
−0.0002…−0.0009. Per-window correlation is invariant under the
positive per-channel window gains dynamics applies; the overall
correlation change is window-reweighting only.

## Detectability

Forced FFT is trivially detectable in both configurations: AUC pooled
and full **1.000** per-channel (6/6 tracks) and stereo (5/6 decode-ok
tracks), same center-hole/spike mechanism as before. No stealth FFT
variant was tested per channel this round. Dynamics: stormtrooper
1.000, darthvader 0.499 (above).

## Unmeasured / open

- Ear verdict (no listenability render yet).
- Codec survival: joint-stereo MP3 couples L/R (M/S coding), so
  per-channel payloads face a different adversary than stereo FFT;
  untested.
- Mono fold-down after per-channel embedding (expected to destroy
  both payloads by candidate drift/mixing; untested), gain rides,
  stealth-FFT per channel, interaction with width channel in the
  same file.
- Album arithmetic if this holds generally: FFT per-channel alone is
  ~0.7–1.2 KB/track gross; combined-channel totals need interaction
  measurements before claiming.

## Reproduction

```
# on bailetaraan, carriers in ~/dynstego/confirm-corpus
~/dynstego-venv/bin/python per_channel_fft.py --workers 10
# writes per-channel-fft-results.json; per-job cache ~/dynstego/per-channel-cache
```
