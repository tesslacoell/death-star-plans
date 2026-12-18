#!/usr/bin/env python3
"""Benchmark public non-LSB audio stego/watermark methods vs adversary suite.

Methods (literature representatives, own implementations, no LSB):
  spread_spectrum  Cox et al. additive PN, correlation decode
  patchwork        Bender et al. pseudorandom sample-pair +/- delta
  echo_hiding      Gruhl/Bender echo kernels, cepstrum decode
  phase_coding     Bender et al. first-segment phase, phase-diff preserved
  block_qim        Chen-Wornell dither modulation on block log-RMS

Same protocol as chaff/jitter suites: 18 carriers, fresh 18 B payload+key
per track (sliceB pairing), 216-bit framed payload, all_known seg30 LOTO
logreg/rf/extratrees/hgb + whole logreg + album aggregation (jitter_test),
null dB, decode exact/bit-errors, wrong-key, robustness transforms
(quant16, gain-6dB, mono fold, MP3 320/128 with correlation re-sync).
Capacity: realized framed bits/min + nominal slot bits/min per method.

Run on bailetaraan (nice, low jobs; other sweeps may be running):
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 10 \
    ~/steg-strong-venv/bin/python other_methods_bench.py --jobs 4
Cache: cache-other-methods/ (not committed). Writes other-methods-results.json.
"""
import argparse, hashlib, json, os, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np

BASE = os.path.expanduser("~/dynstego")
sys.path.insert(0, BASE)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CACHE = os.path.join(HERE, "cache-other-methods")
SLICEB = os.path.join(HERE, "cache-sliceB")
GROUPS = ["ratio", "autocorr", "spectral", "boundary", "xchan"]
METHODS = ["spread_spectrum", "patchwork", "echo_hiding",
           "phase_coding", "block_qim"]
# nominal slot capacity bits/min at 44.1 kHz-class parameters below
SLOT_BPM = {"spread_spectrum": 240.0,   # 0.25 s chips
            "patchwork": 240.0,         # 0.25 s blocks
            "echo_hiding": 120.0,       # 0.5 s segments
            "phase_coding": None,       # N/2 bits per 32768-sample segment
            "block_qim": 240.0}         # 0.25 s blocks


