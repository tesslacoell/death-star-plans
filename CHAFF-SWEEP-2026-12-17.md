# Chaff-amount sweep — sith / multiband stealth (2026-12-17)

Research branch only. Question: stealth currently assumes a particular
chaff amount; does stealth degrade when chaff is tuned below/current/
above? Above-current expected pointless (message already small), so
grid focuses below/current with one slight-above bound. Harness
`chaff_sweep.py`, raw `chaff-sweep-results.json`, cache `cache-chaff/`
(not committed). All compute on bailetaraan.

## Sith dynamics — real embeds

18 carriers (17 embed; 1 capacity refusal, same every variant), fresh
18 B payload+key per track paired across variants, median duration
240 s, median capacity 298 bits = 82.2 bits/min capacity,
216-bit framed payload = 53.9 framed bits/min. Chaff amount tuned by
greedy penalty scale lambda (shipped penalty ~0.6-1.2 per flip;
objective gains dwarf it, so lambda 0.5-4 changes nothing — greedy
saturates; lambda must be >>1 to thin chaff). lambda=1 encoder
verified bit-identical to shipped `diff_encode` on catch-master.
Adversary: all_known seg30 LOTO logreg/RF/ExtraTrees/HGB (rich +
sign-aware features), album-5 unpaired from segment scores.

| lambda | chaff flips med | frac of current | seg AUC range | seg logreg [CI95] | album5u range | null dB med | decode |
|---|---|---|---|---|---|---|---|
| inf (none) | 0 | 0 | 0.516-0.550 | 0.516 [0.501,0.534] | 0.574-0.775 | -34.66 | 17/17, wrong-key 0 |
| 100 | 2 | 0.09 | 0.514-0.537 | 0.514 [0.500,0.530] | 0.568-0.703 | -34.66 | 17/17, wrong-key 0 |
| 30 | 10 | 0.46 | 0.515-0.585 | 0.515 [0.500,0.532] | 0.596-0.897 | -34.65 | 17/17, wrong-key 0 |
| 10 | 17 | 0.79 | 0.520-0.562 | 0.520 [0.502,0.544] | 0.597-0.777 | -34.45 | 17/17, wrong-key 0 |
| 1 (current) | 22 | 1.00 | 0.510-0.555 | 0.510 [0.488,0.531] | 0.525-0.732 | -34.38 | 17/17, wrong-key 0 |
| 0 (above bound) | 22 | 1.00 | 0.511-0.567 | 0.511 [0.490,0.530] | 0.512-0.776 | -33.51 | 17/17, wrong-key 0 |

Capacity identical every variant (chaff is embed-only, no capacity
cost): 298 bits median, 82.2 bits/min.

Reading:
- Segment stealth barely moves across the whole chaff range. Even
  zero chaff (balance+matrix only) is 0.516-0.550 seg — codeword
  balance + matrix embedding carry most of the segment stealth;
  sign-chaff is not load-bearing at excerpt scale.
- Album aggregation is where chaff matters, and it is noisy /
  non-monotonic at n=17: current lambda=1 album5u 0.525-0.732,
  no-chaff 0.574-0.775, lambda=30 worst (0.596-0.897, trees exploit
  partial restoration overshoot), lambda=100 (~9% of current chaff)
  0.568-0.703 — as good as current within noise, quieter null.
- Above current is literally saturated: lambda=0 median chaff flips
  identical to current (22), null 0.9 dB louder, album trees worse.
  No stealth to buy above current. Tess's prior confirmed.
- Current chaff amount is not a sharp optimum. If anything the
  operating point could drop to ~10% of current chaff flips with no
  measured segment loss and no album loss beyond noise; but album
  CIs overlap heavily, so "less chaff is free" is directional, not
  settled. Keep current unless audibility (null) argues otherwise:
  null gain from dropping chaff is only ~0.3 dB median.

## Multiband width12/FFT12 perm+balance+floor0.02 — series sim

Current multiband stealth uses zero compensating chaff. Sweep adds
greedy compensating-chaff flips capped at fraction f of payload
flips. 6-track permfix corpus, median duration 209 s, 216-bit framed
payload = 62.1 framed bits/min (slot capacity ~2.5k bits =
~665-673 bits/min is NOT stealth capacity; fill is detectable,
payload cap stands). Sim validated against real permfix embeds at
f=0 (width signaware sim 0.497 vs real 0.495; fft sim 0.547 vs real
0.533). Null/decode at f=0 are real measurements (width null median
-49.3 dB, fft -42.1 dB); chaff rows sim construction-decode 6/6,
null not waveform-measured (more flips, louder, unquantified).

| channel | f | chaff flips/track | seg signaware AUC range | seg full range | whole signaware logreg | album5u signaware/full |
|---|---|---|---|---|---|---|
| width12 | 0 (current) | 0 | 0.486-0.527 | 0.485-0.554 | 0.417 | 0.362 / 0.332 |
| width12 | 0.25 | 23-30 | 0.509-0.542 | 0.506-0.543 | 0.500 | 0.612 / 0.610 |
| width12 | 0.5 | 46-60 | 0.509-0.571 | 0.478-0.563 | 0.611 | 0.697 / 0.805 |
| width12 | 1.0 | 55-75 | 0.525-0.559 | 0.463-0.559 | 0.556 | 0.805 / 0.862 |
| fft12 | 0 (current) | 0 | 0.490-0.547 | 0.500-0.541 | 0.528 | 0.810 / 0.807 |
| fft12 | 0.25 | 26-32 | 0.489-0.535 | 0.490-0.540 | 0.583 | 0.778 / 0.755 |
| fft12 | 0.5 | 49-64 | 0.469-0.535 | 0.451-0.535 | 0.611 | 0.749 / 0.753 |
| fft12 | 1.0 | 49-88 | 0.448-0.539 | 0.453-0.536 | 0.611 | 0.749 / 0.725 |

Reading:
- Width: adding compensating chaff hurts monotonically, album
  especially (0.36 -> 0.81 signaware album5u at f=1). Keep zero.
  Confirms earlier sim warning: do not port sith compensating chaff
  to multiband.
- FFT: small chaff slightly improves seg/album (album5u 0.81 ->
  0.75) but whole-track logreg worsens (0.528 -> 0.611) and n=6
  album numbers are noisy. Not a clear win; keep zero pending
  real-embed validation if ever pursued.
- Album5u below 0.5 at width f=0 is inversion/noise at n=6, not
  super-stealth.

## Bounds

n=17 sith / n=6 multiband, LOTO, fixed hyperparams, AUCs are
adversary-scoped lower bounds. Album aggregation from segment-score
means, bootstrap unpaired; CIs overlap across chaff levels — no
sharp optimum claimed. Multiband chaff rows are series sim, not
real embeds; null/audibility for chaff rows unmeasured. No
data-rich CNN adversary. Stealth payload caps unchanged
(sith ~18-20 B/track, multiband 216-bit frame).
