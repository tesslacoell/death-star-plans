#!/usr/bin/env python3
"""Full end-to-end confirmation on NEW carriers, 2026-12-15.

Carriers (never embedded before, copies in ~/dynstego/confirm-corpus):
  catch-master       Exposure Kills & Jordana - Catch (Master)
  hearts-master      ExposureKills_Hearts-16b441kMASTER
  midnightride-master Orville Peck ft Kylie/Diplo - Midnight Ride (EK Remix) Master
  psyop-master       UwU Underground - Can't Stop the Psyop (EK Remix) Master
  whatitsounds-master Huntrix - What it Sounds Like (EK Remix) Master
  velvetmind         Betty X - THE VELVET MIND
All 44.1 kHz stereo. Originals on exposurekills, untouched.
Compute: bailetaraan only. Payload "Death Star plans!!", key rebellion-key.

Claims checked vs published (SUMMARY-2026-12-14.md + repro + stealth AUC):
 dynamics: stormtrooper clean/MP3/mono, moff clean/static-gain/MP3-fail,
   grandmoff clean/ride2/ride6, darthvader clean, dynamics AUC spot
 width: jabba/bobafett/lukeskywalker single clean, bobafett MP3,
   jabba MP3-fail, mono kills width cleanly; 12-band o12 jabba/bobafett/
   lukeskywalker clean, bobafett12 MP3, mono spot
 FFT: 12/16-band o12 clean, fft16 MP3-fail, fft12 mono
 geometry: lukeskywalker+bobafett --geometry key round-trip, wrong key fails
 AUC spot: width stealth 12-band vs jabba12 control (known geometry),
   dynamics stormtrooper vs darthvader histogram LOTO
 capacities/nulls recorded per config.
Per-job cache ~/dynstego/confirm-cache/*.json, resumable.
"""
import os, sys, json, time
os.environ.setdefault("FFTBAND_ORDER", "12")
import numpy as np
from concurrent.futures import ProcessPoolExecutor, as_completed

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
CORPUS = os.path.expanduser("~/dynstego/confirm-corpus")
CACHE = os.path.expanduser("~/dynstego/confirm-cache")
# set before any ProcessPool forkserver starts; workers inherit env
os.environ["DYNS_CORPUS"] = CORPUS
os.environ["DYNS_CACHE"] = CACHE
KEY = b"rebellion-key"
WRONG = b"empire-key"
MSG = b"Death Star plans!!"
TRACKS = ["catch-master", "hearts-master", "midnightride-master",
          "psyop-master", "whatitsounds-master", "velvetmind"]


def null_db(y, x):
    return float(20 * np.log10(np.sqrt(np.mean((y - x) ** 2)) /
                                (np.sqrt(np.mean(x ** 2)) + 1e-18)))


def mono(x):
    m = x.mean(axis=1, keepdims=True)
    return np.repeat(m, 2, axis=1)


def load(slug):
    import rancor as R
    return R.load(os.path.join(CORPUS, slug + ".wav"))


