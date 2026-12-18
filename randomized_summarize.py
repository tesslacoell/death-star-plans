#!/usr/bin/env python3
"""Summarize randomized_interactions results into report markdown."""
import json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(
    HERE, "randomized-interactions-results.json")))
rows = d["rows"]; pred = d["predictive"]
for r in rows:
    adv = r.get("adversary", {})
    r["_seg"] = adv.get("seg_max")
    r["_alb"] = adv.get("album", {}).get("album5_unpaired")
usable = [r for r in rows if r["_seg"] is not None and r["n_embed"] >= 3]
def fmt(v, n=3):
    return "—" if v is None else f"{v:.{n}f}"
def cfg_str(r):
    if r["arm"] == "dynamics":
        lam = "none" if r["chaff_lambda"] is None else f"{r['chaff_lambda']:.2g}"
        return (f"win{r['win_ms']:.0f} den{r['density_den']} λ{lam} "
                f"{r['payload_bytes']}B matrix={int(r['matrix'])} "
                f"bal={int(r['balance'])}")
    return (f"{r['channel']}{r['bands']}-o{r['order']} "
            f"den{r['density_den']} chaff{r['chaff_frac']:.2f} "
            f"{r['payload_bytes']}B matrix={int(r['matrix'])}")
lines = []
lines.append("# Randomized interaction sweep — 2026-12-17\n")
lines.append(
    "Latin-hypercube randomized configurations: 48 dynamics (real "
    "sith embeds, 18 carriers, fresh payload+key/track/config) + "
    "72 multiband width/FFT perm+balance (series sim on cached clean "
    "geometry, 6 carriers, win100). Parameters randomized jointly: "
    "window, density, chaff, payload, bands, filter order, matrix, "
    "balance. Adversary per config: known-geometry series sign-aware "
    "+ full features, seg30 LOTO logreg/RF/HGB, whole logreg, "
    "album-5 unpaired. Tolerable = seg AUC ≤0.60 and album5 ≤0.75.\n")
