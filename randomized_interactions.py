#!/usr/bin/env python3
"""Randomized interaction sweep (2026-12-17).

Tess: predict how parameter changes interact; where do interactions
break? Randomize interactions and plot them, like the options sweep.

Design: Latin-hypercube randomized configurations, two arms.
  dynamics  48 configs, REAL sith embeds, 18 carriers, fresh
            payload+key per track/config. Parameters: window
            12.5-125 ms (log), density_den 1-4, chaff lambda
            none/log 0.3-100, payload 9-144 B (log), matrix on/off,
            balance on/off, chaff-jitter on/off.
  multiband 72 configs, series SIM on cached clean geometry
            (validated vs real permfix in prior sweeps), 6 carriers,
            width/FFT perm+balance+floor0.02. Parameters: channel,
            bands 4/8/12, filter order (width8: 2-16 from
            cache-filter-order clean series; otherwise 12),
            density_den 1-4, chaff fraction 0-1 of payload flips,
            payload 9-144 B (log), matrix on/off. Window fixed
            100 ms (cached geometry bound).
Adversary per config: known-geometry series sign-aware + full
features, seg30 LOTO logreg/RF/HGB, whole logreg, album-5 unpaired
from logreg segment scores. Capacity bits/min (slot + framed),
null (dynamics real; multiband flip-energy estimate calibrated to
real permfix base, labelled), decode exact / embed refusal,
wrong-key (dynamics real; multiband construction only).

Predictive model validation: config-level train/test split (stratified
by arm, seed fixed) + 5-fold CV; ridge-quadratic vs ExtraTrees vs
HGB regressors for seg AUC / album AUC / null; break classification
(seg>0.60 or album>0.75). Interaction strength: two-way partial
dependence variance from the ExtraTrees model + threshold heatmaps.

All compute on bailetaraan. Cache cache-randomized/ (not committed).
Writes randomized-interactions-results.json + CSV + graphs/.
Run: nice -n 10 ~/steg-strong-venv/bin/python \
       randomized_interactions.py --jobs 4
"""
import argparse, csv, hashlib, json, os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, \
    as_completed
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.expanduser("~/dynstego"))
sys.path.insert(0, HERE)
CACHE = os.path.join(HERE, "cache-randomized")
SLICEC = os.path.join(HERE, "sliceC-cache")
FILTERC = os.path.join(HERE, "cache-filter-order")
PERMFIX = os.path.join(HERE, "cache-permfix")
MB_TRACKS = ["digitalghost-master", "golden-master", "innocente-master",
             "more-master", "nightclub-premaster", "sabrina-premaster"]
SEED = 20261217


# ------------------------------------------------------------------ design
def lhs(n, d, seed):
    rng = np.random.default_rng(seed)
    cut = np.linspace(0, 1, n + 1)
    u = rng.random((n, d))
    pts = cut[:-1, None] + u * (cut[1] - cut[0])
    for j in range(d):
        rng.shuffle(pts[:, j])
    return pts


def design():
    cfgs = []
    u = lhs(48, 7, SEED)
    for i, r in enumerate(u):
        lam = None if r[2] < 0.12 else float(10 ** (-0.52 + r[2] * 2.52))
        cfgs.append(dict(
            id=f"dyn{i:02d}", arm="dynamics",
            win_ms=float(10 ** (np.log10(12.5) + r[0] * 1.0)),
            density_den=int(1 + min(3, int(r[1] * 4))),
            chaff_lambda=lam,
            payload_bytes=int(round(10 ** (np.log10(9) + r[3] *
                                           np.log10(16)))),
            matrix=bool(r[4] < 0.65), balance=bool(r[5] < 0.8),
            chaff_jitter=bool(r[6] < 0.4), bands=1, order=0,
            channel="dynamics"))
    u = lhs(72, 7, SEED + 1)
    for i, r in enumerate(u):
        ch = "width" if r[0] < 0.5 else "fft"
        bands = [4, 8, 12][min(2, int(r[1] * 3))]
        if ch == "width" and bands == 8:
            order = [2, 4, 6, 8, 10, 12, 16][min(6, int(r[2] * 7))]
        else:
            order = 12
        cfgs.append(dict(
            id=f"mb{i:02d}", arm="multiband", channel=ch, bands=bands,
            order=order, win_ms=100.0,
            density_den=int(1 + min(3, int(r[3] * 4))),
            chaff_frac=float(r[4] ** 1.5),
            payload_bytes=int(round(10 ** (np.log10(9) + r[5] *
                                           np.log10(16)))),
            matrix=bool(r[6] < 0.35), balance=True, chaff_jitter=False))
    return cfgs


