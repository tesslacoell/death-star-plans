# OpenCode findings/code review — 2026-12-17

Scope: completed findings and code updates reviewed for merge into the
public tree. One excluded result file was not read or used.

## Merged

- FFT amplitude-band channel in `deathstar.py`: `--scheme fft`,
  `--bands`, `--floor-hz`, `--order`, `--fft-channels {max,per,mid}`,
  presets `fft-jabba`, `fft-bobafett`, `fft-lukeskywalker`,
  `fft-lukeskywalker-per`, FB1 framing.
- Sign-preservation options (`--sign-chaff`, `--codeword-balance`,
  `--matrix-embedding`) accepted for width multiband.
- Prior-scheme window retest and randomized-interactions findings were
  already merged/scored in the public tree; no duplicate copy added.

## Discrepancies fixed

1. Combined/mid FFT encode duplicated encoded mono into L and R,
   destroying stereo. Partial embed checks showed nulls around
   −8 to −11 dB on one stereo carrier versus about −50 dB per-channel,
   exposing the bug. Fixed by adding only the embed delta to each
   channel; side signal is preserved exactly and mean-channel decode
   is unchanged.
2. Per-channel FFT was described as independent carriers. It carries
   the same framed payload redundantly in L/R with sub-keys; capacity
   is not doubled. README corrected.
3. README channel-count and blanket FFT null claims were inconsistent/
   unsupported across configurations. Corrected to four encoding paths
   and configuration-dependent null bounds.
4. Local execution/directory material was removed from README; results
   and bounds only.

## Incomplete / not findings

- Multiband-window embeds completed, adversary analysis/report not
  completed at review time: unscored, no stealth claim.
- FFT window/band/channel embed check was partial (18 checks, all
  decode-ok, two carriers, one window/band subset) and pre-dated the
  stereo-delta fix for combined mode: functional smoke evidence only,
  not an adversary result.
- Width window sweep had partial output and no completed result table:
  not reported.
- Filter-order adversary analysis was still running at review time:
  not reported here.
- New FFT presets: unscored/provisional missing all worst-adversary
  scoring cells; ABX unmeasured.

## Bounds

Embed/decode, capacity, and null do not establish stealth. Stealth
claims require worst-adversary segment/album/whole/max-segment/
transfer/unknown-geometry cells under the scoring system, with
coverage stated. Survivability remains a measured bound, not a
hardening claim.
