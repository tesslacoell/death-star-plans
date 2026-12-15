#!/usr/bin/env python3
"""Mono-native embedding test, 2026-12-15.

Question: dynamics/FFT do not survive stereo->embed->mono fold-down
(candidate-set drift, confirmation-2026-12-15 PM-1). Does the order
stereo->mono fold FIRST -> embed on the mono signal -> decode mono work?

Carriers: the six confirmation masters in ~/dynstego/confirm-corpus
(44.1 kHz stereo). Mono carriers are written as actual one-channel
float32 WAVs in ~/dynstego/mono-native-corpus, folded (L+R)/2 before
any embedding. Every config is also run on the stereo original as a
paired comparison. Payload "Death Star plans!!", key rebellion-key.

Configs: dynamics stormtrooper/moff/grandmoff/darthvader; FFT amplitude
bands 12/16, order 12, 250 Hz floor untouched below.
Metrics: capacity, relative null, exact decode, wrong-key control;
stereo jobs also embed-then-fold decode (known-failure control), mono
jobs also dual-mono (duplicated channel) decode. AUC spot checks:
dynamics |pair-ratio| histogram LOTO (stormtrooper, darthvader) and
FFT pooled/full band features LOTO (12/16), clean vs embedded within
each domain, adversary knows scheme/geometry.
Compute: bailetaraan only. Per-job cache ~/dynstego/mono-native-cache.
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

os.environ.setdefault("FFTBAND_ORDER", "12")
import numpy as np
from scipy.io import wavfile

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
CORPUS = os.path.expanduser("~/dynstego/confirm-corpus")
MONO_CORPUS = os.path.expanduser("~/dynstego/mono-native-corpus")
CACHE = os.path.expanduser("~/dynstego/mono-native-cache")
KEY = b"rebellion-key"
WRONG = b"empire-key"
MSG = b"Death Star plans!!"
TRACKS = ["catch-master", "hearts-master", "midnightride-master",
          "psyop-master", "whatitsounds-master", "velvetmind"]
DYN_PRESETS = ["stormtrooper", "moff", "grandmoff", "darthvader"]
FFT_BANDS = [12, 16]


def null_db(y, x):
    return float(20 * np.log10(np.sqrt(np.mean((y - x) ** 2)) /
                                (np.sqrt(np.mean(x ** 2)) + 1e-18)))


def fold(x):
    return x.mean(axis=1, keepdims=True)


def load(slug, domain):
    import rancor as R
    root = MONO_CORPUS if domain == "mono" else CORPUS
    return R.load(os.path.join(root, slug + ".wav"))


def dyn_hist_feats(x, sr):
    """30 s segment histogram of |adjacent-window peak ratio| (dB)."""
    import deathstar as ds
    edges = np.array([0, 0.1, 0.3, 0.5, 0.8, 1.0, 1.2, 1.5, 2.0, 3.0, 1e9])
    vals, _, _ = ds.window_peaks(x, sr, 100.0)
    ratio = np.abs(ds.pair_ratios(vals))
    seg = 150
    rows = []
    for i in range(0, len(ratio) - seg + 1, seg):
        h, _ = np.histogram(ratio[i:i + seg], bins=edges)
        rows.append((h / h.sum()).tolist())
    return rows


def dynamics_job(slug, domain, preset):
    import deathstar as ds
    sr, x = load(slug, domain)
    cfg = ds.resolve_config({"preset": preset})
    out = {"channels": int(x.shape[1])}
    try:
        if preset == "moff":
            thresh = ds.median_thresh(x, sr, cfg)
            out["thresh_db"] = float(thresh)
            out["capacity"] = int(ds.threshold_capacity(x, sr, cfg, thresh))
            y = ds.threshold_encode(x, sr, MSG, KEY, cfg, thresh)
            decode = lambda sig, key=KEY, t=thresh: ds.threshold_decode(
                sig, sr, key, cfg, t)
            out["median_thresh_decode_ok"] = bool(
                decode(y, t=ds.median_thresh(y, sr, cfg)) == MSG)
        else:
            out["capacity"] = int(ds.diff_capacity(x, sr, cfg))
            y = ds.diff_encode(x, sr, MSG, KEY, cfg)
            decode = lambda sig, key=KEY: ds.diff_decode(sig, sr, key, cfg)
        out["null_db"] = null_db(y, x)
        out["peak_dbfs"] = float(20 * np.log10(np.max(np.abs(y)) + 1e-18))
        out["decode_ok"] = bool(decode(y) == MSG)
        out["wrong_key_ok"] = bool(decode(y, WRONG) == MSG)
        if domain == "stereo":
            out["embed_then_fold_ok"] = bool(decode(fold(y)) == MSG)
        else:
            out["dual_mono_ok"] = bool(
                decode(np.repeat(y, 2, axis=1)) == MSG)
        if preset in ("stormtrooper", "darthvader"):
            out["auc_feats_clean"] = dyn_hist_feats(x, sr)
            out["auc_feats_emb"] = dyn_hist_feats(y, sr)
    except Exception as exc:
        out["decode_ok"] = False
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def fft_feats(tr, sig, nbands):
    import fftband_probe as fb
    import multiband_classifier as mb
    meas = fb.measure(tr, sig, nbands, 250.0, True)
    bands = [(A, dA, fb.valid(rms))
             for A, dA, rms in meas[1:]]  # skip untouched low component
    pooled, full = mb.segment_features(bands)
    return pooled.tolist(), full.tolist()


def fft_job(slug, domain, nbands):
    import fftband_probe as fb
    assert fb.ORDER == 12
    root = MONO_CORPUS if domain == "mono" else CORPUS
    tr = fb.Track(os.path.join(root, slug + ".wav"))
    out = {"channels": int(tr.x.shape[1])}
    try:
        y, info = fb.encode(tr, nbands, 250.0, True)
        out.update({k: info[k] for k in
                    ("capacity", "null_db", "peak_dbfs", "converged",
                     "decode_ok", "bit_errors", "cand_drift",
                     "max_gain_db", "repair_iters")})
        # wrong-key control: selection domains are keyed
        fb.KEY = WRONG
        try:
            dec, _, _ = fb.decode_signal(tr, y, nbands, 250.0, True)
            out["wrong_key_ok"] = bool(dec == MSG)
        finally:
            fb.KEY = KEY
        if domain == "stereo":
            dec, errors, drift = fb.decode_signal(
                tr, fold(y), nbands, 250.0, True)
            out["embed_then_fold_ok"] = bool(dec == MSG)
            out["embed_then_fold_bit_errors"] = int(errors)
            out["embed_then_fold_drift"] = int(drift)
        else:
            dec, errors, drift = fb.decode_signal(
                tr, np.repeat(y, 2, axis=1), nbands, 250.0, True)
            out["dual_mono_ok"] = bool(dec == MSG)
            out["dual_mono_bit_errors"] = int(errors)
            out["dual_mono_drift"] = int(drift)
        clean_p, clean_f = fft_feats(tr, tr.x, nbands)
        emb_p, emb_f = fft_feats(tr, y, nbands)
        out["auc_feats_clean_pooled"] = clean_p
        out["auc_feats_emb_pooled"] = emb_p
        out["auc_feats_clean_full"] = clean_f
        out["auc_feats_emb_full"] = emb_f
    except Exception as exc:
        out["decode_ok"] = False
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def run_job(job):
    domain, config, slug = job
    os.makedirs(CACHE, exist_ok=True)
    cache = os.path.join(CACHE, f"{domain}-{config}-{slug}.json")
    if os.path.exists(cache):
        with open(cache) as fh:
            return job, json.load(fh), "cached"
    t0 = time.time()
    if config.startswith("fft"):
        result = fft_job(slug, domain, int(config[3:]))
    else:
        result = dynamics_job(slug, domain, config)
    result["wall_s"] = round(time.time() - t0, 1)
    with open(cache, "w") as fh:
        json.dump(result, fh)
    return job, result, f"{time.time() - t0:.0f}s"


def make_mono_corpus():
    import rancor as R
    os.makedirs(MONO_CORPUS, exist_ok=True)
    for slug in TRACKS:
        dst = os.path.join(MONO_CORPUS, slug + ".wav")
        if os.path.exists(dst):
            continue
        sr, x = R.load(os.path.join(CORPUS, slug + ".wav"))
        assert x.shape[1] == 2, (slug, x.shape)
        wavfile.write(dst, sr, fold(x)[:, 0].astype(np.float32))
        print("mono carrier", dst, flush=True)


def auc_spots(results):
    import multiband_classifier as mb
    out = {}
    for domain in ("mono", "stereo"):
        for preset in ("stormtrooper", "darthvader"):
            clean = {t: np.array(results[t][domain][preset]
                                 ["auc_feats_clean"]) for t in TRACKS}
            emb = {t: np.array(results[t][domain][preset]
                               ["auc_feats_emb"]) for t in TRACKS}
            a, per = mb.loto(clean, emb, TRACKS)
            out[f"{domain}-dynamics-{preset}"] = {
                "auc_hist_pooled": a, "auc_hist_per_track": per}
        for nb in FFT_BANDS:
            cfg = f"fft{nb}"
            ok = [t for t in TRACKS
                  if results[t][domain][cfg].get("decode_ok")]
            entry = {"tracks_decode_ok": ok}
            for kind in ("pooled", "full"):
                clean = {t: np.array(results[t][domain][cfg]
                                     [f"auc_feats_clean_{kind}"])
                         for t in ok}
                emb = {t: np.array(results[t][domain][cfg]
                                   [f"auc_feats_emb_{kind}"]) for t in ok}
                a, per = mb.loto(clean, emb, ok)
                entry[f"auc_{kind}"] = a
                entry[f"auc_{kind}_per_track"] = per
            out[f"{domain}-{cfg}"] = entry
    return out


def strip_feats(results):
    for slug in results:
        for domain in results[slug]:
            for cfg in results[slug][domain]:
                for k in list(results[slug][domain][cfg]):
                    if k.startswith("auc_feats"):
                        del results[slug][domain][cfg][k]
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true",
                    help="one representative job: mono fft12 catch-master")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    make_mono_corpus()
    configs = DYN_PRESETS + [f"fft{n}" for n in FFT_BANDS]
    if a.smoke:
        job = ("mono", "fft12", "catch-master")
        _, result, msg = run_job(job)
        print("SMOKE", job, msg,
              {k: result.get(k) for k in
               ("capacity", "null_db", "converged", "decode_ok",
                "bit_errors", "cand_drift", "max_gain_db", "wall_s")})
        return
    jobs = [(d, c, t) for d in ("mono", "stereo") for c in configs
            for t in TRACKS]
    # heavy FFT jobs first for load balance
    jobs.sort(key=lambda j: (not j[1].startswith("fft"), j[1], j[0]))
    results = {t: {"mono": {}, "stereo": {}} for t in TRACKS}
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futs = [pool.submit(run_job, j) for j in jobs]
        for fut in as_completed(futs):
            (domain, config, slug), result, msg = fut.result()
            results[slug][domain][config] = result
            print(domain, config, slug, msg,
                  "ok" if result.get("decode_ok") else "FAIL",
                  flush=True)
    auc = auc_spots(results)
    print("AUC", json.dumps(auc, indent=1))
    out_path = os.path.expanduser("~/dynstego/mono-native-results.json")
    with open(out_path, "w") as fh:
        json.dump({"tracks": strip_feats(results), "auc": auc}, fh, indent=1)
    print("DONE", out_path)


if __name__ == "__main__":
    main()