def dynamics_job(slug):
    import deathstar as ds
    from reproducibility import mp3_roundtrip, ride
    sr, x = load(slug)
    out = {"sr": sr, "dur_s": round(len(x) / sr, 1),
           "peak_dbfs": float(20 * np.log10(np.max(np.abs(x)) + 1e-18))}
    for preset in ("stormtrooper", "grandmoff", "darthvader"):
        cfg = ds.resolve_config({"preset": preset})
        e = {"capacity": int(ds.diff_capacity(x, sr, cfg))}
        try:
            y = ds.diff_encode(x, sr, MSG, KEY, cfg)
            e["null_db"] = null_db(y, x)
            e["clean_ok"] = bool(ds.diff_decode(y, sr, KEY, cfg) == MSG)
            e["mono_ok"] = bool(ds.diff_decode(mono(y), sr, KEY, cfg) == MSG)
            e["wrong_key_ok"] = bool(ds.diff_decode(y, sr, WRONG, cfg) == MSG)
            if preset == "stormtrooper":
                z, zl, lag = mp3_roundtrip(y, sr)
                e["mp3_ok"] = bool(ds.diff_decode(z, sr, KEY, cfg) == MSG)
                e["mp3_lag"] = lag
                if not e["mp3_ok"]:
                    e["mp3_lag_aligned_ok"] = bool(
                        ds.diff_decode(zl, sr, KEY, cfg) == MSG)
            if preset == "grandmoff":
                e["ride_2db_60s_ok"] = bool(
                    ds.diff_decode(ride(y, sr, 2, 60), sr, KEY, cfg) == MSG)
                e["ride_6db_30s_ok"] = bool(
                    ds.diff_decode(ride(y, sr, 6, 30), sr, KEY, cfg) == MSG)
        except Exception as exc:
            e["clean_ok"] = False
            e["error"] = f"{type(exc).__name__}: {exc}"
        out[preset] = e
    # moff threshold
    cfg = ds.resolve_config({"preset": "moff"})
    e = {}
    try:
        thresh = ds.median_thresh(x, sr, cfg)
        e["thresh_db"] = thresh
        e["capacity"] = int(ds.threshold_capacity(x, sr, cfg, thresh))
        y = ds.threshold_encode(x, sr, MSG, KEY, cfg, thresh)
        e["null_db"] = null_db(y, x)
        e["clean_ok"] = bool(ds.threshold_decode(y, sr, KEY, cfg, thresh) == MSG)
        for g in (2.5, -2.9):
            e[f"gain_{g:+.1f}db_ok"] = bool(
                ds.threshold_decode(y * 10 ** (g / 20), sr, KEY, cfg,
                                    thresh) == MSG)
        z, zl, lag = mp3_roundtrip(y, sr)
        e["mp3_ok"] = bool(ds.threshold_decode(z, sr, KEY, cfg, thresh) == MSG)
        e["mp3_lag"] = lag
    except Exception as exc:
        e["clean_ok"] = False
        e["error"] = f"{type(exc).__name__}: {exc}"
    out["moff"] = e
    return out


def width_job(args):
    slug, label, explicit, transforms = args
    import deathstar as ds
    from reproducibility import mp3_roundtrip
    sr, x = load(slug)
    cfg = ds.resolve_config(explicit)
    out = {}
    try:
        out["capacity"] = int(ds.width_capacity(x, sr, cfg, KEY))
        y = ds.width_encode(x, sr, MSG, KEY, cfg)
        out["null_db"] = null_db(y, x)
        out["clean_ok"] = bool(ds.width_decode(y, sr, KEY, cfg) == MSG)
        if "mono" in transforms:
            out["mono_decode"] = ds.width_decode(mono(y), sr, KEY, cfg)
            out["mono_ok"] = bool(out["mono_decode"] == MSG)
            out["mono_decode"] = (out["mono_decode"].decode("utf-8", "replace")
                                  if out["mono_decode"] else None)
        if "wrongkey" in transforms:
            out["wrong_key_ok"] = bool(
                ds.width_decode(y, sr, WRONG, cfg) == MSG)
        if "mp3" in transforms:
            z, zl, lag = mp3_roundtrip(y, sr)
            out["mp3_ok"] = bool(ds.width_decode(z, sr, KEY, cfg) == MSG)
            out["mp3_lag"] = lag
            if not out["mp3_ok"]:
                out["mp3_lag_aligned_ok"] = bool(
                    ds.width_decode(zl, sr, KEY, cfg) == MSG)
    except Exception as exc:
        out["clean_ok"] = False
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


