#!/usr/bin/env python3
"""Summarize param-sweep-results.json -> PARAM-SWEEP-2026-12-17.md
Frontier: capacity bits/min vs seg AUC (max clf), album5 unpaired,
null, decode. Tolerable = seg max <=0.60 and album5u <=0.75 (stated,
arbitrary-but-explicit; raw numbers in table for re-thresholding)."""
import json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(HERE, "param-sweep-results.json")))

def rng(vals):
    vals = [v for v in vals if v is not None]
    return f"{min(vals):.3f}-{max(vals):.3f}" if vals else "-"

lines = ["# Sith parameter sweep: capacity/min vs AUC frontier "
         "(2026-12-17)", "",
         "Single-band: real embeds, 18 carriers, fresh payload+key/track "
         "paired. Multiband: series sim validated vs real permfix, "
         "6 tracks. Tolerable (explicit, re-threshold from raw): "
         "seg max-clf AUC <= 0.60 and album5 unpaired <= 0.75.", ""]

s = d["sith"]
lines += ["## Single-band sith", "",
          "| variant | embed | decode | wrong-key | cap bits | "
          "cap/min | framed/min | seg30 AUC range | seg max | "
          "album5u range | whole LR | null dB |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
frontier = []
for name, r in s["summary"].items():
    auc = s["auc"].get(name, {})
    seg = [auc["seg30"][c]["auc_pooled"] for c in auc.get("seg30", {})]
    agg = s["aggregation"].get(name, {})
    alb = []
    for c, a in agg.items():
        try:
            alb.append(a["album_5"]["auc_unpaired"])
        except Exception:
            pass
    whole = auc.get("whole", {}).get("logreg", {}).get("auc_pooled")
    capmin = r["capacity_bits_per_min_all_median"]
    segmax = max(seg) if seg else None
    albmax = max(alb) if alb else None
    tol = (segmax is not None and segmax <= 0.60
           and (albmax is None or albmax <= 0.75)
           and r["decode_exact"] == r["n_embed"] and r["n_embed"] >= 15)
    frontier.append((name, capmin, segmax, albmax, tol,
                     r["framed_bits_per_min_median"]))
    lines.append(
        f"| {name} | {r['n_embed']}/{r['n_tracks']} | "
        f"{r['decode_exact']} | {r['wrong_key_decode']} | "
        f"{r['capacity_bits_median']:.0f} | {capmin:.1f} | "
        f"{r['framed_bits_per_min_median']:.1f} | {rng(seg)} | "
        f"{segmax:.3f} | {rng(alb)} | "
        f"{whole:.3f} | {r['null_db_median']:.1f} |"
        if seg and whole is not None and r["null_db_median"] is not None
        else f"| {name} | {r['n_embed']}/{r['n_tracks']} | "
             f"{r['decode_exact']} | {r['wrong_key_decode']} | - | "
             f"{capmin:.1f} | - | - | - | - | - | - |")
lines += ["", "Segment-boundary adversary (logreg seg AUC):", ""]
for name in ("base", "den1", "win50", "off50"):
    auc = s["auc"].get(name, {})
    row = {sc: auc[sc]["logreg"]["auc_pooled"]
           for sc in ("seg15", "seg30", "seg60") if sc in auc}
    lines.append(f"- {name}: " + ", ".join(
        f"{k} {v:.3f}" for k, v in row.items()))
tol_rows = [f for f in frontier if f[4]]
tol_rows.sort(key=lambda f: -f[1])
lines += ["", "Tolerable single-band frontier (cap/min desc): "
          + ", ".join(f"{n} {c:.0f}/min segmax {sm:.3f} albmax "
                      f"{am:.3f}" if am else f"{n} {c:.0f}/min"
                      for n, c, sm, am, _, _ in tol_rows), ""]

lines += ["## Multiband width/fft perm+balance (sim)", "",
          "| variant | embed | decode(sim) | cap bits | cap/min | "
          "framed/min | signaware seg range | full seg range | "
          "album5u signaware | whole signaware |",
          "|---|---|---|---|---|---|---|---|---|---|"]
mb_frontier = []
for name, e in d.get("multiband", {}).items():
    rows = [r for r in e["rows"] if r.get("embed_ok")]
    if not rows:
        lines.append(f"| {name} | 0/6 | - | - | - | - | - | - | - | - |")
        continue
    cap = float(np.median([r["capacity_bits"] for r in rows]))
    capmin = float(np.median([r["capacity_bits"] / (r["duration_s"] / 60)
                               for r in rows]))
    frmin = float(np.median([r["framed_bits"] / (r["duration_s"] / 60)
                              for r in rows]))
    dec = sum(1 for r in rows if r.get("decode_ok"))
    sa = [e["auc_seg"][f"signaware_{c}"]["auc"]
          for c in ("logreg", "rf", "hgb")
          if f"signaware_{c}" in e["auc_seg"]]
    fu = [e["auc_seg"][f"full_{c}"]["auc"]
          for c in ("logreg", "rf", "hgb") if f"full_{c}" in e["auc_seg"]]
    alb = e["album"].get("signaware", {}).get("album_5", {}) \
        .get("auc_unpaired")
    whole = e["auc_whole"].get("signaware_logreg", {}).get("auc")
    segmax = max(sa + fu) if sa or fu else None
    tol = (segmax is not None and segmax <= 0.60
           and (alb is None or alb <= 0.75) and dec == len(rows))
    mb_frontier.append((name, capmin, segmax, alb, tol, frmin))
    lines.append(
        f"| {name} | {len(rows)}/6 | {dec} | {cap:.0f} | {capmin:.1f} | "
        f"{frmin:.1f} | {rng(sa)} | {rng(fu)} | "
        f"{alb:.3f} | {whole:.3f} |" if alb is not None
        and whole is not None else
        f"| {name} | {len(rows)}/6 | {dec} | {cap:.0f} | {capmin:.1f} | "
        f"{frmin:.1f} | {rng(sa)} | {rng(fu)} | - | - |")
tol_mb = sorted([f for f in mb_frontier if f[4]], key=lambda f: -f[1])
lines += ["", "Tolerable multiband frontier (cap/min desc): "
          + ", ".join(f"{n} {c:.0f}/min segmax {sm:.3f} alb {am:.3f}"
                      if am else f"{n} {c:.0f}/min"
                      for n, c, sm, am, _, _ in tol_mb), "",
          "Bounds: single n=17-18 embed/track variants, multiband n=6 "
          "sim; LOTO, fixed hyperparams, adversary-scoped lower bounds; "
          "album CIs overlap; no CNN adversary; multiband null "
          "unmeasured in sim rows; capacity/min is slot capacity, "
          "framed/min is payload actually embedded. No LSB schemes."]
open(os.path.join(HERE, "PARAM-SWEEP-2026-12-17.md"), "w").write(
    "\n".join(lines) + "\n")
print("\n".join(lines))
