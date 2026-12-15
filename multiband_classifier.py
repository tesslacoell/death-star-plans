#!/usr/bin/env python3
"""Steganalysis classifier AUC for multiband configs, 2026-12-15.

Same methodology as steganalysis_classifier.py: leave-one-track-out
logistic regression (numpy, L2=1.0) on 30 s segment features, adversary
knows the algorithm. Features are the multiband analogue of the original
36: pooled across active bands, the adjacent-pair |delta| histogram
(delta = dW for width, dA for FFT amplitude bands), sign balance /
autocorrelation (per band, averaged), spike fractions at the known
forced magnitudes (1.0 dB target, 3.0 dB guard), guard-zone and
candidate fractions, and base-series (W or A) stats. A secondary
"full" model adds per-band center/spike/candidate fractions.

Configs (all floor 250 Hz, order 12, key rebellion-key,
payload "Death Star plans!!", corpus = 6 tracks in ~/dynstego/corpus):
  rancor-jabba-12band-o12, rancor-bobafett-12band-o12,
  rancor-jabba-16band-o12, fftband-12band-o12, fftband-16band-o12

Embeddings are decode-verified; a track whose embedding does not
decode bit-exact is dropped from that config's LOTO (reported).
Features/info are cached as .npz/.json under ~/dynstego/multiband-auc-cache
so reruns only redo the classifier.
"""
import os, sys, json, time
os.environ.setdefault("FFTBAND_ORDER", "12")
import numpy as np
from concurrent.futures import ProcessPoolExecutor, as_completed

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
CORPUS = os.environ.get("DYNS_CORPUS",
                        os.path.expanduser("~/dynstego/corpus"))
CACHE = os.path.expanduser("~/dynstego/multiband-auc-cache")
KEY = b"rebellion-key"
MSG = b"Death Star plans!!"
TRACKS = ["digitalghost-master", "golden-master", "innocente-master",
          "more-master", "nightclub-premaster", "sabrina-premaster"]
CONFIGS = [
    # name, channel, preset-or-None, bands
    ("rancor-jabba-12band-o12", "width", "jabba", 12),
    ("rancor-bobafett-12band-o12", "width", "bobafett", 12),
    ("rancor-jabba-16band-o12", "width", "jabba", 16),
    ("fftband-12band-o12", "fft", None, 12),
    ("fftband-16band-o12", "fft", None, 16),
]
EDGES = [0, .1, .2, .3, .5, .7, .85, .95, 1.05, 1.2, 1.4, 1.6, 1.8,
         2.0, 2.5, 2.9, 3.1, 4, 6, 1e9]


def _ac(v, lag):
    if len(v) <= lag or np.std(v[:-lag]) == 0 or np.std(v[lag:]) == 0:
        return 0.0
    return float(np.corrcoef(v[:-lag], v[lag:])[0, 1])


