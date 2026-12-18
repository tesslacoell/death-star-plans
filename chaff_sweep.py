#!/usr/bin/env python3
"""Chaff-amount sweep for stealth schemes (2026-12-17, research branch).

Question (Tess): stealth currently assumes a particular chaff amount --
does stealth degrade if the chaff amount is tuned below/current/above?
Above-current is expected pointless (message already small), so the grid
focuses below/current with one slight-above bound.

Sith dynamics (real embeds, 18 carriers, fresh 18 B payload+key/track,
paired across variants): sign-chaff greedy penalty scale lambda.
  lambda=inf  no sign-chaff (balance+matrix only)
  lambda=100,30,10  less chaff than current (penalty must be >>1:
               objective gains dwarf the shipped ~0.6-1.2 penalty, so
               lambda 0.5-4 changes nothing; greedy saturates)
  lambda=1    current shipped sith
  lambda=0    slight-above bound (zero penalty; saturation check)
Realized chaff flips and fraction-of-current reported per variant.
Adversary: all_known seg30 LOTO logreg/rf/extratrees/hgb (rich +
sign-aware features), whole-track logreg, album aggregation from
segment scores (jitter protocol). Capacity bits/min, null, decode,
wrong-key.

Multiband width12/fft12 perm+balance+floor0.02 (series sim validated
against real permfix embeds; current chaff = 0 compensating flips):
compensating-chaff flips capped at fraction f of payload flips,
f in {0, 0.25, 0.5, 1.0 bound}. 6-track permfix corpus, 216-bit
framed payload. Adversary: signbal/signaware/full seg30 LOTO
logreg/rf/extratrees/hgb, whole logreg, album3/5 from segment means.
Null/decode at f=0 are the real permfix measurements; chaff rows are
sim (construction decode), null not waveform-measured.

Run on bailetaraan:
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
    ~/steg-strong-venv/bin/python chaff_sweep.py --jobs 8
Cache: cache-chaff/ (not committed). Writes chaff-sweep-results.json.
"""
import argparse, hashlib, inspect, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np

BASE = os.path.expanduser("~/dynstego")
sys.path.insert(0, BASE)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CACHE = os.path.join(HERE, "cache-chaff")
SLICEB = os.path.join(HERE, "cache-sliceB")
PERMFIX = os.path.join(HERE, "cache-permfix")
GROUPS = ["ratio", "autocorr", "spectral", "boundary", "xchan"]
LAMBDAS = [("inf", None), ("100", 100.0), ("30", 30.0), ("10", 10.0),
           ("1", 1.0), ("0", 0.0)]
MB_TRACKS = ["digitalghost-master", "golden-master", "innocente-master",
             "more-master", "nightclub-premaster", "sabrina-premaster"]
MB_FRACS = [0.0, 0.25, 0.5, 1.0]


