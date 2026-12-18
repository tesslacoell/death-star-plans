# Stealth scoring system — 2026-12-17

## Purpose

Stealth is not an average AUC. A configuration is only as stealthy as
the strongest measured adversary against it, at the largest measured
aggregation scale. Averaging classifiers, feature families, domains, or
aggregation scales can hide the one leak that identifies the embed.

This document defines a worst-adversary vector, a composite risk index,
stealth classes, coverage rules, and capacity-at-class reporting for the
measured configurations in this repository. It is a reporting system for
completed measurements, not a claim that an unmeasured adversary is safe.

## 1. Worst-adversary vector

Every scored configuration is reported as

```text
V = (S, W, M, A, T, G)
```

where each cell is the worst measured adversary in that cell:

| Cell | Meaning | Required reporting |
|---|---|---|
| `S` | Segment adversary | Worst classifier/feature family on the stated segment length, normally 30 s leave-one-track-out |
| `W` | Whole-track adversary | Worst whole-track aggregation/classifier |
| `M` | Max-segment adversary | Worst max/top-k segment aggregation; state k and segment length |
| `A` | Album adversary | Worst album aggregation; state album size and paired/unpaired protocol, normally album-5 unpaired |
| `T` | Transfer adversary | Worst train/test mismatch: config, carrier set, artist, geometry, or processing-domain transfer; state the mismatch |
| `G` | Unknown-geometry adversary | Worst guessed-geometry/search adversary; state the search space |

Within a cell, take the maximum over classifiers, feature families,
domains, and reported protocol variants. Do not average them. If a report
gives a range, score the worst endpoint. If a confidence interval is
available, classification should use its upper endpoint when that endpoint
is the relevant worst-case bound; the point estimate may also be shown.

### Folded AUC: inversion is signal

AUC below 0.50 is not extra stealth. A systematic inversion can be flipped
by the adversary. Score each adversary with folded AUC

```text
AUC* = max(AUC, 1 - AUC)
leak = 2*AUC* - 1 = |2*AUC - 1|
```

Thus AUC 0.444 scores as 0.556, and AUC 0.173 scores as 0.827. Small-n
inversions may be noise, but they must be flagged as inversion risk rather
than rewarded as margin. The raw AUC and sample size stay in the source
report.

Missing cells are missing. They are never imputed as 0.50, never treated as
zero leak, and never silently omitted from a class claim.

## 2. Composite risk

Different aggregation scales have different tolerable AUC budgets. The
Class B budgets below preserve the repository's existing tolerability
thresholds for segment and album adversaries and extend the same idea to
the other cells:

| Cell | Class B AUC budget | Leak budget `b_i = 2*AUC_budget - 1` |
|---|---:|---:|
| Segment `S` | 0.60 | 0.20 |
| Whole-track `W` | 0.65 | 0.30 |
| Max-segment `M` | 0.65 | 0.30 |
| Album-5 `A` | 0.75 | 0.50 |
| Transfer `T` | 0.65 | 0.30 |
| Unknown geometry `G` | 0.65 | 0.30 |

For each measured cell, normalized risk is

```text
r_i = leak_i / b_i
```

The composite is worst-cell-first:

```text
Rmax = max_i r_i                         over measured cells
Rmean = mean_i min(r_i, 2)               over measured cells, tie-break only
Stealth Risk Index (SRI) = 100*Rmax + 5*Rmean
```

Lower SRI is better. `Rmax <= 1` means every measured cell is inside its
Class B budget. The small mean term only breaks ties between configurations
with similar worst cells; it cannot compensate for a bad worst cell in class
assignment. Ranking is lexicographic:

```text
(class, coverage grade, Rmax, Rmean, capacity-at-class)
```

Report SRI only with its vector, coverage, payload, carrier set, adversary
suite/date, and fresh-versus-fixed key/payload protocol. An SRI from a sparse
vector is not comparable as a complete score.

## 3. Stealth classes

Classes are gates on the worst measured cells, not averages.

