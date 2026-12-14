#!/usr/bin/env python3
"""Differential dynamics steganography — Tess LaCoell design, 2026-12-14.

Bit = which of two adjacent 100 ms windows has the higher peak.
Candidate pairs: adjacent-window peak ratio within +/-2 dB, forced to a
target ratio magnitude (weak: exactly 1 dB; strong: distribution-matched
sample from carrier candidate |ratio|, min 0.3 dB, cap 1.8 dB), preserving
the pair geometric mean. Guard band: non-candidate pairs with ratio
2-3 dB pushed out to 3 dB, same sign, so gain rides cannot drift pairs
across the candidate boundary. Key (HMAC-SHA256) selects message pairs at
density 1/2 of candidates; chaff fills the rest (weak uniform, strong
Markov P(stay)=0.7). Encode AFTER final mastering/dither, lossless only.
Survives static and time-varying gain; lossy codecs destroy it (by design).
"""
import argparse, hashlib, hmac, struct, sys, zlib
import numpy as np
from scipy.io import wavfile

MAGIC = b"DS1"
CAND_DB = 2.0      # candidate pair ratio bound
GUARD_DB = 3.0     # guard pairs pushed to this ratio magnitude
MIN_PEAK_DB = -40.0  # pairs quieter than this excluded (dither LSB would swamp ratio)
WEAK_RATIO_DB = 1.0

def hmac_stream(key, domain, n):
    out = b""; ctr = 0
    while len(out) < n:
        out += hmac.new(key, domain + struct.pack(">Q", ctr), hashlib.sha256).digest()
        ctr += 1
    return out[:n]

