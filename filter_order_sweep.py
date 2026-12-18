#!/usr/bin/env python3
"""Multiband filter-order break point (2026-12-17).

Real perm+balance+floor0.02 embeds, 216-bit framed payload, key
rebellion-key, floor250, width/FFT x bands8/12 x Butterworth orders
2/4/6/8/10/12/16, 6-track corpus. Order is the sosfiltfilt lowpass
order in the cascaded-residual split (effective slope ~2x order).
Per job: convergence/repair iters, clean decode + bit errors, quant16
decode, capacity, null, candidate/selection drift, clean+stego series
cached for AUC. Bands12/order12 reuses permfix cache (identical config).
All compute on bailetaraan; cache-filter-order/ not committed.
"""
import argparse, json, os, shutil, struct, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.expanduser("~/dynstego"))
sys.path.insert(0, HERE)
import sliceC_common as C
from permfix_run import TRACKS, slot_plan, desired_map, width_series, fft_series

CACHE = os.path.join(HERE, "cache-filter-order")
CORPUS = os.path.expanduser("~/dynstego/corpus")
ORDERS = [2, 4, 6, 8, 10, 12, 16]
BANDS = [8, 12]
VARIANT = dict(order="keyedperm", balance=True, floor=0.02)
MAX_ITERS = 60


def encode_width(x, sr, bands_n, order):
    import deathstar as ds
    cfg = ds.resolve_config({"preset": "lukeskywalker", "bands": bands_n,
                             "order": order, "floor_hz": 250.0})
    ds._ensure_geometry(cfg, C.KEY)
    ds._WIDTH_KEY[0] = C.KEY
    bands, mid_energy, n, total = ds._width_bands(x, sr, cfg)
    pairs = total // 2
    active = [b for b in range(len(bands)) if not bands[b]["inactive"]]
    sels = [bands[b]["sel"] for b in active]
    deltas = [bands[b]["dw"] for b in active]
    bits = ds._frame_bits_magic(C.MSG, ds.RANCOR_MAGIC)
    slots, emb, info = slot_plan(sels, deltas, bits, VARIANT)
    desired_a = desired_map(slots, emb)
    desired = {active[b]: d for b, d in desired_a.items()}
    floor = VARIANT["floor"]
    targets = [dict() for _ in bands]
    for b, d in desired.items():
        for p, want in d.items():
            if (1 if bands[b]["dw"][p] >= 0 else 0) == want:
                continue
            mag = max(floor, abs(bands[b]["dw"][p]))
            targets[b][p] = mag if want else -mag
    mid = (x[:, 0] + x[:, 1]) / 2.0
    side = (x[:, 0] - x[:, 1]) / 2.0
    side_comps = [c.astype(np.float32) for c in
                  ds._width_split(side, sr, cfg["bands"], cfg["floor_hz"],
                                  cfg["order"], cfg.get("edges"))]
    gains = [np.zeros(total) for _ in bands]
    cand_sets = [set(b["cand"]) for b in bands]
    out, converged, iters = x.copy(), False, 0
    for it in range(MAX_ITERS):
        iters = it + 1
        side_stego = np.zeros_like(side)
        for b in range(len(bands)):
            env = np.ones(len(side))
            env[:total * n] = ds._envelope(gains[b], n, total, sr)
            side_stego += side_comps[b].astype(np.float64) * env
        out = np.empty_like(x)
        out[:, 0] = mid + side_stego
        out[:, 1] = mid - side_stego
        meas, *_ = ds._width_measure(out, sr, cfg, mid_energy)
        any_fix = False
        for b in range(len(bands)):
            if bands[b]["inactive"]:
                continue
            _, dw2, mid_rms2, side_rms2 = meas[b]
            valid2 = ds._width_valid(mid_rms2, side_rms2)
            cand2 = {p for p in range(pairs)
                     if abs(dw2[p]) <= cfg["cand_db"]
                     and valid2[2 * p] and valid2[2 * p + 1]}
            fix = {p: t for p, t in targets[b].items()
                   if abs(dw2[p] - t) > 0.1}
            for p, want in desired.get(b, {}).items():
                if (1 if dw2[p] >= 0 else 0) != want and p not in fix:
                    mag = max(floor, abs(bands[b]["dw"][p]))
                    fix[p] = mag if want else -mag
                    targets[b][p] = fix[p]
            for p in cand2 ^ cand_sets[b]:
                if p not in fix and p not in targets[b]:
                    fix[p] = bands[b]["dw"][p]
            if fix:
                any_fix = True
                for p, t in fix.items():
                    adj = 0.85 * (t - dw2[p]) / 2.0
                    gains[b][2 * p] += adj
                    gains[b][2 * p + 1] -= adj
        if not any_fix:
            converged = True
            break
    info.update(converged=bool(converged), repair_iters=int(iters),
                payload_bits=int(len(bits)))
    return out, emb, info


