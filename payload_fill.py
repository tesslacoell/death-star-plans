#!/usr/bin/env python3
"""Sith payload-fill break at small windows (2026-12-17).

Real embeds, 18 carriers, fresh payload+key/track paired with
param-sweep/window-break protocol, density 2, matrix+balance+chaff.
Windows 7.5/10/15/25/35 ms; payloads 36/72/144 B, plus 18 B floor
reference at win7.5/win10. Known-geometry rich+sign-aware seg30 LOTO
logreg/rf/extratrees/hgb, whole logreg, album5 unpaired. Null dB is
audibility proxy only. Survivability not optimized/measured here.
"""
import argparse, hashlib, json, os, time
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np
import param_sweep as ps

ps.CACHE = os.path.join(ps.HERE, "cache-payload-fill")
VARIANTS = []
for w in (7.5, 10.0):
    VARIANTS.append((f"win{w:g}-payload18", {"win_ms": w}, 18, 0.0, 30, False))
for w in (7.5, 10.0, 15.0, 25.0, 35.0):
    for n in (36, 72, 144):
        VARIANTS.append((f"win{w:g}-payload{n}", {"win_ms": w}, n, 0.0, 30, False))
ps.VARIANTS = VARIANTS
ps.SEG_VARIANTS = set()

_orig_payload_key = ps.payload_key
def payload_key(slug, nbytes=18):
    """Preserve paired 96 B stream + key exactly; extend >96 B from a
    separate deterministic stream so 144 B has the same prefix/key."""
    if nbytes <= 96:
        return _orig_payload_key(slug, nbytes)
    stream, key = _orig_payload_key(slug, 96)
    seed = int.from_bytes(hashlib.sha256(
        f"sliceB-2026-12-17|{slug}|rand18-ext".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    ext = rng.integers(0, 256, nbytes - 96, dtype=np.uint8).tobytes()
    return stream + ext, key
ps.payload_key = payload_key

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=6)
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
            print("skip AUC", name, "embedded tracks", len(tr), flush=True)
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
    with open(os.path.join(ps.HERE, "payload-fill-results.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote payload-fill-results.json", out["runtime_s"], "s")

if __name__ == "__main__":
    main()
