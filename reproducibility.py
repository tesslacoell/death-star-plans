#!/usr/bin/env python3
"""Reproducibility run on a completely different file set, 2026-12-15.

File set: 6 other-artists carriers (Caustic, Heatsync, MALE TEARS,
Neon Funeral, Hyperestis, MATT HART — used 2026-12-14 only for
threshold/differential dynamics) + 6 unused sibling tracks from the
same albums, never embedded before. None are in the original 8-track
corpus. Copies in ~/dynstego/repro-corpus/ on bailetaraan (originals
on exposurekills /Volumes/Music, untouched). Compute: bailetaraan.

Key configs, payload "Death Star plans!!", key rebellion-key:
  stormtrooper  clean + MP3 320k round-trip
  darthvader    clean
  grandmoff     clean + gain rides (+-2 dB/60 s sine, +-6 dB/30 s sine)
  bobafett      12-band order12 floor250 clean + MP3 320k
  fftband       16-band order12 floor250 clean + MP3 320k
MP3: ffmpeg libmp3lame 320k (joint stereo default), decode offset 0
(ffmpeg trims encoder delay, as in the original MP3 sweep); lag-aligned
decode recorded as secondary if offset 0 fails.
Per-job results cached in ~/dynstego/repro-cache/.
"""
import os, sys, json, time, subprocess, tempfile
os.environ.setdefault("FFTBAND_ORDER", "12")
import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve
from concurrent.futures import ProcessPoolExecutor, as_completed

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
CORPUS = os.path.expanduser("~/dynstego/repro-corpus")
CACHE = os.path.expanduser("~/dynstego/repro-cache")
KEY = b"rebellion-key"
MSG = b"Death Star plans!!"
# slug -> (display, group)
TRACKS = {
    "caustic-buggy": ("Caustic – Buggy", "other-artists"),
    "heatsync-continuum": ("Heatsync – Continuum", "other-artists"),
    "male-tears-talk-to-me": ("MALE TEARS – Talk to Me", "other-artists"),
    "neon-funeral-avolition": ("Neon Funeral – Avolition", "other-artists"),
    "hyperestis-o-diva": ("Hyperestis – O Diva", "other-artists"),
    "matt-hart-decimate": ("MATT HART – DECIMATE", "other-artists"),
    "caustic-hold-that-tiger": ("Caustic – Hold That Tiger", "unused"),
    "heatsync-far-beyond": ("Heatsync – Far Beyond", "unused"),
    "male-tears-leave-it-alone": ("MALE TEARS – Leave it Alone", "unused"),
    "neon-funeral-high-tech-low-life":
        ("Neon Funeral – High Tech Low Life", "unused"),
    "hyperestis-safe-house": ("Hyperestis – Safe House", "unused"),
    "matt-hart-i-am-overlord": ("MATT HART – I AM OVERLORD", "unused"),
}
FFMPEG = os.environ.get("FFMPEG") or os.path.expanduser("~/dynstego/bin/ffmpeg")
if not os.path.exists(FFMPEG):
    FFMPEG = "ffmpeg"


def null_db(y, x):
    return float(20 * np.log10(np.sqrt(np.mean((y - x) ** 2)) /
                                (np.sqrt(np.mean(x ** 2)) + 1e-18)))