def payload_key(cfg_id, slug, nbytes):
    seed = int.from_bytes(hashlib.sha256(
        f"randint-2026-12-17|{cfg_id}|{slug}".encode()).digest()[:8],
        "big")
    rng = np.random.default_rng(seed)
    return (rng.integers(0, 256, nbytes, dtype=np.uint8).tobytes(),
            rng.integers(0, 256, 16, dtype=np.uint8).tobytes())


def null_db(x, y):
    return float(20 * np.log10(np.sqrt(np.mean((y - x) ** 2)) /
                                (np.sqrt(np.mean(x ** 2)) + 1e-18)))


def album_from_scores(scores, tracks, seed=SEED):
    import sliceC_common as C
    rng = np.random.default_rng(seed)
    cm, em = [], []
    for t in tracks:
        s, y = scores[t]
        cm.append(s[y == 0].mean()); em.append(s[y == 1].mean())
    cm, em = np.array(cm), np.array(em)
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
        out[f"album{m}_paired"] = float(np.mean(paired))
        out[f"album{m}_unpaired"] = float(np.mean(unpaired))
    out["track_mean_auc"] = C.auc_score(
        np.concatenate([cm, em]),
        np.array([0] * len(tracks) + [1] * len(tracks)))
    return out


def adversary(clean_f, emb_f, clean_w, emb_w, tracks):
    """clean_f/emb_f: track -> segment_groups dict."""
    import sliceC_common as C
    out = {"seg": {}, "whole": {}, "album": {}}
    if len(tracks) < 3:
        return out
    for g in ("signaware", "full"):
        clean = {t: clean_f[t][g] for t in tracks}
        emb = {t: emb_f[t][g] for t in tracks}
        if min(len(clean[t]) for t in tracks) < 2:
            continue
        for clf in ("logreg", "rf", "hgb"):
            r = C.loto(clean, emb, tracks, clf, return_scores=True)
            out["seg"][f"{g}_{clf}"] = float(r["auc"])
            if clf == "logreg" and g == "signaware":
                out["album"] = album_from_scores(r["_scores"], tracks)
        cleanw = {t: clean_w[t][g] for t in tracks}
        embw = {t: emb_w[t][g] for t in tracks}
        r = C.loto(cleanw, embw, tracks, "logreg")
        out["whole"][f"{g}_logreg"] = float(r["auc"])
    if out["seg"]:
        out["seg_max"] = float(max(out["seg"].values()))
        out["seg_logreg"] = out["seg"].get("signaware_logreg")
    return out


# ---------------------------------------------------------------- dynamics
def dyn_series(x, sr, win_ms, cfg):
    import deathstar as ds
    base, delta, valid = [], [], []
    for c in range(2):
        cc = min(c, x.shape[1] - 1)
        v, _, _ = ds.window_peaks(x[:, cc:cc + 1], sr, win_ms)
        ratio = ds.pair_ratios(v)
        base.append(20 * np.log10(np.maximum(v, 1e-12)))
        delta.append(ratio)
        floor = 10 ** (cfg["min_peak_db"] / 20)
        valid.append((v[0:2 * len(ratio):2] >= floor) &
                     (v[1:2 * len(ratio):2] >= floor) &
                     (np.abs(ratio) < 90))
    vals, _, _ = ds.window_peaks(x, sr, win_ms)
    cand_list, _ = ds.diff_candidates(vals, cfg["cand_db"],
                                      cfg["min_peak_db"])
    cand = np.zeros((2, len(delta[0])), bool)
    cand[:, cand_list] = True
    return (np.array(base), np.array(delta), cand, np.array(valid))