def payload_key(slug):
    seed = int.from_bytes(hashlib.sha256(
        f"sliceB-2026-12-17|{slug}|rand18".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    stream = rng.integers(0, 256, 96, dtype=np.uint8).tobytes()
    key = rng.integers(0, 256, 16, dtype=np.uint8).tobytes()
    return stream[:18], key


def null_db(x, y):
    return float(20 * np.log10(np.sqrt(np.mean((y - x) ** 2)) /
                                (np.sqrt(np.mean(x ** 2)) + 1e-18)))


def chaff_encoder(ds):
    """deathstar.signfix_encode with greedy chaff penalty scaled by lam
    and flip statistics returned. lam=1 is bit-identical to shipped."""
    src = inspect.getsource(ds.signfix_encode)
    src = src.replace("def signfix_encode(x, sr, payload, key, cfg):",
                      "def signfix_encode_chaff(x, sr, payload, key, cfg, lam):")
    old = "- (0.6 + 0.3 * abs(ratio[p]))"
    assert old in src
    src = src.replace(old, "- lam * (0.6 + 0.3 * abs(ratio[p]))")
    old_ret = "            return out\n"
    assert old_ret in src
    _res_line = ("            _res = reserved if cfg.get('sign_chaff') "
                 "else set(sel[:3 * (len(bits) // 2)]) if matrix "
                 "else set(sel[:len(bits)])\n")
    stats = (_res_line +
             "            _pf = sum(1 for p in _res if p in target"
             " and lane_sign[p] != (1 if target[p] else -1))\n"
             "            _cf = sum(1 for p in target if p not in _res"
             " and lane_sign[p] != (1 if target[p] else -1))\n"
             "            return out, dict(payload_flips=int(_pf),"
             " chaff_flips=int(_cf),"
             " chaff_targets=int(len(target) - len(_res)))\n")
    src = src.replace(old_ret, stats, 1)
    ns = dict(ds.__dict__)
    exec(compile(src, "signfix_encode_chaff", "exec"), ns)
    return ns["signfix_encode_chaff"]


def sith_track_job(job):
    setname, slug = job
    import deathstar as ds, rancor as R, sign_fixes as sf
    cj = os.path.join(CACHE, slug + ".json")
    cn = os.path.join(CACHE, slug + ".npz")
    if os.path.exists(cj) and os.path.exists(cn):
        with open(cj) as fh:
            return slug, json.load(fh), True
    sr, x = R.load(os.path.join(sf.SETS[setname][0], slug + ".wav"))
    if x.ndim == 1:
        x = x[:, None]
    payload, key = payload_key(slug)
    enc = chaff_encoder(ds)
    info = {"set": setname, "slug": slug, "sr": int(sr),
            "duration_s": float(len(x) / sr), "variants": {}}
    feats = {}
    for name, lam in LAMBDAS:
        expl = {"preset": "sith"}
        if lam is None:
            expl["sign_chaff"] = False
        cfg = ds.resolve_config(expl)
        rec = {"lambda": name,
               "capacity_bits": int(ds.diff_capacity(x, sr, cfg, key=key)),
               "framed_bits": int(len(ds.frame_bits(payload)))}
        try:
            if lam is None:
                y, st = enc(x.copy(), sr, payload, key, cfg, 1.0)
            else:
                y, st = enc(x.copy(), sr, payload, key, cfg, lam)
        except Exception as exc:
            rec.update(embed_ok=False,
                       error=f"{type(exc).__name__}: {exc}")
            info["variants"][name] = rec
            continue
        rec.update(embed_ok=True, **st,
                   decode_exact=bool(ds.diff_decode(y, sr, key, cfg)
                                     == payload),
                   wrong_key_decode=bool(
                       ds.diff_decode(y, sr, b"wrong-key-chaff", cfg)),
                   null_db=null_db(x, y),
                   sign_emb=sf.sign_stats(y, sr))
        info["variants"][name] = rec
        feats[name] = sf.extract_known(y, sr)
    os.makedirs(CACHE, exist_ok=True)
    flat = {f"{v}|{sc}|{g}": a for v, scales in feats.items()
            for sc, groups in scales.items() for g, a in groups.items()
            if g in GROUPS}
    np.savez_compressed(cn, **flat)
    with open(cj, "w") as fh:
        json.dump(info, fh, indent=1)
    return slug, info, False


def load_sith_feats(slugs):
    feats = {}
    for slug in slugs:
        per = {}
        z = np.load(os.path.join(SLICEB, slug + ".npz"))
        for scale in ("seg30", "whole"):
            per.setdefault("clean", {})[scale] = np.hstack(
                [z[f"clean|{scale}|{g}"] for g in GROUPS])
        z = np.load(os.path.join(CACHE, slug + ".npz"))
        for name, _ in LAMBDAS:
            for scale in ("seg30", "whole"):
                try:
                    per.setdefault(name, {})[scale] = np.hstack(
                        [z[f"{name}|{scale}|{g}"] for g in GROUPS])
                except KeyError:
                    pass
        feats[slug] = per
    return feats


def clf_job(args):
    feats, name, scale, clf, tracks = args
    import steganalysis_strong as ss
    import jitter_test as jt
    clean = {t: feats[t]["clean"][scale] for t in tracks}
    emb = {t: feats[t][name][scale] for t in tracks}
    res, scores = ss.loto(clean, emb, tracks, clf)
    res["ci95_cluster"] = ss.cluster_ci(scores, tracks, reps=1000)
    res["n_tracks"] = len(tracks)
    agg = None
    if scale == "seg30":
        split = {t: (scores[t][0], scores[t][1], len(clean[t]))
                 for t in tracks}
        agg = jt.aggregate(split, tracks)
    return name, scale, clf, res, agg


def mb_album(scores, tracks, seed=20261217):
    """Album AUC from per-track mean segment scores (unpaired/paired)."""
    import steganalysis_strong as ss
    rng = np.random.default_rng(seed)
    clean = {t: scores[t][0][:scores[t][1].tolist().index(1)]
             if 1 in scores[t][1] else scores[t][0] for t in tracks}
    # scores tuple is (s, y); clean segments come first in loto()
    clean = {}
    emb = {}
    for t in tracks:
        s, y = scores[t]
        clean[t] = s[y == 0]
        emb[t] = s[y == 1]
    cm = np.array([clean[t].mean() for t in tracks])
    em = np.array([emb[t].mean() for t in tracks])
    out = {}
    for m in (3, 5):
        if m > len(tracks):
            continue
        paired, unpaired = [], []
        for _ in range(20000):
            idx = rng.choice(len(tracks), size=m, replace=False)
            paired.append(em[idx].mean() > cm[idx].mean())
            idx2 = rng.choice(len(tracks), size=m, replace=False)
            unpaired.append(em[idx].mean() > cm[idx2].mean())
        out[f"album_{m}"] = {"auc_paired": float(np.mean(paired)),
                             "auc_unpaired": float(np.mean(unpaired))}
    out["track_mean_auc"] = ss.auc_score(
        np.concatenate([cm, em]),
        np.array([0] * len(tracks) + [1] * len(tracks)))
    return out


def multiband():
    import sliceC_common as C
    out = {}
    for ch in ("width", "fft"):
        magic = b"RC1" if ch == "width" else b"FB1"
        bits = C.frame_bits(C.MSG, magic)
        per_frac = {f: {"clean_f": {}, "emb_f": {}, "clean_w": {},
                        "emb_w": {}, "rows": []} for f in MB_FRACS}
        for t in MB_TRACKS:
            z = np.load(os.path.join(
                PERMFIX, f"{ch}12-permbal_f002-{t}.npz"))
            base = z["clean_base"].astype(np.float64)
            delta = z["clean_delta"].astype(np.float64)
            cand, valid = z["clean_cand"], z["clean_valid"]
            with open(os.path.join(
                    PERMFIX, f"{ch}12-permbal_f002-{t}.json")) as fh:
                real_info = json.load(fh)
            sels = C.sel_per_band(cand, ch, 12)
            slots = C.slot_order(sels, "keyedperm")[:len(bits)]
            payload_set = set(slots)
            duration_s = delta.shape[1] * 0.2
            clean_f = C.segment_groups(delta, base, cand, valid)
            clean_w = C.segment_groups(delta, base, cand, valid,
                                       seg_pairs=None)
            for f in MB_FRACS:
                d2, b2, sinfo = C.simulate(
                    delta, base, cand, sels, bits, order="keyedperm",
                    balance=True, mag_floor=0.02)
                cap = int(round(f * sinfo["flips"]))
                chaff_flips = 0
                if cap > 0:
                    chaff_flips = C._compensating_chaff(
                        delta, d2, b2, cand, payload_set, max_flips=cap)
                read = np.array([1 if d2[b, p] >= 0 else 0
                                 for b, p in slots])
                # construction decode of masked bits == simulate check
                pf = per_frac[f]
                pf["clean_f"][t] = clean_f
                pf["emb_f"][t] = C.segment_groups(d2, b2, cand, valid)
                pf["clean_w"][t] = clean_w
                pf["emb_w"][t] = C.segment_groups(d2, b2, cand, valid,
                                                  seg_pairs=None)
                pf["rows"].append(dict(
                    track=t, duration_s=duration_s,
                    capacity_bits=int(sinfo["capacity"]),
                    framed_bits=int(len(bits)),
                    payload_flips=int(sinfo["flips"]),
                    chaff_cap=int(cap), chaff_flips=int(chaff_flips),
                    sim_decode_ok=bool(sinfo["decode_ok"]),
                    real_null_db_f0=real_info.get("null_db"),
                    real_decode_ok_f0=real_info.get("decode_ok")))
        for f in MB_FRACS:
            pf = per_frac[f]
            entry = {"rows": pf["rows"], "auc_seg30": {},
                     "auc_whole": {}, "album": {}}
            for g in ("signbal", "signaware", "full"):
                clean = {t: pf["clean_f"][t][g] for t in MB_TRACKS}
                emb = {t: pf["emb_f"][t][g] for t in MB_TRACKS}
                for clf in ("logreg", "rf", "extratrees", "hgb"):
                    r = C.loto(clean, emb, MB_TRACKS, clf,
                               return_scores=True)
                    e = dict(auc=r["auc"],
                             mean_per_track=r["mean_per_track"],
                             n_seg_per_class=r["n_seg_per_class"])
                    if clf == "logreg":
                        e["bootstrap_ci95"] = C.cluster_bootstrap_ci(
                            r["_scores"], MB_TRACKS)
                        if g in ("signaware", "full"):
                            entry["album"][g] = mb_album(
                                r["_scores"], MB_TRACKS)
                    entry["auc_seg30"][f"{g}_{clf}"] = e
                cleanw = {t: pf["clean_w"][t][g] for t in MB_TRACKS}
                embw = {t: pf["emb_w"][t][g] for t in MB_TRACKS}
                r = C.loto(cleanw, embw, MB_TRACKS, "logreg")
                entry["auc_whole"][f"{g}_logreg"] = dict(
                    auc=r["auc"], mean_per_track=r["mean_per_track"])
            out[f"{ch}12_f{f}"] = entry
            sa = entry["auc_seg30"]["signaware_logreg"]["auc"]
            fu = entry["auc_seg30"]["full_logreg"]["auc"]
            print(f"mb {ch}12 f={f}: signaware {sa:.3f} full {fu:.3f} "
                  f"album5u {entry['album'].get('signaware', {}).get('album_5', {}).get('auc_unpaired', float('nan')):.3f}",
                  flush=True)
    return out


def summarize_sith(infos):
    rows = {}
    base_chaff = {}
    for slug, info in infos.items():
        r = info["variants"].get("1", {})
        if r.get("embed_ok"):
            base_chaff[slug] = r["chaff_flips"]
    for name, _ in LAMBDAS:
        recs = [(s, i["variants"][name]) for s, i in infos.items()
                if name in i["variants"]]
        ok = [(s, r) for s, r in recs if r.get("embed_ok")]
        def med(key, pairs=ok):
            vals = [r[key] for _, r in pairs if r.get(key) is not None]
            return float(np.median(vals)) if vals else None
        fracs = [r["chaff_flips"] / base_chaff[s] for s, r in ok
                 if base_chaff.get(s)]
        rows[name] = dict(
            n_embed=len(ok), n_tracks=len(recs),
            decode_exact=int(sum(r["decode_exact"] for _, r in ok)),
            wrong_key_decode=int(sum(r["wrong_key_decode"]
                                     for _, r in ok)),
            capacity_bits_median=med("capacity_bits"),
            capacity_bits_per_min_median=float(np.median(
                [r["capacity_bits"] / (infos[s]["duration_s"] / 60)
                 for s, r in ok])) if ok else None,
            framed_bits_per_min_median=float(np.median(
                [r["framed_bits"] / (infos[s]["duration_s"] / 60)
                 for s, r in ok])) if ok else None,
            duration_s_median=float(np.median(
                [infos[s]["duration_s"] for s, _ in ok])) if ok else None,
            null_db_median=med("null_db"),
            payload_flips_median=med("payload_flips"),
            chaff_flips_median=med("chaff_flips"),
            chaff_frac_of_current_median=(float(np.median(fracs))
                                          if fracs else None),
            chaff_per_payload_flip_median=float(np.median(
                [r["chaff_flips"] / max(r["payload_flips"], 1)
                 for _, r in ok])) if ok else None)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--skip-multiband", action="store_true")
    args = ap.parse_args()
    import sign_fixes as sf
    t0 = time.time()
    infos = {}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(sith_track_job, t): t for t in sf.TRACKS}
        for fut in as_completed(futs):
            slug, info, cached = fut.result()
            infos[slug] = info
            print(f"sith track {slug} {'cached' if cached else 'done'} "
                  f"{time.time()-t0:.0f}s", flush=True)
    slugs = [t[1] for t in sf.TRACKS]
    feats = load_sith_feats(slugs)
    jobs = []
    for name, _ in LAMBDAS:
        tr = [s for s in slugs if name in feats[s]
              and "seg30" in feats[s][name]]
        for scale in ("seg30", "whole"):
            for clf in ("logreg", "rf", "extratrees", "hgb"):
                jobs.append((feats, name, scale, clf, tr))
    auc, agg = {}, {}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        for name, scale, clf, res, a in ex.map(clf_job, jobs):
            auc.setdefault(name, {}).setdefault(scale, {})[clf] = res
            if a:
                agg.setdefault(name, {})[clf] = a
            print("sith", name, scale, clf, round(res["auc_pooled"], 3),
                  f"{time.time()-t0:.0f}s", flush=True)
    out = {"generated": "2026-12-17",
           "sith": {"tracks": infos, "summary": summarize_sith(infos),
                    "auc": auc, "aggregation": agg},
           "runtime_s": round(time.time() - t0, 1)}
    if not args.skip_multiband:
        out["multiband"] = multiband()
        out["runtime_s"] = round(time.time() - t0, 1)
    with open(os.path.join(HERE, "chaff-sweep-results.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote chaff-sweep-results.json", round(time.time() - t0, 1),
          "s")


if __name__ == "__main__":
    main()