| Class | Name | Gate on folded worst-cell AUC |
|---|---|---|
| **A** | Album-stealth | `S <= 0.55`, `W <= 0.60`, `M <= 0.60`, `A <= 0.65`, `T <= 0.60`, `G <= 0.60` |
| **B** | Tolerable stealth | `S <= 0.60`, `W <= 0.65`, `M <= 0.65`, `A <= 0.75`, `T <= 0.65`, `G <= 0.65` |
| **C** | Excerpt-stealth / aggregation-exposed | Segment gate passes (`S <= 0.60`) but a larger-scale or transfer cell exceeds Class B without reaching Class E; normally `A 0.75-0.90` or `W/M/T/G 0.65-0.85` |
| **D** | Detectable | `S 0.60-0.75`, or aggregation/transfer exposure beyond Class C but below Class E |
| **E** | Exposed | `S > 0.75`, or `W/M/T/G > 0.85`, or `A > 0.97` |

Boundary rules:

- If any measured cell reaches Class E, the configuration is Class E.
- Otherwise, if segment AUC exceeds 0.60, it cannot be Class A, B, or C.
- A near-chance segment cell does not rescue an exposed album cell.
- A near-chance wrong-geometry cell does not rescue a known-geometry leak.
- Robustness, decode success, wrong-key behaviour, null level, and ABX
  audibility are separate axes and never raise the stealth class.

## 4. Coverage completeness

Coverage is part of the score:

```text
coverage = measured cells / 6
```

| Coverage grade | Rule | Claim allowed |
|---|---|---|
| **Complete** | At least 5/6 cells, including `S` and `A` | Class without provisional suffix, still adversary-suite-scoped |
| **Partial** | 3-4/6 cells, including `S` | Provisional class, written `A_p`, `B_p`, etc. |
| **Sparse** | 1-2/6 cells, or no segment cell | Provisional only; no complete stealth claim |

Additional rules:

- Class A without the provisional suffix requires Complete coverage.
- If album is missing, the class is provisional even when segment and whole
  cells look excellent.
- If transfer and unknown geometry are both missing, say so; geometry secrecy
  and cover mismatch are untested, not passed.
- A trained CNN/data-rich adversary, sparse carriers, and audibility ABX are
  currently unmeasured bounds for the project as a whole. They do not change
  the arithmetic, but every class remains scoped to the measured suite.
- Embedded-subset AUCs must say so. Capacity refusal is not stealth success.

## 5. Capacity-at-class

Capacity is reported only at the class actually measured:

```text
capacity-at-class = maximum measured framed payload rate
                    (and bytes/track) meeting that class,
                    with embed/decode fit and carrier count
```

Rules:

- Use framed payload bits/min and bytes/track, not slot capacity.
- State fill fraction when available.
- State embed/decode fit, e.g. 18/18 or 11/18 embedded subset.
- A configuration that is Class B at 18 B and Class C at 36 B has
  capacity-at-B of 18 B, not an average class across payloads.
- Slot capacity may be reported separately as an upper bound, never as
  stealth capacity.
- Wrong-key false decodes and decode failures are functional gates reported
  beside capacity; density-1 key-protection failure disqualifies a key-bound
  claim regardless of AUC.

## 6. Separate axes: audibility, null, robustness

The stealth class measures detectability by the stated adversaries. It does
not measure whether a listener can hear the embed.

Report separately:

- **Null median (dB):** an audibility proxy only.
- **ABX:** unmeasured unless a blind ABX result is explicitly reported.
- **Ear verdict:** useful spot-checking, not a substitute for ABX.
- **Robustness:** codec/processing survival and decode rate.
- **Key binding:** wrong-key decode count and density.

A quiet null cannot raise a stealth class. A high stealth class cannot imply
inaudibility.

## 7. Classification of reported variants

Values below are worst reported endpoints, folded where AUC < 0.50. `—`
means missing in the cited summary/report, not chance. Coverage counts the
six vector cells only.