def select_windows(key, total, density_den=2):
    stream = hmac_stream(key, b"diff-select", total * 4)
    rnd = [struct.unpack(">I", stream[i*4:i*4+4])[0] for i in range(total)]
    order = sorted(range(total), key=lambda i: rnd[i])
    return sorted(order[: total // density_den])

def chaff_bits(key, total, mode):
    if mode == "strong":
        stream = hmac_stream(key, b"diff-chaff-markov", total)
        bit = stream[0] & 1; out = []
        for i in range(total):
            if stream[i] / 255.0 > 0.7:
                bit ^= 1
            out.append(bit)
        return out
    s = hmac_stream(key, b"diff-chaff", (total + 7) // 8)
    return [(s[i // 8] >> (i % 8)) & 1 for i in range(total)]

def frame(payload):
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

def window_peaks(x, sr, win_ms=100):
    n = int(sr * win_ms / 1000); total = len(x) // n
    vals = np.array([np.max(np.abs(x[i*n:(i+1)*n])) for i in range(total)])
    return vals, n, total

def pair_ratios(vals):
    pairs = len(vals) // 2
    ratio = np.full(pairs, 99.0)
    a, b = vals[0:2*pairs:2], vals[1:2*pairs:2]
    ok = (a > 0) & (b > 0)
    ratio[ok] = 20 * np.log10(a[ok] / b[ok])
    return ratio

def candidates(vals):
    ratio = pair_ratios(vals)
    floor = 10 ** (MIN_PEAK_DB / 20)
    return [p for p in range(len(ratio)) if abs(ratio[p]) <= CAND_DB
            and vals[2*p] >= floor and vals[2*p+1] >= floor], ratio

def capacity(x, sr, win_ms=100, density_den=2):
    vals, _, _ = window_peaks(x, sr, win_ms)
    cand, _ = candidates(vals)
    return len(cand) // density_den

def encode(x, sr, payload, key, win_ms=100, density_den=2, mode="weak", chaff="markov",
           mag_floor=0.3, mag_cap=1.8, guard="exact", touch="all", payload_only=False, mag_mode="sample"):
    # detection-fix options (2026-12-14): mag_floor/mag_cap bound strong ratio
    # sampling (mag_floor=0 -> untruncated pool); guard exact|sampled|none;
    # touch all|flips (only modify pairs whose natural sign != desired);
    # payload_only: force only payload pairs, not whole selection/chaff.
    y = x.copy()
    if y.ndim == 1: y = y[:, None]
    vals, n, total = window_peaks(y, sr, win_ms)
    pairs = total // 2
    cand, ratio = candidates(vals)
    cand_set = set(cand)
    sel = [cand[i] for i in select_windows(key, len(cand), density_den)]
    bits = []
    for byte in frame(payload):
        for j in range(7, -1, -1): bits.append((byte >> j) & 1)
    if len(bits) > len(sel):
        raise ValueError(f"payload needs {len(bits)} bits, capacity {len(sel)}")
    chaff_mode = chaff
    chaff = chaff_bits(key, pairs, mode)
    if mode == "strong" and chaff_mode == "tuned":
        signs = np.array([1.0 if ratio[p] >= 0 else -1.0 for p in cand])
        ac = float(np.corrcoef(signs[:-1], signs[1:])[0, 1]) if len(signs) > 2 else 0.0
        p_stay = min(0.95, max(0.05, (ac + 1) / 2))
        stream = hmac_stream(key, b"diff-chaff-tuned", pairs)
        bit = stream[0] & 1; chaff = []
        for i in range(pairs):
            if stream[i] / 255.0 > p_stay:
                bit ^= 1
            chaff.append(bit)
    elif mode == "strong" and chaff_mode == "carrier":
        pool_signs = [1 if ratio[p] >= 0 else 0 for p in range(pairs)
                      if p not in cand_set and abs(ratio[p]) < 90]
        stream = hmac_stream(key, b"diff-chaff-carrier", pairs * 4)
        chaff = []
        for i in range(pairs):
            u = struct.unpack(">I", stream[i*4:i*4+4])[0]
            chaff.append(pool_signs[u % len(pool_signs)] if pool_signs else 0)
    desired = {p: (bits[k] if k < len(bits) else chaff[p]) for k, p in enumerate(sel)}
    # strong: distribution-matched ratio magnitudes from candidate |ratio|
    pool = np.sort(np.abs(ratio[cand])); pool = pool[pool >= mag_floor] if len(pool[pool >= mag_floor]) else np.array([WEAK_RATIO_DB])
    guard_pool = np.sort(np.abs(ratio[(np.abs(ratio) > CAND_DB + 0.2) & (np.abs(ratio) < 90)]))
    target_mag = {}
    gains = np.ones((len(y), y.shape[1]))
    for p in range(pairs):
        a, b = 2 * p, 2 * p + 1
        if vals[a] <= 0 or vals[b] <= 0: continue
        gm = np.sqrt(vals[a] * vals[b])
        if p in cand_set:
            if mode == "strong" and chaff_mode == "none" and p not in desired:
                continue
            if payload_only and p not in sel[:len(bits)]:
                continue
            want = desired.get(p, chaff[p])
            if touch == "flips" and (1 if ratio[p] >= 0 else 0) == want:
                continue
            if mode == "strong":
                r = hmac_stream(key, b"diff-ratio" + struct.pack(">Q", p), 2)
                u = struct.unpack(">H", r)[0] / 65535.0
                mag = float(pool[min(len(pool) - 1, int(u * len(pool)))])
                mag = min(mag_cap, max(mag_floor, mag))
                if mag_mode == "preserve":
                    mag = max(mag_floor, abs(ratio[p]))
            else:
                mag = WEAK_RATIO_DB
            target_mag[p] = mag
            rr = 10 ** ((mag / 2) / 20)
            ta, tb = (gm * rr, gm / rr) if want else (gm / rr, gm * rr)
        elif abs(ratio[p]) <= GUARD_DB:
            if guard == "none":
                continue
            if guard == "sampled" and len(guard_pool):
                r = hmac_stream(key, b"diff-guard" + struct.pack(">Q", p), 2)
                u = struct.unpack(">H", r)[0] / 65535.0
                gmag = float(guard_pool[min(len(guard_pool) - 1, int(u * len(guard_pool)))])
                gmag = min(5.0, max(CAND_DB + 0.2, gmag))
            else:
                gmag = GUARD_DB
            target_mag[p] = gmag
            rr = 10 ** ((gmag / 2) / 20)
            ta, tb = (gm * rr, gm / rr) if ratio[p] >= 0 else (gm / rr, gm * rr)
        else:
            continue
        gains[a*n:(a+1)*n] = ta / vals[a]
        gains[b*n:(b+1)*n] = tb / vals[b]
    if mode == "strong":
        k = max(1, int(sr * 0.001))
        kernel = np.ones(k) / k
        for c in range(gains.shape[1]):
            gains[:, c] = np.convolve(np.pad(gains[:, c], k//2, mode="edge"), kernel, mode="valid")[:len(y)]
    out = y * gains
    # Verify-and-repair: message signs, candidate set, guard exclusion.
    for _ in range(5):
        v2, _, _ = window_peaks(out, sr, win_ms)
        cand2, ratio2 = candidates(v2)
        bad = []
        for k, p in enumerate(sel[:len(bits)]):
            if (1 if v2[2*p] >= v2[2*p+1] else 0) != bits[k]:
                bad.append(p)
        drift = sorted(set(cand2) ^ cand_set)
        if not bad and not drift:
            return out
        for p in set(bad) | set(drift):
            a, b = 2 * p, 2 * p + 1
            if v2[a] <= 0 or v2[b] <= 0: continue
            gm = np.sqrt(v2[a] * v2[b])
            if p in cand_set:
                if mode == "strong" and chaff_mode == "none" and p not in desired:
                    rr = 10 ** ((abs(ratio[p]) / 2) / 20)
                    ta, tb = (gm * rr, gm / rr) if ratio[p] >= 0 else (gm / rr, gm * rr)
                else:
                    want = desired.get(p, chaff[p])
                    rr = 10 ** ((max(0.05, target_mag.get(p, 1.0)) / 2) / 20)
                    ta, tb = (gm * rr, gm / rr) if want else (gm / rr, gm * rr)
            else:
                rr = 10 ** ((target_mag.get(p, GUARD_DB) / 2) / 20)
                s = 1 if ratio[p] >= 0 else -1
                ta, tb = (gm * rr, gm / rr) if s > 0 else (gm / rr, gm * rr)
            out[a*n:(a+1)*n] *= ta / v2[a]
            out[b*n:(b+1)*n] *= tb / v2[b]
    raise RuntimeError("verify-and-repair did not converge")

def decode(x, sr, key, win_ms=100, density_den=2):
    y = x[:, None] if x.ndim == 1 else x
    vals, _, _ = window_peaks(y, sr, win_ms)
    cand, _ = candidates(vals)
    if not cand: return None
    sel = [cand[i] for i in select_windows(key, len(cand), density_den)]
    return unframe([1 if vals[2*p] >= vals[2*p+1] else 0 for p in sel])

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("embed", "extract"):
        p = sub.add_parser(name)
        p.add_argument("inp"); p.add_argument("--key", required=True)
        p.add_argument("--out"); p.add_argument("--message")
        p.add_argument("--win-ms", type=float, default=100)
        p.add_argument("--density-den", type=int, default=2)
        p.add_argument("--mode", choices=["weak", "strong"], default="strong")
        p.add_argument("--chaff", choices=["markov", "tuned", "carrier", "none"], default="markov")
    a = ap.parse_args()
    sr, data = wavfile.read(a.inp)
    x, dtype, scale = to_float(data)
    key = a.key.encode()
    if a.cmd == "embed":
        y = encode(x, sr, a.message.encode(), key, win_ms=a.win_ms,
                   density_den=a.density_den, mode=a.mode, chaff=a.chaff)
        out = np.clip(y * scale, -scale, scale - 1).astype(dtype) if scale > 1 else y.astype(np.float32)
        wavfile.write(a.out, sr, out)
        print(f"embedded {len(a.message)} bytes ({a.mode}) -> {a.out}")
    else:
        payload = decode(x, sr, key, win_ms=a.win_ms, density_den=a.density_den)
        print(payload.decode() if payload else "DECODE FAILED (wrong key or corrupted)")
        sys.exit(0 if payload else 1)

if __name__ == "__main__":
    main()