def segment_features(bands, seg_pairs=150):
    """bands: list of (base, delta, win_valid) per active band.
    Returns (pooled_feats, full_feats) arrays, one row per 30 s segment."""
    pairs = min(len(d) for _, d, _ in bands)
    pooled_rows, full_rows = [], []
    for s in range(0, pairs - seg_pairs + 1, seg_pairs):
        e = s + seg_pairs
        all_d, all_base, valid_fracs = [], [], []
        sign_means, sign_acs, base_acs, base_diffs = [], [], [], []
        per_band = []
        for base, delta, win_valid in bands:
            d = delta[s:e]
            pv = win_valid[2 * s:2 * e:2] & win_valid[2 * s + 1:2 * e:2]
            dv = d[pv]
            bv = base[2 * s:2 * e][win_valid[2 * s:2 * e]]
            all_d.append(dv)
            all_base.append(bv)
            valid_fracs.append(float(np.mean(pv)))
            signs = np.where(dv >= 0, 1.0, -1.0)
            sign_means.append(float(np.mean(signs)) if len(signs) else 0.0)
            sign_acs.append([_ac(signs, lag) for lag in (1, 2, 4)])
            base_acs.append([_ac(bv, lag) for lag in (1, 2)])
            base_diffs.append(float(np.std(np.diff(bv))) if len(bv) > 1 else 0.0)
            ad = np.abs(dv)
            per_band += [
                float(np.mean(ad < 0.1)) if len(ad) else 0.0,
                float(np.mean(np.abs(ad - 1.0) < 0.02)) if len(ad) else 0.0,
                float(np.mean(np.abs(ad - 3.0) < 0.02)) if len(ad) else 0.0,
                float(np.mean(ad <= 2.0)) if len(ad) else 0.0,
                float(np.mean(ad)) if len(ad) else 0.0,
            ]
        d = np.concatenate(all_d)
        ad = np.abs(d)
        base = np.concatenate(all_base)
        hist, _ = np.histogram(ad, bins=EDGES)
        hist = hist / max(len(ad), 1)
        sac = np.mean(sign_acs, axis=0)
        bac = np.mean(base_acs, axis=0)
        pooled = list(hist) + [
            float(np.mean(sign_means)), float(sac[0]), float(sac[1]),
            float(sac[2]),
            float(np.mean(ad)), float(np.std(ad)), float(np.median(ad)),
            float(np.mean(np.abs(ad - 1.0) < 0.02)),   # spike @1.0 target
            float(np.mean(np.abs(ad - 3.0) < 0.02)),   # spike @3.0 guard
            float(np.mean((ad > 2.0) & (ad < 2.9))),    # guard-zone
            float(np.mean(ad <= 2.0)),                  # candidate frac
            float(np.mean(base)), float(np.std(base)),
            float(np.percentile(base, 90) - np.percentile(base, 10)),
            float(bac[0]), float(bac[1]),
            float(np.mean(base_diffs)),
            float(np.mean(valid_fracs)),
        ]
        pooled_rows.append(pooled)
        full_rows.append(pooled + per_band)
    return np.array(pooled_rows), np.array(full_rows)


def width_bands(x, sr, cfg):
    import deathstar as ds
    meas, *_ = ds._width_measure(x, sr, cfg)
    out = []
    for b, (W, dw, mid_rms, side_rms) in enumerate(meas):
        if cfg["bands"] > 1 and b == 0:
            continue  # untouched lows
        out.append((W, dw, ds._width_valid(mid_rms, side_rms)))
    return out


def fft_bands(tr, x, nbands):
    import fftband_probe as fb
    meas = fb.measure(tr, x, nbands, 250.0, True)
    out = []
    for b, (A, dA, rms_db) in enumerate(meas):
        if b == 0:
            continue  # untouched lows
        out.append((A, dA, fb.valid(rms_db)))
    return out


def load_track(track):
    import rancor as R
    return R.load(os.path.join(CORPUS, track + ".wav"))


def clean_job(args):
    os.makedirs(CACHE, exist_ok=True)
    channel, nbands, track = args
    tag = f"clean-{channel}{nbands}-{track}"
    npz = os.path.join(CACHE, tag + ".npz")
    if os.path.exists(npz):
        return tag, "cached"
    t0 = time.time()
    sr, x = load_track(track)
    if channel == "width":
        import deathstar as ds
        cfg = ds.resolve_config({"preset": "jabba", "bands": nbands,
                                 "order": 12, "floor_hz": 250.0})
        bands = width_bands(x, sr, cfg)
    else:
        import fftband_probe as fb
        tr = fb.Track(os.path.join(CORPUS, track + ".wav"))
        bands = fft_bands(tr, x, nbands)
    pooled, full = segment_features(bands)
    np.savez(npz, pooled=pooled, full=full)
    return tag, f"{pooled.shape} {time.time()-t0:.0f}s"