| Variant | S | W | M | A | T | G | Class | Coverage | Capacity / payload | Missing / caveat |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|
| Sith stereo baseline, fresh key/payload | 0.555 | 0.550 | 0.607 | 0.732 | 0.570 | 0.583 | **B** | 6/6 Complete | ~18 B/track; 17/18 embed | Album is binding cell; CNN/ABX unmeasured |
| Sith + chaff-jitter | 0.542 | — | — | 0.656 | — | — | **B_p** | 2/6 Sparse | ~18 B/track; 17/18 | Whole/max/transfer/geometry missing; album near Class A gate |
| Sith + param-jitter | 0.566 | — | — | 0.780 | — | — | **C_p** | 2/6 Sparse | ~18 B, tighter; 16/18 | Album exceeds B; capacity cost |
| Sith + both jitters, fresh | 0.563 | 0.586* | — | 0.755 | — | — | **C_p** | 3/6 Partial | ~18 B, tighter; 16/18 | *Whole folded from 0.414 inversion; album just over B |
| Fix32 stereo | 0.592 | 0.600 | — | 0.821 | — | — | **C_p** | 3/6 Partial | Full-capacity lane, ~18 B tested | Excerpt-stealthy, album-exposed |
| Darthvader stereo | 0.690 | 0.820 | — | 1.000 | 0.740 | 0.640 | **E** | 5/6 Complete | Differential stealth lane | Sign leak; album exposed |
| Sith mono | 0.532 | 0.500 | — | 0.827* | — | — | **C_p** | 3/6 Partial | 18 B where it fits, 14/18 | *Album folded from rich-HGB 0.173 inversion; other album cells 0.638-0.664, inversion must be resolved |
| Sith/fix32 per-channel, shipped | 0.761 | — | — | 1.000 | — | — | **E_p** | 2/6 Sparse | ~1.9x capacity lane | Cross-channel sign-agreement leak |
| Moff / moff_mid / grandmoff | 1.000 | — | — | 1.000 | — | — | **E_p** | 2/6 Sparse | Robust/capacity lanes | Detectable by design |
| Width12 perm+balance+floor | 0.505* | 0.556* | — | — | — | 0.528 | **B_p** | 3/6 Partial | 216-bit frame, ~18 B class | *Folded from 0.495/0.444; album/transfer/max missing, drift-fragile |
| FFT12 perm+balance+floor | 0.533 | 0.611 | — | — | — | 0.528 | **B_p** | 3/6 Partial | 216-bit frame, ~18 B class | Album/transfer/max missing, drift-fragile |
| Width12 baseline | 0.679 | 0.944 | — | — | — | — | **E_p** | 2/6 Sparse | 216-bit frame | Band-major sign leak |
| FFT12 baseline | 0.611 | 0.722 | — | — | — | — | **D_p** | 2/6 Sparse | 216-bit frame | Sign leak |
| Sith200 + FFT18 combined | 0.640 | 0.735 | — | 0.936 | — | 0.541 | **D_p** | 4/6 Partial | 26 B/track; 164.2 framed bits/min; 17/18 | Wrong geometry near chance does not rescue combined/album leak |
| Sith200 + FFT36 combined | 0.714 | 0.824 | — | 0.987 | — | — | **E_p** | 3/6 Partial | 44 B/track; 241.1 framed bits/min; 15/18 | Album exposed |
| Triple width+FFT+sith | 0.787 | 0.898 | — | 1.000 | — | — | **E_p** | 3/6 Partial | 44 B target; 0/18 all-arm decode | Functional failure as well as exposed |
| width12-o12 filter-order | 0.531 | 0.556 | — | 0.610 | — | — | **A_p** | 3/6 Partial | 216-bit frame, 6/6 decode, slot 664 bits/min | Album folded from 0.390 inversion; full 28-config table in `FILTER-ORDER-2026-12-17.md` |
| fft12-o8 filter-order | 0.545 | 0.556 | — | 0.614 | — | — | **A_p** | 3/6 Partial | 216-bit frame, 6/6 decode, slot 682 bits/min | Album folded from 0.386 inversion |
| width12-o6 filter-order | 0.550 | 0.556 | — | 0.526 | — | — | **A_p** | 3/6 Partial | 216-bit frame, 6/6 decode, slot 688 bits/min | Lowest width12 order at 6/6 |
| Randomized dyn37 | 0.562 | — | — | 0.656 | — | — | **B_p** | 2/6 Sparse | 111 B; 241.7 framed bits/min; 18/18 | Whole/max/transfer/geometry missing |
| Randomized mb23 | 0.538 | — | — | 0.696 | — | — | **B_p** | 2/6 Sparse | 42 B; 117.3 framed bits/min; 6/6 | Six-carrier row; album noisier |
| Win15 payload fill, 144 B | 0.525 | — | — | 0.622 | — | — | **A_p** | 2/6 Sparse | 144 B/track; 308.2 framed bits/min; fill 0.56; 18/18 | Best measured frontier point, but whole/max/transfer/geometry and ABX missing |
| Win10 payload fill, 144 B | 0.543 | — | — | 0.733 | — | — | **B_p** | 2/6 Sparse | 144 B/track; 308.2 framed bits/min; fill 0.39; 18/18 | Album nearer B limit |
| Win7.5 payload fill, 36 B | 0.529 | — | — | 0.759 | — | — | **C_p** | 2/6 Sparse | 36 B/track; 90.7 framed bits/min; 18/18 | Album break despite segment stealth |
| Spread spectrum benchmark | 0.899 | 0.835 | — | 1.000 | — | — | **E_p** | 3/6 Partial | 240 slot bits/min; 18 B tested | Robustness separate |
| Patchwork benchmark | 0.889 | 0.781 | — | 1.000 | — | — | **E_p** | 3/6 Partial | 240 slot bits/min; 18 B tested | Robustness separate |
| Echo hiding benchmark | 0.896 | 0.860 | — | 1.000 | — | — | **E_p** | 3/6 Partial | 120 slot bits/min; 18 B tested | Null -20.0 dB separate |
| Phase coding benchmark | 0.964 | 0.880 | — | 1.000 | — | — | **E_p** | 3/6 Partial | ~16,384 bits/segment; 18 B tested | Null -4.4 dB separate |
| Block QIM benchmark | 0.772 | 0.832 | — | 0.998 | — | — | **E_p** | 3/6 Partial | 240 slot bits/min; 18 B tested | Quiet null does not rescue class |

