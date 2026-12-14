#!/usr/bin/env python3
"""Dynamics steganography PoC — winnow-and-chaff over exact amplitude thresholds.
Tess LaCoell design, 2026-12-14. Encode AFTER final mastering/dither, lossless only.
Modes: statistic peak|rms ; channels max|per|mid. Margin sweep supported.
"""
import argparse, hashlib, hmac, struct, sys, zlib
import numpy as np
from scipy.io import wavfile

MAGIC = b"DS1"

def hmac_stream(key: bytes, domain: bytes, n: int) -> bytes:
    out = b""; ctr = 0
    while len(out) < n:
        out += hmac.new(key, domain + struct.pack(">Q", ctr), hashlib.sha256).digest()
        ctr += 1
    return out[:n]

def select_windows(key, total, density_den=8):
    """Deterministic message-window selection: shuffle via HMAC stream, take total//den."""
    idx = list(range(total))
    stream = hmac_stream(key, b"select", total * 4)
    rnd = [struct.unpack(">I", stream[i*4:i*4+4])[0] for i in range(total)]
    order = sorted(idx, key=lambda i: rnd[i])
    return sorted(order[: total // density_den])

def chaff_bits(key, total):
    s = hmac_stream(key, b"chaff", (total + 7) // 8)
    return [(s[i // 8] >> (i % 8)) & 1 for i in range(total)]

def frame(payload: bytes) -> bytes:
    return MAGIC + struct.pack(">H", len(payload)) + payload + struct.pack(">I", zlib.crc32(payload))

def unframe(bits):
    by = bytearray()
    for i in range(0, len(bits) - 7, 8):
        v = 0
        for j in range(8): v = (v << 1) | bits[i + j]
        by.append(v)
    if bytes(by[:3]) != MAGIC: return None
    ln = struct.unpack(">H", bytes(by[3:5]))[0]
    payload = bytes(by[5:5 + ln])
    if len(payload) < ln or len(by) < 5 + ln + 4: return None
    crc = struct.unpack(">I", bytes(by[5 + ln:9 + ln]))[0]
    return payload if zlib.crc32(payload) == crc else None

def to_float(data):
    if data.dtype == np.int16: return data.astype(np.float64) / 32768.0, np.int16, 32768.0
    if data.dtype == np.int32: return data.astype(np.float64) / 2147483648.0, np.int32, 2147483648.0
    return data.astype(np.float64), data.dtype, 1.0

def windows(x, sr, win_ms):
    n = int(sr * win_ms / 1000)
    return n, len(x) // n

def stat_of(seg, mode):
    if mode == "peak": return np.max(np.abs(seg))
    return float(np.sqrt(np.mean(seg ** 2)))

def slot_stats(y, sr, win_ms, statistic, channels):
    n, total = windows(y, sr, win_ms)
    lanes = 2 if channels == "per" and y.shape[1] >= 2 else 1
    vals = []
    for slot in range(total * lanes):
        w, lane = divmod(slot, lanes)
        sl = slice(w * n, (w + 1) * n)
        seg = y[sl, lane:lane+1] if channels == "per" else (y[sl].mean(axis=1, keepdims=True) if channels == "mid" else y[sl])
        vals.append(stat_of(seg, statistic))
    return np.array(vals), n, total, lanes

def encode(x, sr, payload, key, win_ms=100, thresh_db=-12.0, margin_db=0.5,
           statistic="peak", channels="max", density_den=8, max_nudge_db=3.0,
           candidate_band_db=None, mode="weak"):
    y = x.copy()
    if y.ndim == 1: y = y[:, None]
    n, total = windows(y, sr, win_ms)
    lanes = 2 if channels == "per" and y.shape[1] >= 2 else 1
    slots = total * lanes
    cand = list(range(slots))
    if candidate_band_db is not None:
        vals, *_ = slot_stats(y, sr, win_ms, statistic, channels)
        T0 = 10 ** (thresh_db / 20)
        cand = [i for i, v in enumerate(vals) if v > 0 and abs(20*np.log10(v/T0)) <= candidate_band_db]
    sel = select_windows(key, len(cand), density_den)
    msg_idx = [cand[i] for i in sel]
    framed = frame(payload)
    bits = []
    for byte in framed:
        for j in range(7, -1, -1): bits.append((byte >> j) & 1)
    if len(bits) > len(msg_idx):
        raise ValueError(f"payload needs {len(bits)} bits, capacity {len(msg_idx)}")
    chaff = chaff_bits(key, slots)
    if mode == "strong":
        # Markov chaff: P(stay)=0.7, music-like temporal correlation
        stream = hmac_stream(key, b"chaff-markov", slots)
        bit = stream[0] & 1; chaff = []
        for i in range(slots):
            if stream[i] / 255.0 > 0.7:
                bit ^= 1
            chaff.append(bit)
    desired = {idx: bits[k] if k < len(bits) else chaff[idx] for k, idx in enumerate(msg_idx)}
    cand_set = set(cand)
    T = 10 ** (thresh_db / 20)
    offset_pool_pos = offset_pool_neg = np.array([])
    if mode == "strong":
        vals0, *_ = slot_stats(y, sr, win_ms, statistic, channels)
        T0 = 10 ** (thresh_db / 20)
        offs = np.array([20*np.log10(v/T0) for v in vals0 if v > 0])
        if candidate_band_db is not None:
            offs = offs[np.abs(offs) <= candidate_band_db]
        offset_pool_pos = np.sort(offs[offs > 0.15])
        offset_pool_neg = np.sort(-offs[offs < -0.15])
    gains = np.ones((len(y), y.shape[1]))
    for slot in range(slots):
        if candidate_band_db is not None and slot not in cand_set:
            continue
        w, lane = divmod(slot, lanes)
        seg_slice = slice(w * n, (w + 1) * n)
        if channels == "per":
            seg = y[seg_slice, lane:lane + 1]
        elif channels == "mid":
            seg = y[seg_slice].mean(axis=1, keepdims=True)
        else:
            seg = y[seg_slice]
        want = desired.get(slot, chaff[slot])
        if mode == "strong":
            # distribution-matched margin: sample |offset| from carrier's own
            # candidate offsets on the desired side of threshold (min 0.15 dB)
            r = hmac_stream(key, b"margin" + struct.pack(">Q", slot), 2)
            u = struct.unpack(">H", r)[0] / 65535.0
            pool = offset_pool_pos if want else offset_pool_neg
            m_db = float(pool[min(len(pool)-1, int(u * len(pool)))]) if len(pool) else margin_db
            m_db = max(0.15, m_db)
            if candidate_band_db is not None:
                m_db = min(m_db, max(0.05, max_nudge_db - candidate_band_db))
        else:
            m_db = margin_db
        cur = stat_of(seg, statistic)
        if cur <= 0: continue
        M = 10 ** (m_db / 20)
        target = T * M if want else T / M
        gain = target / cur
        if abs(20 * np.log10(gain)) > max_nudge_db:
            continue  # leave; decodes as whatever it is (erasure risk noted)
        if channels == "per":
            gains[seg_slice, lane] = gain
        else:
            gains[seg_slice] = gain
    if mode == "strong":
        # smooth gain envelope at window boundaries (5 ms)
        k = max(1, int(sr * 0.001))
        kernel = np.ones(k) / k
        for c in range(gains.shape[1]):
            gains[:, c] = np.convolve(np.pad(gains[:, c], k//2, mode="edge"), kernel, mode="valid")[:len(y)]
    out = y * gains
    # Verify-and-repair: smoothing/rounding must not flip message bits or move
    # the candidate set. Repair wrong message windows with exact gain (no smoothing).
    for _ in range(3):
        vals, *_ = slot_stats(out, sr, win_ms, statistic, channels)
        wrong = []
        for idx in msg_idx[:len(bits)]:
            bit = 1 if vals[idx] >= T else 0
            if bit != desired[idx]:
                wrong.append(idx)
        if not wrong:
            break
        for idx in wrong:
            w, lane = divmod(idx, lanes)
            sl = slice(w * n, (w + 1) * n)
            cur = vals[idx]
            if cur <= 0:
                continue
            M = 10 ** (margin_db / 20)
            target = T * M if desired[idx] else T / M
            g = target / cur
            if channels == "per":
                out[sl, lane] *= g
            else:
                out[sl] *= g
    else:
        raise RuntimeError("verify-and-repair did not converge")
    if candidate_band_db is not None:
        # Repair candidate-set drift (smoothing pulled a window across the band edge)
        for _ in range(3):
            vals, *_ = slot_stats(out, sr, win_ms, statistic, channels)
            cand2 = [i for i, v in enumerate(vals) if v > 0 and abs(20*np.log10(v/T)) <= candidate_band_db]
            if cand2 == cand:
                break
            orig_vals, *_ = slot_stats(y, sr, win_ms, statistic, channels)
            for idx in set(cand2) ^ set(cand):
                w, lane = divmod(idx, lanes)
                sl = slice(w * n, (w + 1) * n)
                if vals[idx] <= 0 or orig_vals[idx] <= 0:
                    continue
                g = orig_vals[idx] / vals[idx]  # restore original statistic exactly
                if channels == "per":
                    out[sl, lane] *= g
                else:
                    out[sl] *= g
        else:
            raise RuntimeError("candidate set repair did not converge")
    return out

def decode(x, sr, key, win_ms=100, thresh_db=-12.0, statistic="peak",
           channels="max", density_den=8, candidate_band_db=None,
           gain_search_db=3.0, gain_step_db=0.01):
    """Decode with static-gain search: try threshold offsets, CRC is the oracle.
    Accuracy over speed (Tess ruling 2026-12-14); window stats precomputed once
    so each offset trial is cheap. gain_search_db=0 disables."""
    y = x[:, None] if x.ndim == 1 else x
    vals, n, total, lanes = slot_stats(y, sr, win_ms, statistic, channels)
    slots = total * lanes
    offsets = [0.0]
    if gain_search_db and gain_search_db > 0:
        steps = int(round(gain_search_db / gain_step_db))
        offsets = [0.0] + [s * gain_step_db for k in range(1, steps + 1) for s in (k, -k)]
    for off in offsets:
        t_db = thresh_db + off
        T = 10 ** (t_db / 20)
        if candidate_band_db is not None:
            cand = [i for i, v in enumerate(vals)
                    if v > 0 and abs(20 * np.log10(v / T)) <= candidate_band_db]
        else:
            cand = list(range(slots))
        if not cand:
            continue
        sel = select_windows(key, len(cand), density_den)
        bits = [1 if vals[cand[i]] >= T else 0 for i in sel]
        payload = unframe(bits)
        if payload is not None:
            return payload
    return None

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("embed", "extract"):
        p = sub.add_parser(name)
        p.add_argument("inp"); p.add_argument("--key", required=True)
        p.add_argument("--out"); p.add_argument("--message")
        p.add_argument("--win-ms", type=float, default=100)
        p.add_argument("--thresh-db", type=float, default=-12)
        p.add_argument("--margin-db", type=float, default=0.5)
        p.add_argument("--statistic", choices=["peak", "rms"], default="peak")
        p.add_argument("--channels", choices=["max", "per", "mid"], default="max")
    a = ap.parse_args()
    sr, data = wavfile.read(a.inp)
    x, dtype, scale = to_float(data)
    key = a.key.encode()
    kw = dict(win_ms=a.win_ms, thresh_db=a.thresh_db, statistic=a.statistic, channels=a.channels)
    if a.cmd == "embed":
        y = encode(x, sr, a.message.encode(), key, margin_db=a.margin_db, **kw)
        out = np.clip(y * scale, -scale, scale - 1).astype(dtype) if scale > 1 else y.astype(dtype)
        wavfile.write(a.out, sr, out)
        print(f"embedded {len(a.message)} bytes -> {a.out}")
    else:
        payload = decode(x, sr, key, **kw)
        print(payload.decode() if payload else "DECODE FAILED (wrong key or corrupted)")
        sys.exit(0 if payload else 1)

if __name__ == "__main__":
    main()
