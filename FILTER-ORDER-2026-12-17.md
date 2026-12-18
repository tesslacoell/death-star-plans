# Multiband filter-order sweep — 2026-12-17

Real perm+balance+floor0.02 embeds, 216-bit framed payload, width/FFT x bands 8/12 x Butterworth orders 2/4/6/8/10/12/16, 250 Hz floor, 6 carriers, fresh series cached per embed. Order is the sosfiltfilt lowpass order in the cascaded-residual split (effective slope ~2x order). Bands12/order12 reuses the identical permfix config cache.

Adversaries: 30 s segment leave-one-track-out, sign-aware + full feature families x logreg/RF/ExtraTrees/HGB; whole-track logreg; album-5 unpaired/paired from sign-aware logreg track-mean scores (6 carriers, so album-5 resamples 5 of 6 — noisy, inversion-prone). Stealth class per `STEALTH-SCORING-2026-12-17.md`: worst folded AUC per cell, coverage S/W/A = 3/6 Partial (max-segment/transfer/unknown-geometry missing), hence provisional classes. Null is an audibility proxy, not ABX. Decode failure is a functional gate separate from class.

## Table

| Config | Conv | Decode | q16 | Iters med | Slot bits/min med | Framed bits/min | Null med dB | S worst folded | W worst folded | A album5 folded (raw) | Class | SRI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| fft8-o2 | 1/6 | 2/6 | 0/6 | 60 | 521 | 62 | -29.8 | 0.533 | 0.667 | 0.779 (0.779) | C_p | 115.9 |
| fft8-o4 | 6/6 | 6/6 | 5/6 | 11 | 488 | 62 | -39.6 | 0.539 | 0.611 | 0.642 (0.642) | B_p | 76.9 |
| fft8-o6 | 6/6 | 6/6 | 5/6 | 8 | 474 | 62 | -40.1 | 0.557 | 0.500 | 0.723 (0.723) | B_p | 91.6 |
| fft8-o8 | 6/6 | 6/6 | 5/6 | 5 | 469 | 62 | -40.5 | 0.559 | 0.639 | 0.723 (0.277) | B_p | 96.6 |
| fft8-o10 | 6/6 | 6/6 | 4/6 | 6 | 466 | 62 | -40.6 | 0.535 | 0.583 | 0.669 (0.669) | B_p | 70.1 |
| fft8-o12 | 5/6 | 5/6 | 5/6 | 4 | 465 | 62 | -39.7 | 0.584 | 0.667 | 0.642 (0.358) | C_p | 115.3 |
| fft8-o16 | 6/6 | 6/6 | 6/6 | 4 | 465 | 62 | -40.1 | 0.567 | 0.556 | 0.643 (0.357) | B_p | 70.2 |
| fft12-o2 | 0/6 | 0/6 | 0/6 | 60 | 763 | 62 | -11.3 | 0.598 | 0.694 | 0.942 (0.942) | D_p | 183.6 |
| fft12-o4 | 4/6 | 4/6 | 2/6 | 30 | 722 | 62 | -38.3 | 0.571 | 0.639 | 0.863 (0.863) | C_p | 150.3 |
| fft12-o6 | 5/6 | 5/6 | 2/6 | 16 | 697 | 62 | -41.1 | 0.524 | 0.583 | 0.753 (0.247) | C_p | 104.1 |
| fft12-o8 | 6/6 | 6/6 | 4/6 | 9 | 682 | 62 | -42.3 | 0.545 | 0.556 | 0.614 (0.386) | A_p | 47.9 |
| fft12-o10 | 6/6 | 6/6 | 4/6 | 6 | 676 | 62 | -42.1 | 0.564 | 0.500 | 0.836 (0.836) | C_p | 137.5 |
| fft12-o12 | 6/6 | 6/6 | 4/6 | 8 | 673 | 62 | -42.1 | 0.533 | 0.611 | 0.756 (0.756) | C_p | 106.0 |
| fft12-o16 | 6/6 | 6/6 | 4/6 | 6 | 668 | 62 | -41.7 | 0.520 | 0.611 | 0.583 (0.417) | B_p | 76.2 |
| width8-o2 | 1/6 | 1/6 | 1/6 | 60 | 522 | 62 | -31.0 | 0.554 | 0.556 | 0.807 (0.193) | C_p | 126.5 |
| width8-o4 | 6/6 | 6/6 | 4/6 | 14 | 491 | 62 | -46.3 | 0.539 | 0.528 | 0.702 (0.702) | B_p | 83.2 |
| width8-o6 | 6/6 | 6/6 | 4/6 | 10 | 479 | 62 | -46.8 | 0.556 | 0.667 | 0.750 (0.750) | C_p | 115.6 |
| width8-o8 | 6/6 | 6/6 | 2/6 | 7 | 472 | 62 | -47.2 | 0.546 | 0.583 | 0.724 (0.724) | B_p | 92.6 |
| width8-o10 | 6/6 | 6/6 | 4/6 | 6 | 469 | 62 | -47.6 | 0.582 | 0.556 | 0.693 (0.693) | B_p | 84.9 |
| width8-o12 | 6/6 | 6/6 | 4/6 | 6 | 468 | 62 | -48.1 | 0.592 | 0.500 | 0.723 (0.723) | B_p | 94.9 |
| width8-o16 | 6/6 | 6/6 | 4/6 | 5 | 466 | 62 | -48.2 | 0.610 | 0.667 | 0.611 (0.611) | D_p | 115.5 |
| width12-o2 | 0/6 | 0/6 | 0/6 | 60 | 767 | 62 | -17.5 | 0.608 | 0.611 | 0.917 (0.917) | D_p | 172.5 |
| width12-o4 | 3/6 | 4/6 | 1/6 | 52 | 710 | 62 | -41.7 | 0.624 | 0.556 | 0.691 (0.691) | D_p | 127.5 |
| width12-o6 | 6/6 | 6/6 | 3/6 | 12 | 688 | 62 | -49.2 | 0.550 | 0.556 | 0.526 (0.526) | A_p | 51.2 |
| width12-o8 | 5/6 | 5/6 | 3/6 | 9 | 677 | 62 | -47.8 | 0.560 | 0.556 | 0.862 (0.862) | C_p | 149.0 |
| width12-o10 | 6/6 | 6/6 | 3/6 | 9 | 670 | 62 | -49.2 | 0.592 | 0.528 | 0.526 (0.473) | B_p | 94.4 |
| width12-o12 | 6/6 | 6/6 | 3/6 | 6 | 664 | 62 | -49.3 | 0.531 | 0.556 | 0.610 (0.390) | A_p | 45.7 |
| width12-o16 | 6/6 | 6/6 | 2/6 | 6 | 661 | 62 | -48.8 | 0.552 | 0.556 | 0.837 (0.837) | C_p | 138.4 |

