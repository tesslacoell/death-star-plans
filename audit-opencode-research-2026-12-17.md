# OpenCode audit note — research arm, 2026-12-17

Independent audit of the research-arm reasoning, statistics,
and code paths behind the 2026-12-17 adversary results
(`reasoning-statistics-2026-12-17.md` and the README measured
results). This note records how that audit is run; findings
are reported against the claims, with suggested fixes
described, not applied silently.

Scope: research material only.

## Rules

1. **Audit-only.** No code changes, no document edits, no
   re-embeds that overwrite existing results, no preset or
   default changes. Findings and suggested fixes are reported;
   nothing is applied without the maintainer's explicit
   go-ahead on that fix.
2. **Multiple models, independently.** Each model audits the
   same packet alone. No model reads another model's findings,
   prompts, or intermediate notes until its own first-pass
   report is complete and locked (timestamped, unedited
   thereafter; corrections go in a dated addendum). Convergence
   between independent reports is evidence; divergence is a
   finding, not a problem to average away.
3. **Check and report; do not kill.** If a run is in progress,
   auditors do not stop or restart it. Diagnosis is the
   auditor's job; the kill decision is the maintainer's.
4. **Measured means measured.** The width/FFT all-schemes suite
   landed 2026-12-17 and is audited as measured (shipped
   band-major presets). Cells no suite measured — e.g.
   width/FFT perm+balance under rich/album adversaries, sparse
   carriers, decoy payloads, book keys — must never be stated
   as results.

## Audit packet

- `reasoning-statistics-2026-12-17.md` (primary claims document)
- README measured-results sections, including the 2026-12-17
  stronger-adversaries section, cross-checked for stale claims
  the newer arms supersede
- `deathstar.py` as shipped in this repo (jitter options
  default OFF; presets unchanged)
- The dated adversary reports behind the reasoning document
  (synthesis, jitter, perm+balance+floor, classifier/processing
  slices, rich/sign-aware suites, moff/grandmoff,
  per-channel/mono, width/FFT all-schemes), with results JSON
  where published

Each report records the exact commit hash audited, model
name/version, date, what was actually read vs skimmed, and
what was re-derived by running read-only checks vs taken from
reports. A claim checked only by reading the report that
asserts it is marked as such — that is traceability, not
verification. Spot re-derivation is encouraged where cheap and
read-only (recompute an AUC from a results JSON, re-check
capacity arithmetic, re-run a null from cached scores).

## What is audited

- **Claim-to-number traceability.** Every number traces to a
  named source cell. Flag rounding across a boundary that
  changes meaning, harness cells stated as shipped, paired
  album stated where unpaired is meant, simulation stated
  where real embed is meant, segment stated where album is
  the honest scale. Headline cells include: sith stereo seg
  ET 0.560 / album5 unpaired ~0.70; fix32 album 0.821;
  chaff-jitter album RF 0.732 -> 0.656, param-jitter OFF;
  width sign-aware 0.679 -> 0.495 with perm+balance+floor,
  whole 0.944 -> 0.444; fft 0.611 -> 0.533, whole residual
  0.611; width/FFT fresh18 lukeskywalker12 sign-aware LR
  0.621/0.731, rich HGB 0.678/0.886, fft-stealth sign-aware
  ~0.70-0.73 seg; per-channel shipped sign-aware seg
  0.743/0.761, album 0.998/1.000; sith_mono seg 0.518-0.532,
  album 0.638/0.664, HGB inversion; moff/grandmoff seg
  0.98-1.00, album 1.000.
- **Statistics.** Leave-one-track-out integrity (no held-out
  information in training, scaling, calibration, or parameter
  selection); track-cluster bootstrap, not segment resampling;
  permutation/label-swap null construction; multiplicity and
  selection effects, including capacity-exclusion bias;
  AUC < 0.5 reported as signal (inversion), never as stealth;
  aggregation math and paired vs unpaired definitions;
  simulation-vs-real validation and upper-bound labels;
  feature-budget asymmetry disclosed in cross-lane comparisons.
- **Code paths: shipped vs harness.** Which encoder produced
  the measured embeds, per scheme — in particular the
  per-channel shipped-vs-harness gap (agreement term inert as
  shipped), fix32/sith construction, jitter seeding/domain
  separation and defaults OFF, perm+balance slot permutation
  and candidate-drift mechanism, mono fold-first construction,
  threshold re-derivation, density-1 key removal, and
  determinism/provenance of results.
- **Reasoning-only sections.** Sparse-carrier pilot, decoy
  payloads, and book keys are audited as design analysis, not
  results; any sentence that reads as a measurement is a
  finding. Capacity/stealth frontier arithmetic is checked.
- **Language and claim discipline.** Unscoped stealth language
  ("invisible", "undetectable", "near chance" without
  adversary and n) is listed with file/line. Failures and
  unmeasured cells must be complete against the source reports.

## Finding format

One entry per finding: ID, severity (blocker / major / minor /
note), exact claim quoted, source file and commit, evidence
(read / recomputed / code-traced), expected vs observed,
impact, suggested fix (described, not applied), confidence.
Each report also lists checks that passed and what was not
audited and why. Blockers affecting a quotable number are
reported as soon as found, not held for the final report.
