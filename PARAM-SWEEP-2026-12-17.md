# Sith parameter sweep: capacity/min vs AUC frontier (2026-12-17)

Single-band: real embeds, 18 carriers, fresh payload+key/track paired. Multiband: series sim validated vs real permfix, 6 tracks. Tolerable (explicit, re-threshold from raw): seg max-clf AUC <= 0.60 and album5 unpaired <= 0.75.

## Single-band sith

| variant | embed | decode | wrong-key | cap bits | cap/min | framed/min | seg30 AUC range | seg max | album5u range | whole LR | null dB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base | 17/18 | 17 | 0 | 298 | 82.4 | 53.9 | 0.508-0.543 | 0.543 | 0.514-0.680 | 0.542 | -34.4 |
| den1 | 18/18 | 18 | 3 | 590 | 165.1 | 54.4 | 0.540-0.582 | 0.582 | 0.611-0.808 | 0.542 | -35.4 |
| den3 | 7/18 | 7 | 0 | 244 | 54.9 | 49.2 | 0.521-0.552 | 0.552 | 0.646-0.717 | 0.633 | -39.4 |
| den4 | 0/18 | 0 | 0 | - | 41.1 | - | - | - | - | - | - |
| win50 | 18/18 | 18 | 0 | 579 | 168.6 | 54.4 | 0.517-0.533 | 0.533 | 0.550-0.651 | 0.532 | -36.9 |
| win80 | 18/18 | 18 | 0 | 371 | 103.0 | 54.4 | 0.521-0.540 | 0.540 | 0.545-0.686 | 0.540 | -35.5 |
| win125 | 11/18 | 11 | 0 | 274 | 66.5 | 52.2 | 0.502-0.543 | 0.543 | 0.522-0.662 | 0.533 | -36.2 |
| win200 | 1/18 | 1 | 0 | - | 43.7 | - | - | - | - | - | - |
| off25 | 17/18 | 17 | 0 | 306 | 82.4 | 53.9 | 0.512-0.535 | 0.535 | 0.552-0.720 | 0.576 | -34.8 |
| off50 | 17/18 | 17 | 0 | 298 | 83.0 | 53.9 | 0.526-0.556 | 0.556 | 0.589-0.704 | 0.540 | -33.7 |
| phaseflip | 17/18 | 17 | 0 | 294 | 82.8 | 53.9 | 0.513-0.541 | 0.541 | 0.546-0.681 | 0.540 | -34.4 |
| chaffblk10 | 17/18 | 17 | 0 | 298 | 82.4 | 53.9 | 0.504-0.585 | 0.585 | 0.544-0.817 | 0.552 | -33.6 |
| chaffblk60 | 17/18 | 17 | 0 | 298 | 82.4 | 53.9 | 0.502-0.556 | 0.556 | 0.509-0.767 | 0.552 | -34.4 |
| matrix-strided | 17/18 | 17 | 0 | 298 | 82.4 | 53.9 | 0.512-0.537 | 0.537 | 0.547-0.665 | 0.514 | -33.7 |
| nomatrix | 18/18 | 18 | 0 | 443 | 123.9 | 54.4 | 0.542-0.557 | 0.557 | 0.676-0.733 | 0.540 | -32.8 |
| payload36 | 5/18 | 5 | 0 | 380 | 82.4 | 80.3 | 0.514-0.584 | 0.584 | 0.000-1.000 | 0.560 | -36.5 |
| win50-den1 | 18/18 | 18 | 3 | 1159 | 337.6 | 90.7 | 0.525-0.547 | 0.547 | 0.594-0.692 | 0.560 | -34.9 |
| win50-nomatrix | 18/18 | 18 | 0 | 870 | 253.3 | 90.7 | 0.541-0.566 | 0.566 | 0.641-0.727 | 0.563 | -32.4 |
| den1-nomatrix | 18/18 | 18 | 4 | 886 | 247.9 | 90.7 | 0.579-0.606 | 0.606 | 0.749-0.889 | 0.591 | -31.2 |
| win80-den1 | 18/18 | 18 | 3 | 744 | 206.5 | 90.7 | 0.550-0.580 | 0.580 | 0.692-0.759 | 0.585 | -33.1 |
| win50-payload72 | 8/18 | 8 | 0 | 728 | 168.6 | 152.1 | 0.528-0.573 | 0.573 | 0.766-0.954 | 0.609 | -34.6 |
| den3-win125 | 11/18 | 11 | 0 | 182 | 44.3 | 34.8 | 0.513-0.542 | 0.542 | 0.565-0.780 | 0.525 | -37.3 |

Segment-boundary adversary (logreg seg AUC):

- base: seg15 0.509, seg30 0.508, seg60 0.508
- den1: seg15 0.524, seg30 0.540, seg60 0.547
- win50: seg15 0.514, seg30 0.517, seg60 0.528
- off50: seg15 0.533, seg30 0.526, seg60 0.529