def dyn_track_job(job):
    setname, slug, cfgs = job
    import deathstar as ds, rancor as R, sign_fixes as sf
    import sliceC_common as C
    from chaff_sweep import chaff_encoder
    cj = os.path.join(CACHE, f"dyn-{slug}.json")
    cn = os.path.join(CACHE, f"dyn-{slug}.npz")
    if os.path.exists(cj) and os.path.exists(cn):
        with open(cj) as fh:
            return slug, json.load(fh), True
    sr, x = R.load(os.path.join(sf.SETS[setname][0], slug + ".wav"))
    if x.ndim == 1:
        x = x[:, None]
    enc = chaff_encoder(ds)
    info = {"slug": slug, "duration_s": float(len(x) / sr), "cfgs": {}}
    feats = {}
    clean_cache = {}
    for cfgd in cfgs:
        expl = {"preset": "sith", "win_ms": cfgd["win_ms"],
                "density_den": cfgd["density_den"],
                "matrix_embedding": cfgd["matrix"],
                "codeword_balance": cfgd["balance"],
                "sign_chaff": cfgd["chaff_lambda"] is not None,
                "chaff_jitter": bool(cfgd["chaff_jitter"] and
                                     cfgd["chaff_lambda"] is not None)}
        cfg = ds.resolve_config(expl)
        payload, key = payload_key(cfgd["id"], slug,
                                   cfgd["payload_bytes"])
        rec = {"capacity_bits": int(ds.diff_capacity(x, sr, cfg, key=key)),
               "framed_bits": int(len(ds.frame_bits(payload)))}
        try:
            y, st = enc(x.copy(), sr, payload, key, cfg,
                        cfgd["chaff_lambda"] or 1.0)
        except Exception as exc:
            rec.update(embed_ok=False,
                       error=f"{type(exc).__name__}: {exc}"[:200])
            info["cfgs"][cfgd["id"]] = rec
            continue
        rec.update(embed_ok=True, **st,
                   decode_exact=bool(ds.diff_decode(y, sr, key, cfg)
                                     == payload),
                   wrong_key_decode=bool(ds.diff_decode(
                       y, sr, b"wrong-key-randint", cfg)),
                   null_db=null_db(x, y))
        info["cfgs"][cfgd["id"]] = rec
        seg_pairs = max(10, int(round(30000 / cfgd["win_ms"] / 2)))
        cb, cd, cc, cv = dyn_series(x, sr, cfgd["win_ms"], cfg)
        eb, ed, ec, ev = dyn_series(y, sr, cfgd["win_ms"], cfg)
        # adversary knows clean candidate geometry
        feats[cfgd["id"]] = {
            "clean": C.segment_groups(cd, cb, cc, cv,
                                      seg_pairs=seg_pairs),
            "emb": C.segment_groups(ed, eb, cc, cv,
                                    seg_pairs=seg_pairs),
            "clean_w": C.segment_groups(cd, cb, cc, cv, seg_pairs=None),
            "emb_w": C.segment_groups(ed, eb, cc, cv, seg_pairs=None)}
    os.makedirs(CACHE, exist_ok=True)
    flat = {}
    for cid, scales in feats.items():
        for sc, groups in scales.items():
            for g in ("signaware", "full"):
                flat[f"{cid}|{sc}|{g}"] = groups[g]
    np.savez_compressed(cn, **flat)
    with open(cj, "w") as fh:
        json.dump(info, fh, indent=1)
    return slug, info, False


def run_dynamics(cfgs, jobs):
    import sign_fixes as sf
    infos = {}
    with ProcessPoolExecutor(max_workers=jobs) as ex:
        futs = {ex.submit(dyn_track_job, (s, slug, cfgs)): slug
                for s, slug in sf.TRACKS}
        for fut in as_completed(futs):
            slug, info, cached = fut.result()
            infos[slug] = info
            print(f"dyn track {slug} {'cached' if cached else 'done'}",
                  flush=True)
    slugs = [t[1] for t in sf.TRACKS]
    feats = {}
    for slug in slugs:
        z = np.load(os.path.join(CACHE, f"dyn-{slug}.npz"))
        per = {}
        for k in z.files:
            cid, sc, g = k.split("|")
            per.setdefault(cid, {}).setdefault(sc, {})[g] = z[k]
        feats[slug] = per
    rows = []
    for cfgd in cfgs:
        tracks = [s for s in slugs if cfgd["id"] in feats[s]]
        recs = [(s, infos[s]["cfgs"][cfgd["id"]]) for s in slugs]
        ok = [(s, r) for s, r in recs if r.get("embed_ok")]
        def med(key, pairs=ok):
            vals = [r[key] for _, r in pairs if r.get(key) is not None]
            return float(np.median(vals)) if vals else None
        row = dict(cfgd)
        row.update(
            n_tracks=len(recs), n_embed=len(ok),
            decode_exact=int(sum(r["decode_exact"] for _, r in ok)),
            wrong_key_decode=int(sum(r["wrong_key_decode"]
                                     for _, r in ok)),
            capacity_bits_median=med("capacity_bits", recs),
            capacity_per_min=float(np.median(
                [r["capacity_bits"] / (infos[s]["duration_s"] / 60)
                 for s, r in recs])),
            framed_per_min=float(np.median(
                [r["framed_bits"] / (infos[s]["duration_s"] / 60)
                 for s, r in recs])),
            duration_s_median=float(np.median(
                [infos[s]["duration_s"] for s, _ in recs])),
            null_db_median=med("null_db"),
            payload_flips_median=med("payload_flips"),
            chaff_flips_median=med("chaff_flips"))
        row["_tracks"] = tracks
        rows.append(row)
    jobs_list = []
    for row in rows:
        tracks = row.pop("_tracks")
        sub = {t: feats[t][row["id"]] for t in tracks}
        jobs_list.append((row, tracks, sub))
    with ProcessPoolExecutor(max_workers=jobs) as ex:
        rows = list(ex.map(dyn_adv_job, jobs_list))
    return rows


