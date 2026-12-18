# Sith payload-fill break at small windows (2026-12-17)

Real embeds, 18 carriers, fresh payload+key/track paired (param-sweep/window-break protocol), density 2, matrix+balance+chaff. Known-geometry rich+sign-aware seg30 LOTO logreg/rf/extratrees/hgb; whole logreg; album5 unpaired. Null dB is an audibility proxy only, not ABX. Tolerable threshold carried from param sweep: segment max-classifier AUC <= 0.60 and album5 unpaired <= 0.75. Survivability measured as bound only elsewhere; not optimized or hardened here.

| variant | embed | decode | wrong-key | cap bits med | cap/min | framed bits | framed/min | fill med | seg30 AUC range | seg max | album5u range | album5u max | whole LR | null dB med | median duration s | tolerable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| win7.5-payload18 | 18/18 | 18 | 0 | 4011 | 1013.2 | 216 | 54.4 | 0.05 | 0.504-0.518 | 0.518 | 0.522-0.605 | 0.605 | 0.517 | -45.1 | 238.3 | yes |
| win10-payload18 | 18/18 | 18 | 0 | 3155 | 792.7 | 216 | 54.4 | 0.07 | 0.492-0.508 | 0.508 | 0.435-0.529 | 0.529 | 0.508 | -43.4 | 238.3 | yes |
| win7.5-payload36 | 18/18 | 18 | 0 | 4011 | 1013.2 | 360 | 90.7 | 0.09 | 0.506-0.529 | 0.529 | 0.525-0.759 | 0.759 | 0.542 | -41.8 | 238.3 | no |
| win7.5-payload72 | 18/18 | 18 | 0 | 4011 | 1013.2 | 648 | 163.2 | 0.16 | 0.503-0.544 | 0.544 | 0.515-0.783 | 0.783 | 0.556 | -38.7 | 238.3 | no |
| win7.5-payload144 | 18/18 | 18 | 0 | 4011 | 1013.2 | 1224 | 308.2 | 0.31 | 0.501-0.544 | 0.544 | 0.504-0.771 | 0.771 | 0.579 | -35.8 | 238.3 | no |
| win10-payload36 | 18/18 | 18 | 0 | 3155 | 792.7 | 360 | 90.7 | 0.11 | 0.499-0.506 | 0.506 | 0.498-0.531 | 0.531 | 0.502 | -40.8 | 238.3 | yes |
| win10-payload72 | 18/18 | 18 | 0 | 3155 | 792.7 | 648 | 163.2 | 0.21 | 0.503-0.515 | 0.515 | 0.523-0.605 | 0.605 | 0.532 | -37.8 | 238.3 | yes |
| win10-payload144 | 18/18 | 18 | 0 | 3155 | 792.7 | 1224 | 308.2 | 0.39 | 0.522-0.543 | 0.543 | 0.583-0.733 | 0.733 | 0.542 | -35.3 | 238.3 | yes |
| win15-payload36 | 18/18 | 18 | 0 | 2174 | 543.8 | 360 | 90.7 | 0.17 | 0.496-0.506 | 0.506 | 0.471-0.564 | 0.564 | 0.526 | -39.4 | 238.3 | yes |
| win15-payload72 | 18/18 | 18 | 0 | 2174 | 543.8 | 648 | 163.2 | 0.30 | 0.513-0.518 | 0.518 | 0.539-0.607 | 0.607 | 0.517 | -37.0 | 238.3 | yes |
| win15-payload144 | 18/18 | 18 | 0 | 2174 | 543.8 | 1224 | 308.2 | 0.56 | 0.508-0.525 | 0.525 | 0.522-0.622 | 0.622 | 0.532 | -34.1 | 238.3 | yes |
| win25-payload36 | 18/18 | 18 | 0 | 1288 | 333.2 | 360 | 90.7 | 0.28 | 0.472-0.522 | 0.522 | 0.395-0.650 | 0.650 | 0.545 | -38.0 | 238.3 | yes |
| win25-payload72 | 18/18 | 18 | 0 | 1288 | 333.2 | 648 | 163.2 | 0.50 | 0.507-0.529 | 0.529 | 0.551-0.637 | 0.637 | 0.551 | -34.9 | 238.3 | yes |
| win25-payload144 | 11/18 | 11 | 0 | 1288 | 333.2 | 1224 | 287.2 | 0.90 | 0.511-0.522 | 0.522 | 0.539-0.602 | 0.602 | 0.599 | -32.4 | 238.3 | yes |
| win35-payload36 | 18/18 | 18 | 0 | 871 | 238.8 | 360 | 90.7 | 0.41 | 0.478-0.500 | 0.500 | 0.416-0.549 | 0.549 | 0.508 | -35.8 | 238.3 | yes |
| win35-payload72 | 17/18 | 17 | 0 | 871 | 238.8 | 648 | 161.8 | 0.74 | 0.493-0.513 | 0.513 | 0.498-0.594 | 0.594 | 0.552 | -33.5 | 238.3 | yes |
| win35-payload144 | 1/18 | 1 | 0 | 871 | 238.8 | 1224 | 247.3 | 0.98 | - | - | - | - | - | -34.1 | 238.3 | n/a |

Bounds: n=18 carriers (fewer embedded where capacity refuses); AUCs on embedded subset only; LOTO, fixed hyperparameters, adversary-scoped lower bounds; album CIs overlap; no CNN adversary; known geometry. Capacity/min is slot capacity; framed/min and fill are the filled stealth payload. Null dB audibility proxy only.
