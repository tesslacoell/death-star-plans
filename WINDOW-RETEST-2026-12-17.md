# Prior-scheme window retest — 2026-12-17

Retest of prior schemes at 15/25/100 ms windows. This is the dynamics/width/classic-method retest only; no 15 ms sith-multiband test is included.

## Protocol

- 18 carriers, fresh 18 B payload + fresh key per track (per-lane payload/key for per-channel variants).
- Known-geometry rich/sign-aware features; segment = worst folded pooled AUC over logreg/RF/ExtraTrees/HGB, 30 s leave-one-track-out.
- Whole = folded whole-track logreg AUC. Album = worst folded album-5 unpaired AUC over the four segment classifiers.
- Stealth class/SRI per `STEALTH-SCORING-2026-12-17.md`: worst adversary, never average. Coverage is 3/6 Partial (S/W/A); max-segment, transfer, and unknown-geometry cells are missing, so every class is provisional (`_p`).
- Null, survival, decode, and wrong-key counts are separate axes and do not raise stealth class.
- Runtime recorded in results JSON: 12037.1 s.

## Headline bounds

- Small windows rescue several prior schemes at fixed 18 B: darthvader, fix32, sith, lukeskywalker1, and per-channel variants reach A_p at win15; fix32/sith/lukeskywalker1 also reach A_p at win25.
- Win100 remains the exposed regime for most prior schemes: only fix32 (B_p) and sith (B_p) stay tolerable; darthvader and lukeskywalker1 are D_p, per-channel and classic methods E_p.
- Robust/capacity presets (stormtrooper, grandmoff, moff, moff_mid, jabba1, bobafett1) stay E_p at every window. Smaller windows do not make loud schemes stealthy.
- Mono rows are a protocol artifact: mono embed was duplicated to identical stereo channels, so AUC 1.000 measures channel identity, not the earlier fold-first mono result. Do not compare these mono rows with native/fold-first mono measurements.
- Classic-method small-window rows are functionally bounded: spread spectrum decoded 0/18 at win15 and 3/18 at win25; echo 1/18 and 4/18 with matching wrong-key decodes; patchwork failed to embed at win15/win25. Their AUC classes are not usable capacity claims. Phase coding wrong-key decoded on every embedded track, so it is not key-bound in this harness. Block QIM is the exception: 18/18 decode, A_p at win15, C_p at win25, E_p at win100, but quant16/gain/mono survival 0.
- Wrong-key decodes were 0 for all dynamics/width schemes. Survival is a bound, not a hardening target: mono fold kills stereo dynamics/width rows; quant16/gain survival is partial and scheme-dependent.
- ABX audibility, data-rich CNN adversary, max-segment, transfer, and unknown-geometry adversaries remain unmeasured for this retest.

## Results

