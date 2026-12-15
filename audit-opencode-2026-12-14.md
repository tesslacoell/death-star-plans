# Independent audit (OpenCode), 2026-12-14

Auditor read the full staged directory: spec, five reports, deathstar.py,
rancor.py. Verdict summary (full text in conversation record):

- Spec faithfully implemented in both files: windowing, statistics,
  thresholding, chaff, HMAC keyed selection, framing, embedding mechanics.
- Empirical conclusions valid within measured bounds:
  - Differential weak/strong trivially detectable, AUC 1.000 held-out.
  - Guard-none variants near chance (0.541-0.548) at robustness cost.
  - Rancor lukeskywalker AUC 0.570, small sample, indicative.
  - MP3 320k survival real for differential weak ratio 1.5 and rancor
    bobafett joint stereo; not guaranteed across bitrates/codecs.
  - Audibility verdicts subjective, reported honestly as such.
- One overstated conclusion corrected: album payload ~1.5-6 KB measured
  (10-15 tracks), not ~10 KB.
- No bugs found invalidating reported results. Main engineering risks:
  candidate-set drift under transform (dominant MP3 failure mode), no
  differential gain-search decoder, rancor accumulating-gain repair loop
  convergence, duplicated framing helpers between files, unframe
  trailing-partial-byte fragility.
- Correction to audit itself: threshold strong AUC 0.754 is not the
  stealthiest measured; guard-none/darthvader 0.541 is. Threshold strong
  is the stealthiest robust variant.