WIDTH_CONFIGS = [
    ("jabba1", {"preset": "jabba"}, ("mono", "mp3")),
    ("bobafett1", {"preset": "bobafett"}, ("mono", "mp3")),
    ("lukeskywalker1", {"preset": "lukeskywalker"}, ("mono",)),
    ("jabba12", {"preset": "jabba", "bands": 12, "order": 12,
                 "floor_hz": 250.0}, ("mono",)),
    ("bobafett12", {"preset": "bobafett", "bands": 12, "order": 12,
                    "floor_hz": 250.0}, ("mp3",)),
    ("lukeskywalker12", {"preset": "lukeskywalker", "bands": 12,
                         "order": 12, "floor_hz": 250.0}, ()),
    ("lukeskywalker-geomkey", {"preset": "lukeskywalker",
                               "geometry": "key"}, ("wrongkey",)),
    ("bobafett-geomkey", {"preset": "bobafett", "geometry": "key"},
     ("wrongkey",)),
]


def fft_job(args):
    slug, nbands = args
    import fftband_probe as fb
    from reproducibility import mp3_roundtrip
    assert fb.ORDER == 12
    tr = fb.Track(os.path.join(CORPUS, slug + ".wav"))
    out = {}
    try:
        y, info = fb.encode(tr, nbands, 250.0, True)
        out.update({k: info[k] for k in
                    ("capacity", "null_db", "converged", "decode_ok",
                     "bit_errors", "cand_drift", "max_gain_db",
                     "repair_iters") if k in info})
        out["clean_ok"] = bool(info["decode_ok"])
        if nbands == 12:
            dec, errors, drift = fb.decode_signal(tr, mono(y), 12, 250.0, True)
            out["mono_ok"] = bool(dec == MSG)
            out["mono_bit_errors"] = int(errors)
        if nbands == 16:
            z, zl, lag = mp3_roundtrip(y, tr.sr)
            dec, errors, drift = fb.decode_signal(tr, z, 16, 250.0, True)
            out["mp3_ok"] = bool(dec == MSG)
            out["mp3_bit_errors"] = int(errors)
            out["mp3_lag"] = lag
    except Exception as exc:
        out["clean_ok"] = False
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def dyn_auc_feats(slug):
    """30 s segment histogram features of |pair ratio| clean vs embedded."""
    import deathstar as ds
    sr, x = load(slug)
    edges = np.array([0, 0.1, 0.3, 0.5, 0.8, 1.0, 1.2, 1.5, 2.0, 3.0, 1e9])

    def feats(sig):
        vals, _, _ = ds.window_peaks(sig, sr, 100.0)
        ratio = np.abs(ds.pair_ratios(vals))
        seg = 150
        rows = []
        for i in range(0, len(ratio) - seg + 1, seg):
            h, _ = np.histogram(ratio[i:i + seg], bins=edges)
            rows.append(h / h.sum())
        return np.array(rows)

    out = {"clean": feats(x)}
    for preset in ("stormtrooper", "darthvader"):
        cfg = ds.resolve_config({"preset": preset})
        y = ds.diff_encode(x, sr, MSG, KEY, cfg)
        out[preset] = feats(y)
        out[preset + "_decode_ok"] = bool(
            ds.diff_decode(y, sr, KEY, cfg) == MSG)
    return out


def run_job(args):
    kind, slug = args
    os.makedirs(CACHE, exist_ok=True)
    cache = os.path.join(CACHE, f"{kind}-{slug}.json")
    if os.path.exists(cache):
        with open(cache) as fh:
            return kind, slug, json.load(fh), "cached"
    t0 = time.time()
    if kind == "dynamics":
        result = dynamics_job(slug)
    elif kind.startswith("width-"):
        label = kind[6:]
        cfg = [c for c in WIDTH_CONFIGS if c[0] == label][0]
        result = width_job((slug, label, cfg[1], cfg[2]))
    elif kind in ("fft12", "fft16"):
        result = fft_job((slug, int(kind[3:])))
    else:
        raise ValueError(kind)
    result["wall_s"] = round(time.time() - t0, 1)
    with open(cache, "w") as fh:
        json.dump(result, fh, indent=1, default=str)
    return kind, slug, result, f"{time.time()-t0:.0f}s"


