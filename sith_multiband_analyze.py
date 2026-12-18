#!/usr/bin/env python3
"""Analyze sith+multiband combined: decode/capacity/null + combined-domain
adversary AUC (seg30 LOTO, whole-track, album-5 mean-score), wrong
geometry. Reads cache-sithmb/ from sith_multiband_run.py."""
import itertools, json, os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.expanduser("~/dynstego")); sys.path.insert(0, HERE)
import sliceC_common as C
from sith_multiband_run import TRACKS, CONFIGS, CACHE

CLFS = ["logreg", "rf", "extratrees", "hgb"]
DOMAINS = ["dyn", "width", "fft"]


def load(tag):
    z = np.load(os.path.join(CACHE, tag + ".npz"))
    out = {}
    for name in z.files:
        pass
    prefixes = sorted({k.rsplit("_", 1)[0] for k in z.files})
    for p in prefixes:
        out[p] = (z[p + "_base"].astype(np.float64),
                  z[p + "_delta"].astype(np.float64),
                  z[p + "_cand"], z[p + "_valid"])
    return out


def feats(series, seg_pairs=C.SEG_PAIRS):
    return C.segment_groups(series[1], series[0], series[2], series[3],
                            seg_pairs=seg_pairs)


def concat_feats(per_domain, group):
    n = min(len(per_domain[d][group]) for d in DOMAINS)
    return np.hstack([per_domain[d][group][:n] for d in DOMAINS])


def auc_block(clean_f, emb_f, tracks, whole=False):
    out = {}
    for group in ("signaware", "full"):
        clean = {t: concat_feats(clean_f[t], group) for t in tracks}
        emb = {t: concat_feats(emb_f[t], group) for t in tracks}
        for clf in (["logreg"] if whole else CLFS):
            r = C.loto(clean, emb, tracks, clf, return_scores=True)
            entry = dict(auc=r["auc"], mean_per_track=r["mean_per_track"],
                         n_seg_per_class=r["n_seg_per_class"], dim=r["dim"])
            if clf == "logreg":
                entry["bootstrap_ci95"] = C.cluster_bootstrap_ci(r["_scores"], tracks)
                entry["_scores"] = r["_scores"]
            out[f"combined_{group}_{clf}"] = entry
    # per-domain signaware logreg (leak source)
    for d in DOMAINS:
        clean = {t: clean_f[t][d]["signaware"] for t in tracks}
        emb = {t: emb_f[t][d]["signaware"] for t in tracks}
        r = C.loto(clean, emb, tracks, "logreg")
        out[f"{d}_signaware_logreg"] = dict(auc=r["auc"], dim=r["dim"])
    return out


def album5(scores, tracks):
    """Mean whole-track score over 5-track albums, all combos, unpaired."""
    clean_s = {t: float(np.mean(scores[t][0][scores[t][1] == 0])) for t in tracks}
    emb_s = {t: float(np.mean(scores[t][0][scores[t][1] == 1])) for t in tracks}
    cs = [np.mean([clean_s[t] for t in combo])
          for combo in itertools.combinations(tracks, 5)]
    es = [np.mean([emb_s[t] for t in combo])
          for combo in itertools.combinations(tracks, 5)]
    return C.auc_score(np.array(cs + es),
                       np.array([0] * len(cs) + [1] * len(es)))


