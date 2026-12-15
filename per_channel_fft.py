#!/usr/bin/env python3
"""Per-channel (L/R as independent mono carriers) embedding test, 2026-12-15.

Question (Tess): mono-native FFT/dynamics works when the fold happens
before embedding. Can L and R instead each be treated as a mono carrier,
with independent payloads/keys per channel, doubling the channel count?
What does that do to capacity, null, stereo image, and detectability?

Carriers: six confirmation masters in ~/dynstego/confirm-corpus.
FFT: 12 bands, order 12, 250 Hz floor untouched below, jabba-equivalent
forcing (fftband_probe.py), independent payload/key per channel, plus a
fresh paired stereo-FFT encode (equal L/R gains) as control.
Dynamics: stormtrooper + darthvader differential presets per channel,
independent payload/key; stereo comparison from mono-native-results.json.
Metrics: per-channel/total capacity, exact decode from the recombined
stereo file, wrong-key and cross-channel-key controls, relative null,
stereo-image impact (100 ms width statistic W=10log10(E_side/E_mid)
change distribution, L/R correlation change, overall side/mid ratio),
AUC spot checks (LOTO logistic, 30 s segments, adversary knows
scheme/geometry; per-channel features concatenated L+R).
Compute: bailetaraan only. Per-job cache ~/dynstego/per-channel-cache.
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

os.environ.setdefault("FFTBAND_ORDER", "12")
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
CORPUS = os.path.expanduser("~/dynstego/confirm-corpus")
CACHE = os.path.expanduser("~/dynstego/per-channel-cache")
TRACKS = ["catch-master", "hearts-master", "midnightride-master",
          "psyop-master", "whatitsounds-master", "velvetmind"]
PAYLOADS = [b"Left Death Star!!!", b"Right Death Star!!"]  # 18 bytes each
KEYS = [b"rebellion-key-left", b"rebellion-key-right"]
STEREO_PAYLOAD = b"Death Star plans!!"
STEREO_KEY = b"rebellion-key"
WRONG = b"empire-key"
NBANDS = 12


def null_db(y, x):
    return float(20 * np.log10(np.sqrt(np.mean((y - x) ** 2)) /
                                (np.sqrt(np.mean(x ** 2)) + 1e-18)))


def load(slug):
    import rancor as R
    return R.load(os.path.join(CORPUS, slug + ".wav"))


def make_track(sr, x):
    import fftband_probe as fb
    import rancor as R
    tr = object.__new__(fb.Track)
    tr.sr = sr
    tr.x = x
    tr.n = int(round(sr * R.WIN_MS / 1000.0))
    tr.total = len(x) // tr.n
    tr.pairs = tr.total // 2
    return tr


def image_metrics(x, y, sr):
    """Stereo-image change: width statistic + correlation, 100 ms windows."""
    n = int(round(sr * 0.1))
    total = min(len(x), len(y)) // n

    def stats(sig):
        seg = sig[:total * n].reshape(total, n, 2)
        L, Rr = seg[:, :, 0], seg[:, :, 1]
        mid, side = (L + Rr) / 2, (L - Rr) / 2
        e_mid = np.einsum('ij,ij->i', mid, mid) / n
        e_side = np.einsum('ij,ij->i', side, side) / n
        e_l = np.einsum('ij,ij->i', L, L) / n
        e_r = np.einsum('ij,ij->i', Rr, Rr) / n
        cov = np.einsum('ij,ij->i', L, Rr) / n
        W = 10 * np.log10((e_side + 1e-18) / (e_mid + 1e-18))
        corr = cov / (np.sqrt(e_l * e_r) + 1e-18)
        return W, corr, e_mid, e_side

    W0, c0, em0, es0 = stats(x)
    W1, c1, em1, es1 = stats(y)
    med = np.median(em0[em0 > 0]) if np.any(em0 > 0) else 1e-18
    valid = em0 > med * 1e-4  # mid energy within 40 dB of median window
    dW = (W1 - W0)[valid]
    dc = (c1 - c0)[valid]
    overall_corr = lambda s: float(np.corrcoef(s[:, 0], s[:, 1])[0, 1])
    return {
        "width_median_clean_db": float(np.median(W0[valid])),
        "width_median_emb_db": float(np.median(W1[valid])),
        "dwidth_median_db": float(np.median(dW)),
        "dwidth_median_abs_db": float(np.median(np.abs(dW))),
        "dwidth_p90_abs_db": float(np.percentile(np.abs(dW), 90)),
        "dwidth_max_abs_db": float(np.max(np.abs(dW))),
        "corr_overall_clean": overall_corr(x),
        "corr_overall_emb": overall_corr(y),
        "dcorr_median_abs": float(np.median(np.abs(dc))),
        "dcorr_p90_abs": float(np.percentile(np.abs(dc), 90)),
        "side_mid_overall_clean_db": float(
            10 * np.log10(es0.sum() / (em0.sum() + 1e-18))),
        "side_mid_overall_emb_db": float(
            10 * np.log10(es1.sum() / (em1.sum() + 1e-18))),
        "valid_windows": int(valid.sum()),
        "windows": int(total),
    }


def fft_feats(tr, sig):
    import fftband_probe as fb
    import multiband_classifier as mb
    meas = fb.measure(tr, sig, NBANDS, 250.0, True)
    bands = [(A, dA, fb.valid(rms)) for A, dA, rms in meas[1:]]
    pooled, full = mb.segment_features(bands)
    return pooled, full


def fft_pair_job(slug):
    """Encode L and R independently, recombine, decode each from stereo."""
    import fftband_probe as fb
    assert fb.ORDER == 12
    sr, x = load(slug)
    y = np.zeros_like(x)
    chans, feats = [], {}
    for ch in (0, 1):
        mono = x[:, ch:ch + 1].copy()
        tr = make_track(sr, mono)
        fb.KEY, fb.PAYLOAD = KEYS[ch], PAYLOADS[ch]
        ych, info = fb.encode(tr, NBANDS, 250.0, True)
        y[:, ch:ch + 1] = ych
        clean_p, clean_f = fft_feats(tr, mono)
        emb_p, emb_f = fft_feats(tr, ych)
        feats[f"clean_{ch}_pooled"] = clean_p
        feats[f"clean_{ch}_full"] = clean_f
        feats[f"emb_{ch}_pooled"] = emb_p
        feats[f"emb_{ch}_full"] = emb_f
        chans.append({k: info[k] for k in
                      ("capacity", "null_db", "peak_dbfs", "converged",
                       "decode_ok", "bit_errors", "cand_drift",
                       "max_gain_db", "repair_iters")})
    # decode each channel back out of the recombined stereo signal
    for ch in (0, 1):
        tr = make_track(sr, x[:, ch:ch + 1].copy())
        mono = y[:, ch:ch + 1]
        fb.KEY, fb.PAYLOAD = KEYS[ch], PAYLOADS[ch]
        dec, errors, drift = fb.decode_signal(tr, mono, NBANDS, 250.0, True)
        fb.KEY = WRONG
        dec_wrong, _, _ = fb.decode_signal(tr, mono, NBANDS, 250.0, True)
        fb.KEY, fb.PAYLOAD = KEYS[1 - ch], PAYLOADS[1 - ch]
        dec_cross, _, _ = fb.decode_signal(tr, mono, NBANDS, 250.0, True)
        chans[ch].update(decode_exact=bool(dec == PAYLOADS[ch]),
                         decode_bit_errors=int(errors),
                         decode_cand_drift=int(drift),
                         wrong_key_ok=bool(dec_wrong == PAYLOADS[ch]),
                         cross_key_ok=bool(dec_cross == PAYLOADS[ch]))
    out = {"L": chans[0], "R": chans[1],
           "capacity_total": int(chans[0]["capacity"] + chans[1]["capacity"]),
           "null_db": null_db(y, x),
           "peak_dbfs": float(20 * np.log10(np.max(np.abs(y)) + 1e-18)),
           "image": image_metrics(x, y, sr)}
    return out, feats


def fft_stereo_job(slug):
    import fftband_probe as fb
    assert fb.ORDER == 12
    sr, x = load(slug)
    tr = make_track(sr, x)
    fb.KEY, fb.PAYLOAD = STEREO_KEY, STEREO_PAYLOAD
    y, info = fb.encode(tr, NBANDS, 250.0, True)
    dec, errors, drift = fb.decode_signal(tr, y, NBANDS, 250.0, True)
    clean_p, clean_f = fft_feats(tr, x)
    emb_p, emb_f = fft_feats(tr, y)
    out = {k: info[k] for k in ("capacity", "null_db", "peak_dbfs",
                                "converged", "decode_ok", "bit_errors",
                                "cand_drift", "max_gain_db", "repair_iters")}
    out.update(decode_exact=bool(dec == STEREO_PAYLOAD),
               image=image_metrics(x, y, sr))
    return out, {"clean_pooled": clean_p, "clean_full": clean_f,
                 "emb_pooled": emb_p, "emb_full": emb_f}


def dyn_hist_feats(x, sr):
    import deathstar as ds
    edges = np.array([0, 0.1, 0.3, 0.5, 0.8, 1.0, 1.2, 1.5, 2.0, 3.0, 1e9])
    vals, _, _ = ds.window_peaks(x, sr, 100.0)
    ratio = np.abs(ds.pair_ratios(vals))
    seg = 150
    rows = []
    for i in range(0, len(ratio) - seg + 1, seg):
        h, _ = np.histogram(ratio[i:i + seg], bins=edges)
        rows.append((h / h.sum()).tolist())
    return np.array(rows)


def dynamics_job(slug, preset):
    import deathstar as ds
    sr, x = load(slug)
    cfg = ds.resolve_config({"preset": preset})
    y = np.zeros_like(x)
    chans = []
    feats = {}
    for ch in (0, 1):
        mono = x[:, ch:ch + 1].copy()
        cap = int(ds.diff_capacity(mono, sr, cfg))
        ych = ds.diff_encode(mono, sr, PAYLOADS[ch], KEYS[ch], cfg)
        y[:, ch:ch + 1] = ych
        chans.append({"capacity": cap, "null_db": null_db(ych, mono)})
        feats[f"clean_{ch}"] = dyn_hist_feats(mono, sr)
        feats[f"emb_{ch}"] = dyn_hist_feats(ych, sr)
    # decode each channel back out of the recombined stereo signal
    for ch in (0, 1):
        mono = y[:, ch:ch + 1]
        chans[ch].update(
            decode_exact=bool(ds.diff_decode(
                mono, sr, KEYS[ch], cfg) == PAYLOADS[ch]),
            wrong_key_ok=bool(ds.diff_decode(
                mono, sr, WRONG, cfg) == PAYLOADS[ch]),
            cross_key_ok=bool(ds.diff_decode(
                mono, sr, KEYS[1 - ch], cfg) == PAYLOADS[ch]))
    out = {"channels": chans,
           "capacity_total": int(sum(c["capacity"] for c in chans)),
           "null_db": null_db(y, x),
           "peak_dbfs": float(20 * np.log10(np.max(np.abs(y)) + 1e-18)),
           "image": image_metrics(x, y, sr)}
    return out, feats


def run_job(job):
    kind, slug = job
    os.makedirs(CACHE, exist_ok=True)
    tag = f"{kind}-{slug}"
    js = os.path.join(CACHE, tag + ".json")
    npz = os.path.join(CACHE, tag + ".npz")
    if os.path.exists(js) and os.path.exists(npz):
        with open(js) as fh:
            return job, json.load(fh), "cached"
    t0 = time.time()
    try:
        if kind == "fft-pair":
            result, feats = fft_pair_job(slug)
        elif kind == "fft-stereo":
            result, feats = fft_stereo_job(slug)
        elif kind.startswith("dyn-"):
            result, feats = dynamics_job(slug, kind[4:])
        else:
            raise ValueError(kind)
    except Exception as exc:
        result, feats = {"decode_exact": False,
                         "error": f"{type(exc).__name__}: {exc}"}, {}
    result["wall_s"] = round(time.time() - t0, 1)
    with open(js, "w") as fh:
        json.dump(result, fh, indent=1)
    np.savez(npz, **feats)
    return job, result, f"{time.time() - t0:.0f}s"


def load_feats(kind, slug):
    return np.load(os.path.join(CACHE, f"{kind}-{slug}.npz"))


def auc_spots(results):
    import multiband_classifier as mb
    out = {}
    # FFT per-channel: concatenated L+R pooled features
    ok = [t for t in TRACKS
          if results[t]["fft"]["L"].get("decode_exact")
          and results[t]["fft"]["R"].get("decode_exact")]
    entry = {"tracks_decode_ok": ok}
    for kind in ("pooled", "full"):
        clean, emb = {}, {}
        for t in ok:
            f = load_feats("fft-pair", t)
            n = min(len(f[f"clean_0_{kind}"]), len(f[f"clean_1_{kind}"]))
            clean[t] = np.hstack([f[f"clean_0_{kind}"][:n],
                                  f[f"clean_1_{kind}"][:n]])
            emb[t] = np.hstack([f[f"emb_0_{kind}"][:n],
                                f[f"emb_1_{kind}"][:n]])
        a, per = mb.loto(clean, emb, ok)
        entry[f"auc_{kind}"] = a
        entry[f"auc_{kind}_per_track"] = per
    out["fft-perchannel-12band"] = entry
    # FFT stereo control
    ok = [t for t in TRACKS if results[t]["fft"]["stereo"].get("decode_exact")]
    entry = {"tracks_decode_ok": ok}
    for kind in ("pooled", "full"):
        clean = {t: load_feats("fft-stereo", t)[f"clean_{kind}"] for t in ok}
        emb = {t: load_feats("fft-stereo", t)[f"emb_{kind}"] for t in ok}
        a, per = mb.loto(clean, emb, ok)
        entry[f"auc_{kind}"] = a
        entry[f"auc_{kind}_per_track"] = per
    out["fft-stereo-12band"] = entry
    # dynamics per-channel
    for preset in ("stormtrooper", "darthvader"):
        ok = [t for t in TRACKS
              if all(c.get("decode_exact")
                     for c in results[t]["dynamics"][preset]["channels"])]
        clean, emb = {}, {}
        for t in ok:
            f = load_feats(f"dyn-{preset}", t)
            n = min(len(f["clean_0"]), len(f["clean_1"]))
            clean[t] = np.hstack([f["clean_0"][:n], f["clean_1"][:n]])
            emb[t] = np.hstack([f["emb_0"][:n], f["emb_1"][:n]])
        a, per = mb.loto(clean, emb, ok)
        out[f"dynamics-perchannel-{preset}"] = {
            "tracks_decode_ok": ok, "auc_hist_pooled": a,
            "auc_hist_per_track": per}
    return out


def med(vals):
    return float(np.median(vals)) if vals else None


def summarize(results):
    s = {}
    fft = [results[t]["fft"] for t in TRACKS]
    s["fft_perchannel"] = {
        "decode_both": sum(1 for f in fft if f["L"].get("decode_exact")
                           and f["R"].get("decode_exact")),
        "capacity_L": [f["L"].get("capacity") for f in fft],
        "capacity_R": [f["R"].get("capacity") for f in fft],
        "capacity_total": [f["capacity_total"] for f in fft],
        "capacity_total_median": med([f["capacity_total"] for f in fft]),
        "null_db": [f["null_db"] for f in fft],
        "null_median": med([f["null_db"] for f in fft]),
        "converged_L": sum(1 for f in fft if f["L"].get("converged")),
        "converged_R": sum(1 for f in fft if f["R"].get("converged")),
        "dwidth_median_abs_median": med(
            [f["image"]["dwidth_median_abs_db"] for f in fft]),
        "dwidth_p90_abs_median": med(
            [f["image"]["dwidth_p90_abs_db"] for f in fft]),
        "dcorr_median_abs_median": med(
            [f["image"]["dcorr_median_abs"] for f in fft]),
    }
    s["fft_stereo"] = {
        "decode": sum(1 for f in fft if f["stereo"].get("decode_exact")),
        "capacity": [f["stereo"].get("capacity") for f in fft],
        "capacity_median": med([f["stereo"]["capacity"] for f in fft]),
        "null_median": med([f["stereo"]["null_db"] for f in fft]),
        "dwidth_median_abs_median": med(
            [f["stereo"]["image"]["dwidth_median_abs_db"] for f in fft]),
    }
    s["fft_capacity_ratio_total_over_stereo"] = [
        round(f["capacity_total"] / f["stereo"]["capacity"], 3)
        for f in fft]
    s["fft_capacity_ratio_median"] = med(
        s["fft_capacity_ratio_total_over_stereo"])
    for preset in ("stormtrooper", "darthvader"):
        dyn = [results[t]["dynamics"][preset] for t in TRACKS]
        s[f"dynamics_{preset}"] = {
            "decode_both": sum(
                1 for d in dyn
                if all(c.get("decode_exact") for c in d["channels"])),
            "capacity_total": [d["capacity_total"] for d in dyn],
            "capacity_total_median": med([d["capacity_total"] for d in dyn]),
            "null_median": med([d["null_db"] for d in dyn]),
            "dwidth_median_abs_median": med(
                [d["image"]["dwidth_median_abs_db"] for d in dyn]),
            "dwidth_p90_abs_median": med(
                [d["image"]["dwidth_p90_abs_db"] for d in dyn]),
            "dcorr_median_abs_median": med(
                [d["image"]["dcorr_median_abs"] for d in dyn]),
        }
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true",
                    help="one job: fft-pair catch-master")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    if a.smoke:
        job, result, msg = run_job(("fft-pair", "catch-master"))
        print("SMOKE", job, msg,
              {k: result.get(k) for k in
               ("capacity_total", "null_db", "wall_s")},
              result.get("L"), result.get("R"), flush=True)
        return
    kinds = ["fft-pair", "fft-stereo",
             "dyn-stormtrooper", "dyn-darthvader"]
    jobs = [(k, t) for k in kinds for t in TRACKS]
    raw = {}
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futs = {pool.submit(run_job, j): j for j in jobs}
        for fut in as_completed(futs):
            job, result, msg = fut.result()
            raw[job] = result
            print(job, msg, "cap", result.get("capacity",
                  result.get("capacity_total")),
                  "decode", result.get("decode_exact",
                  [c.get("decode_exact")
                   for c in result.get("channels", [])]),
                  flush=True)
    results = {}
    for t in TRACKS:
        pair = raw[("fft-pair", t)]
        pair["stereo"] = raw[("fft-stereo", t)]
        results[t] = {
            "fft": pair,
            "dynamics": {
                "stormtrooper": raw[("dyn-stormtrooper", t)],
                "darthvader": raw[("dyn-darthvader", t)]},
        }
    out = {"tracks": results, "summary": summarize(results),
           "auc": auc_spots(results)}
    dst = os.path.join(BASE, "per-channel-fft-results.json")
    with open(dst, "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out["summary"], indent=1))
    print(json.dumps({k: {kk: vv for kk, vv in v.items()
                           if not kk.endswith("per_track")}
                      for k, v in out["auc"].items()}, indent=1))
    print("wrote", dst)


if __name__ == "__main__":
    main()
