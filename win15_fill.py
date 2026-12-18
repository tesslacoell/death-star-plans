#!/usr/bin/env python3
"""Win15 payload-fill adversaries for A_p schemes (2026-12-17).

Schemes: darthvader, fix32, lukeskywalker1, darthvader_perchan,
fix32_perchan, sith_perchan. Single-lane payloads 18..288 B;
per-channel total payloads 36..576 B (split across lanes).
18 carriers, fresh paired payload+key/track, known-geometry rich+
sign-aware seg30/whole LOTO, max-segment + album-5 from segment
scores, config/payload transfer, guessed-geometry search.
Stealth+capacity objective; survivability not measured here.
Cache cache-win15-fill/ resumable. No multiband arm.
"""
import argparse, hashlib, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np

BASE = os.path.expanduser("~/dynstego"); sys.path.insert(0, BASE)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import param_sweep as ps
import window_retest as wr

CACHE = os.path.join(HERE, "cache-win15-fill")
WIN = 15.0
SINGLE = ["darthvader", "fix32", "lukeskywalker1"]
PERCHAN = ["darthvader_perchan", "fix32_perchan", "sith_perchan"]
SCHEMES = SINGLE + PERCHAN
LEVELS = {s: [18, 36, 72, 144, 216, 288] for s in SINGLE}
LEVELS.update({s: [36, 72, 144, 288, 432, 576] for s in PERCHAN})
GUESSES = [(10.0, 0.0), (25.0, 0.0), (50.0, 0.0), (100.0, 0.0), (15.0, 7.5)]
CLFS = ("logreg", "rf", "extratrees", "hgb")
UNK_GROUPS = ["ratio", "boundary", "xchan"]

