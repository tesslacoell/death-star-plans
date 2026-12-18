# Sith window-size break point below win50 (2026-12-17)

Real embeds, 18 carriers, fresh 18 B payload+key/track paired (param-sweep protocol), density 2, matrix+balance+chaff. Known-geometry rich+sign-aware seg30 LOTO logreg/rf/extratrees/hgb; whole logreg; album5 unpaired. Null dB is an audibility proxy only, not an ABX result. Tolerable threshold carried from param sweep: segment max-classifier AUC <= 0.60 and album5 unpaired <= 0.75.

| variant | embed | decode | wrong-key | cap bits med | cap/min | framed/min | seg30 AUC range | seg max | album5u range | album5u max | whole LR | null dB med | median duration s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| win15 | 18/18 | 18 | 0 | 2174 | 543.8 | 54.4 | 0.500-0.514 | 0.514 | 0.495-0.550 | 0.550 | 0.498 | -42.4 | 238.3 |
| win25 | 18/18 | 18 | 0 | 1288 | 333.2 | 54.4 | 0.502-0.523 | 0.523 | 0.503-0.618 | 0.618 | 0.517 | -40.4 | 238.3 |
| win35 | 18/18 | 18 | 0 | 871 | 238.8 | 54.4 | 0.504-0.510 | 0.510 | 0.515-0.553 | 0.553 | 0.520 | -38.8 | 238.3 |
| win40 | 18/18 | 18 | 0 | 736 | 207.8 | 54.4 | 0.504-0.522 | 0.522 | 0.515-0.581 | 0.581 | 0.531 | -38.2 | 238.3 |
| win50 | 18/18 | 18 | 0 | 579 | 168.6 | 54.4 | 0.517-0.533 | 0.533 | 0.550-0.651 | 0.651 | 0.532 | -36.9 | 238.3 |
| win65 | 18/18 | 18 | 0 | 446 | 127.5 | 54.4 | 0.497-0.547 | 0.547 | 0.467-0.732 | 0.732 | 0.529 | -36.8 | 238.3 |

Bounds: n=18 carriers (fewer embedded where capacity refuses, if any); LOTO, fixed hyperparameters, adversary-scoped lower bounds; album CIs overlap; no CNN adversary; payload fixed at 18 B so framed/min is constant across windows and capacity/min is slot capacity, not filled stealth payload. Smaller windows raise slot capacity; whether filled payload at that capacity stays tolerable is a separate fill test. Null dB audibility proxy only.