Tolerable single-band frontier (cap/min desc): win50-den1 338/min segmax 0.547 albmax 0.692, win50-nomatrix 253/min segmax 0.566 albmax 0.727, win50 169/min segmax 0.533 albmax 0.651, nomatrix 124/min segmax 0.557 albmax 0.733, win80 103/min segmax 0.540 albmax 0.686, off50 83/min segmax 0.556 albmax 0.704, phaseflip 83/min segmax 0.541 albmax 0.681, base 82/min segmax 0.543 albmax 0.680, off25 82/min segmax 0.535 albmax 0.720, matrix-strided 82/min segmax 0.537 albmax 0.665

## Multiband width/fft perm+balance (sim)

| variant | embed | decode(sim) | cap bits | cap/min | framed/min | signaware seg range | full seg range | album5u signaware | whole signaware |
|---|---|---|---|---|---|---|---|---|---|
| width-base12 | 6/6 | 6 | 2362 | 623.3 | 62.1 | 0.491-0.506 | 0.461-0.508 | 0.419 | 0.500 |
| width-bands4 | 6/6 | 6 | 716 | 197.3 | 62.1 | 0.521-0.573 | 0.558-0.561 | 0.743 | 0.611 |
| width-bands8 | 6/6 | 6 | 1562 | 420.7 | 62.1 | 0.501-0.556 | 0.506-0.575 | 0.918 | 0.528 |
| width-den1 | 6/6 | 6 | 4730 | 1248.6 | 62.1 | 0.503-0.530 | 0.514-0.534 | 0.588 | 0.472 |
| width-den3 | 6/6 | 6 | 1573 | 415.4 | 62.1 | 0.476-0.494 | 0.440-0.497 | 0.417 | 0.639 |
| width-den4 | 6/6 | 6 | 1178 | 310.7 | 62.1 | 0.474-0.521 | 0.499-0.527 | 0.639 | 0.611 |
| width-payload9 | 6/6 | 6 | 2362 | 623.3 | 41.4 | 0.504-0.563 | 0.508-0.552 | 0.416 | 0.472 |
| width-payload36 | 6/6 | 6 | 2362 | 623.3 | 103.5 | 0.468-0.576 | 0.485-0.562 | 0.137 | 0.583 |
| width-payload72 | 6/6 | 6 | 2362 | 623.3 | 186.3 | 0.554-0.689 | 0.563-0.692 | 0.917 | 0.556 |
| width-roundrobin | 6/6 | 6 | 2362 | 623.3 | 62.1 | 0.517-0.553 | 0.509-0.567 | 0.695 | 0.611 |
| width-bandmajor | 6/6 | 6 | 2362 | 623.3 | 62.1 | 0.456-0.489 | 0.458-0.507 | 0.221 | 0.500 |
| width-matrix32 | 6/6 | 6 | 1574 | 415.2 | 62.1 | 0.493-0.525 | 0.472-0.515 | 0.526 | 0.472 |
| width-phase1pair | 6/6 | 6 | 2362 | 623.9 | 62.2 | 0.510-0.554 | 0.512-0.561 | 0.583 | 0.583 |
| width-seg15 | 6/6 | 6 | 2362 | 623.3 | 62.1 | 0.460-0.509 | 0.477-0.513 | 0.581 | 0.500 |
| width-seg60 | 6/6 | 6 | 2362 | 623.3 | 62.1 | 0.495-0.575 | 0.483-0.580 | 0.385 | 0.500 |
| width-segoff75 | 6/6 | 6 | 2362 | 623.3 | 62.1 | 0.447-0.489 | 0.446-0.504 | 0.337 | 0.500 |
| width-den1-payload72 | 6/6 | 6 | 4730 | 1248.6 | 186.3 | 0.546-0.553 | 0.548-0.560 | 0.946 | 0.833 |
| width-den1-matrix32 | 6/6 | 6 | 3152 | 832.3 | 62.1 | 0.482-0.510 | 0.502-0.519 | 0.419 | 0.472 |
| width-bands8-den1-payload36 | 6/6 | 6 | 3128 | 842.2 | 103.5 | 0.474-0.509 | 0.485-0.524 | 0.504 | 0.500 |
| width-bands4-payload9 | 6/6 | 6 | 716 | 197.3 | 41.4 | 0.460-0.506 | 0.444-0.514 | 0.634 | 0.528 |
| fft-base12 | 6/6 | 6 | 2322 | 615.5 | 62.1 | 0.501-0.529 | 0.506-0.522 | 0.647 | 0.472 |
| fft-bands4 | 6/6 | 6 | 710 | 184.8 | 62.1 | 0.432-0.520 | 0.411-0.520 | 0.695 | 0.389 |
| fft-bands8 | 6/6 | 6 | 1557 | 404.6 | 62.1 | 0.476-0.503 | 0.472-0.509 | 0.631 | 0.556 |
| fft-den1 | 6/6 | 6 | 4650 | 1232.4 | 62.1 | 0.467-0.562 | 0.474-0.510 | 0.526 | 0.611 |
| fft-den3 | 6/6 | 6 | 1546 | 410.0 | 62.1 | 0.504-0.544 | 0.493-0.538 | 0.753 | 0.528 |
| fft-den4 | 6/6 | 6 | 1159 | 307.0 | 62.1 | 0.480-0.552 | 0.492-0.542 | 0.642 | 0.528 |
| fft-payload9 | 6/6 | 6 | 2322 | 615.5 | 41.4 | 0.506-0.520 | 0.507-0.508 | 0.505 | 0.444 |
| fft-payload36 | 6/6 | 6 | 2322 | 615.5 | 103.5 | 0.473-0.536 | 0.480-0.511 | 0.700 | 0.472 |
| fft-payload72 | 6/6 | 6 | 2322 | 615.5 | 186.3 | 0.548-0.676 | 0.541-0.673 | 0.808 | 0.528 |
| fft-roundrobin | 6/6 | 6 | 2322 | 615.5 | 62.1 | 0.514-0.530 | 0.520-0.540 | 0.837 | 0.556 |
| fft-bandmajor | 6/6 | 6 | 2322 | 615.5 | 62.1 | 0.533-0.535 | 0.490-0.536 | 0.755 | 0.500 |
| fft-matrix32 | 6/6 | 6 | 1547 | 410.3 | 62.1 | 0.505-0.547 | 0.503-0.540 | 0.556 | 0.444 |
| fft-phase1pair | 6/6 | 6 | 2321 | 616.1 | 62.2 | 0.499-0.518 | 0.502-0.517 | 0.700 | 0.500 |
| fft-seg15 | 6/6 | 6 | 2322 | 615.5 | 62.1 | 0.479-0.509 | 0.483-0.507 | 0.588 | 0.472 |
| fft-seg60 | 6/6 | 6 | 2322 | 615.5 | 62.1 | 0.440-0.525 | 0.444-0.515 | 0.415 | 0.472 |
| fft-segoff75 | 6/6 | 6 | 2322 | 615.5 | 62.1 | 0.463-0.489 | 0.466-0.489 | 0.361 | 0.472 |
| fft-den1-payload72 | 6/6 | 6 | 4650 | 1232.4 | 186.3 | 0.539-0.562 | 0.540-0.577 | 0.918 | 0.639 |
| fft-den1-matrix32 | 6/6 | 6 | 3100 | 821.4 | 62.1 | 0.513-0.581 | 0.516-0.550 | 0.810 | 0.500 |
| fft-bands8-den1-payload36 | 6/6 | 6 | 3120 | 810.8 | 103.5 | 0.434-0.522 | 0.442-0.524 | 0.836 | 0.528 |
| fft-bands4-payload9 | 6/6 | 6 | 710 | 184.8 | 41.4 | 0.498-0.542 | 0.502-0.539 | 0.807 | 0.583 |

