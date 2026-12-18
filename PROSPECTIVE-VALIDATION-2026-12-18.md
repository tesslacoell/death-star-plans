# Prospective validation — 2026-12-18
Question: do the locked parabolic/power equations and SD bands predict segment/album AUC and stealth class on carriers not used in fitting?
## Protocol
- Equations, coefficients, SD bands, payloads, and class gates locked in `prospective-locked-predictions.json` and committed (`909fda4`) **before** any embed or adversary measurement on the held-out set. No refit before scoring.
- Held-out carriers: the 6 corpus masters. The fitting set for win15-fill/parabolic equations was the 18 confirm+repro carriers; repro/confirm were therefore **not** held out, so corpus was used instead.
- Win15 darthvader/fix32/sith at 36/72/144/216 B, fresh payload+key per track, worst-classifier folded AUC, segment/whole/max-segment/album-5/transfer/unknown-geometry vector. Sith-216 embedded on 4/6 carriers (capacity refusal on 2), so album-5 is unavailable there.
- Album-5 here is 5-of-6 resampling, versus 5-of-18 in fitting: intrinsically noisier. That protocol difference is part of the prospective test and a bound on interpretation.

## Locked equations
- darthvader segment: `AUC=-2.50737e-07*x^2+0.000260795*x+0.492321`, SD 0.003; album: `0.5+0.00762516*x^0.566592`, SD 0.022
- fix32 segment: `0.5+0.000647749*x^0.716808`, SD 0.005; album: `0.5+0.00922392*x^0.508053`, SD 0.036
- sith segment: `0.5+3.24586e-05*x^1.18679`, SD 0.010; album: `0.5+0.00668010*x^0.517996`, SD 0.030 (fit pre-lock to payload-fill win15 aggregate points, SD inflated for n=3)
- x = framed bits/min at held-out median duration 209.0 s.

## Results
| Scheme | Payload | Seg pred→meas | z | Album pred→meas | z | Pred class | Meas class (seg+album / full) | Embed/decode/wrong-key |
|---|---:|---|---:|---|---:|---|---|---|
| darthvader | 36 B | 0.517→0.533 | +5.62 | 0.606→0.777 | +7.79 | A_p(seg+album) | C_p / C | 6/6, 6, 0 |
| darthvader | 72 B | 0.532→0.527 | -1.84 | 0.647→0.744 | +4.41 | A_p(seg+album) | B_p / B | 6/6, 6, 0 |
| darthvader | 144 B | 0.553→0.518 | -11.81 | 0.711→0.632 | -3.60 | B_p(seg+album) | A_p / B | 6/6, 6, 0 |
| darthvader | 216 B | 0.560→0.525 | -11.82 | 0.763→0.725 | -1.72 | C_p(seg+album) | B_p / B | 6/6, 6, 0 |
| fix32 | 36 B | 0.518→0.507 | -2.24 | 0.597→0.610 | +0.34 | A_p(seg+album) | A_p / B | 6/6, 6, 0 |
| fix32 | 72 B | 0.527→0.526 | -0.38 | 0.631→0.775 | +3.99 | A_p(seg+album) | C_p / C | 6/6, 6, 0 |
| fix32 | 144 B | 0.543→0.535 | -1.63 | 0.681→0.865 | +5.09 | B_p(seg+album) | C_p / C | 6/6, 6, 0 |
| fix32 | 216 B | 0.557→0.539 | -3.64 | 0.720→0.855 | +3.73 | B_p(seg+album) | C_p / C | 6/6, 6, 0 |
| sith | 36 B | 0.508→0.506 | -0.20 | 0.574→0.604 | +0.99 | A_p(seg+album) | A_p / B | 6/6, 6, 0 |
| sith | 72 B | 0.516→0.514 | -0.19 | 0.600→0.665 | +2.17 | A_p(seg+album) | B_p / C | 6/6, 6, 0 |
| sith | 144 B | 0.534→0.527 | -0.72 | 0.639→0.754 | +3.84 | A_p(seg+album) | C_p / C | 6/6, 6, 0 |
| sith | 216 B | 0.554→0.547 | -0.70 | 0.670→n/a | n/a | B_p(seg+album) | C_p / C | 4/6, 4, 0 |

## Coverage / calibration
- Segment: 5/12 within ±1 SD (42%, expect ~68%), 7/12 within ±2 SD (58%, expect ~95%); MAE 0.013 AUC, bias z -2.46.
- Album-5: 2/11 within ±1 SD (18%), 3/11 within ±2 SD (27%); MAE 0.097 AUC, bias z +2.46 (measured systematically above prediction).
- All cells: 7/23 within ±1 SD, 10/23 within ±2 SD. Exact seg+album class: 2/12.

## Interpretation
- **The SD bands do not cover prospectively.** LOO SDs from the fitting carrier set are far too narrow for a new carrier set, especially album. Within-set predictability was real; cross-carrier-set calibration is not established.
- Segment equations still screen usefully in absolute terms (MAE 0.013 AUC; sith segment predictions within 0.007 at every payload), but darthvader's quadratic overpredicts segment AUC at 144/216 B by ~0.035 on this set and underpredicts at 36 B — coefficient transfer, not just noise.
- Album is the failure: MAE 0.097 AUC, measured above prediction in 9/11 cells. Carrier-set shift plus 5-of-6 album resampling noise dominate the fitted √framed-rate law at this n. Album must be measured per carrier set/config; the equation cannot certify class.
- Full-vector classes were mostly B/C; transfer and unknown-geometry stayed near chance (≤0.572), aggregation remained binding. Wrong-key decodes 0 throughout; decode exact on every embedded track.
- Revised rule stands, strengthened: **equations screen, measurements certify** — and SD bands must be inflated by carrier-set/protocol variance before any prospective use. A defensible prospective album SD from this test is ~0.10 AUC, not 0.022–0.036.

Graph: `graphs/prospective-pred-vs-meas.png`. Data: `prospective-locked-predictions.json`, `prospective-results.json`, `prospective-scored.json`. Harness: `prospective_validation.py`, scorer `prospective_score.py`.
