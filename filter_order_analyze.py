#!/usr/bin/env python3
"""Analyze filter-order sweep: convergence/decode/capacity/null + AUC
seg30 signaware/full LOTO (logreg/rf/extratrees/hgb), whole logreg,
album5 unpaired from signaware logreg scores. Bailetaraan only."""
import json, os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.expanduser("~/dynstego"))
sys.path.insert(0, HERE)
import sliceC_common as C
from permfix_run import TRACKS
from filter_order_sweep import CACHE, ORDERS, BANDS
from param_sweep import mb_album

CLFS = ["logreg", "rf", "extratrees", "hgb"]


def load_series(tag):
    z = np.load(os.path.join(CACHE, tag + ".npz"))
    clean = (z["clean_base"].astype(np.float64),
             z["clean_delta"].astype(np.float64),
             z["clean_cand"], z["clean_valid"])
    real = (z["real_base"].astype(np.float64),
            z["real_delta"].astype(np.float64),
            z["real_cand"], z["real_valid"])
    return clean, real


def main():
    t0 = time.time()
    results = dict(meta=dict(tracks=TRACKS, orders=ORDERS, bands=BANDS,
                             payload="216-bit framed perm+balance+floor0.02",
                             key="rebellion-key", floor_hz=250),
                   configs={})
    for ch in ("width", "fft"):
        for bands_n in BANDS:
            for order in ORDERS:
                name = f"{ch}{bands_n}-o{order}"
                rows, clean_f, emb_f, clean_w, emb_w = [], {}, {}, {}, {}
                for t in TRACKS:
                    tag = f"{name}-{t}"
                    with open(os.path.join(CACHE, tag + ".json")) as fh:
                        info = json.load(fh)
                    rows.append(info)
                    if "error" in info:
                        continue
                    clean, real = load_series(tag)
                    clean_f[t] = C.segment_groups(clean[1], clean[0],
                                                  clean[2], clean[3])
                    emb_f[t] = C.segment_groups(real[1], real[0],
                                                real[2], real[3])
                    clean_w[t] = C.segment_groups(clean[1], clean[0],
                                                  clean[2], clean[3],
                                                  seg_pairs=None)
                    emb_w[t] = C.segment_groups(real[1], real[0],
                                                real[2], real[3],
                                                seg_pairs=None)
                tracks = [t for t in TRACKS if t in emb_f]
                def med(key):
                    vals = [r[key] for r in rows if r.get(key) is not None]
                    return float(np.median(vals)) if vals else None
                cap_min = [r["capacity"] / (r["duration_s"] / 60.0)
                           for r in rows if r.get("capacity")]
                entry = dict(
                    rows=rows,
                    converged=int(sum(bool(r.get("converged")) for r in rows)),
                    decode_ok=int(sum(bool(r.get("decode_ok")) for r in rows)),
                    quant16_ok=int(sum(bool(r.get("robust", {})
                                            .get("quant16", {})
                                            .get("decode_ok"))
                                       for r in rows)),
                    bit_errors=[r.get("bit_errors") for r in rows],
                    repair_iters=[r.get("repair_iters") for r in rows],
                    repair_iters_median=med("repair_iters"),
                    capacity=[r.get("capacity") for r in rows],
                    capacity_median=med("capacity"),
                    capacity_per_min_median=float(np.median(cap_min))
                    if cap_min else None,
                    framed_per_min_median=float(np.median(
                        [216.0 / (r["duration_s"] / 60.0) for r in rows])),
                    duration_s_median=med("duration_s"),
                    null_db_median=med("null_db"),
                    null_db=[r.get("null_db") for r in rows],
                    cand_drift_median=med("cand_drift"),
                    sel_drift_median=med("sel_drift"),
                    flips_median=med("flips"),
                    wall_s_median=med("wall_s"),
                    auc_seg={}, auc_whole={}, album={})
                if len(tracks) >= 3:
                    for g in ("signaware", "full"):
                        clean = {t: clean_f[t][g] for t in tracks}
                        emb = {t: emb_f[t][g] for t in tracks}
                        for clf in CLFS:
                            r = C.loto(clean, emb, tracks, clf,
                                       return_scores=True)
                            e = dict(auc=r["auc"],
                                     mean_per_track=r["mean_per_track"],
                                     n_seg_per_class=r["n_seg_per_class"])
                            if clf == "logreg":
                                e["bootstrap_ci95"] = \
                                    C.cluster_bootstrap_ci(r["_scores"],
                                                           tracks)
                                if g == "signaware":
                                    entry["album"] = mb_album(r["_scores"],
                                                              tracks)
                            entry["auc_seg"][f"{g}_{clf}"] = e
                        cleanw = {t: clean_w[t][g] for t in tracks}
                        embw = {t: emb_w[t][g] for t in tracks}
                        r = C.loto(cleanw, embw, tracks, "logreg")
                        entry["auc_whole"][f"{g}_logreg"] = dict(
                            auc=r["auc"], mean_per_track=r["mean_per_track"])
                results["configs"][name] = entry
                sa = [entry["auc_seg"].get(f"signaware_{c}", {}).get("auc")
                      for c in CLFS]
                alb = entry["album"].get("album_5", {}).get("auc_unpaired")
                print(f"{name}: conv {entry['converged']}/6 dec "
                      f"{entry['decode_ok']}/6 q16 {entry['quant16_ok']}/6 "
                      f"cap/min {entry['capacity_per_min_median']} "
                      f"null {entry['null_db_median']} segSA {sa} "
                      f"album5u {alb} [{time.time()-t0:.0f}s]", flush=True)
    with open(os.path.join(HERE, "filter-order-results.json"), "w") as fh:
        json.dump(results, fh, indent=1)
    print(f"wrote filter-order-results.json {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
