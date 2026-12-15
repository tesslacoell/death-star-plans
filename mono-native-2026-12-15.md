# Mono-native embedding — 2026-12-15

Question (Tess): dynamics/FFT do not survive stereo -> embed -> mono
fold-down (confirmation-2026-12-15 PM-1, candidate-set drift). Can they
be applied to a mono file — pre-collapse first, then embed?

**Answer: yes.** Fold first, embed on the mono signal, decode mono:
dynamics decode 6/6 in every preset; FFT 12-band 6/6, FFT 16-band 5/6
(the same carrier-dependent FFT16 bound as stereo). Mono is only a
universal adversary when the fold happens *after* embedding.

## Method

Carriers: the six confirmation masters (Catch, Hearts, Midnight Ride,
Psyop, What It Sounds Like, Betty X Velvet Mind; 44.1 kHz stereo) in
bailetaraan `~/dynstego/confirm-corpus/`. Mono carriers written as
actual one-channel float32 WAVs in `~/dynstego/mono-native-corpus/`,
folded (L+R)/2 before any embedding. Every config also run on the
stereo original as a paired comparison. Payload "Death Star plans!!"
(216 framed bits), key `rebellion-key`, compute bailetaraan only.
Harness `mono_native.py`, raw data `mono-native-results.json`,
per-job cache `~/dynstego/mono-native-cache/`.

Configs: dynamics stormtrooper / moff / grandmoff / darthvader;
FFT amplitude bands 12/16, order 12, 250 Hz floor untouched below
(forced jabba-equivalent magnitudes, as in the FFT probe).
`fftband_probe.py` now embeds/decodes true one-channel files natively
(previously stereo-only); `deathstar.py` already handled mono files.
Controls: wrong key everywhere; stereo jobs embed-then-fold decode
(known-failure control); mono jobs dual-mono (channel duplicated)
decode. AUC spot checks are leave-one-track-out logistic, clean vs
embedded within each domain, adversary knows scheme/geometry:
dynamics |pair-ratio| histogram (stormtrooper, darthvader), FFT
pooled/full band features (12/16).

## Results

Nulls are relative to the respective clean carrier (mono null vs mono
clean, stereo null vs stereo clean).

| config | domain | decode | capacity bits (median) | null dB (median) | wrong key | fold-after / dual-mono |
|---|---|---:|---:|---:|---:|---:|
| stormtrooper | mono | 6/6 | 370–632 (516) | −21.3…−19.6 (−20.6) | 0/6 | dual 6/6 |
| stormtrooper | stereo | 6/6 | 382–664 (549) | −21.3…−19.9 (−21.0) | 0/6 | fold-after 0/6 |
| moff | mono | 6/6 | 318–648 (544) | −19.7…−12.7 (−18.6) | 0/6 | dual 6/6 |
| moff | stereo | 6/6 | 343–684 (559) | −19.3…−12.8 (−18.6) | 0/6 | fold-after 0/6 |
| grandmoff | mono | 6/6 | 338–601 (492) | −24.9…−22.1 (−23.7) | 0/6 | dual 6/6 |
| grandmoff | stereo | 6/6 | 356–646 (531) | −24.3…−22.2 (−23.6) | 0/6 | fold-after 0/6 |
| darthvader | mono | 6/6 | 338–601 (492) | −36.2…−27.6 (−31.8) | 0/6 | dual 6/6 |
| darthvader | stereo | 6/6 | 356–646 (531) | −40.6…−28.4 (−33.7) | 0/6 | fold-after 0/6 |
| FFT 12-band o12 | mono | 6/6 | 2,447–4,291 (2,806) | −32.5…−24.6 (−28.3) | 0/6 | dual 6/6 |
| FFT 12-band o12 | stereo | 5/6 | 2,848–4,961 (3,474) | −30.1…−24.6 (−27.1) | 0/6 | fold-after 0/6 |
| FFT 16-band o12 | mono | 5/6 | 3,150–5,553 (3,674) | −32.1…−24.2 (−25.9) | 0/6 | dual 5/6 |
| FFT 16-band o12 | stereo | 5/6 | 3,641–6,457 (4,516) | −29.5…−24.5 (−26.1) | 0/6 | fold-after 0/6 |

Paired mono/stereo capacity ratio (median, range): stormtrooper
0.948 (0.936–0.969), moff 0.962 (0.927–0.983), grandmoff/darthvader
0.933 (0.894–0.949), FFT12 0.857 (0.751–0.935), FFT16 0.850
(0.758–0.931). Pre-collapse costs ~4–7% of dynamics capacity and
~14–15% of FFT capacity on these masters — the fold removes some
candidate windows/bands (phase cancellation), it does not break the
channel. Mono nulls track stereo nulls closely except darthvader,
whose mono nulls run louder (median +2.8 dB vs stereo; touch-only-flips
has fewer naturally-matching pairs to prefer after the fold).

Failures, recorded: FFT16 mono fails Psyop (1 bit error, drift 6,
max gain 18.6 dB, not converged); FFT12 stereo fails Catch and FFT16
stereo fails What It Sounds Like, as in confirmation. FFT repair
convergence is rare in both domains (mono FFT12 converged 1/6, FFT16
0/6; stereo 3/6 and 0/6) — decode succeeds without formal convergence
in most cells, same as published. Moff median-derived threshold
(no supplied thresh) decoded 6/6 in both domains on this corpus.

## AUC spot checks

| config | mono AUC | stereo AUC |
|---|---:|---:|
| dynamics stormtrooper (histogram) | 1.000 | 1.000 |
| dynamics darthvader (histogram) | 0.503 | 0.494 |
| FFT 12-band pooled / full | 1.000 / 1.000 | 1.000 / 1.000 |
| FFT 16-band pooled / full | 1.000 / 1.000 | 1.000 / 1.000 |

Detection profile is unchanged by pre-collapse: forced modes trivially
detectable with known geometry, darthvader stealth near chance in mono
(0.503) as in stereo. FFT stealth (guard-none) mono AUC unmeasured.

## File-level verification

- `deathstar.py embed` on one-channel `catch-master.wav`
  (stormtrooper): capacity 632, embedded WAV is one channel
  (13,094,118 samples), `extract` returns the exact payload.
- `fftband_probe.py --render` on one-channel `velvetmind.wav`
  (12-band o12): capacity 2,767, rendered WAV is one channel
  (7,595,576 samples), render decode verified exact, drift 10,
  not converged.
Artifacts in bailetaraan `~/dynstego/mono-native-verify/`.

## Bound revision

Confirmation PM-1 stands for embed-then-fold: no channel survives a
mono fold-down applied after embedding (reproduced here as the
fold-after control, 0/6 in every dynamics/FFT config). The revised
bound: **pre-collapsed mono is a first-class carrier** for dynamics
(all presets 6/6) and FFT bands (12-band 6/6, 16-band 5/6
carrier-dependent), at ~85–96% of stereo capacity and unchanged
detection profile. Width (rancor) remains stereo-only by construction
(side channel is zero in mono). Unmeasured: mono MP3/codec survival,
mono gain rides, FFT stealth mono AUC, ear verdict on mono embeds.