def dyn_adv_job(args):
    row, tracks, sub = args
    if len(tracks) < 3:
        return row
    clean_f = {t: sub[t]["clean"] for t in tracks}
    emb_f = {t: sub[t]["emb"] for t in tracks}
    clean_w = {t: sub[t]["clean_w"] for t in tracks}
    emb_w = {t: sub[t]["emb_w"] for t in tracks}
    row["adversary"] = adversary(clean_f, emb_f, clean_w, emb_w, tracks)
    print(f"dyn {row['id']} embed {row['n_embed']}/18 seg_max "
          f"{row['adversary'].get('seg_max')}", flush=True)
    return row


# --------------------------------------------------------------- multiband
def mb_clean_series(cfgd, track):
    ch, bands, order = cfgd["channel"], cfgd["bands"], cfgd["order"]
    if ch == "width" and bands == 8 and order != 12:
        path = os.path.join(FILTERC, f"width8-o{order}-{track}.npz")
        if os.path.exists(path):
            z = np.load(path)
            return (z["clean_base"].astype(np.float64)[1:],
                    z["clean_delta"].astype(np.float64)[1:],
                    z["clean_cand"][1:], z["clean_valid"][1:])
    z = np.load(os.path.join(SLICEC, f"band-{ch}{bands}-{track}.npz"))
    return (z["clean_base"].astype(np.float64)[1:],
            z["clean_delta"].astype(np.float64)[1:],
            z["clean_cand"][1:], z["clean_valid"][1:])


