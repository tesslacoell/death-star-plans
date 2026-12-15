# Full confirmation on new carriers — 2026-12-15

Tess direction: pull new WAVs, confirm ALL findings beginning to end.
Any finding that does not reproduce gets a post-mortem (claim, original
evidence, fresh result, mechanism hypothesis, bound revision).

## Carriers (never embedded before)

Copies in bailetaraan `~/dynstego/confirm-corpus/`, originals on
exposurekills untouched. All 44.1 kHz stereo masters, payload
"Death Star plans!!", key `rebellion-key`, compute bailetaraan only.
Harness: `confirmation.py`, per-job cache, raw data
`confirmation-results.json`.

| slug | carrier | dur | peak dBFS |
|---|---|---:|---:|
| catch-master | Exposure Kills & Jordana – Catch (Master) | 296.9 s | −0.06 |
| hearts-master | ExposureKills_Hearts-16b441kMASTER | 278.2 s | −1.00 |
| midnightride-master | Orville Peck ft. Kylie Minogue & Diplo – Midnight Ride (Exposure Kills Remix) Master | 248.4 s | −0.94 |
| psyop-master | UwU Underground – Can't Stop the Psyop (Exposure Kills Remix) Master | 236.2 s | −0.98 |
| whatitsounds-master | Huntrix – What It Sounds Like (Exposure Kills Remix) Master | 222.7 s | −0.99 |
| velvetmind | Betty X – THE VELVET MIND | 172.2 s | −1.05 |

## Claim-by-claim verdicts

| # | Published claim | Fresh result (6 new carriers) | Verdict |
|---|---|---|---|
| 1 | stormtrooper clean decode, capacity ~300–800 | 6/6, cap 382–664, null −19.9…−21.3 rel | CONFIRMED |
| 2 | stormtrooper survives MP3 320k (8/8 + 6/6, repro 12/12) | 6/6 | CONFIRMED |
| 3 | moff clean + gain-search decoder ±3 dB class | clean 6/6, +2.5 dB 6/6, −2.9 dB 6/6, cap 343–684 | CONFIRMED |
| 4 | moff/threshold dies to MP3 320k | 0/6 | CONFIRMED (negative) |
| 5 | grandmoff clean, ride ±2 dB/60 s (repro 11/12) | clean 6/6, ride2 6/6, cap 356–646 | CONFIRMED |
| 6 | grandmoff ride ±6 dB/30 s bounded (repro 4/12) | 3/6 | CONFIRMED bound |
| 7 | darthvader clean, stealth AUC ~0.54 | clean 6/6, histogram-LOTO AUC 0.494, null −28.4…−40.6 rel | CONFIRMED |
| 8 | dynamics detectable when forced (stormtrooper AUC 1.000) | histogram-LOTO AUC 1.000 | CONFIRMED |
| 9 | width single-band cap 259–480, clean decode | jabba/bobafett/lukeskywalker 6/6 each, cap 306–454 | CONFIRMED |
| 10 | bobafett single survives MP3 320k joint (4/4) | 6/6 | CONFIRMED |
| 11 | jabba MP3-fragile (0/4) | 1/6 (whatitsounds passed) | CONFIRMED, carrier-dependent edge |
| 12 | mono fold-down kills width cleanly | 0/6 all width configs, clean CRC failure, no garbage | CONFIRMED |
| 13 | width 12-band order12 reliable ceiling, cap ~2,288–2,987, null −31…−38 | bobafett12 6/6, lukeskywalker12 6/6, jabba12 5/6; cap 2,291–3,910; null jabba/bobafett −31.7…−38.0, luke −41.8…−52.3 | MOSTLY — see PM-3 |
| 14 | bobafett12 MP3 carrier-dependent (repro 10/12) | 6/6 | CONFIRMED, stronger here |
| 15 | stealth width 12-band AUC 0.514 pooled / 0.537 full | 0.521 pooled / 0.516 full, 6/6 decode-verified | CONFIRMED |
| 16 | forced width 12-band AUC 1.000 known geometry | 1.000 pooled/full (5 decode-ok tracks) | CONFIRMED |
| 17 | key-derived geometry round-trip, wrong key fails (luke 6/6 keys, bobafett 3/4) | lukeskywalker-geomkey 6/6, bobafett-geomkey 6/6, wrong key 0/12 | CONFIRMED |
| 18 | FFT 12-band order12 converged/clean (Sabrina 2,709 cap, null −29.4) | clean 5/6, converged 3/6, cap 2,848–4,961, null −24.6…−30.1 | PARTIAL — PM-2 |
| 19 | FFT 16-band clean carrier-dependent (5/6 corpus, repro 12/12) | clean 5/6, cap 3,641–6,457, null −24.5…−29.5 | CONFIRMED bound |
| 20 | FFT MP3 mostly fails | fft16 MP3 0/6 | CONFIRMED (negative) |
| 21 | FFT/dynamics survive mono (equal L/R gains; dynamics max-channel) | FFT12 mono 0/6, dynamics mono 0/6 all presets | **NOT REPRODUCED — PM-1** |
| 22 | wrong key fails cleanly everywhere | dynamics 0/18, geometry 0/12 decode | CONFIRMED |