def pk(slug, n, tag=""):
    seed = int.from_bytes(hashlib.sha256(
        f"sliceB-2026-12-17|{slug}|rand18{tag}".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    stream = rng.integers(0, 256, 96, dtype=np.uint8).tobytes()
    key = rng.integers(0, 256, 16, dtype=np.uint8).tobytes()
    if n > 96:
        seed2 = int.from_bytes(hashlib.sha256(
            f"sliceB-2026-12-17|{slug}|rand18-ext{tag}".encode()).digest()[:8], "big")
        rng2 = np.random.default_rng(seed2)
        stream += rng2.integers(0, 256, n - 96, dtype=np.uint8).tobytes()
    return stream[:n], key

def embed(scheme, x, sr, slug, nbytes):
    import deathstar as ds
    cfg = wr.cfg_for(scheme, WIN)
    if scheme == "lukeskywalker1":
        payload, key = pk(slug, nbytes)
        cap = int(ds.width_capacity(x, sr, cfg, key))
        y = ds.width_encode(x.copy(), sr, payload, key, cfg)
        return (y, cap, bool(ds.width_decode(y, sr, key, cfg) == payload),
                bool(ds.width_decode(y, sr, b"wrong-key-win15fill", cfg)),
                len(ds.frame_bits(payload)))
    if scheme.endswith("_perchan"):
        lane = nbytes // 2
        ys, cap, dec, wk, framed = [], 0, True, False, 0
        for c in range(2):
            p, k = pk(slug, lane, tag=f"-lane{c}")
            y, cp, d, w = wr.diff_embed(x[:, c:c+1], sr, p, k, cfg)
            # diff_embed wrong-key uses fixed string; recheck ours
            w = bool(ds.diff_decode(y, sr, b"wrong-key-win15fill", cfg))
            ys.append(y); cap += cp; dec = dec and d; wk = wk or w
            framed += len(ds.frame_bits(p))
        return np.hstack(ys), cap, dec, wk, framed
    payload, key = pk(slug, nbytes)
    y, cap, dec, wk = wr.diff_embed(x, sr, payload, key, cfg)
    wk = bool(ds.diff_decode(y, sr, b"wrong-key-win15fill", cfg))
    return y, cap, dec, wk, len(ds.frame_bits(payload))

def unk_groups(x, sr, win, off):
    import steganalysis_strong as ss
    per = {"ratio": [], "boundary": []}
    for ch in (0, 1):
        xc = x[:, ch]
        vp, _ = ss.window_series(xc, sr, win, off, "peak")
        per["ratio"].append(ss.ratio_feats(vp))
        per["boundary"].append(ps.boundary_feats_gen(xc, sr, win, off))
    return {"ratio": np.concatenate(per["ratio"]),
            "boundary": np.concatenate(per["boundary"]),
            "xchan": ps.xchan_feats_gen(x, sr, win, off)}

def unk_extract(x, sr, win, off):
    seg_n = int(30 * sr)
    rows = [unk_groups(x[s:s+seg_n], sr, win, off)
            for s in range(0, len(x) - seg_n + 1, seg_n)]
    return {g: np.vstack([r[g] for r in rows]) for g in UNK_GROUPS}

def job(arg):
    setname, slug = arg
    cj = os.path.join(CACHE, slug + ".json")
    cn = os.path.join(CACHE, slug + ".npz")
    if os.path.exists(cj) and os.path.exists(cn):
        return slug, json.load(open(cj)), True
    import rancor as R, sign_fixes as sf
    sr, x = R.load(os.path.join(sf.SETS[setname][0], slug + ".wav"))
    if x.ndim == 1:
        x = x[:, None]
    info = {"set": setname, "slug": slug, "sr": int(sr),
            "duration_s": float(len(x) / sr), "variants": {}}
    feats = {"clean15": ps.extract_gen(x, sr, WIN, 0.0, (30,))}
    for win, off in GUESSES:
        feats[f"cleanG{win:g}_{off:g}"] = {"seg30": unk_extract(x, sr, win, off)}
    for scheme in SCHEMES:
        for n in LEVELS[scheme]:
            name = f"{scheme}-payload{n}"
            try:
                y, cap, dec, wk, framed = embed(scheme, x, sr, slug, n)
                rec = {"embed_ok": True, "capacity_bits": int(cap),
                       "framed_bits": int(framed), "payload_bytes": n,
                       "fill": float(framed / cap) if cap else None,
                       "decode_exact": bool(dec),
                       "wrong_key_decode": bool(wk),
                       "null_db": ps.null_db(x, y)}
                feats[name] = ps.extract_gen(y, sr, WIN, 0.0, (30,))
                for win, off in GUESSES:
                    feats[f"{name}|G{win:g}_{off:g}"] = {
                        "seg30": unk_extract(y, sr, win, off)}
            except Exception as e:
                rec = {"embed_ok": False, "payload_bytes": n,
                       "error": f"{type(e).__name__}: {e}"}
            info["variants"][name] = rec
    os.makedirs(CACHE, exist_ok=True)
    flat = {}
    for v, scales in feats.items():
        for sc, groups in scales.items():
            for g, a in groups.items():
                flat[f"{v}|{sc}|{g}"] = a
    np.savez_compressed(cn, **flat)
    json.dump(info, open(cj, "w"), indent=1)
    return slug, info, False

def load_feats(slugs):
    feats = {}
    for slug in slugs:
        per = {}; z = np.load(os.path.join(CACHE, slug + ".npz"))
        for k in z.files:
            v, sc, g = k.rsplit("|", 2)
            per.setdefault(v, {}).setdefault(sc, {})[g] = z[k]
        feats[slug] = per
    return feats

def stack(feats, slug, variant, scale, groups=ps.GROUPS):
    return np.hstack([feats[slug][variant][scale][g] for g in groups])

def clf_job(args):
    feats, name, scale, clf, tracks = args
    import steganalysis_strong as ss, jitter_test as jt
    clean = {t: stack(feats, t, "clean15", scale) for t in tracks}
    emb = {t: stack(feats, t, name, scale) for t in tracks}
    res, scores = ss.loto(clean, emb, tracks, clf)
    res["ci95_cluster"] = ss.cluster_ci(scores, tracks, reps=1000)
    res["n_tracks"] = len(tracks)
    agg = None
    if scale == "seg30":
        split = {t: (scores[t][0], scores[t][1], len(clean[t])) for t in tracks}
        if len(tracks) >= 9:
            agg = jt.aggregate(split, tracks)
        elif len(tracks) >= 5:
            rng = np.random.default_rng(20261217)
            cm = np.array([scores[t][0][:len(clean[t])].mean() for t in tracks])
            em = np.array([scores[t][0][len(clean[t]):].mean() for t in tracks])
            paired, unpaired = [], []
            for _ in range(20000):
                idx = rng.choice(len(tracks), size=5, replace=False)
                paired.append(em[idx].mean() > cm[idx].mean())
                idx2 = rng.choice(len(tracks), size=5, replace=False)
                unpaired.append(em[idx].mean() > cm[idx2].mean())
            agg = {"album_5": {"auc_paired": float(np.mean(paired)),
                               "auc_unpaired": float(np.mean(unpaired))}}
        else:
            agg = {}
        cs = np.array([scores[t][0][:len(clean[t])].max() for t in tracks])
        es = np.array([scores[t][0][len(clean[t]):].max() for t in tracks])
        agg["max_segment"] = {"auc": ss.auc_score(
            np.concatenate([cs, es]),
            np.array([0] * len(tracks) + [1] * len(tracks)))}
        agg["top2_segment"] = {"auc": ss.auc_score(
            np.concatenate([
                [np.sort(scores[t][0][:len(clean[t])])[-2:].mean() for t in tracks],
                [np.sort(scores[t][0][len(clean[t]):])[-2:].mean() for t in tracks]]),
            np.array([0] * len(tracks) + [1] * len(tracks)))}
    return name, scale, clf, res, agg

def unk_job(args):
    feats, name, win, off, clf, tracks = args
    import steganalysis_strong as ss
    ck, ek = f"cleanG{win:g}_{off:g}", f"{name}|G{win:g}_{off:g}"
    clean = {t: stack(feats, t, ck, "seg30", UNK_GROUPS) for t in tracks}
    emb = {t: stack(feats, t, ek, "seg30", UNK_GROUPS) for t in tracks}
    res, scores = ss.loto(clean, emb, tracks, clf)
    res["n_tracks"] = len(tracks)
    return name, f"{win:g}_{off:g}", clf, res

def transfer_job(args):
    feats, target, source, kind, clf, tracks = args
    import steganalysis_strong as ss
    scores, labels = [], []
    for held in tracks:
        rest = [t for t in tracks if t != held]
        Xtr = np.vstack([stack(feats, t, "clean15", "seg30") for t in rest] +
                        [stack(feats, t, source, "seg30") for t in rest])
        ytr = np.array([0] * sum(len(stack(feats, t, "clean15", "seg30")) for t in rest) +
                       [1] * sum(len(stack(feats, t, source, "seg30")) for t in rest))
        Xtr = np.nan_to_num(Xtr, nan=0.0, posinf=0.0, neginf=0.0)
        model = ss.make_clf(clf, 20261217); model.fit(Xtr, ytr)
        Xte = np.nan_to_num(np.vstack([
            stack(feats, held, "clean15", "seg30"),
            stack(feats, held, target, "seg30")]),
            nan=0.0, posinf=0.0, neginf=0.0)
        s = (model.predict_proba(Xte)[:, 1] if hasattr(model, "predict_proba")
             else model.decision_function(Xte))
        scores.append(s)
        labels.append(np.array([0] * len(stack(feats, held, "clean15", "seg30")) +
                               [1] * len(stack(feats, held, target, "seg30"))))
    auc = ss.auc_score(np.concatenate(scores), np.concatenate(labels))
    return target, kind, source, clf, {"auc_pooled": auc, "n_tracks": len(tracks)}

def summarize(infos):
    rows = {}
    for scheme in SCHEMES:
        for n in LEVELS[scheme]:
            name = f"{scheme}-payload{n}"
            recs = [(s, i["variants"][name]) for s, i in infos.items()]
            ok = [(s, r) for s, r in recs if r.get("embed_ok")]
            def med(k, pairs=ok):
                v = [r[k] for _, r in pairs if r.get(k) is not None]
                return float(np.median(v)) if v else None
            def rate(k):
                return float(np.median([r[k] / (infos[s]["duration_s"] / 60)
                                        for s, r in ok])) if ok else None
            rows[name] = dict(
                scheme=scheme, payload_bytes=n, n_embed=len(ok),
                n_tracks=len(recs),
                decode_exact=int(sum(r["decode_exact"] for _, r in ok)),
                wrong_key_decode=int(sum(r["wrong_key_decode"] for _, r in ok)),
                capacity_bits_per_min_median=rate("capacity_bits"),
                framed_bits_per_min_median=rate("framed_bits"),
                payload_bytes_per_min_median=float(np.median(
                    [n / (infos[s]["duration_s"] / 60) for s, _ in ok])) if ok else None,
                fill_median=med("fill"), null_db_median=med("null_db"),
                duration_s_median=float(np.median(
                    [i["duration_s"] for i in infos.values()])))
    return rows

CLFCACHE = os.path.join(HERE, "cache-win15-fill-clf")
def _ckpt(key, fn, args):
    os.makedirs(CLFCACHE, exist_ok=True)
    path = os.path.join(CLFCACHE, key + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    out = fn(args)
    json.dump(out, open(path, "w"))
    return out
def clf_job_ck(args):
    feats, name, scale, clf, tracks = args
    return _ckpt(f"known-{name}-{scale}-{clf}", clf_job, args)
def unk_job_ck(args):
    feats, name, win, off, clf, tracks = args
    return _ckpt(f"unk-{name}-{win:g}_{off:g}-{clf}", unk_job, args)
def transfer_job_ck(args):
    feats, target, source, kind, clf, tracks = args
    return _ckpt(f"tr-{target}-{kind}-{clf}", transfer_job, args)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--jobs", type=int, default=12)
    args = ap.parse_args()
    import sign_fixes as sf
    t0 = time.time(); infos = {}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(job, t): t for t in sf.TRACKS}
        for fut in as_completed(futs):
            slug, info, cached = fut.result(); infos[slug] = info
            print(slug, "cached" if cached else "done",
                  round(time.time() - t0), flush=True)
    slugs = [t[1] for t in sf.TRACKS]
    feats = load_feats(slugs)
    names = [f"{s}-payload{n}" for s in SCHEMES for n in LEVELS[s]]
    present = {name: [s for s in slugs
                      if infos[s]["variants"][name].get("embed_ok")]
               for name in names}
    jobs = [(feats, name, scale, clf, present[name])
            for name in names if len(present[name]) >= 3
            for scale in ("seg30", "whole") for clf in CLFS]
    print(len(jobs), "known classifier jobs", flush=True)
    auc, agg = {}, {}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        for name, scale, clf, res, a in ex.map(clf_job_ck, jobs):
            auc.setdefault(name, {}).setdefault(scale, {})[clf] = res
            if a: agg.setdefault(name, {})[clf] = a
            print(name, scale, clf, round(res["auc_pooled"], 3),
                  round(time.time() - t0), flush=True)
    ujobs = [(feats, name, win, off, clf, present[name])
             for name in names if len(present[name]) >= 3
             for win, off in GUESSES for clf in ("logreg", "rf")]
    print(len(ujobs), "unknown-geometry jobs", flush=True)
    unk = {}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        for name, geom, clf, res in ex.map(unk_job_ck, ujobs):
            unk.setdefault(name, {}).setdefault(geom, {})[clf] = res
            print(name, "G", geom, clf, round(res["auc_pooled"], 3),
                  round(time.time() - t0), flush=True)
    tjobs = []
    for scheme in SCHEMES:
        base = LEVELS[scheme][0]
        for n in LEVELS[scheme]:
            target = f"{scheme}-payload{n}"
            srcs = []
            if n != base:
                srcs.append((f"{scheme}-payload{base}", "payload-transfer"))
            if scheme in SINGLE:
                other = "fix32" if scheme == "darthvader" else "darthvader"
                srcs.append((f"{other}-payload{n}", "config-transfer"))
            else:
                other = ("fix32_perchan" if scheme == "darthvader_perchan"
                         else "darthvader_perchan")
                srcs.append((f"{other}-payload{n}", "config-transfer"))
            for source, kind in srcs:
                tr = [s for s in present[target] if s in present[source]]
                if len(tr) >= 3:
                    for clf in ("logreg", "rf"):
                        tjobs.append((feats, target, source, kind, clf, tr))
    print(len(tjobs), "transfer jobs", flush=True)
    transfer = {}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        for target, kind, source, clf, res in ex.map(transfer_job_ck, tjobs):
            transfer.setdefault(target, {}).setdefault(kind, {})[clf] = {
                **res, "source": source}
            print(target, kind, clf, round(res["auc_pooled"], 3),
                  round(time.time() - t0), flush=True)
    out = {"generated": "2026-12-17", "win_ms": WIN, "schemes": SCHEMES,
           "levels": LEVELS, "guesses": GUESSES, "tracks": infos,
           "summary": summarize(infos), "auc": auc, "aggregation": agg,
           "unknown_geometry": unk, "transfer": transfer,
           "runtime_s": round(time.time() - t0, 1)}
    json.dump(out, open(os.path.join(HERE, "win15-fill-results.json"), "w"),
              indent=1)
    print("wrote win15-fill-results.json", out["runtime_s"], flush=True)

if __name__ == "__main__":
    main()