def mb_config_job(cfgd):
    import sliceC_common as C
    from param_sweep import sel_per_band_den, matrix_sim
    ch, bands = cfgd["channel"], cfgd["bands"]
    magic = b"RC1" if ch == "width" else b"FB1"
    rows, clean_f, emb_f, clean_w, emb_w = [], {}, {}, {}, {}
    for t in MB_TRACKS:
        base, delta, cand, valid = mb_clean_series(cfgd, t)
        payload, key = payload_key(cfgd["id"], t,
                                   cfgd["payload_bytes"])
        bits = C.frame_bits(payload, magic)
        sels = sel_per_band_den(cand, ch, bands, cfgd["density_den"])
        # fresh key per track/config for slot perm + balance mask:
        # simulate() takes key; sel domains stay shipped-key based
        # (selection geometry), slot order/balance use fresh key.
        try:
            if cfgd["matrix"]:
                # matrix_sim uses shipped KEY internally; acceptable
                # bound, labelled in report
                d2, b2, info = matrix_sim(delta, base, cand, sels, bits)
                slots = C.slot_order(sels, "keyedperm")[
                    :3 * (len(bits) // 2)]
            else:
                d2, b2, info = C.simulate(
                    delta, base, cand, sels, bits, order="keyedperm",
                    balance=True, mag_floor=0.02, key=key)
                slots = C.slot_order(sels, "keyedperm", key)[:len(bits)]
        except Exception as exc:
            rows.append(dict(track=t, embed_ok=False,
                             error=f"{type(exc).__name__}: {exc}"[:200],
                             capacity_bits=int(sum(len(s) for s in sels)),
                             framed_bits=int(len(bits)),
                             duration_s=float(delta.shape[1] * 0.2)))
            continue
        cap_flips = int(round(cfgd["chaff_frac"] * info["flips"]))
        chaff_flips = 0
        if cap_flips > 0:
            chaff_flips = C._compensating_chaff(
                delta, d2, b2, cand, set(slots), max_flips=cap_flips)
        # flip-energy null proxy: sum of squared base adjustments
        flip_energy = float(np.sum((b2 - base) ** 2))
        info.update(track=t, embed_ok=True, chaff_flips=int(chaff_flips),
                    flip_energy=flip_energy,
                    duration_s=float(delta.shape[1] * 0.2),
                    framed_bits=int(len(bits)),
                    capacity_bits=int(info["capacity"]))
        rows.append(info)
        clean_f[t] = C.segment_groups(delta, base, cand, valid)
        emb_f[t] = C.segment_groups(d2, b2, cand, valid)
        clean_w[t] = C.segment_groups(delta, base, cand, valid,
                                      seg_pairs=None)
        emb_w[t] = C.segment_groups(d2, b2, cand, valid, seg_pairs=None)
    tracks = [t for t in MB_TRACKS if t in emb_f]
    ok = [r for r in rows if r.get("embed_ok")]
    def med(key, pairs=rows):
        vals = [r[key] for r in pairs if r.get(key) is not None]
        return float(np.median(vals)) if vals else None
    row = dict(cfgd)
    row.update(
        n_tracks=len(rows), n_embed=len(ok),
        decode_exact=int(sum(r["decode_ok"] for r in ok)),
        wrong_key_decode=None,
        capacity_bits_median=med("capacity_bits"),
        capacity_per_min=float(np.median(
            [r["capacity_bits"] / (r["duration_s"] / 60) for r in rows])),
        framed_per_min=float(np.median(
            [r["framed_bits"] / (r["duration_s"] / 60) for r in rows])),
        duration_s_median=med("duration_s"),
        payload_flips_median=med("flips", ok),
        chaff_flips_median=med("chaff_flips", ok),
        flip_energy_median=med("flip_energy", ok),
        null_db_median=None, rows=rows)
    if len(tracks) >= 3:
        row["adversary"] = adversary(clean_f, emb_f, clean_w, emb_w,
                                     tracks)
    return row


def calibrate_mb_null(rows):
    """Estimate multiband null from flip energy, calibrated per
    channel to real permfix permbal_f002 median null at 216-bit
    base config flip energy (simulated here at base geometry)."""
    import sliceC_common as C
    from param_sweep import sel_per_band_den
    calib = {}
    for ch in ("width", "fft"):
        energies, nulls = [], []
        for t in MB_TRACKS:
            base, delta, cand, valid = mb_clean_series(
                dict(channel=ch, bands=12, order=12), t)
            bits = C.frame_bits(C.MSG, b"RC1" if ch == "width"
                                else b"FB1")
            sels = sel_per_band_den(cand, ch, 12, 2)
            d2, b2, info = C.simulate(delta, base, cand, sels, bits,
                                      order="keyedperm", balance=True,
                                      mag_floor=0.02)
            energies.append(float(np.sum((b2 - base) ** 2)))
            with open(os.path.join(
                    PERMFIX, f"{ch}12-permbal_f002-{t}.json")) as fh:
                nulls.append(json.load(fh)["null_db"])
        calib[ch] = dict(flip_energy_median=float(np.median(energies)),
                         null_db_median=float(np.median(nulls)))
    for row in rows:
        if row["arm"] == "multiband" and row.get("flip_energy_median"):
            c = calib[row["channel"]]
            row["null_db_median"] = float(
                c["null_db_median"] + 10 * np.log10(
                    row["flip_energy_median"] / c["flip_energy_median"]))
            row["null_estimated"] = True
    return calib


# ---------------------------------------------------------- predictive model
def feature_row(r):
    lam = r.get("chaff_lambda")
    chaff = (r.get("chaff_frac") if r["arm"] == "multiband"
             else (0.0 if lam is None else 1.0 / (1.0 + np.log10(lam + 1))))
    return [
        1.0 if r["arm"] == "multiband" else 0.0,
        1.0 if r.get("channel") == "fft" else 0.0,
        np.log10(r["win_ms"]), np.log10(r["density_den"]),
        float(chaff), np.log10(r["payload_bytes"]),
        np.log10(max(r["bands"], 1)), float(r.get("order") or 0) / 12,
        1.0 if r["matrix"] else 0.0,
        1.0 if r.get("balance") else 0.0,
        np.log10(max(r["capacity_per_min"], 1)),
        np.log10(max(r["framed_per_min"], 1)),
        r["framed_per_min"] / max(r["capacity_per_min"], 1),
    ]


FEATURE_NAMES = ["multiband", "fft", "log_win", "log_density", "chaff",
                 "log_payload", "log_bands", "order12", "matrix",
                 "balance", "log_cap_min", "log_framed_min", "fill_frac"]


def predictive(rows):
    from sklearn.ensemble import ExtraTreesRegressor, \
        HistGradientBoostingRegressor
    from sklearn.linear_model import Ridge
    from sklearn.model_selection import KFold, train_test_split
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import PolynomialFeatures, StandardScaler
    from sklearn.metrics import mean_absolute_error, r2_score, \
        roc_auc_score
    usable = [r for r in rows if r.get("adversary", {}).get("seg_max")
              is not None and r["n_embed"] >= 3]
    X = np.array([feature_row(r) for r in usable])
    targets = {
        "seg_max": np.array([r["adversary"]["seg_max"] for r in usable]),
        "album5_unpaired": np.array([
            r["adversary"].get("album", {}).get("album5_unpaired",
                                                np.nan)
            for r in usable]),
        "null_db": np.array([r["null_db_median"] for r in usable],
                            dtype=float),
    }
    arms = np.array([r["arm"] for r in usable])
    idx = np.arange(len(usable))
    tr, te = train_test_split(idx, test_size=0.3, random_state=SEED,
                              stratify=arms)
    models = {
        "ridge_quadratic": lambda: make_pipeline(
            PolynomialFeatures(2, include_bias=False), StandardScaler(),
            Ridge(alpha=10.0)),
        "extra_trees": lambda: ExtraTreesRegressor(
            n_estimators=500, min_samples_leaf=3, random_state=SEED,
            n_jobs=2),
        "hgb": lambda: HistGradientBoostingRegressor(
            max_iter=300, learning_rate=0.05, max_depth=3,
            min_samples_leaf=8, l2_regularization=1.0,
            random_state=SEED),
    }
    out = {"n_usable": len(usable), "n_train": len(tr), "n_test": len(te),
           "test_ids": [usable[i]["id"] for i in te], "targets": {}}
    fitted = {}
    for tname, y in targets.items():
        ok = ~np.isnan(y)
        out["targets"][tname] = {}
        for mname, make in models.items():
            m = make()
            m.fit(X[tr][ok[tr]], y[tr][ok[tr]])
            pred = m.predict(X[te][ok[te]])
            # 5-fold CV on all usable
            kf = KFold(5, shuffle=True, random_state=SEED)
            cv_pred = np.full(len(y), np.nan)
            for a, b in kf.split(X[ok]):
                mm = make(); mm.fit(X[ok][a], y[ok][a])
                cv_pred[np.flatnonzero(ok)[b]] = mm.predict(X[ok][b])
            out["targets"][tname][mname] = dict(
                test_mae=float(mean_absolute_error(y[te][ok[te]], pred)),
                test_r2=float(r2_score(y[te][ok[te]], pred)),
                cv_mae=float(mean_absolute_error(y[ok], cv_pred[ok])),
                cv_r2=float(r2_score(y[ok], cv_pred[ok])),
                test_pred=[float(p) for p in pred],
                test_true=[float(v) for v in y[te][ok[te]]])
            if tname == "seg_max" and mname == "extra_trees":
                fitted["seg_max"] = m
    # break classification from seg model predictions (test)
    y = targets["seg_max"]; alb = targets["album5_unpaired"]
    brk = ((y > 0.60) | (alb > 0.75)).astype(int)
    pred = fitted["seg_max"].predict(X[te])
    out["break"] = dict(
        prevalence=float(brk.mean()), test_prevalence=float(brk[te].mean()),
        auc_seg_pred=float(roc_auc_score(brk[te], pred))
        if len(np.unique(brk[te])) > 1 else None)
    # permutation importance (test, seg_max extra trees)
    rng = np.random.default_rng(SEED)
    base_mae = mean_absolute_error(y[te], pred)
    imp = {}
    for j, name in enumerate(FEATURE_NAMES):
        Xp = X[te].copy(); rng.shuffle(Xp[:, j])
        imp[name] = float(mean_absolute_error(
            y[te], fitted["seg_max"].predict(Xp)) - base_mae)
    out["permutation_importance_seg"] = imp
    # two-way partial dependence interaction strength
    pairs = [("log_win", "log_payload"), ("log_win", "log_density"),
             ("chaff", "log_payload"), ("log_bands", "order12"),
             ("log_bands", "log_payload"),
             ("log_density", "log_payload"),
             ("log_win", "chaff"), ("fill_frac", "log_win")]
    inter = {}
    for a, b in pairs:
        ja, jb = FEATURE_NAMES.index(a), FEATURE_NAMES.index(b)
        ga = np.quantile(X[:, ja], np.linspace(0.05, 0.95, 9))
        gb = np.quantile(X[:, jb], np.linspace(0.05, 0.95, 9))
        pd2 = np.zeros((len(ga), len(gb)))
        for ia, va in enumerate(ga):
            for ib, vb in enumerate(gb):
                Xg = X.copy(); Xg[:, ja] = va; Xg[:, jb] = vb
                pd2[ia, ib] = fitted["seg_max"].predict(Xg).mean()
        # interaction = residual after additive row/col means
        resid = pd2 - pd2.mean(1, keepdims=True) \
            - pd2.mean(0, keepdims=True) + pd2.mean()
        inter[f"{a} x {b}"] = dict(
            pd_grid=pd2.tolist(), grid_a=ga.tolist(), grid_b=gb.tolist(),
            interaction_rms=float(np.sqrt(np.mean(resid ** 2))),
            pd_range=float(pd2.max() - pd2.min()))
    out["interactions"] = inter
    return out, usable


def graphs(rows, pred, usable):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    gdir = os.path.join(HERE, "graphs")
    os.makedirs(gdir, exist_ok=True)
    seg = np.array([r["adversary"]["seg_max"] for r in usable])
    alb = np.array([r["adversary"].get("album", {}).get(
        "album5_unpaired", np.nan) for r in usable])
    framed = np.array([r["framed_per_min"] for r in usable])
    arms = [r["arm"] for r in usable]
    fig, ax = plt.subplots(figsize=(8, 5))
    for arm, mk in (("dynamics", "o"), ("multiband", "s")):
        m = np.array([a == arm for a in arms])
        ax.scatter(framed[m], seg[m], marker=mk, label=arm, alpha=0.8)
    ax.axhline(0.60, ls="--", c="r", lw=1)
    ax.set_xscale("log"); ax.set_xlabel("framed bits/min")
    ax.set_ylabel("segment AUC max-clf")
    ax.set_title("Randomized interactions: capacity vs stealth")
    ax.legend(); ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(gdir, "randomized-capacity-auc.png"), dpi=150)
    fig.savefig(os.path.join(gdir, "randomized-capacity-auc.svg"))
    plt.close(fig)
    # interaction heatmaps (top 4 by interaction RMS)
    inter = sorted(pred["interactions"].items(),
                   key=lambda kv: -kv[1]["interaction_rms"])[:4]
    fig, axes = plt.subplots(2, 2, figsize=(10, 8))
    for ax, (name, d) in zip(axes.ravel(), inter):
        im = ax.imshow(np.array(d["pd_grid"]), origin="lower",
                       aspect="auto", vmin=0.48, vmax=0.85,
                       cmap="viridis")
        ax.set_title(f"{name}\ninteraction RMS {d['interaction_rms']:.3f}")
        ax.set_xlabel(name.split(" x ")[1]); ax.set_ylabel(
            name.split(" x ")[0])
        fig.colorbar(im, ax=ax, label="pred seg AUC")
    fig.suptitle("Two-way partial dependence (ExtraTrees, seg AUC)")
    fig.tight_layout()
    fig.savefig(os.path.join(gdir, "randomized-interactions.png"), dpi=150)
    fig.savefig(os.path.join(gdir, "randomized-interactions.svg"))
    plt.close(fig)
    # predicted vs observed, test split
    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    for ax, tname in zip(axes, ("seg_max", "album5_unpaired", "null_db")):
        d = pred["targets"][tname]["extra_trees"]
        ax.scatter(d["test_true"], d["test_pred"], alpha=0.8)
        lo = min(min(d["test_true"]), min(d["test_pred"]))
        hi = max(max(d["test_true"]), max(d["test_pred"]))
        ax.plot([lo, hi], [lo, hi], "r--", lw=1)
        ax.set_title(f"{tname}\ntest MAE {d['test_mae']:.3f} "
                     f"R2 {d['test_r2']:.2f}")
        ax.set_xlabel("observed"); ax.set_ylabel("predicted")
        ax.grid(alpha=0.3)
    fig.suptitle("Predictive model validation (held-out configs)")
    fig.tight_layout()
    fig.savefig(os.path.join(gdir, "randomized-pred-vs-obs.png"), dpi=150)
    fig.savefig(os.path.join(gdir, "randomized-pred-vs-obs.svg"))
    plt.close(fig)
    # album vs segment, null vs segment
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].scatter(seg, alb, alpha=0.8)
    axes[0].axhline(0.75, ls="--", c="r", lw=1)
    axes[0].axvline(0.60, ls="--", c="r", lw=1)
    axes[0].set_xlabel("segment AUC"); axes[0].set_ylabel("album5 AUC")
    axes[0].set_title("Aggregation break")
    nulls = np.array([r["null_db_median"] for r in usable], dtype=float)
    axes[1].scatter(nulls, seg, alpha=0.8)
    axes[1].set_xlabel("null dB (mb estimated)")
    axes[1].set_ylabel("segment AUC")
    axes[1].set_title("Null vs stealth")
    for ax in axes:
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(gdir, "randomized-album-null.png"), dpi=150)
    fig.savefig(os.path.join(gdir, "randomized-album-null.svg"))
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--skip-dynamics", action="store_true")
    ap.add_argument("--skip-multiband", action="store_true")
    args = ap.parse_args()
    t0 = time.time()
    cfgs = design()
    rows = []
    if not args.skip_dynamics:
        rows += run_dynamics([c for c in cfgs if c["arm"] == "dynamics"],
                             args.jobs)
    if not args.skip_multiband:
        mb = [c for c in cfgs if c["arm"] == "multiband"]
        with ProcessPoolExecutor(max_workers=args.jobs) as ex:
            for row in ex.map(mb_config_job, mb):
                rows.append(row)
                print(f"mb {row['id']} {row['channel']}{row['bands']}"
                      f"-o{row['order']} embed {row['n_embed']}/6 "
                      f"seg_max {row.get('adversary', {}).get('seg_max')}",
                      flush=True)
    calib = calibrate_mb_null(rows)
    pred, usable = predictive(rows)
    graphs(rows, pred, usable)
    out = dict(generated="2026-12-17", seed=SEED, design=cfgs,
               rows=rows, mb_null_calibration=calib, predictive=pred,
               runtime_s=round(time.time() - t0, 1))
    with open(os.path.join(HERE,
                           "randomized-interactions-results.json"),
              "w") as fh:
        json.dump(out, fh, indent=1, default=float)
    with open(os.path.join(HERE, "randomized-interactions.csv"),
              "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "arm", "channel", "win_ms", "density_den",
                    "chaff_lambda", "chaff_frac", "payload_bytes",
                    "bands", "order", "matrix", "n_embed", "n_tracks",
                    "decode_exact", "wrong_key_decode",
                    "capacity_per_min", "framed_per_min",
                    "duration_s_median", "null_db_median",
                    "seg_max", "seg_logreg", "album5_unpaired"])
        for r in rows:
            adv = r.get("adversary", {})
            w.writerow([r["id"], r["arm"], r.get("channel"),
                        round(r["win_ms"], 2), r["density_den"],
                        r.get("chaff_lambda"), r.get("chaff_frac"),
                        r["payload_bytes"], r["bands"], r.get("order"),
                        r["matrix"], r["n_embed"], r["n_tracks"],
                        r["decode_exact"], r.get("wrong_key_decode"),
                        round(r["capacity_per_min"], 1),
                        round(r["framed_per_min"], 1),
                        round(r["duration_s_median"], 1),
                        r.get("null_db_median"),
                        adv.get("seg_max"), adv.get("seg_logreg"),
                        adv.get("album", {}).get("album5_unpaired")])
    print(f"done {time.time() - t0:.0f}s usable {pred['n_usable']}",
          flush=True)


if __name__ == "__main__":
    main()
