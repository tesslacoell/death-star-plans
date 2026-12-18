#!/usr/bin/env python3
"""Sith dynamics + multiband width/FFT perm+balance+floor combined.

Research branch only. Design findings from pilot (golden-master):
- sith 100 ms common-gain steps destroy multiband decode (filter leakage
  + FFT differential shift).
- sith 200 ms windows: gain constant over each 100 ms multiband pair,
  FFT12 permbal_f002 survives; width12 does not (candidate drift).
- Alternating joint repair tested for width at sith 100 ms.

Configs (fresh key + fresh random payload per track/arm):
  sith200_fft18/36/54   sith win200 (<=8 B) + FFT12 permbal_f002
  sith200_width18       sith win200 + width12 permbal_f002
  alt_width18           alternating width/sith100 joint repair (18+18 B)
  triple18              width18 -> fft18 -> sith200 (<=8 B)
Per job: capacity, clean decode both arms, null, quant16, wrong key,
series cache (dynamics B=2, width B=12, fft B=12) clean+stego for
combined-domain adversary AUC. Wrong-geometry series (8band-o4) for
fft18/width18 configs. Cache in cache-sithmb/ (not committed).
"""
import argparse, hashlib, json, os, struct, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.expanduser("~/dynstego"))
sys.path.insert(0, HERE)
import sliceC_common as C
import permfix_run as P

CACHE = os.path.join(HERE, "cache-sithmb")
SETS = [("corpus", os.path.expanduser("~/dynstego/corpus"),
         ["digitalghost-master", "golden-master", "innocente-master",
          "more-master", "nightclub-premaster", "sabrina-premaster"]),
        ("repro", os.path.expanduser("~/dynstego/repro-corpus"),
         ["caustic-buggy", "caustic-hold-that-tiger", "heatsync-continuum",
          "heatsync-far-beyond", "hyperestis-o-diva", "hyperestis-safe-house",
          "male-tears-leave-it-alone", "male-tears-talk-to-me",
          "matt-hart-decimate", "matt-hart-i-am-overlord",
          "neon-funeral-avolition", "neon-funeral-high-tech-low-life"])]
TRACKS = [(s, d, t) for s, d, ts in SETS for t in ts]
CONFIGS = ["sith200_fft18", "sith200_fft36", "sith200_fft54",
           "sith200_width18", "alt_width18", "triple18"]
VAR = P.VARIANTS["permbal_f002"]


def track_key(track):
    return hashlib.sha256(b"sithmb-fresh-key-v1" + track.encode()).digest()


def payload(tag, track, n):
    return hashlib.shake_256(b"sithmb" + tag.encode() + track.encode()).digest(n)


def decode_mb(delta, cand, channel, key):
    sels = C.sel_per_band(cand, channel, 12, key=key)
    slots = [(b, int(p)) for b, s in enumerate(sels) for p in s]
    stream = C.hmac_stream(key, b"sliceC-slotperm-v1", len(slots) * 4)
    rnd = [struct.unpack(">I", stream[i * 4:i * 4 + 4])[0]
           for i in range(len(slots))]
    slots = [slots[i] for i in sorted(range(len(slots)), key=lambda i: rnd[i])]
    raw = np.array([1 if delta[b][p] >= 0 else 0 for b, p in slots], dtype=int)
    import deathstar as ds
    for qi in range(17):
        q = qi / 16
        bits = raw ^ C.balance_mask(key, q, len(raw)) if q else raw
        if channel == "width":
            pl = ds._unframe_magic(list(bits), ds.RANCOR_MAGIC)
        else:
            import fftband_probe as fb
            pl = fb.unframe(list(bits))
        if pl is not None:
            return pl, raw
    return None, raw


def dyn_series(x, sr, win_ms):
    import deathstar as ds
    bases, deltas, cands, valids = [], [], [], []
    for ch in range(2):
        vals, n, total = ds.window_peaks(x[:, ch:ch + 1], sr, win_ms)
        ratio = ds.pair_ratios(vals)
        cand, _ = ds.diff_candidates(vals, 2.0, -40.0)
        cm = np.zeros(len(ratio), bool); cm[cand] = True
        bases.append(20 * np.log10(vals + 1e-12))
        deltas.append(ratio); cands.append(cm)
        valids.append(np.abs(ratio) < 90)
    # segment_groups expects base windows = 2*pairs (approx ok)
    P_ = min(len(d) for d in deltas)
    base = np.array([b[:2 * P_] for b in bases], np.float32)
    return (base, np.array([d[:P_] for d in deltas], np.float32),
            np.array([c[:P_] for c in cands]), np.array([v[:P_] for v in valids]))