def encode_fft(tr, bands_n, order):
    import fftband_probe as fb
    import rancor as R
    fb.ORDER = order
    fb._SOS.clear()
    floor_hz, untouched = 250.0, True
    comps = [[c.astype(np.float32) for c in
              fb.split_iter(tr.x[:, ch], tr.sr, bands_n, floor_hz, untouched)]
             for ch in range(2)]
    meas = fb.measure(tr, tr.x, bands_n, floor_hz, untouched)
    bands = []
    for b in range(fb.ncomp(bands_n, untouched)):
        A, dA, rms_db = meas[b]
        if untouched and b == 0:
            bands.append(dict(dA=dA, cand=[], sel=[], inactive=True))
            continue
        cand = R.candidates(dA, fb.valid(rms_db))
        sel = [cand[i] for i in R.select_indices(
            C.KEY, len(cand), R.DENSITY_DEN, b"fftband-select-%d" % b)]
        bands.append(dict(dA=dA, cand=cand, sel=sel))
    active = [b for b in range(len(bands)) if not bands[b].get("inactive")]
    sels = [bands[b]["sel"] for b in active]
    deltas = [bands[b]["dA"] for b in active]
    bits = fb.frame_bits(C.MSG)
    slots, emb, info = slot_plan(sels, deltas, bits, VARIANT)
    desired_a = desired_map(slots, emb)
    desired = {active[b]: d for b, d in desired_a.items()}
    mag_floor = VARIANT["floor"]
    targets = [dict() for _ in bands]
    for b, d in desired.items():
        for p, want in d.items():
            if (1 if bands[b]["dA"][p] >= 0 else 0) == want:
                continue
            mag = max(mag_floor, abs(bands[b]["dA"][p]))
            targets[b][p] = mag if want else -mag
    gains = [np.zeros(tr.total) for _ in bands]
    for b in range(len(bands)):
        for p, t in targets[b].items():
            adj = (t - bands[b]["dA"][p]) / 2.0
            gains[b][2 * p] += adj
            gains[b][2 * p + 1] -= adj
    cand_sets = [set(b["cand"]) for b in bands]
    converged, iters, out = False, 0, tr.x
    for it in range(MAX_ITERS):
        iters = it + 1
        out = fb.render(tr, comps, gains)
        meas2 = fb.measure(tr, out, bands_n, floor_hz, untouched)
        any_fix = False
        for b in range(len(bands)):
            if bands[b].get("inactive"):
                continue
            A2, dA2, rms2 = meas2[b]
            cand2 = set(R.candidates(dA2, fb.valid(rms2)))
            fix = {p: t for p, t in targets[b].items()
                   if abs(dA2[p] - t) > 0.1}
            for p, want in desired.get(b, {}).items():
                if (1 if dA2[p] >= 0 else 0) != want and p not in fix:
                    mag = max(mag_floor, abs(bands[b]["dA"][p]))
                    fix[p] = mag if want else -mag
                    targets[b][p] = fix[p]
            for p in cand2 ^ cand_sets[b]:
                if p not in fix and p not in targets[b]:
                    fix[p] = bands[b]["dA"][p]
            if fix:
                any_fix = True
                for p, t in fix.items():
                    adj = 0.85 * (t - dA2[p]) / 2.0
                    gains[b][2 * p] += adj
                    gains[b][2 * p + 1] -= adj
        if not any_fix:
            converged = True
            break
    out = fb.render(tr, comps, gains)
    info.update(converged=bool(converged), repair_iters=int(iters),
                payload_bits=int(len(bits)))
    return out, emb, info


def decode_series(delta, cand, channel, bands_n):
    sels = C.sel_per_band(cand, channel, bands_n)
    slots_all = [(b, int(p)) for b, s in enumerate(sels) for p in s]
    stream = C.hmac_stream(C.KEY, b"sliceC-slotperm-v1", len(slots_all) * 4)
    rnd = [struct.unpack(">I", stream[i * 4:i * 4 + 4])[0]
           for i in range(len(slots_all))]
    slots_all = [slots_all[i] for i in
                 sorted(range(len(slots_all)), key=lambda i: rnd[i])]
    raw = np.array([1 if delta[b][p] >= 0 else 0 for b, p in slots_all],
                   dtype=int)
    for qi in range(17):
        q = qi / 16
        bits = raw ^ C.balance_mask(C.KEY, q, len(raw)) if q else raw
        if channel == "width":
            import deathstar as ds
            payload = ds._unframe_magic(list(bits), ds.RANCOR_MAGIC)
        else:
            import fftband_probe as fb
            payload = fb.unframe(list(bits))
        if payload is not None:
            return payload, q, raw
    return None, None, raw