for arm in ("dynamics", "multiband"):
    a = [r for r in rows if r["arm"] == arm]
    u = [r for r in usable if r["arm"] == arm]
    tol = [r for r in u if r["_seg"] <= 0.60 and
           (r["_alb"] is None or r["_alb"] <= 0.75)]
    lines.append(f"## {arm}\n")
    lines.append(
        f"- configs {len(a)}, usable (≥3 embeds + AUC) {len(u)}, "
        f"tolerable {len(tol)}/{len(u)}")
    lines.append(
        f"- embed fit median {np.median([r['n_embed'] for r in a]):.0f}"
        f"/{a[0]['n_tracks']}, decode exact total "
        f"{sum(r['decode_exact'] for r in a)}/"
        f"{sum(r['n_embed'] for r in a)} embedded, wrong-key "
        f"{sum(r['wrong_key_decode'] or 0 for r in a)}")
    if u:
        lines.append(
            f"- seg AUC median {np.median([r['_seg'] for r in u]):.3f} "
            f"range {min(r['_seg'] for r in u):.3f}–"
            f"{max(r['_seg'] for r in u):.3f}; album5 median "
            f"{np.nanmedian([r['_alb'] for r in u]):.3f} range "
            f"{np.nanmin([r['_alb'] for r in u]):.3f}–"
            f"{np.nanmax([r['_alb'] for r in u]):.3f}")
        lines.append(
            f"- framed bits/min median "
            f"{np.median([r['framed_per_min'] for r in u]):.1f}, "
            f"tolerable max framed/min "
            f"{max([r['framed_per_min'] for r in tol], default=float('nan')):.1f}")
    lines.append("\nBest tolerable by framed bits/min:\n")
    lines.append("| config | params | embed | framed/min | cap/min | "
                 "seg AUC | album5 | null dB |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in sorted(tol, key=lambda r: -r["framed_per_min"])[:8]:
        lines.append(
            f"| {r['id']} | {cfg_str(r)} | {r['n_embed']}/{r['n_tracks']} "
            f"| {r['framed_per_min']:.1f} | {r['capacity_per_min']:.0f} "
            f"| {r['_seg']:.3f} | {fmt(r['_alb'])} "
            f"| {fmt(r['null_db_median'],1)} |")
    lines.append("\nWorst segment AUC:\n")
    lines.append("| config | params | embed | framed/min | seg AUC | "
                 "album5 | null dB |")
    lines.append("|---|---|---|---|---|---|---|")
    for r in sorted(u, key=lambda r: -r["_seg"])[:5]:
        lines.append(
            f"| {r['id']} | {cfg_str(r)} | {r['n_embed']}/{r['n_tracks']} "
            f"| {r['framed_per_min']:.1f} | {r['_seg']:.3f} "
            f"| {fmt(r['_alb'])} | {fmt(r['null_db_median'],1)} |")
    lines.append("")
lines.append("## Predictive model validation\n")
lines.append(f"Usable configs {pred['n_usable']}, train {pred['n_train']}, "
             f"held-out test {pred['n_test']} (stratified by arm). "
             "Features: arm/channel, log window/density/payload/bands, "
             "chaff, order, matrix, balance, log capacity/framed per "
             "min, fill fraction.\n")
lines.append("| target | model | test MAE | test R² | 5-fold CV MAE | "
             "CV R² |")
lines.append("|---|---|---|---|---|---|")
for t, models in pred["targets"].items():
    for m, v in models.items():
        lines.append(f"| {t} | {m} | {v['test_mae']:.3f} | "
                     f"{v['test_r2']:.2f} | {v['cv_mae']:.3f} | "
                     f"{v['cv_r2']:.2f} |")
lines.append(f"\nBreak prevalence (seg>0.60 or album>0.75) "
             f"{pred['break']['prevalence']:.2f}; held-out break AUC "
             f"from predicted seg AUC "
             f"{fmt(pred['break']['auc_seg_pred'])}.\n")
lines.append("Permutation importance (seg AUC, held-out, ΔMAE):\n")
for k, v in sorted(pred["permutation_importance_seg"].items(),
                   key=lambda kv: -kv[1]):
    lines.append(f"- {k}: {v:+.4f}")
lines.append("\nInteraction strength (two-way partial-dependence "
             "residual RMS, ExtraTrees seg model):\n")
for k, v in sorted(pred["interactions"].items(),
                   key=lambda kv: -kv[1]["interaction_rms"]):
    lines.append(f"- {k}: RMS {v['interaction_rms']:.4f}, "
                 f"PD range {v['pd_range']:.3f}")
lines.append("\n## Bounds\n")
lines.append(
    "- Dynamics AUCs are series-feature adversaries (sign-aware/full), "
    "not the rich boundary/spectral/xchan suite; comparable within "
    "this sweep, lower bounds vs stronger adversaries.\n"
    "- Multiband rows are series sim (validated vs real permfix in "
    "prior sweeps), win100 cached geometry; window interaction for "
    "multiband unmeasured here. Multiband null is flip-energy "
    "estimate calibrated to real permfix base; decode is "
    "construction decode, wrong-key unmeasured for sim. Matrix "
    "multiband sim uses shipped key internally.\n"
    "- Filter order varies only for width8 (cached clean series); "
    "other geometries order12. Bands in sim drop first cached band "
    "row, matching param_sweep convention.\n"
    "- Configs embedding on <3 carriers have no AUC; capacity "
    "refusal is itself a break outcome. Album AUC n=6 multiband / "
    "variable dynamics embed count, CIs overlap. No CNN adversary.\n"
    "- Predictive model is interpolation inside the randomized "
    "design box, not extrapolation; held-out MAE is the honest "
    "prediction error.\n")
lines.append("\nGraphs: graphs/randomized-capacity-auc.png, "
             "graphs/randomized-interactions.png, "
             "graphs/randomized-pred-vs-obs.png, "
             "graphs/randomized-album-null.png. "
             "Data: randomized-interactions.csv, "
             "randomized-interactions-results.json.\n")
out = "\n".join(lines)
open(os.path.join(HERE, "RANDOMIZED-INTERACTIONS-2026-12-17.md"),
     "w").write(out)
print(out)
