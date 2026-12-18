#!/usr/bin/env python3
"""Summarize window-retest-results.json with worst-adversary stealth scoring."""
import csv, json, os
HERE=os.path.dirname(os.path.abspath(__file__))
D=json.load(open(os.path.join(HERE,"window-retest-results.json")))
def fold(x): return max(x,1-x)
def classify(S,W,A):
    if S is None: return "unscored"
    if S>0.75 or (W is not None and W>0.85) or (A is not None and A>0.97): return "E_p"
    if S>0.60: return "D_p"
    if S<=0.55 and (W is None or W<=0.60) and (A is None or A<=0.65): return "A_p"
    if S<=0.60 and (W is None or W<=0.65) and (A is None or A<=0.75): return "B_p"
    return "C_p"
rows=[]
for name,s in D["summary"].items():
    a=D["auc"].get(name,{})
    S=max((fold(v["auc_pooled"]) for v in a.get("seg30",{}).values()),default=None)
    W=max((fold(v["auc_pooled"]) for v in a.get("whole",{}).values()),default=None)
    A=max((fold(v["album_5"]["auc_unpaired"]) for v in D["aggregation"].get(name,{}).values()),default=None)
    risks=[]
    if S is not None: risks.append((2*S-1)/0.20)
    if W is not None: risks.append((2*W-1)/0.30)
    if A is not None: risks.append((2*A-1)/0.50)
    sri=100*max(risks)+5*sum(min(r,2) for r in risks)/len(risks) if risks else None
    rows.append(dict(variant=name,scheme=s["scheme"],win_ms=s["win_ms"],embed=f'{s["n_embed"]}/{s["n_tracks"]}',decode_exact=s["decode_exact"],wrong_key=s["wrong_key_decode"],slot_bits_min=s["capacity_bits_per_min_median"],framed_bits_min=s["framed_bits_per_min_median"],null_db=s["null_db_median"],segment_auc=S,whole_auc=W,album5_auc=A,stealth_class=classify(S,W,A),coverage="3/6 Partial" if S is not None else "0/6",sri=sri,quant16=s["survive"]["quant16"],gain_m6=s["survive"]["gain_m6"],mono=s["survive"]["mono"]))
with open(os.path.join(HERE,"window-retest-summary.csv"),"w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def fmt(x,n=3): return "—" if x is None else f"{x:.{n}f}"
lines=["# Prior-scheme window retest — 2026-12-17","",
"Retest of prior schemes at 15/25/100 ms windows. This is the dynamics/width/classic-method retest only; no 15 ms sith-multiband test is included.",
"",
"## Protocol","",
"- 18 carriers, fresh 18 B payload + fresh key per track (per-lane payload/key for per-channel variants).",
"- Known-geometry rich/sign-aware features; segment = worst folded pooled AUC over logreg/RF/ExtraTrees/HGB, 30 s leave-one-track-out.",
"- Whole = folded whole-track logreg AUC. Album = worst folded album-5 unpaired AUC over the four segment classifiers.",
"- Stealth class/SRI per `STEALTH-SCORING-2026-12-17.md`: worst adversary, never average. Coverage is 3/6 Partial (S/W/A); max-segment, transfer, and unknown-geometry cells are missing, so every class is provisional (`_p`).",
"- Null, survival, decode, and wrong-key counts are separate axes and do not raise stealth class.",
"- Runtime recorded in results JSON: %.1f s."%D["runtime_s"],"",
"## Headline bounds","",
"- Small windows rescue several prior schemes at fixed 18 B: darthvader, fix32, sith, lukeskywalker1, and per-channel variants reach A_p at win15; fix32/sith/lukeskywalker1 also reach A_p at win25.",
"- Win100 remains the exposed regime for most prior schemes: only fix32 (B_p) and sith (B_p) stay tolerable; darthvader and lukeskywalker1 are D_p, per-channel and classic methods E_p.",
"- Robust/capacity presets (stormtrooper, grandmoff, moff, moff_mid, jabba1, bobafett1) stay E_p at every window. Smaller windows do not make loud schemes stealthy.",
"- Mono rows are a protocol artifact: mono embed was duplicated to identical stereo channels, so AUC 1.000 measures channel identity, not the earlier fold-first mono result. Do not compare these mono rows with native/fold-first mono measurements.",
"- Classic-method small-window rows are functionally bounded: spread spectrum decoded 0/18 at win15 and 3/18 at win25; echo 1/18 and 4/18 with matching wrong-key decodes; patchwork failed to embed at win15/win25. Their AUC classes are not usable capacity claims. Phase coding wrong-key decoded on every embedded track, so it is not key-bound in this harness. Block QIM is the exception: 18/18 decode, A_p at win15, C_p at win25, E_p at win100, but quant16/gain/mono survival 0.",
"- Wrong-key decodes were 0 for all dynamics/width schemes. Survival is a bound, not a hardening target: mono fold kills stereo dynamics/width rows; quant16/gain survival is partial and scheme-dependent.",
"- ABX audibility, data-rich CNN adversary, max-segment, transfer, and unknown-geometry adversaries remain unmeasured for this retest.","",
"## Results","",
"| Variant | Embed | Decode | Wrong-key | Slot bits/min | Framed bits/min | Null dB | S | W | Album-5 | Class | SRI | quant16/gain/mono |",
"|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|"]
for r in rows:
    lines.append(f'| {r["variant"]} | {r["embed"]} | {r["decode_exact"]} | {r["wrong_key"]} | {fmt(r["slot_bits_min"],1)} | {fmt(r["framed_bits_min"],1)} | {fmt(r["null_db"],1)} | {fmt(r["segment_auc"])} | {fmt(r["whole_auc"])} | {fmt(r["album5_auc"])} | {r["stealth_class"]} | {fmt(r["sri"],1)} | {r["quant16"]}/{r["gain_m6"]}/{r["mono"]} |')
lines+=["","## Files","","- `window_retest.py` — harness (resumable cache).","- `window_retest_summarize.py` — this report/CSV generator.","- `window-retest-results.json` — full results.","- `window-retest-summary.csv` — flat scored table.",""]
open(os.path.join(HERE,"WINDOW-RETEST-2026-12-17.md"),"w").write("\n".join(lines))
print("wrote WINDOW-RETEST-2026-12-17.md and window-retest-summary.csv",len(rows),"rows")