Win15 payload-fill rows (full 6/6 vector unless noted; full grid in
`WIN15-FILL-2026-12-17.md`):

| Variant | S | W | M | A | T | G | Class | Coverage | Capacity / payload | SRI |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|
| fix32 win15 144 B | 0.537 | 0.563 | 0.574 | 0.648 | 0.527 | 0.536 | **A** | 6/6 Complete | 144 B; 308.2 framed bits/min; 18/18 | 61.1 |
| darthvader win15 72 B | 0.531 | 0.529 | 0.582 | 0.645 | 0.519 | 0.521 | **A** | 6/6 Complete | 72 B; 163.2 framed bits/min; 18/18 | 59.7 |
| sith_perchan win15 72 B | 0.518 | 0.539 | 0.573 | 0.562 | 0.517 | 0.520 | **A** | 6/6 Complete | 72 B total; 181.3 framed bits/min; 18/18 | 49.5 |
| lukeskywalker1 win15 72 B | 0.528 | 0.574 | 0.548 | 0.610 | 0.509 | 0.544 | **A_p** | 6/6 cells, 17/18 subset | 72 B; 164.6 framed bits/min | 51.2 |
| darthvader win15 216 B | 0.559 | 0.593 | 0.623 | 0.727 | 0.544 | 0.546 | **B** | 6/6 Complete | 216 B; 453.3 framed bits/min; 18/18 | 93.6 |
| sith_perchan win15 144 B | 0.548 | 0.554 | 0.582 | 0.715 | 0.535 | 0.525 | **B** | 6/6 Complete | 144 B total; 326.3 framed bits/min; 18/18 | 88.2 |
| fix32 win15 288 B | 0.560 | 0.539 | 0.625 | 0.741 | 0.553 | 0.551 | **B_p** | 6/6 cells, 16/18 subset | 288 B; 583.5 framed bits/min | 99.2 |
| fix32_perchan win15 288 B | 0.596 | 0.636 | 0.715 | 0.882 | 0.569 | 0.562 | **C** | 6/6 Complete | 288 B total; 616.4 framed bits/min; 18/18 | 157.7 |
| fix32_perchan win15 432 B | 0.627 | 0.673 | 0.684 | 0.900 | 0.633 | 0.606 | **D** | 6/6 Complete | 432 B total; 906.5 framed bits/min; 18/18 | 165.7 |
| darthvader_perchan win15 576 B | 0.707 | 0.754 | 0.805 | 0.988 | 0.696 | 0.609 | **E_p** | 6/6 cells, 16/18 subset | 576 B total; 1167.0 framed bits/min | 215.0 |