def payload_key(slug):
    seed = int.from_bytes(hashlib.sha256(
        f"sliceB-2026-12-17|{slug}|rand18".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    stream = rng.integers(0, 256, 96, dtype=np.uint8).tobytes()
    key = rng.integers(0, 256, 16, dtype=np.uint8).tobytes()
    return stream[:18], key


def rng_for(key, tag):
    seed = int.from_bytes(hashlib.sha256(key + tag.encode()).digest()[:8],
                          "big")
    return np.random.default_rng(seed)


def null_db(x, y):
    return float(20 * np.log10(np.sqrt(np.mean((y - x) ** 2)) /
                                (np.sqrt(np.mean(x ** 2)) + 1e-18)))


def spread_blocks(n_samples, sr, nbits, block_s):
    """Evenly spaced non-overlapping block starts across the track."""
    blen = int(round(block_s * sr))
    if nbits * blen > n_samples:
        blen = n_samples // nbits
    starts = np.linspace(0, n_samples - blen, nbits).astype(int)
    return starts, blen


# ------------------------------------------------------------------ methods
def ss_embed(x, sr, bits, key, alpha=0.04):
    y = x.copy()
    starts, blen = spread_blocks(len(x), sr, len(bits), 0.25)
    rng = rng_for(key, "ss")
    for i, s in enumerate(starts):
        seg = y[s:s + blen]
        pn = rng.choice([-1.0, 1.0], size=(blen, 1))
        rms = np.sqrt(np.mean(seg ** 2)) + 1e-12
        y[s:s + blen] = seg + alpha * rms * pn * (2 * bits[i] - 1)
    return y


def ss_decode(x, sr, nbits, key):
    starts, blen = spread_blocks(len(x), sr, nbits, 0.25)
    rng = rng_for(key, "ss")
    out = []
    for s in starts:
        seg = x[s:s + blen]
        pn = rng.choice([-1.0, 1.0], size=(blen, 1))
        out.append(1 if np.sum(seg * pn) > 0 else 0)
    return out


def pw_embed(x, sr, bits, key, alpha=0.05, npairs=2000):
    y = x.copy()
    starts, blen = spread_blocks(len(x), sr, len(bits), 0.25)
    rng = rng_for(key, "pw")
    delta = alpha * (np.sqrt(np.mean(x ** 2)) + 1e-12)
    for i, s in enumerate(starts):
        idx = rng.choice(blen, size=2 * npairs, replace=False)
        a, b = s + idx[:npairs], s + idx[npairs:]
        sign = 2 * bits[i] - 1
        y[a] += sign * delta
        y[b] -= sign * delta
    return y


def pw_decode(x, sr, nbits, key, npairs=2000):
    starts, blen = spread_blocks(len(x), sr, nbits, 0.25)
    rng = rng_for(key, "pw")
    out = []
    for s in starts:
        idx = rng.choice(blen, size=2 * npairs, replace=False)
        a, b = s + idx[:npairs], s + idx[npairs:]
        out.append(1 if np.mean(x[a]) - np.mean(x[b]) > 0 else 0)
    return out


def echo_embed(x, sr, bits, key, alpha=0.15):
    y = x.copy()
    starts, blen = spread_blocks(len(x), sr, len(bits), 0.5)
    d = [int(round(0.0008 * sr)), int(round(0.0016 * sr))]
    for i, s in enumerate(starts):
        seg = x[s:s + blen].copy()
        delay = d[bits[i]]
        echo = np.zeros_like(seg)
        echo[delay:] = seg[:-delay]
        # short crossfade at segment edges to limit clicks
        fade = min(256, blen // 8)
        w = np.ones(blen)
        w[:fade] = np.linspace(0, 1, fade)
        w[-fade:] = np.linspace(1, 0, fade)
        y[s:s + blen] = seg + alpha * echo * w[:, None]
    return y


def echo_decode(x, sr, nbits, key):
    starts, blen = spread_blocks(len(x), sr, nbits, 0.5)
    d = [int(round(0.0008 * sr)), int(round(0.0016 * sr))]
    out = []
    for s in starts:
        seg = x[s:s + blen].mean(axis=1)
        seg = seg - seg.mean()
        spec = np.fft.rfft(seg * np.hanning(blen), n=2 * blen)
        cep = np.fft.irfft(np.log(np.abs(spec) + 1e-12))
        out.append(1 if cep[d[1]] > cep[d[0]] else 0)
    return out


PHASE_N = 32768


def phase_embed(x, sr, bits, key):
    # Classic Bender phase coding: bits in first-segment bin phases
    # (+-pi/2), phase delta propagated to all later segments so
    # inter-segment phase differences are preserved. Rectangular
    # segments (classic form); boundary artifacts are part of the bound.
    y = x.copy()
    nseg = len(x) // PHASE_N
    bins = np.arange(100, 100 + len(bits))
    for c in range(x.shape[1]):
        segs = x[:nseg * PHASE_N, c].reshape(nseg, PHASE_N)
        spec = np.fft.rfft(segs, axis=1)
        mag, phase = np.abs(spec), np.angle(spec)
        target = np.where(np.array(bits) == 1, np.pi / 2, -np.pi / 2)
        delta = target - phase[0, bins]
        phase[:, bins] += delta[None, :]
        y[:nseg * PHASE_N, c] = np.fft.irfft(
            mag * np.exp(1j * phase), n=PHASE_N, axis=1).reshape(-1)
    return y


def phase_decode(x, sr, nbits, key):
    bins = np.arange(100, 100 + nbits)
    spec = np.fft.rfft(x[:PHASE_N].mean(axis=1))
    return [1 if np.angle(spec[b]) > 0 else 0 for b in bins]


def qim_embed(x, sr, bits, key, step_db=0.5):
    y = x.copy()
    starts, blen = spread_blocks(len(x), sr, len(bits), 0.25)
    rng = rng_for(key, "qim")
    dither = rng.uniform(0, step_db, size=len(bits))
    for i, s in enumerate(starts):
        seg = y[s:s + blen]
        rms = np.sqrt(np.mean(seg ** 2)) + 1e-12
        lvl = 20 * np.log10(rms)
        # lattice points: dither + k*step + bit*step/2
        base = dither[i] + bits[i] * step_db / 2
        k = np.round((lvl - base) / step_db)
        target = base + k * step_db
        y[s:s + blen] = seg * 10 ** ((target - lvl) / 20)
    return y


def qim_decode(x, sr, nbits, key, step_db=0.5):
    starts, blen = spread_blocks(len(x), sr, nbits, 0.25)
    rng = rng_for(key, "qim")
    dither = rng.uniform(0, step_db, size=nbits)
    out = []
    for i, s in enumerate(starts):
        seg = x[s:s + blen]
        rms = np.sqrt(np.mean(seg ** 2)) + 1e-12
        lvl = 20 * np.log10(rms)
        frac = ((lvl - dither[i]) % step_db) / step_db  # 0 or 0.5 ideal
        out.append(1 if 0.25 < frac < 0.75 else 0)
    return out


EMBED = {"spread_spectrum": ss_embed, "patchwork": pw_embed,
         "echo_hiding": echo_embed, "phase_coding": phase_embed,
         "block_qim": qim_embed}
DECODE = {"spread_spectrum": ss_decode, "patchwork": pw_decode,
          "echo_hiding": echo_decode, "phase_coding": phase_decode,
          "block_qim": qim_decode}


# ------------------------------------------------------------------ attacks
def mp3_roundtrip(x, sr, kbps):
    from scipy.io import wavfile
    import rancor as R
    with tempfile.TemporaryDirectory(dir=CACHE) as td:
        pin, pmp3, pout = (os.path.join(td, f) for f in
                           ("in.wav", "m.mp3", "out.wav"))
        wavfile.write(pin, sr, x.astype(np.float32))
        ff = os.path.expanduser("~/bin/ffmpeg")
        subprocess.run([ff, "-v", "error", "-y", "-i", pin,
                        "-codec:a", "libmp3lame", "-b:a", f"{kbps}k", pmp3],
                       check=True)
        subprocess.run([ff, "-v", "error", "-y", "-i", pmp3, pout],
                       check=True)
        _, z = R.load(pout)
    # re-sync: correlation offset search on mono mix, first 10 s
    a = x[:10 * sr].mean(axis=1)
    b = z[:12 * sr].mean(axis=1)
    from scipy.signal import fftconvolve
    corr = fftconvolve(b - b.mean(), (a - a.mean())[::-1], mode="valid")
    off = int(np.argmax(corr))
    z = z[off:]
    if len(z) < len(x):
        z = np.vstack([z, np.zeros((len(x) - len(z), z.shape[1]))])
    return z[:len(x)]


def transforms(x, sr):
    q16 = np.round(np.clip(x, -1, 1) * 32767) / 32767
    mono = np.repeat(x.mean(axis=1, keepdims=True), x.shape[1], axis=1)
    return {"quant16": q16, "gain_-5.7db": x * 10 ** (-5.7 / 20),
            "mono_fold": mono,
            "mp3_320": mp3_roundtrip(x, sr, 320),
            "mp3_128": mp3_roundtrip(x, sr, 128)}


# ------------------------------------------------------------------ jobs
def track_job(job):
    setname, slug = job[:2]
    skip_feats = len(job) > 2 and job[2]
    import deathstar as ds, rancor as R, sign_fixes as sf
    suffix = ".pilot" if skip_feats else ""
    cj = os.path.join(CACHE, slug + suffix + ".json")
    cn = os.path.join(CACHE, slug + suffix + ".npz")
    if os.path.exists(cj) and os.path.exists(cn):
        with open(cj) as fh:
            return slug, json.load(fh), True
    sr, x = R.load(os.path.join(sf.SETS[setname][0], slug + ".wav"))
    if x.ndim == 1:
        x = x[:, None]
    payload, key = payload_key(slug)
    bits = ds.frame_bits(payload)
    info = {"set": setname, "slug": slug, "sr": int(sr),
            "duration_s": float(len(x) / sr), "framed_bits": len(bits),
            "methods": {}}
    feats = {}
    for name in METHODS:
        rec = {}
        try:
            y = EMBED[name](x, sr, bits, key)
            dec = DECODE[name](y, sr, len(bits), key)
            rec["embed_ok"] = True
            rec["null_db"] = null_db(x, y)
            rec["bit_errors_clean"] = int(sum(a != b for a, b in
                                              zip(dec, bits)))
            rec["decode_exact"] = bool(ds.unframe(dec) == payload)
            wk = DECODE[name](y, sr, len(bits), b"wrong-key-other")
            rec["wrong_key_decode"] = bool(ds.unframe(wk) == payload)
            rec["wrong_key_bit_errors"] = int(sum(a != b for a, b in
                                                  zip(wk, bits)))
            rec["attacks"] = {}
            for tname, z in transforms(y, sr).items():
                d2 = DECODE[name](z, sr, len(bits), key)
                rec["attacks"][tname] = {
                    "bit_errors": int(sum(a != b for a, b in
                                          zip(d2, bits))),
                    "decode_exact": bool(ds.unframe(d2) == payload)}
            if not skip_feats:
                feats[name] = sf.extract_known(y, sr)
        except Exception as exc:
            rec.update(embed_ok=False,
                       error=f"{type(exc).__name__}: {exc}")
        info["methods"][name] = rec
    os.makedirs(CACHE, exist_ok=True)
    flat = {f"{v}|{sc}|{g}": a for v, scales in feats.items()
            for sc, groups in scales.items() for g, a in groups.items()
            if g in GROUPS}
    np.savez_compressed(cn, **flat)
    with open(cj, "w") as fh:
        json.dump(info, fh, indent=1)
    return slug, info, False


def load_feats(slugs):
    feats = {}
    for slug in slugs:
        per = {}
        z = np.load(os.path.join(SLICEB, slug + ".npz"))
        for scale in ("seg30", "whole"):
            per.setdefault("clean", {})[scale] = np.hstack(
                [z[f"clean|{scale}|{g}"] for g in GROUPS])
        z = np.load(os.path.join(CACHE, slug + ".npz"))
        for name in METHODS:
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--pilot", type=int, default=0,
                    help="only N tracks, decode/null only, no adversary")
    args = ap.parse_args()
    import sign_fixes as sf
    tracks = sf.TRACKS
    if args.pilot:
        tracks = tracks[:args.pilot]
    os.makedirs(CACHE, exist_ok=True)
    infos = {}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(track_job, t + (bool(args.pilot),)): t for t in tracks}
        for fut in as_completed(futs):
            slug, info, cached = fut.result()
            infos[slug] = info
            print(slug, "cached" if cached else "done", flush=True)
    slugs = [t for _, t in tracks]
    if args.pilot:
        for slug in slugs:
            info = infos[slug]
            print(slug, f"{info['duration_s']:.0f}s")
            for name in METHODS:
                r = info["methods"][name]
                if r.get("embed_ok"):
                    print(f"  {name}: null {r['null_db']:.1f} dB, "
                          f"biterr {r['bit_errors_clean']}/216, "
                          f"exact {r['decode_exact']}, attacks " +
                          ", ".join(f"{k}:{v['bit_errors']}"
                                    for k, v in r["attacks"].items()))
                else:
                    print(f"  {name}: FAIL {r.get('error')}")
        return
    feats = load_feats(slugs)
    jobs = [(feats, name, scale, clf, slugs)
            for name in METHODS
            for scale, clfs in (("seg30", ["logreg", "rf", "extratrees",
                                           "hgb"]),
                                ("whole", ["logreg"]))
            for clf in clfs]
    adv = {}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        for fut in as_completed([ex.submit(clf_job, j) for j in jobs]):
            name, scale, clf, res, agg = fut.result()
            adv.setdefault(name, {})[f"{scale}|{clf}"] = {
                "auc_pooled": res["auc_pooled"],
                "auc_per_track_mean": res["auc_per_track_mean"],
                "ci95_cluster": res["ci95_cluster"],
                "aggregate": agg}
            print(name, scale, clf, f"{res['auc_pooled']:.3f}", flush=True)
    out = {"protocol": "18 carriers, fresh 18B payload+key/track, "
                       "216-bit frame, all_known seg30 LOTO",
           "slot_bits_per_min": SLOT_BPM,
           "tracks": infos, "adversary": adv}
    with open(os.path.join(HERE, "other-methods-results.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote other-methods-results.json")


if __name__ == "__main__":
    main()