def job(arg):
    channel, bands_n, order, track = arg
    tag = f"{channel}{bands_n}-o{order}-{track}"
    npz = os.path.join(CACHE, tag + ".npz")
    js = os.path.join(CACHE, tag + ".json")
    if os.path.exists(npz) and os.path.exists(js):
        return tag, "cached"
    os.makedirs(CACHE, exist_ok=True)
    # identical config to permfix permbal_f002: reuse
    if bands_n == 12 and order == 12:
        src_npz = os.path.join(HERE, "cache-permfix",
                               f"{channel}12-permbal_f002-{track}.npz")
        src_js = os.path.join(HERE, "cache-permfix",
                              f"{channel}12-permbal_f002-{track}.json")
        if os.path.exists(src_npz) and os.path.exists(src_js):
            shutil.copyfile(src_npz, npz)
            with open(src_js) as fh:
                info = json.load(fh)
            info.update(channel=channel, bands=bands_n, order=order,
                        reused_permfix=True)
            with open(js, "w") as fh:
                json.dump(info, fh, indent=1)
            return tag, "reused-permfix"
    t0 = time.time()
    import rancor as R
    sr, x = R.load(os.path.join(CORPUS, track + ".wav"))
    info = dict(channel=channel, bands=bands_n, order=order, track=track,
                sr=int(sr), duration_s=round(len(x) / sr, 1),
                peak=float(np.max(np.abs(x))))
    try:
        tr = None
        if channel == "width":
            cb, cd, cc, cv = width_series(x, sr, bands_n, order)
            y, emb, einfo = encode_width(x, sr, bands_n, order)
            rb, rd, rc, rv = width_series(y, sr, bands_n, order)
        else:
            import fftband_probe as fb
            tr = fb.Track(os.path.join(CORPUS, track + ".wav"))
            cb, cd, cc, cv = fft_series(tr, x, bands_n, order)
            y, emb, einfo = encode_fft(tr, bands_n, order)
            rb, rd, rc, rv = fft_series(tr, y, bands_n, order)
        info.update(einfo)
        info["null_db"] = float(20 * np.log10(
            np.sqrt(np.mean((y - x) ** 2)) /
            (np.sqrt(np.mean(x ** 2)) + 1e-18)))
        info["peak_stego"] = float(np.max(np.abs(y)))
        payload, q_dec, raw = decode_series(rd, rc, channel, bands_n)
        info["decode_ok"] = bool(payload == C.MSG)
        info["q_decode"] = q_dec
        info["bit_errors"] = int(np.sum(raw[:len(emb)] != emb))
        sels_c = C.sel_per_band(cc, channel, bands_n)
        sels_r = C.sel_per_band(rc, channel, bands_n)
        info["cand_drift"] = int(sum(
            len(set(np.flatnonzero(cc[b])) ^ set(np.flatnonzero(rc[b])))
            for b in range(cc.shape[0])))
        info["sel_drift"] = int(sum(
            len(set(sels_c[b].tolist()) ^ set(sels_r[b].tolist()))
            for b in range(cc.shape[0])))
        slots, _, _ = slot_plan(sels_c, [cd[b] for b in range(cc.shape[0])],
                                [0] * len(emb), VARIANT)
        margins = np.array([abs(rd[b][p]) for b, p in slots])
        info["slot_margin_min"] = float(np.min(margins))
        info["slot_margin_lt002"] = int(np.sum(margins < 0.02))
        # quant16 robustness
        qy = np.round(y * 32767.0) / 32767.0
        if channel == "width":
            qb, qd, qc, qv = width_series(qy, sr, bands_n, order)
        else:
            qb, qd, qc, qv = fft_series(tr, qy, bands_n, order)
        qpayload, qq, qraw = decode_series(qd, qc, channel, bands_n)
        info["robust"] = {"quant16": dict(
            decode_ok=bool(qpayload == C.MSG),
            bit_errors=int(np.sum(qraw[:len(emb)] != emb)))}
        np.savez_compressed(
            npz, clean_base=cb, clean_delta=cd, clean_cand=cc,
            clean_valid=cv, real_base=rb, real_delta=rd, real_cand=rc,
            real_valid=rv)
    except Exception as exc:
        import traceback
        info["decode_ok"] = False
        info["converged"] = False
        info["error"] = f"{type(exc).__name__}: {exc}"
        info["traceback"] = traceback.format_exc()[-2000:]
    info["wall_s"] = round(time.time() - t0, 1)
    with open(js, "w") as fh:
        json.dump(info, fh, indent=1)
    return tag, (f"conv={info.get('converged')} iters={info.get('repair_iters')} "
                 f"ok={info.get('decode_ok')} err={info.get('bit_errors')} "
                 f"cap={info.get('capacity')} null={info.get('null_db')} "
                 f"{info['wall_s']}s {info.get('error', '')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--only", default=None)
    args = ap.parse_args()
    todo = [(ch, b, o, t) for ch in ("width", "fft") for b in BANDS
            for o in ORDERS for t in TRACKS
            if args.only is None or args.only in f"{ch}{b}-o{o}-{t}"]
    print(f"{len(todo)} jobs, pool {args.jobs}", flush=True)
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(job, j): j for j in todo}
        for fut in as_completed(futs):
            tag, msg = fut.result()
            print(f"[{time.time() - t0:7.1f}s] {tag}: {msg}", flush=True)
    print(f"done {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