Tolerable multiband frontier (cap/min desc): width-den1 1249/min segmax 0.534 alb 0.588, fft-den1 1232/min segmax 0.562 alb 0.526, width-bands8-den1-payload36 842/min segmax 0.524 alb 0.504, width-den1-matrix32 832/min segmax 0.519 alb 0.419, width-phase1pair 624/min segmax 0.561 alb 0.583, width-base12 623/min segmax 0.508 alb 0.419, width-payload9 623/min segmax 0.563 alb 0.416, width-payload36 623/min segmax 0.576 alb 0.137, width-roundrobin 623/min segmax 0.567 alb 0.695, width-bandmajor 623/min segmax 0.507 alb 0.221, width-seg15 623/min segmax 0.513 alb 0.581, width-seg60 623/min segmax 0.580 alb 0.385, width-segoff75 623/min segmax 0.504 alb 0.337, fft-phase1pair 616/min segmax 0.518 alb 0.700, fft-base12 616/min segmax 0.529 alb 0.647, fft-payload9 616/min segmax 0.520 alb 0.505, fft-payload36 616/min segmax 0.536 alb 0.700, fft-seg15 616/min segmax 0.509 alb 0.588, fft-seg60 616/min segmax 0.525 alb 0.415, fft-segoff75 616/min segmax 0.489 alb 0.361, width-den3 415/min segmax 0.497 alb 0.417, width-matrix32 415/min segmax 0.525 alb 0.526, fft-matrix32 410/min segmax 0.547 alb 0.556, fft-bands8 405/min segmax 0.509 alb 0.631, width-den4 311/min segmax 0.527 alb 0.639, fft-den4 307/min segmax 0.552 alb 0.642, width-bands4 197/min segmax 0.573 alb 0.743, width-bands4-payload9 197/min segmax 0.514 alb 0.634, fft-bands4 185/min segmax 0.520 alb 0.695

Bounds: single n=17-18 embed/track variants, multiband n=6 sim; LOTO, fixed hyperparams, adversary-scoped lower bounds; album CIs overlap; no CNN adversary; multiband null unmeasured in sim rows; capacity/min is slot capacity, framed/min is payload actually embedded. No LSB schemes.