def embed_mb(channel, x, sr, path, pay, key):
    C.KEY = key; C.MSG = pay
    if channel == "width":
        y, emb, info = P.encode_width(x, sr, VAR)
        return y, info, None
    import fftband_probe as fb
    tr = fb.Track(path); tr.x = x.copy()
    y, emb, info = P.encode_fft(tr, VAR)
    return y, info, tr


def mb_series(channel, y, sr, tr, bands=12, order=12, floor=250.0):
    if channel == "width":
        return P.width_series(y, sr, bands, order, floor)
    return P.fft_series(tr, y, bands, order, floor)


def job(arg):
    config, setname, directory, track = arg
    tag = f"{config}-{track}"
    npz = os.path.join(CACHE, tag + ".npz")
    js = os.path.join(CACHE, tag + ".json")
    if os.path.exists(npz) and os.path.exists(js):
        return tag, "cached"
    os.makedirs(CACHE, exist_ok=True)
    t0 = time.time()
    import rancor as R, deathstar as ds
    path = os.path.join(directory, track + ".wav")
    sr, x = R.load(path)
    key = track_key(track)
    wrong_key = hashlib.sha256(b"wrong" + key).digest()
    win = 100.0 if config == "alt_width18" else 200.0
    cfg = ds.resolve_config({"preset": "sith", "chaff_jitter": True,
                             "win_ms": win})
    cap_dyn = ds.diff_capacity(x, sr, cfg, key)
    dyn_len = min(18 if win == 100.0 else 8, cap_dyn // 8 - 9)
    info = dict(config=config, track=track, set=setname, sr=int(sr),
                duration_s=round(len(x) / sr, 1), cap_dyn=int(cap_dyn),
                dyn_payload_bytes=int(dyn_len), win_ms=win)
    try:
        if dyn_len < 1:
            raise ValueError(f"sith capacity {cap_dyn} too small")
        pay_dyn = payload("dyn" + config, track, dyn_len)
        arms = {}
        if config.startswith("sith200_fft"):
            mb_len = int(config[-2:])
            pay_mb = payload("fft" + config, track, mb_len)
            y, einfo, tr = embed_mb("fft", x, sr, path, pay_mb, key)
            arms["fft"] = (pay_mb, einfo, tr)
            z = ds.diff_encode(y, sr, pay_dyn, key, cfg)
        elif config == "sith200_width18":
            pay_mb = payload("width" + config, track, 18)
            y, einfo, tr = embed_mb("width", x, sr, path, pay_mb, key)
            arms["width"] = (pay_mb, einfo, tr)
            z = ds.diff_encode(y, sr, pay_dyn, key, cfg)
        elif config == "triple18":
            pay_w = payload("width" + config, track, 18)
            y, einfo_w, _ = embed_mb("width", x, sr, path, pay_w, key)
            pay_f = payload("fft" + config, track, 18)
            y, einfo_f, tr = embed_mb("fft", y, sr, path, pay_f, key)
            arms["width"] = (pay_w, einfo_w, None)
            arms["fft"] = (pay_f, einfo_f, tr)
            z = ds.diff_encode(y, sr, pay_dyn, key, cfg)
        elif config == "alt_width18":
            pay_mb = payload("width" + config, track, 18)
            y, iters = x.copy(), 0
            for it in range(4):
                iters = it + 1
                y, einfo, _ = embed_mb("width", y, sr, path, pay_mb, key)
                b, d, c, v = P.width_series(y, sr)
                wok = decode_mb(d, c, "width", key)[0] == pay_mb
                dok = ds.diff_decode(y, sr, key, cfg) == pay_dyn
                if wok and dok:
                    break
                y = ds.diff_encode(y, sr, pay_dyn, key, cfg)
                b, d, c, v = P.width_series(y, sr)
                wok = decode_mb(d, c, "width", key)[0] == pay_mb
                dok = ds.diff_decode(y, sr, key, cfg) == pay_dyn
                if wok and dok:
                    break
            arms["width"] = (pay_mb, einfo, None)
            info["alt_iters"] = iters
            z = y
        else:
            raise ValueError(config)
        # Alternating joint repair: re-embed any failing arm on current
        # signal, then sith, until all arms decode or 4 rounds.
        repair_rounds = 0
        for rnd in range(4):
            dyn_ok = ds.diff_decode(z, sr, key, cfg) == pay_dyn
            failing = []
            for channel, (pay_mb, einfo, tr) in arms.items():
                rs = mb_series(channel, z, sr, tr)
                if decode_mb(rs[1], rs[2], channel, key)[0] != pay_mb:
                    failing.append(channel)
            if dyn_ok and not failing:
                break
            repair_rounds = rnd + 1
            for channel in failing:
                pay_mb = arms[channel][0]
                z, einfo, tr = embed_mb(channel, z, sr, path, pay_mb, key)
                arms[channel] = (pay_mb, einfo, tr)
            if ds.diff_decode(z, sr, key, cfg) != pay_dyn:
                z = ds.diff_encode(z, sr, pay_dyn, key, cfg)
        info["repair_rounds"] = repair_rounds
        info["null_db"] = float(20 * np.log10(
            np.sqrt(np.mean((z - x) ** 2)) / (np.sqrt(np.mean(x ** 2)) + 1e-18)))
        info["peak"] = float(np.max(np.abs(z)))
        info["dyn_decode"] = bool(ds.diff_decode(z, sr, key, cfg) == pay_dyn)
        info["dyn_wrongkey"] = bool(ds.diff_decode(z, sr, wrong_key, cfg) is not None)
        q = np.round(z * 32767.0) / 32767.0
        info["dyn_quant16"] = bool(ds.diff_decode(q, sr, key, cfg) == pay_dyn)
        total_payload = dyn_len
        series = {}
        # dynamics series at 100 ms for adversary (common grid)
        series["dyn_clean"] = dyn_series(x, sr, 100.0)
        series["dyn_real"] = dyn_series(z, sr, 100.0)
        for channel, (pay_mb, einfo, tr) in arms.items():
            total_payload += len(pay_mb)
            info[f"{channel}_capacity"] = int(einfo.get("capacity", -1))
            info[f"{channel}_converged"] = bool(einfo.get("converged"))
            info[f"{channel}_payload_bytes"] = len(pay_mb)
            cs = mb_series(channel, x, sr, tr)
            rs = mb_series(channel, z, sr, tr)
            series[f"{channel}_clean"] = cs
            series[f"{channel}_real"] = rs
            dec, raw = decode_mb(rs[1], rs[2], channel, key)
            info[f"{channel}_decode"] = bool(dec == pay_mb)
            decw, _ = decode_mb(rs[1], rs[2], channel, wrong_key)
            info[f"{channel}_wrongkey"] = bool(decw is not None)
            qs = mb_series(channel, q, sr, tr)
            decq, _ = decode_mb(qs[1], qs[2], channel, key)
            info[f"{channel}_quant16"] = bool(decq == pay_mb)
            if config in ("sith200_fft18", "sith200_width18"):
                wcs = mb_series(channel, x, sr, tr, 8, 4, 250.0)
                wrs = mb_series(channel, z, sr, tr, 8, 4, 250.0)
                series[f"{channel}_wrong_clean"] = wcs
                series[f"{channel}_wrong_real"] = wrs
        # clean series for non-embedded domains too (adversary sees all)
        for channel in ("width", "fft"):
            if f"{channel}_clean" not in series:
                tr = None
                if channel == "fft":
                    import fftband_probe as fb
                    tr = fb.Track(path)
                series[f"{channel}_clean"] = mb_series(channel, x, sr, tr)
                series[f"{channel}_real"] = mb_series(channel, z, sr, tr)
        info["total_payload_bytes"] = int(total_payload)
        info["total_framed_bits"] = int(sum(
            (info[k] + 9) * 8 for k in info if k.endswith("payload_bytes")))
        save = {}
        for name, (b, d, c, v) in series.items():
            save[name + "_base"] = b; save[name + "_delta"] = d
            save[name + "_cand"] = c; save[name + "_valid"] = v
        np.savez_compressed(npz, **save)
    except Exception as exc:
        import traceback
        info["error"] = f"{type(exc).__name__}: {exc}"
        info["traceback"] = traceback.format_exc()[-2000:]
    info["wall_s"] = round(time.time() - t0, 1)
    with open(js, "w") as fh:
        json.dump(info, fh, indent=1)
    return tag, (f"dyn={info.get('dyn_decode')} "
                 f"w={info.get('width_decode')} f={info.get('fft_decode')} "
                 f"null={info.get('null_db')} {info['wall_s']}s "
                 f"{info.get('error', '')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--only", default=None)
    ap.add_argument("--tracks", default=None, help="comma substrings")
    args = ap.parse_args()
    todo = [(c, s, d, t) for c in CONFIGS for s, d, t in TRACKS
            if (args.only is None or args.only in c)
            and (args.tracks is None or any(k in t for k in args.tracks.split(",")))]
    print(f"{len(todo)} jobs pool {args.jobs}", flush=True)
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(job, j): j for j in todo}
        for fut in as_completed(futs):
            tag, msg = fut.result()
            print(f"[{time.time() - t0:7.1f}s] {tag}: {msg}", flush=True)
    print(f"done {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