Capacities scale with duration/window count as expected; longer
carriers (catch 297 s) exceed published per-track ranges upward
(width12 3,910, FFT16 6,457) — ranges were corpus-bound, not limits.

## Post-mortems (findings that did not reproduce)

### PM-1: Mono survival of dynamics and FFT channels — FAILS

- **Claim:** portfolio framing "each channel survives a different
  adversary (mono, codec, rides, classifier)"; FFT equal L/R band
  gains "width preserved, survives mono"; dynamics assumed mono-safe.
- **Original evidence:** design argument only. No mono test of
  dynamics/FFT was in the measured matrix — width mono-kill was
  measured, the converse was asserted. This confirmation is the
  first direct test.
- **Fresh result:** dynamics mono 0/6 (stormtrooper, grandmoff,
  darthvader), FFT12 mono 0/6. Clean CRC failure in all cases.
- **Mechanism hypothesis:** candidate-set drift, same root cause as
  every other fragility. Mono fold-down (L+R)/2 changes window peaks
  (dynamics statistic is max-across-channels; mono peak ≤ max, with
  phase cancellation) and per-band energies (FFT bands where L/R are
  partially out of phase lose energy), so candidate lists derived at
  decode differ from encode and keyed selection desyncs. The bits
  themselves may largely survive; the selection does not.
- **Bound revision:** NO channel currently survives mono fold-down.
  Width dies by construction (side = 0); dynamics/FFT die by
  candidate drift. Mono is a universal adversary in the current
  design. Fix candidates: candidate derivation from mono-invariant
  statistic (e.g. embed against mid channel only, candidates from
  mid), or decoder candidate-search analogous to gain-search.
  Untested; do not claim mono survival until measured.

### PM-2: FFT 12-band convergence/clean decode — carrier-dependent

- **Claim:** FFT frontier "12 converged / 16 clean" from
  Golden/Sabrina; repro FFT16 clean 12/12 on other-artists set.
- **Fresh result:** FFT12 clean 5/6 (catch-master FAIL, 30 bit
  errors, not converged, max gain 17.0 dB, drift 2); converged only
  3/6. FFT16 clean 5/6 (whatitsounds FAIL, 35 bit errors, max gain
  18.7 dB). Nulls louder than published (−24.5…−30.1 vs −26…−29).
- **Mechanism hypothesis:** same repair-loop coupling as width, but
  FFT amplitude repair has less margin: loud, dense masters
  (catch peak −0.06 dBFS, longest carrier) drive max gains to
  17–19 dB where the loop plateaus without reaching tolerance
  (30-iteration cap in fftband_probe). Carrier loudness/density,
  not band count alone, sets the frontier.
- **Bound revision:** FFT 12/16 clean decode is ~5/6 per carrier
  class on loud masters, not reliable-ceiling. Width 12-band
  (bobafett/lukeskywalker 6/6) remains the reliable multiband
  ceiling. FFT capacity figures stand where decode succeeds.

### PM-3: jabba12 repair convergence — one carrier fails

- **Claim:** 12-band order12 clean/converged (Golden/Sabrina,
  6-track corpus 6/6).
- **Fresh result:** jabba12 velvetmind: verify-and-repair did not
  converge, self-decode failed (encoder refused, no bad file
  emitted). bobafett12 and lukeskywalker12 on same carrier: PASS.
- **Mechanism hypothesis:** jabba forcing (uniform chaff, guard off,
  every selected pair forced) is the hardest repair load; velvetmind
  is shortest (172 s) with narrowest width candidates. Guard/tuned
  (bobafett) and payload-only (lukeskywalker) reduce repair load
  enough to converge.
- **Bound revision:** 12-band reliability is preset-dependent:
  bobafett/lukeskywalker 6/6, jabba 5/6. Encoder failing loudly
  rather than emitting undecodable audio is correct behavior and
  itself confirmed.

### Minor notes (not post-mortems)

- jabba1 MP3 passed 1/6 (whatitsounds) vs 0/4 originally: MP3
  fragility is probabilistic, not absolute. Bound unchanged.
- grandmoff ride6 3/6 sits between original spot-pass and repro
  4/12; ±2 dB/60 s is the claim, ±6/30 is luck-of-carrier.
- Dynamics nulls on loud masters are louder relative (−20ish
  stormtrooper) than premaster figures; audibility on masters
  remains trained-ear territory, ear verdict pending Tess.

## Test suite (new, Tess direction 2026-12-15)

`deathstar.py selftest FILE.wav [FILE.wav ...] [--quick] [--jobs N]
[--key K] [--message M]` runs all 12 preset/channel configs
(stormtrooper, moff, grandmoff, darthvader, jabba/bobafett/
lukeskywalker single + 12-band, lukeskywalker/bobafett key-geometry)
against each carrier with transforms (MP3 320k via ffmpeg if present,
mono, wrong key, static gain, gain rides), prints per-file matrix +
aggregate pass counts with capacities/nulls. Published negative
results marked `FAIL*` (bound confirmed). `--quick` skips slow
12-band/geometry configs. FFT channel remains in fftband_probe.py.
Verified on velvetmind (quick, jobs 7): matrix matches confirmation
values exactly. Full-matrix selftest on the 6 confirmation carriers
would reproduce this report's dynamics/width rows.