def main():
    t0 = time.time()
    results = dict(meta=dict(configs=CONFIGS,
                             tracks=[t for _, _, t in TRACKS],
                             note="fresh key/payload per track; sith chaff-jitter; "
                                  "multiband perm+balance+floor0.02"),
                   embed={}, auc_seg30={}, auc_whole={}, album5={},
                   wrong_geometry={})
    for config in CONFIGS:
        rows, tracks = [], []
        for _, _, track in TRACKS:
            js = os.path.join(CACHE, f"{config}-{track}.json")
            if not os.path.exists(js):
                continue
            rows.append(json.load(open(js))); tracks.append(track)
        ok = [r for r in rows if "error" not in r]
        for r in ok:
            mins = r["duration_s"] / 60.0
            r["payload_bytes_per_min"] = r.get("total_payload_bytes", 0) / mins
            r["framed_bits_per_min"] = r.get("total_framed_bits", 0) / mins
        def agg(key):
            vals = [r[key] for r in ok if r.get(key) is not None]
            return dict(mean=float(np.mean(vals)), median=float(np.median(vals)),
                        min=float(np.min(vals)), max=float(np.max(vals)),
                        values=vals) if vals else None
        emb = dict(n=len(rows), n_ok=len(ok),
                   errors=[r.get("error") for r in rows if "error" in r],
                   dyn_decode=int(sum(r.get("dyn_decode", False) for r in ok)),
                   dyn_quant16=int(sum(r.get("dyn_quant16", False) for r in ok)),
                   dyn_wrongkey_false=int(sum(r.get("dyn_wrongkey", False) for r in ok)),
                   cap_dyn=agg("cap_dyn"), dyn_payload_bytes=agg("dyn_payload_bytes"),
                   total_payload_bytes=agg("total_payload_bytes"),
                   total_framed_bits=agg("total_framed_bits"),
                   null_db=agg("null_db"),
                   duration_s=agg("duration_s"),
                   payload_bytes_per_min=agg("payload_bytes_per_min"),
                   framed_bits_per_min=agg("framed_bits_per_min"),
                   repair_rounds=agg("repair_rounds"))
        for ch in ("width", "fft"):
            if any(f"{ch}_decode" in r for r in ok):
                emb[f"{ch}_decode"] = int(sum(r.get(f"{ch}_decode", False) for r in ok))
                emb[f"{ch}_quant16"] = int(sum(r.get(f"{ch}_quant16", False) for r in ok))
                emb[f"{ch}_wrongkey_false"] = int(sum(r.get(f"{ch}_wrongkey", False) for r in ok))
                emb[f"{ch}_capacity"] = agg(f"{ch}_capacity")
        if any("alt_iters" in r for r in ok):
            emb["alt_iters"] = [r.get("alt_iters") for r in ok]
        results["embed"][config] = emb
        # AUC only over tracks with cache
        tracks = [r["track"] for r in ok
                  if os.path.exists(os.path.join(CACHE, f"{config}-{r['track']}.npz"))]
        if len(tracks) < 4:
            print(config, "too few tracks", len(tracks), flush=True); continue
        clean_f, emb_f, clean_w, emb_w = {}, {}, {}, {}
        wrong_clean, wrong_emb = {}, {}
        for track in tracks:
            series = load(f"{config}-{track}")
            clean_f[track] = {d: feats(series[f"{d}_clean"]) for d in DOMAINS}
            emb_f[track] = {d: feats(series[f"{d}_real"]) for d in DOMAINS}
            clean_w[track] = {d: feats(series[f"{d}_clean"], None) for d in DOMAINS}
            emb_w[track] = {d: feats(series[f"{d}_real"], None) for d in DOMAINS}
            for ch in ("width", "fft"):
                if f"{ch}_wrong_clean" in series:
                    wrong_clean[track] = feats(series[f"{ch}_wrong_clean"])
                    wrong_emb[track] = feats(series[f"{ch}_wrong_real"])
        seg = auc_block(clean_f, emb_f, tracks)
        whole = auc_block(clean_w, emb_w, tracks, whole=True)
        alb = {}
        for group in ("signaware", "full"):
            scores = whole[f"combined_{group}_logreg"].pop("_scores")
            alb[group] = album5(scores, tracks)
        seg_scores = seg["combined_signaware_logreg"].pop("_scores", None)
        seg["combined_full_logreg"].pop("_scores", None)
        results["auc_seg30"][config] = seg
        results["auc_whole"][config] = whole
        results["album5"][config] = alb
        if wrong_clean:
            blk = {}
            for group in ("signbal", "signaware"):
                clean = {t: wrong_clean[t][group] for t in tracks}
                embd = {t: wrong_emb[t][group] for t in tracks}
                for clf in ("logreg", "rf"):
                    r = C.loto(clean, embd, tracks, clf)
                    blk[f"{group}_{clf}"] = dict(auc=r["auc"], dim=r["dim"])
            results["wrong_geometry"][config] = blk
        print(f"{config}: n={len(tracks)} payload_med="
              f"{emb['total_payload_bytes']['median'] if emb['total_payload_bytes'] else None}B "
              f"seg signaware logreg/rf/et/hgb "
              f"{seg['combined_signaware_logreg']['auc']:.3f}/"
              f"{seg['combined_signaware_rf']['auc']:.3f}/"
              f"{seg['combined_signaware_extratrees']['auc']:.3f}/"
              f"{seg['combined_signaware_hgb']['auc']:.3f} "
              f"whole {whole['combined_signaware_logreg']['auc']:.3f} "
              f"album5 {alb['signaware']:.3f} [{time.time()-t0:.0f}s]", flush=True)
    with open(os.path.join(HERE, "sith-multiband-results.json"), "w") as fh:
        json.dump(results, fh, indent=1)
    print("wrote sith-multiband-results.json", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