def embed_job(args):
    os.makedirs(CACHE, exist_ok=True)
    name, channel, preset, nbands, track = args
    tag = f"{name}-{track}"
    npz = os.path.join(CACHE, tag + ".npz")
    js = os.path.join(CACHE, tag + ".json")
    if os.path.exists(npz) and os.path.exists(js):
        return tag, "cached"
    t0 = time.time()
    sr, x = load_track(track)
    info = {"config": name, "track": track}
    try:
        if channel == "width":
            import deathstar as ds
            cfg = ds.resolve_config({"preset": preset, "bands": nbands,
                                     "order": 12, "floor_hz": 250.0})
            info["capacity"] = int(ds.width_capacity(x, sr, cfg, KEY))
            y = ds.width_encode(x, sr, MSG, KEY, cfg)
            info["decode_ok"] = bool(ds.width_decode(y, sr, KEY, cfg) == MSG)
            info["null_db"] = float(20 * np.log10(
                np.sqrt(np.mean((y - x) ** 2)) /
                (np.sqrt(np.mean(x ** 2)) + 1e-18)))
            bands = width_bands(y, sr, cfg)
        else:
            import fftband_probe as fb
            assert fb.ORDER == 12, fb.ORDER
            tr = fb.Track(os.path.join(CORPUS, track + ".wav"))
            y, einfo = fb.encode(tr, nbands, 250.0, True)
            info.update({k: einfo[k] for k in
                         ("capacity", "null_db", "converged", "decode_ok",
                          "bit_errors", "cand_drift", "max_gain_db",
                          "repair_iters")})
            bands = fft_bands(tr, y, nbands)
    except Exception as exc:  # recorded, track dropped from LOTO
        info["decode_ok"] = False
        info["error"] = f"{type(exc).__name__}: {exc}"
        with open(js, "w") as fh:
            json.dump(info, fh, indent=1)
        return tag, f"FAILED {info['error']} {time.time()-t0:.0f}s"
    pooled, full = segment_features(bands)
    np.savez(npz, pooled=pooled, full=full)
    info["segments"] = int(len(pooled))
    info["wall_s"] = round(time.time() - t0, 1)
    with open(js, "w") as fh:
        json.dump(info, fh, indent=1)
    return tag, (f"decode_ok={info['decode_ok']} null={info['null_db']:.1f} "
                 f"cap={info['capacity']} {time.time()-t0:.0f}s")


def auc(scores, labels):
    pos = scores[labels == 1]
    neg = scores[labels == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    wins = sum((p > neg).sum() + 0.5 * (p == neg).sum() for p in pos)
    return float(wins / (len(pos) * len(neg)))


def train_logreg(X, y, l2=1.0, iters=2000, lr=0.1):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    w = np.zeros(Z.shape[1])
    b = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(Z @ w + b)))
        g = p - y
        w -= lr * (Z.T @ g / len(y) + l2 * w / len(y))
        b -= lr * g.mean()
    return w, b, mu, sd


def loto(clean, emb, tracks):
    all_s, all_y, per = [], [], {}
    for held in tracks:
        rest = [t for t in tracks if t != held]
        Xtr = np.vstack([clean[t] for t in rest] + [emb[t] for t in rest])
        ytr = np.array([0] * sum(len(clean[t]) for t in rest) +
                       [1] * sum(len(emb[t]) for t in rest), float)
        w, b, mu, sd = train_logreg(Xtr, ytr)
        Xte = np.vstack([clean[held], emb[held]])
        yte = np.array([0] * len(clean[held]) + [1] * len(emb[held]))
        s = ((Xte - mu) / sd) @ w + b
        per[held] = auc(s, yte)
        all_s.extend(s)
        all_y.extend(yte)
    return auc(np.array(all_s), np.array(all_y)), per


