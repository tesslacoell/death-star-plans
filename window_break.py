#!/usr/bin/env python3
"""Sith window-size break point below win50 (2026-12-17).

Real embeds, 18 carriers, fresh payload+key/track paired exactly as
param_sweep.py. Variants win15/25/35/40/50/65 ms, density 2, 18 B.
Known-geometry rich+sign-aware seg30 LOTO logreg/rf/extratrees/hgb,
whole logreg, album aggregation. Null dB is audibility proxy only.
"""
import argparse, json, os, time
from concurrent.futures import ProcessPoolExecutor, as_completed
import param_sweep as ps

ps.CACHE = os.path.join(ps.HERE, "cache-window-break")
ps.VARIANTS = [
    (f"win{w}", {"win_ms": float(w)}, 18, 0.0, 30, False)
    for w in (15, 25, 35, 40, 50, 65)
]
ps.SEG_VARIANTS = set()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=12)
    args = ap.parse_args()
    import sign_fixes as sf
    t0 = time.time()
    infos = {}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(ps.sith_track_job, t): t for t in sf.TRACKS}
        for fut in as_completed(futs):
            slug, info, cached = fut.result()
            infos[slug] = info
            print(f"track {slug} {'cached' if cached else 'done'} "
                  f"{time.time()-t0:.0f}s", flush=True)
    slugs = [t[1] for t in sf.TRACKS]
    feats = ps.load_feats(slugs)
    jobs = []
    for name, over, nbytes, off_ms, blk_s, stride in ps.VARIANTS:
        geom = (over.get("win_ms", 100.0), off_ms)
        tr = [s for s in slugs if name in feats[s] and "seg30" in feats[s][name]]
        if len(tr) < 3:
            continue
        for scale in ("seg30", "whole"):
            clfs = ("logreg", "rf", "extratrees", "hgb") if scale == "seg30" else ("logreg",)
            for clf in clfs:
                jobs.append((feats, name, scale, clf, tr, geom))
    auc, agg = {}, {}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        for name, scale, clf, res, a in ex.map(ps.clf_job, jobs):
            auc.setdefault(name, {}).setdefault(scale, {})[clf] = res
            if a:
                agg.setdefault(name, {})[clf] = a
            print(name, scale, clf, round(res["auc_pooled"], 3),
                  f"{time.time()-t0:.0f}s", flush=True)
    out = {"generated": "2026-12-17", "tracks": infos,
           "summary": ps.summarize_sith(infos), "auc": auc,
           "aggregation": agg, "runtime_s": round(time.time()-t0, 1)}
    with open(os.path.join(ps.HERE, "window-break-results.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote window-break-results.json", out["runtime_s"], "s")

if __name__ == "__main__":
    main()