def auc_spots():
    """Stealth width12 vs jabba12 control + dynamics histogram AUC."""
    os.environ["DYNS_CORPUS"] = CORPUS
    os.environ["DYNS_CACHE"] = CACHE
    import multiband_classifier as mb
    import stealth_multiband_classifier as sm
    mb.CORPUS = CORPUS
    sm.CACHE = CACHE
    os.makedirs(CACHE, exist_ok=True)
    jobs = []
    for t in TRACKS:
        jobs.append(("clean", ("width", "12band-o12", 12, 12, 250.0, t)))
        jobs.append(("embed", ("width-stealth-12band-o12", "width",
                               "stealth", 12, t)))
        jobs.append(("embed", ("width-jabba-12band-o12-ctl", "width",
                               "jabba", 12, t)))
    # embed_job also writes wrong-geometry feats for UNKNOWN_SOURCES; keep
    sm.UNKNOWN_SOURCES = []
    with ProcessPoolExecutor(max_workers=12) as pool:
        futs = [pool.submit(sm.clean_job if k == "clean" else sm.embed_job, a)
                for k, a in jobs]
        for f in as_completed(futs):
            print("auc-feats", f.result(), flush=True)
    clean_tags = {t: f"clean-width-12band-o12-{t}" for t in TRACKS}
    out = {}
    for name in ("width-stealth-12band-o12", "width-jabba-12band-o12-ctl"):
        emb = {t: f"{name}-{t}" for t in TRACKS}
        ok = []
        for t in TRACKS:
            with open(os.path.join(CACHE, f"{name}-{t}.json")) as fh:
                if json.load(fh).get("decode_ok"):
                    ok.append(t)
        out[name] = {"tracks_decode_ok": ok,
                     **sm.auc_entry(clean_tags, emb, ok)}
    # dynamics histogram AUC
    with ProcessPoolExecutor(max_workers=6) as pool:
        per = dict(zip(TRACKS, pool.map(dyn_auc_feats, TRACKS)))
    clean = {t: per[t]["clean"] for t in TRACKS}
    for preset in ("stormtrooper", "darthvader"):
        emb = {t: per[t][preset] for t in TRACKS}
        a, per_track = mb.loto(clean, emb, TRACKS)
        out[f"dynamics-{preset}"] = {
            "auc_hist_pooled": a, "auc_hist_per_track": per_track,
            "decode_ok": {t: per[t][preset + "_decode_ok"] for t in TRACKS}}
    with open(os.path.join(CACHE, "auc-spots.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    return out


def main():
    missing = [s for s in TRACKS
               if not os.path.exists(os.path.join(CORPUS, s + ".wav"))]
    if missing:
        raise SystemExit(f"missing corpus files: {missing}")
    kinds = (["dynamics"] + [f"width-{c[0]}" for c in WIDTH_CONFIGS]
             + ["fft12", "fft16"])
    sizes = {s: os.path.getsize(os.path.join(CORPUS, s + ".wav"))
             for s in TRACKS}
    jobs = [(k, s) for k in kinds
            for s in sorted(TRACKS, key=lambda s: -sizes[s])]
    results = {s: {} for s in TRACKS}
    workers = int(os.environ.get("CONFIRM_WORKERS", "12"))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(run_job, j) for j in jobs]
        for fut in as_completed(futs):
            kind, slug, result, msg = fut.result()
            results[slug][kind] = result
            print(kind, slug, msg, flush=True)
    auc = auc_spots()
    print("AUC", json.dumps({k: {kk: v[kk] for kk in v
                                 if kk.startswith("auc")}
                             for k, v in auc.items()}, indent=1))
    with open(os.path.expanduser("~/dynstego/confirmation-results.json"),
              "w") as fh:
        json.dump({"tracks": results, "auc": auc}, fh, indent=1, default=str)
    print("DONE")


if __name__ == "__main__":
    main()