### Worked composite examples

Sith stereo baseline:

```text
V = (0.555, 0.550, 0.607, 0.732, 0.570, 0.583)
r = (0.550, 0.333, 0.713, 0.928, 0.467, 0.553)
Rmax = 0.928 (album), Rmean = 0.591
SRI = 100*0.928 + 5*0.591 = 95.8
Class B, Complete coverage
```

Win15 at 144 B:

```text
V = (0.525, -, -, 0.622, -, -)
r_measured = (0.250, 0.488)
Rmax = 0.488 (album), Rmean_measured = 0.369
SRI_measured = 50.6
Class A_p, Sparse coverage -- provisional because four cells are missing
```

The lower SRI does not make win15 a complete Class A claim. Coverage is part
of the result.

## 8. Capacity-at-class summary from current measurements

| Class | Best current measured capacity-at-class | Configuration | Coverage caveat |
|---|---|---|---|
| A, Complete | 144 B/track; 308.2 framed bits/min; SRI 61.1 | fix32 win15 payload fill, 18/18 | Full 6/6 vector; ABX/CNN unmeasured |
| A_p | 144 B/track; 308.2 framed bits/min; SRI 50.6 | sith win15 payload fill | Sparse 2/6; whole/max/transfer/geometry missing for that row |
| B, Complete | 216 B/track; 453.3 framed bits/min; SRI 93.6 | darthvader win15 payload fill, 18/18 | Full 6/6 vector |
| B_p | 288 B/track; 583.5 framed bits/min; SRI 99.2 | fix32 win15, 16/18 embedded subset | Capacity refusal on 2/18; not complete coverage |
| C, Complete | 288 B/track; 616.4 framed bits/min; SRI 157.7 | fix32_perchan win15, 18/18 | Album-exposed by design of the class |
| D, Complete | 432 B/track; 906.5 framed bits/min; SRI 165.7 | fix32_perchan win15, 18/18 | Detectable; capacity bought with detectability |
| E_p | 576 B/track; 1167.0 framed bits/min; SRI 215.0 | darthvader_perchan win15, 16/18 subset | Exposed, album 0.988; not stealth capacity |

Graphs: `graphs/capacity-vs-stealth.png` / `.svg` (framed bits/min vs
SRI, Pareto frontier, hollow = provisional) and
`graphs/class-frontier.png` / `.svg` (best framed bits/min by class);
plotted points in `graphs/capacity-stealth-points.csv`.

## 9. Reporting template

Use this shape for new results:

```text
Config:
Payload / framed bits/min / fill:
Carriers / embed-decode fit / wrong-key:
Protocol: fresh or fixed key/payload; density; lossless/processing path
Vector V=(S,W,M,A,T,G), folded worst-cell AUC:
Rmax / Rmean / SRI:
Class + coverage grade:
Binding cell:
Missing cells:
Null median / ABX status:
Robustness/decode notes:
Adversary suite + date:
```

## Sources

- `README.md` findings tables, updated 2026-12-17.
- `reasoning-statistics-2026-12-17.md` adversary suites, jitter, transfer,
  unknown-geometry, album, and inversion bounds.
- `PAYLOAD-FILL-2026-12-17.md` small-window payload-fill cells.
- `sith-multiband-report-2026-12-17.md` combined-domain cells.
- `OTHER-METHODS-BENCHMARK-2026-12-17.md` classic-method benchmark.
- `RANDOMIZED-INTERACTIONS-2026-12-17.md` dyn37/mb23 cells.