def main():
    os.makedirs(CACHE, exist_ok=True)
    workers = int(os.environ.get("MB_WORKERS", "6"))
    clean_jobs = [(ch, nb, t) for ch, nb in
                  [("width", 12), ("width", 16), ("fft", 12), ("fft", 16)]
                  for t in TRACKS]
    # longest tracks first for load balance
    order = {t: i for i, t in enumerate(
        ["innocente-master", "sabrina-premaster", "nightclub-premaster",
         "golden-master", "more-master", "digitalghost-master"])}
    embed_jobs = [(n, ch, p, nb, t) for n, ch, p, nb in CONFIGS
                  for t in TRACKS]
    embed_jobs.sort(key=lambda j: order[j[4]])
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(clean_job, j) for j in clean_jobs]
        futs += [pool.submit(embed_job, j) for j in embed_jobs]
        for fut in as_completed(futs):
            tag, msg = fut.result()
            print(tag, msg, flush=True)

    results = {}
    for name, channel, preset, nbands in CONFIGS:
        infos, tracks = {}, []
        for t in TRACKS:
            with open(os.path.join(CACHE, f"{name}-{t}.json")) as fh:
                infos[t] = json.load(fh)
            if infos[t].get("decode_ok"):
                tracks.append(t)
        entry = {"channel": channel, "preset": preset, "bands": nbands,
                 "order": 12, "floor_hz": 250.0,
                 "tracks_used": tracks,
                 "tracks_dropped": [t for t in TRACKS if t not in tracks],
                 "per_track_info": infos}
        if len(tracks) >= 3:
            for kind in ("pooled", "full"):
                clean, emb = {}, {}
                for t in tracks:
                    clean[t] = np.load(os.path.join(
                        CACHE, f"clean-{channel}{nbands}-{t}.npz"))[kind]
                    emb[t] = np.load(os.path.join(
                        CACHE, f"{name}-{t}.npz"))[kind]
                pooled_auc, per = loto(clean, emb, tracks)
                entry[f"auc_{kind}"] = pooled_auc
                entry[f"auc_{kind}_per_track"] = per
                entry[f"n_features_{kind}"] = int(clean[tracks[0]].shape[1])
            entry["segments_per_class"] = int(sum(
                len(np.load(os.path.join(
                    CACHE, f"clean-{channel}{nbands}-{t}.npz"))["pooled"])
                for t in tracks))
            # single-feature spike@1.0 (pooled feature index 18+7=25)
            clean = {t: np.load(os.path.join(
                CACHE, f"clean-{channel}{nbands}-{t}.npz"))["pooled"]
                for t in tracks}
            emb = {t: np.load(os.path.join(
                CACHE, f"{name}-{t}.npz"))["pooled"] for t in tracks}
            idx = len(EDGES) - 1 + 7
            s = np.concatenate([np.concatenate([clean[t][:, idx] for t in tracks]),
                                np.concatenate([emb[t][:, idx] for t in tracks])])
            y = np.array([0] * sum(len(clean[t]) for t in tracks) +
                         [1] * sum(len(emb[t]) for t in tracks))
            entry["auc_spike1_single_feature"] = auc(s, y)
            entry["spike1_clean_mean"] = float(np.mean(
                np.concatenate([clean[t][:, idx] for t in tracks])))
            entry["spike1_emb_mean"] = float(np.mean(
                np.concatenate([emb[t][:, idx] for t in tracks])))
            cidx = 0  # center bin [0,0.1)
            entry["center_clean_mean"] = float(np.mean(
                np.concatenate([clean[t][:, cidx] for t in tracks])))
            entry["center_emb_mean"] = float(np.mean(
                np.concatenate([emb[t][:, cidx] for t in tracks])))
        results[name] = entry
        print(name, "tracks", len(tracks),
              "AUC pooled", entry.get("auc_pooled"),
              "full", entry.get("auc_full"),
              "spike1", entry.get("auc_spike1_single_feature"), flush=True)
    out = os.path.join(BASE, "multiband-classifier-results.json")
    with open(out, "w") as fh:
        json.dump(results, fh, indent=1)
    print("wrote", out)


if __name__ == "__main__":
    main()
