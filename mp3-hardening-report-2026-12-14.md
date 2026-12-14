# MP3 hardening sweep — differential branch, 2026-12-14

All 8 corpus tracks (44.1 kHz float sandbox copies), differential weak at
ratio/candidate/guard = (1.0, 2.0, 3.0), (1.5, 2.5, 3.5), (2.0, 3.0, 4.0) dB
plus strong at default parameters. Payload "Death Star plans!!", key
rebellion-key. ffmpeg MP3 round-trip at 320k and 192k (strong: 320k only).
Decode tries sample offset 0 first (ffmpeg trims encoder delay; every pass
below was at offset 0), then offsets 50..2000 step 50 on failure.
Pass = payload bit-exact, CRC valid. Null = RMS of (encoded − clean), dBFS.

| Track | Weak 1.0 null | 320k | 192k | Weak 1.5 null | 320k | 192k | Weak 2.0 null | 320k | 192k | Strong null | 320k |
|---|---|---|---|---|---|---|---|---|---|---|---|
| whitelines-premaster | −48.7 | PASS | PASS | −45.8 | PASS | PASS | −43.6 | PASS | PASS | −48.1 | PASS |
| whitelines-master | −33.6 | PASS | PASS | −30.5 | PASS | PASS | −28.1 | PASS | PASS | −34.0 | PASS |
| digitalghost-master | −34.6 | PASS | PASS | −31.4 | PASS | PASS | −28.7 | PASS | FAIL | −34.4 | FAIL |
| golden-master | −35.6 | PASS | FAIL | −32.0 | PASS | PASS | −29.5 | PASS | PASS | −34.7 | FAIL |
| innocente-master | −33.9 | PASS | FAIL | −30.5 | PASS | FAIL | −28.0 | PASS | FAIL | −32.8 | FAIL |
| more-master | −35.6 | PASS | FAIL | −32.2 | PASS | FAIL | −29.8 | PASS | PASS | −35.6 | PASS |
| nightclub-premaster | −40.1 | PASS | FAIL | −36.9 | PASS | FAIL | −34.3 | FAIL | FAIL | −39.7 | FAIL |
| sabrina-premaster | −42.8 | PASS | FAIL | −39.7 | PASS | FAIL | −37.3 | PASS | PASS | −42.1 | FAIL |

## Findings

- **MP3 320k is reliably survivable in weak mode at ratio 1.0 and 1.5 dB:
  8/8 tracks at both.** No hardening needed for 320k; default parameters
  already pass everywhere. Ratio 2.0 drops to 7/8 (nightclub-premaster
  fails) — wider candidate band admits more fragile pairs, so bigger
  margins are not monotonically safer.
- **192k is not reliable at any ratio tested:** 3/8 at 1.0, 4/8 at 1.5,
  5/8 at 2.0. Failures are carrier-dependent and non-monotonic in ratio
  (digitalghost passes 192k at 1.0/1.5, fails at 2.0).
- **Strong mode fails 320k on 5/8 tracks** (passes whitelines premaster/
  master and more-master only): distribution-matched small ratios are
  exactly what the codec erases. Codec survival and steganalysis
  resistance trade directly against each other.
- Null cost of hardening: ratio 1.0→2.0 costs ~5–6 dB of null per track
  (e.g. golden −35.6→−29.5, sabrina −42.8→−37.3).
- Every pass decoded at sample offset 0; no offset search was needed.

## Listenability files (Mac, native rates, originals in place)

`~/Documents/dynstego-listenability/` now holds, per track: clean,
threshold weak/strong, differential strong (`<track>-differential.wav`),
differential weak (`<track>-differential-weak.wav`), and differential
hardened (`<track>-differential-hardened.wav`, weak ratio 2.0/cand 3.0/
guard 4.0). 48 files total. All 16 new files verified decode on the Mac.
Native-rate nulls, weak/hardened: whitelines-premaster −48.7/−43.5,
nightclub −40.6/−34.0, sabrina −42.8/−37.4, whitelines-master
−33.6/−28.1, golden −35.6/−29.5, more −35.6/−29.8, innocente
−33.9/−28.0, digitalghost −34.6/−28.7.