def mp3_roundtrip(x, sr):
    """Returns decoded signal trimmed/padded to len(x), plus lag-aligned."""
    with tempfile.TemporaryDirectory() as td:
        src, mp3, dec = [os.path.join(td, f)
                         for f in ("in.wav", "in.mp3", "out.wav")]
        wavfile.write(src, sr, x.astype(np.float32))
        subprocess.run([FFMPEG, "-y", "-v", "error", "-i", src,
                        "-codec:a", "libmp3lame", "-b:a", "320k", mp3],
                       check=True)
        subprocess.run([FFMPEG, "-y", "-v", "error", "-i", mp3,
                        "-codec:a", "pcm_f32le", dec], check=True)
        import rancor as R
        sr2, y = R.load(dec)
    assert sr2 == sr
    if y.ndim == 1:
        y = y[:, None]
    if y.shape[1] == 1 and x.shape[1] == 2:
        y = np.repeat(y, 2, axis=1)
    z = np.zeros_like(x)
    m = min(len(x), len(y))
    z[:m] = y[:m]
    # lag-aligned variant (correlation on mono sum, first 10 s)
    a = y[:sr * 10].sum(axis=1)
    b = x[:sr * 10].sum(axis=1)[::-1]
    lag = int(np.argmax(fftconvolve(a, b, mode="full")) - (len(b) - 1))
    seg = y[max(0, lag):max(0, lag) + len(x)]
    zl = np.zeros_like(x)
    zl[:len(seg)] = seg
    return z, zl, lag


def ride(x, sr, amp_db, period_s):
    t = np.arange(len(x)) / sr
    g = 10 ** ((amp_db * np.sin(2 * np.pi * t / period_s)) / 20)
    return x * g[:, None]


def dynamics_job(slug):
    import deathstar as ds
    import rancor as R
    path = os.path.join(CORPUS, slug + ".wav")
    sr, x = R.load(path)
    out = {"sr": sr, "dur_s": round(len(x) / sr, 1),
           "peak_dbfs": float(20 * np.log10(np.max(np.abs(x)) + 1e-18))}
    for preset in ("stormtrooper", "darthvader", "grandmoff"):
        cfg = ds.resolve_config({"preset": preset})
        entry = {"capacity": int(ds.diff_capacity(x, sr, cfg))}
        try:
            y = ds.diff_encode(x, sr, MSG, KEY, cfg)
            entry["null_db"] = null_db(y, x)
            entry["clean_ok"] = bool(ds.diff_decode(y, sr, KEY, cfg) == MSG)
            if preset == "stormtrooper":
                z, zl, lag = mp3_roundtrip(y, sr)
                entry["mp3_ok"] = bool(ds.diff_decode(z, sr, KEY, cfg) == MSG)
                entry["mp3_lag"] = lag
                if not entry["mp3_ok"]:
                    entry["mp3_lag_aligned_ok"] = bool(
                        ds.diff_decode(zl, sr, KEY, cfg) == MSG)
            if preset == "grandmoff":
                entry["ride_2db_60s_ok"] = bool(
                    ds.diff_decode(ride(y, sr, 2, 60), sr, KEY, cfg) == MSG)
                entry["ride_6db_30s_ok"] = bool(
                    ds.diff_decode(ride(y, sr, 6, 30), sr, KEY, cfg) == MSG)
        except Exception as exc:
            entry["clean_ok"] = False
            entry["error"] = f"{type(exc).__name__}: {exc}"
        out[preset] = entry
    return out


def bobafett_job(slug):
    import deathstar as ds
    import rancor as R
    path = os.path.join(CORPUS, slug + ".wav")
    sr, x = R.load(path)
    cfg = ds.resolve_config({"preset": "bobafett", "bands": 12,
                             "order": 12, "floor_hz": 250.0})
    out = {"capacity": int(ds.width_capacity(x, sr, cfg, KEY))}
    try:
        y = ds.width_encode(x, sr, MSG, KEY, cfg)
        out["null_db"] = null_db(y, x)
        out["clean_ok"] = bool(ds.width_decode(y, sr, KEY, cfg) == MSG)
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