## Reading

- Class A_p: 3/28 configs, 3 with 6/6 clean decode; best usable width12-o12 SRI 45.7.
- Class B_p: 11/28 configs, 11 with 6/6 clean decode; best usable fft8-o10 SRI 70.1.
- Class C_p: 10/28 configs, 4 with 6/6 clean decode; best usable fft12-o12 SRI 106.0.
- Class D_p: 4/28 configs, 1 with 6/6 clean decode; best usable width8-o16 SRI 115.5.
- Class E_p: 0/28 configs, 0 with 6/6 clean decode.
- width8: lowest order with 6/6 decode = o4 (B_p, S 0.539, A 0.702, null -46.3 dB); best-SRI usable = o4 (B_p, SRI 83.2, S 0.539, W 0.528, A 0.702, null -46.3 dB, slot 491 bits/min).
- width12: lowest order with 6/6 decode = o6 (A_p, S 0.550, A 0.526, null -49.2 dB); best-SRI usable = o12 (A_p, SRI 45.7, S 0.531, W 0.556, A 0.610, null -49.3 dB, slot 664 bits/min).
- fft8: lowest order with 6/6 decode = o4 (B_p, S 0.539, A 0.642, null -39.6 dB); best-SRI usable = o10 (B_p, SRI 70.1, S 0.535, W 0.583, A 0.669, null -40.6 dB, slot 466 bits/min).
- fft12: lowest order with 6/6 decode = o8 (A_p, S 0.545, A 0.614, null -42.3 dB); best-SRI usable = o8 (A_p, SRI 47.9, S 0.545, W 0.556, A 0.614, null -42.3 dB, slot 682 bits/min).

Interpretation: the break is functional first. Order 2 fails everywhere (0-2/6 decode, null -11 to -31 dB, repair cap hit); bands8 recovers at o4, width12 at o6, fft12 at o8, with non-monotonic dips (width12-o8 and fft8-o12 at 5/6). Above the functional threshold, segment stealth is roughly flat in order (usable S mostly 0.52-0.59; width8-o16 is the exception at 0.610, Class D_p) and album cells swing non-monotonically, consistent with 5-of-6 resampling noise dominating any order trend at n=6. Null improves from o2 to the mid orders then plateaus; slot capacity falls slightly as order rises. Order 12 is not a stealth optimum by itself: width12-o12 is the best measured point (A_p) while fft12-o12 is C_p on a 0.756 album cell. Quant16 survival is channel-shaped, not order-shaped: fft8 4-6/6, width12 2-3/6.


Bounds: 6 carriers only; album-5 from sign-aware logreg only and resampling 5-of-6 tracks, so album cells are the noisiest in the table and folded inversions are flagged in the raw column. Segment/whole cells are worst-of-8 / worst-of-2 classifier-feature combos. No CNN adversary, no ABX, no transfer/unknown-geometry/max-segment cells. Quant16 is a robustness bound, not a stealth input. Slot bits/min is slot capacity, not filled stealth capacity; framed bits/min is the 216-bit frame actually carried.

Data: `filter-order-results.json`, `filter-order-summary.json`, `filter-order.csv`. Graphs: `graphs/filter-order.png` / `.svg`. Harness: `filter_order_sweep.py`, `filter_order_analyze.py`, `filter_order_summarize.py`.