| Variant | Embed | Decode | Wrong-key | Slot bits/min | Framed bits/min | Null dB | S | W | Album-5 | Class | SRI | quant16/gain/mono |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| stormtrooper-win15 | 13/18 | 13 | 0 | 879.3 | 52.2 | -20.6 | 1.000 | 0.941 | 1.000 | E_p | 510.0 | 13/7/0 |
| grandmoff-win15 | 12/18 | 12 | 0 | 821.7 | 53.5 | -23.2 | 0.982 | 0.878 | 1.000 | E_p | 491.7 | 12/9/0 |
| darthvader-win15 | 18/18 | 18 | 0 | 815.9 | 54.4 | -40.6 | 0.507 | 0.511 | 0.550 | A_p | 20.4 | 16/12/0 |
| fix32-win15 | 18/18 | 18 | 0 | 815.9 | 54.4 | -41.0 | 0.509 | 0.508 | 0.540 | A_p | 16.5 | 16/12/0 |
| sith-win15 | 18/18 | 18 | 0 | 543.8 | 54.4 | -42.4 | 0.514 | 0.502 | 0.550 | A_p | 20.6 | 14/11/0 |
| moff-win15 | 18/18 | 15 | 0 | 758.2 | 54.4 | -15.7 | 0.932 | 0.894 | 1.000 | E_p | 442.5 | 16/15/0 |
| moff_mid-win15 | 18/18 | 13 | 0 | 696.0 | 54.4 | -13.6 | 0.952 | 0.927 | 1.000 | E_p | 462.3 | 12/13/13 |
| jabba1-win15 | 17/18 | 17 | 0 | 637.8 | 54.9 | -32.5 | 0.834 | 0.791 | 1.000 | E_p | 344.0 | 17/17/0 |
| bobafett1-win15 | 17/18 | 17 | 0 | 637.8 | 54.9 | -32.2 | 0.876 | 0.770 | 1.000 | E_p | 385.3 | 17/17/0 |
| lukeskywalker1-win15 | 17/18 | 17 | 0 | 637.8 | 54.9 | -49.7 | 0.521 | 0.510 | 0.567 | A_p | 27.8 | 16/17/0 |
| darthvader_perchan-win15 | 18/18 | 18 | 0 | 1545.9 | 108.8 | -40.5 | 0.510 | 0.529 | 0.545 | A_p | 20.3 | 16/10/0 |
| fix32_perchan-win15 | 18/18 | 18 | 0 | 1545.9 | 108.8 | -40.7 | 0.517 | 0.529 | 0.594 | A_p | 38.9 | 17/10/0 |
| sith_perchan-win15 | 18/18 | 18 | 0 | 1030.1 | 108.8 | -41.1 | 0.513 | 0.525 | 0.570 | A_p | 28.9 | 14/8/0 |
| darthvader_mono-win15 | 18/18 | 18 | 0 | 764.9 | 54.4 | -9.4 | 1.000 | 0.946 | 1.000 | E_p | 510.0 | 17/11/18 |
| fix32_mono-win15 | 18/18 | 18 | 0 | 764.9 | 54.4 | -9.4 | 1.000 | 0.946 | 1.000 | E_p | 510.0 | 16/11/18 |
| sith_mono-win15 | 18/18 | 18 | 0 | 509.9 | 54.4 | -9.4 | 1.000 | 0.946 | 1.000 | E_p | 510.0 | 16/10/18 |
| spread_spectrum-win15 | 18/18 | 0 | 0 | 1599.8 | 54.4 | -42.6 | 0.561 | 0.554 | 0.744 | B_p | 100.8 | 0/0/0 |
| patchwork-win15 | 0/18 | 0 | 0 | — | — | — | — | — | — | unscored | — | 0/0/0 |
| echo_hiding-win15 | 18/18 | 1 | 1 | 799.9 | 54.4 | -28.6 | 0.574 | 0.542 | 0.741 | B_p | 99.8 | 0/0/0 |
| phase_coding-win15 | 18/18 | 17 | 17 | 1322781.9 | 54.4 | -6.5 | 0.942 | 0.889 | 1.000 | E_p | 451.7 | 0/0/0 |
| block_qim-win15 | 18/18 | 18 | 0 | 1599.8 | 54.4 | -50.3 | 0.524 | 0.551 | 0.624 | A_p | 51.4 | 0/0/0 |
| stormtrooper-win25 | 10/18 | 10 | 0 | 528.3 | 55.2 | -20.6 | 0.995 | 0.905 | 1.000 | E_p | 504.8 | 10/6/0 |
| grandmoff-win25 | 13/18 | 13 | 0 | 502.2 | 52.2 | -23.3 | 0.938 | 0.926 | 1.000 | E_p | 447.8 | 13/10/0 |
| darthvader-win25 | 18/18 | 18 | 0 | 500.0 | 54.4 | -38.3 | 0.531 | 0.585 | 0.698 | B_p | 81.8 | 14/12/0 |
| fix32-win25 | 18/18 | 18 | 0 | 500.0 | 54.4 | -38.2 | 0.516 | 0.535 | 0.608 | A_p | 44.5 | 13/12/0 |
| sith-win25 | 18/18 | 18 | 0 | 333.2 | 54.4 | -40.4 | 0.523 | 0.517 | 0.618 | A_p | 48.6 | 13/12/0 |
| moff-win25 | 18/18 | 17 | 0 | 455.7 | 54.4 | -15.4 | 0.913 | 0.918 | 1.000 | E_p | 423.1 | 17/17/0 |
| moff_mid-win25 | 18/18 | 13 | 0 | 436.1 | 54.4 | -14.5 | 0.932 | 0.921 | 1.000 | E_p | 442.2 | 13/13/13 |
| jabba1-win25 | 18/18 | 18 | 0 | 400.5 | 54.4 | -32.2 | 0.842 | 0.850 | 1.000 | E_p | 352.5 | 17/18/0 |
| bobafett1-win25 | 18/18 | 18 | 0 | 400.5 | 54.4 | -32.1 | 0.875 | 0.816 | 1.000 | E_p | 385.2 | 18/18/0 |
| lukeskywalker1-win25 | 18/18 | 18 | 0 | 400.5 | 54.4 | -46.4 | 0.511 | 0.505 | 0.549 | A_p | 20.3 | 17/18/0 |
| darthvader_perchan-win25 | 18/18 | 18 | 0 | 958.5 | 108.8 | -37.7 | 0.563 | 0.662 | 0.877 | C_p | 156.2 | 13/9/0 |
| fix32_perchan-win25 | 18/18 | 18 | 0 | 958.5 | 108.8 | -38.1 | 0.565 | 0.579 | 0.771 | C_p | 112.3 | 13/8/0 |
| sith_perchan-win25 | 18/18 | 18 | 0 | 638.4 | 108.8 | -39.2 | 0.528 | 0.577 | 0.680 | B_p | 74.6 | 11/7/0 |
| darthvader_mono-win25 | 18/18 | 18 | 0 | 469.0 | 54.4 | -9.4 | 1.000 | 0.946 | 1.000 | E_p | 510.0 | 17/9/18 |
| fix32_mono-win25 | 18/18 | 18 | 0 | 469.0 | 54.4 | -9.4 | 1.000 | 0.946 | 1.000 | E_p | 510.0 | 17/9/18 |
| sith_mono-win25 | 18/18 | 18 | 0 | 312.7 | 54.4 | -9.4 | 1.000 | 0.946 | 1.000 | E_p | 510.0 | 17/8/18 |
| spread_spectrum-win25 | 18/18 | 3 | 0 | 959.8 | 54.4 | -40.4 | 0.633 | 0.653 | 0.901 | D_p | 166.8 | 0/0/0 |
| patchwork-win25 | 0/18 | 0 | 0 | — | — | — | — | — | — | unscored | — | 0/0/0 |
| echo_hiding-win25 | 18/18 | 4 | 4 | 479.8 | 54.4 | -26.2 | 0.630 | 0.597 | 0.939 | D_p | 181.8 | 0/0/0 |
| phase_coding-win25 | 18/18 | 17 | 17 | 1322558.3 | 54.4 | -5.6 | 0.947 | 0.863 | 1.000 | E_p | 457.2 | 0/0/0 |
| block_qim-win25 | 18/18 | 18 | 0 | 959.8 | 54.4 | -47.9 | 0.573 | 0.588 | 0.779 | C_p | 115.6 | 0/0/0 |
| stormtrooper-win100 | 18/18 | 18 | 0 | 131.1 | 54.4 | -21.0 | 1.000 | 0.948 | 1.000 | E_p | 510.0 | 18/11/0 |
| grandmoff-win100 | 18/18 | 18 | 0 | 123.9 | 54.4 | -23.5 | 1.000 | 0.946 | 1.000 | E_p | 509.9 | 18/10/0 |
| darthvader-win100 | 18/18 | 18 | 0 | 123.9 | 54.4 | -33.2 | 0.629 | 0.637 | 0.949 | D_p | 186.4 | 13/10/0 |
| fix32-win100 | 18/18 | 18 | 0 | 123.9 | 54.4 | -32.8 | 0.557 | 0.540 | 0.733 | B_p | 96.3 | 14/10/0 |
| sith-win100 | 17/18 | 17 | 0 | 82.2 | 53.9 | -34.4 | 0.543 | 0.542 | 0.680 | B_p | 74.6 | 13/8/0 |
| moff-win100 | 17/18 | 16 | 0 | 124.4 | 53.9 | -17.5 | 0.951 | 0.884 | 1.000 | E_p | 461.2 | 16/16/0 |
| moff_mid-win100 | 17/18 | 17 | 0 | 121.6 | 53.9 | -16.7 | 0.983 | 0.919 | 1.000 | E_p | 492.8 | 17/17/17 |
| jabba1-win100 | 15/18 | 15 | 0 | 85.0 | 53.9 | -33.6 | 0.915 | 0.847 | 1.000 | E_p | 425.0 | 14/15/0 |
| bobafett1-win100 | 15/18 | 15 | 0 | 85.0 | 53.9 | -33.2 | 0.943 | 0.844 | 1.000 | E_p | 453.4 | 15/15/0 |
| lukeskywalker1-win100 | 15/18 | 15 | 0 | 85.0 | 53.9 | -38.1 | 0.622 | 0.647 | 0.955 | D_p | 188.6 | 14/15/0 |
| darthvader_perchan-win100 | 18/18 | 18 | 0 | 239.7 | 108.8 | -32.2 | 0.749 | 0.789 | 1.000 | E_p | 258.5 | 13/7/0 |
| fix32_perchan-win100 | 18/18 | 18 | 0 | 239.7 | 108.8 | -32.8 | 0.748 | 0.733 | 1.000 | E_p | 257.7 | 13/7/0 |
| sith_perchan-win100 | 16/18 | 16 | 0 | 159.5 | 106.1 | -34.2 | 0.730 | 0.693 | 1.000 | E_p | 239.0 | 12/6/0 |
| darthvader_mono-win100 | 18/18 | 18 | 0 | 113.3 | 54.4 | -9.4 | 1.000 | 0.946 | 1.000 | E_p | 510.0 | 15/12/18 |
| fix32_mono-win100 | 18/18 | 18 | 0 | 113.3 | 54.4 | -9.4 | 1.000 | 0.946 | 1.000 | E_p | 510.0 | 15/12/18 |
| sith_mono-win100 | 14/18 | 14 | 0 | 76.5 | 54.4 | -9.6 | 1.000 | 0.931 | 1.000 | E_p | 510.0 | 11/9/14 |
| spread_spectrum-win100 | 18/18 | 18 | 0 | 239.9 | 54.4 | -34.4 | 0.891 | 0.836 | 1.000 | E_p | 401.2 | 0/0/0 |
| patchwork-win100 | 18/18 | 13 | 0 | 239.9 | 54.4 | -36.9 | 0.889 | 0.775 | 1.000 | E_p | 398.7 | 0/0/0 |
| echo_hiding-win100 | 18/18 | 11 | 11 | 119.8 | 54.4 | -20.0 | 0.897 | 0.869 | 1.000 | E_p | 407.1 | 0/0/0 |
| phase_coding-win100 | 18/18 | 18 | 18 | 1321316.6 | 54.4 | -4.4 | 0.963 | 0.864 | 1.000 | E_p | 473.2 | 0/0/0 |
| block_qim-win100 | 18/18 | 18 | 0 | 239.9 | 54.4 | -41.8 | 0.760 | 0.826 | 0.997 | E_p | 270.1 | 0/0/0 |

## Files

- `window_retest.py` — harness (resumable cache).
- `window_retest_summarize.py` — this report/CSV generator.
- `window-retest-results.json` — full results.
- `window-retest-summary.csv` — flat scored table.