def fft_job(slug):
    import fftband_probe as fb
    assert fb.ORDER == 12
    path = os.path.join(CORPUS, slug + ".wav")
    tr = fb.Track(path)
    out = {}
    try:
        y, info = fb.encode(tr, 16, 250.0, True)
        out.update({k: info[k] for k in
                    ("capacity", "null_db", "converged", "decode_ok",
                     "bit_errors", "cand_drift", "max_gain_db",
                     "repair_iters")})
        out["clean_ok"] = bool(info["decode_ok"])
        z, zl, lag = mp3_roundtrip(y, tr.sr)
        dec, errors, drift = fb.decode_signal(tr, z, 16, 250.0, True)
        out["mp3_ok"] = bool(dec == MSG)
        out["mp3_bit_errors"] = int(errors)
        out["mp3_lag"] = lag
        if not out["mp3_ok"]:
            dec2, errors2, _ = fb.decode_signal(tr, zl, 16, 250.0, True)
            out["mp3_lag_aligned_ok"] = bool(dec2 == MSG)
            out["mp3_lag_aligned_bit_errors"] = int(errors2)
    except Exception as exc:
        out["clean_ok"] = False
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


JOBS = {"dynamics": dynamics_job, "bobafett12": bobafett_job,
        "fft16": fft_job}


def run_job(args):
    kind, slug = args
    os.makedirs(CACHE, exist_ok=True)
    cache = os.path.join(CACHE, f"{kind}-{slug}.json")
    if os.path.exists(cache):
        with open(cache) as fh:
            return kind, slug, json.load(fh), "cached"
    t0 = time.time()
    result = JOBS[kind](slug)
    result["wall_s"] = round(time.time() - t0, 1)
    with open(cache, "w") as fh:
        json.dump(result, fh, indent=1)
    return kind, slug, result, f"{time.time()-t0:.0f}s"


def main():
    missing = [s for s in TRACKS
               if not os.path.exists(os.path.join(CORPUS, s + ".wav"))]
    if missing:
        raise SystemExit(f"missing corpus files: {missing}")
    sizes = {s: os.path.getsize(os.path.join(CORPUS, s + ".wav"))
             for s in TRACKS}
    jobs = [(kind, slug) for kind in ("bobafett12", "fft16", "dynamics")
            for slug in sorted(TRACKS, key=lambda s: -sizes[s])]
    results = {slug: {"display": TRACKS[slug][0], "group": TRACKS[slug][1]}
               for slug in TRACKS}
    workers = int(os.environ.get("REPRO_WORKERS", "8"))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(run_job, j) for j in jobs]
        for fut in as_completed(futs):
            kind, slug, result, msg = fut.result()
            results[slug][kind] = result
            print(kind, slug, msg, flush=True)
    # pass-rate summary
    def rate(get):
        vals = [get(results[s]) for s in TRACKS]
        return f"{sum(1 for v in vals if v)}/{len(vals)}"
    summary = {
        "stormtrooper_clean": rate(lambda r: r["dynamics"]["stormtrooper"].get("clean_ok")),
        "stormtrooper_mp3": rate(lambda r: r["dynamics"]["stormtrooper"].get("mp3_ok")),
        "darthvader_clean": rate(lambda r: r["dynamics"]["darthvader"].get("clean_ok")),
        "grandmoff_clean": rate(lambda r: r["dynamics"]["grandmoff"].get("clean_ok")),
        "grandmoff_ride_2db_60s": rate(lambda r: r["dynamics"]["grandmoff"].get("ride_2db_60s_ok")),
        "grandmoff_ride_6db_30s": rate(lambda r: r["dynamics"]["grandmoff"].get("ride_6db_30s_ok")),
        "bobafett12_clean": rate(lambda r: r["bobafett12"].get("clean_ok")),
        "bobafett12_mp3": rate(lambda r: r["bobafett12"].get("mp3_ok")),
        "fft16_clean": rate(lambda r: r["fft16"].get("clean_ok")),
        "fft16_mp3": rate(lambda r: r["fft16"].get("mp3_ok")),
    }
    print(json.dumps(summary, indent=1))
    out = {"summary": summary, "tracks": results}
    path = os.path.join(BASE, "reproducibility-results.json")
    with open(path, "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote", path)


if __name__ == "__main__":
    main()
