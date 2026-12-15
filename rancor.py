#!/usr/bin/env python3
"""rancor.py — stereo-image (mid/side width) steganography probe.

Sequel channel to deathstar.py dynamics embedding. Channel: width
W = 10*log10(E_side/E_mid) per 100 ms window. Differential bit = which
adjacent window of a pair is wider. Embedding scales the side channel
per window (mid untouched) with a raised-cosine gain envelope, then
verify-and-repair iterates against measured widths.

Presets (Tess naming, 2026-12-14):
  jabba         weak: candidate pairs |dW|<=2 dB forced to +/-1.0 dB
                (variant +/-0.5), uniform chaff fills all candidates,
                no guard. Detectable by design.
  bobafett      robust: jabba + guard band (2<|dW|<=3 pushed to 3 dB,
                same sign) + tuned-Markov chaff.
  lukeskywalker stealth: guard-none, touch-only-flips, payload-only,
                preserve natural |dW| magnitude (floor 0.1 dB).

Keyed selection density 1/2 of candidates (HMAC-SHA256), framing
magic+len+payload+CRC32, key out of band. Mono fold-down destroys the
channel by construction. Encode after final mastering/dither.
"""
import hashlib
import hmac
import struct
import zlib

import numpy as np
from scipy.io import wavfile

MAGIC = b"RC1"
WIN_MS = 100.0
CAND_DB = 2.0
GUARD_DB = 3.0
DENSITY_DEN = 2


# ---------------------------------------------------------------- framing
def hmac_stream(key, domain, n):
    out, ctr = b"", 0
    while len(out) < n:
        out += hmac.new(key, domain + struct.pack(">Q", ctr),
                        hashlib.sha256).digest()
        ctr += 1
    return out[:n]


def select_indices(key, total, density_den, domain):
    if total <= 0:
        return []
    stream = hmac_stream(key, domain, total * 4)
    rnd = [struct.unpack(">I", stream[i * 4:i * 4 + 4])[0]
           for i in range(total)]
    order = sorted(range(total), key=lambda i: rnd[i])
    return sorted(order[: total // density_den])


def frame_bits(payload):
    data = (MAGIC + struct.pack(">H", len(payload)) + payload
            + struct.pack(">I", zlib.crc32(payload)))
    return [(byte >> j) & 1 for byte in data for j in range(7, -1, -1)]


def unframe(bits):
    by = bytearray()
    for i in range(0, len(bits) - 7, 8):
        v = 0
        for j in range(8):
            v = (v << 1) | bits[i + j]
        by.append(v)
    if bytes(by[:3]) != MAGIC or len(by) < 9:
        return None
    ln = struct.unpack(">H", bytes(by[3:5]))[0]
    payload = bytes(by[5:5 + ln])
    if len(payload) < ln or len(by) < 5 + ln + 4:
        return None
    crc = struct.unpack(">I", bytes(by[5 + ln:9 + ln]))[0]
    return payload if zlib.crc32(payload) == crc else None


def uniform_bits(key, total, domain):
    s = hmac_stream(key, domain, (total + 7) // 8)
    return [(s[i // 8] >> (i % 8)) & 1 for i in range(total)]


def markov_bits(key, total, domain, p_stay):
    if total <= 0:
        return []
    stream = hmac_stream(key, domain, total)
    bit, out = stream[0] & 1, []
    for i in range(total):
        if stream[i] / 255.0 > p_stay:
            bit ^= 1
        out.append(bit)
    return out


def tuned_p_stay(signs):
    signs = np.asarray(signs, dtype=float)
    if len(signs) > 2 and np.std(signs[:-1]) and np.std(signs[1:]):
        ac = float(np.corrcoef(signs[:-1], signs[1:])[0, 1])
    else:
        ac = 0.0
    return min(0.95, max(0.05, (ac + 1) / 2))


# ---------------------------------------------------------------- channel
def load(path):
    sr, data = wavfile.read(path)
    if data.dtype == np.int16:
        x = data.astype(np.float64) / 32768.0
    elif data.dtype == np.int32:
        x = data.astype(np.float64) / 2147483648.0
    elif data.dtype == np.uint8:
        x = (data.astype(np.float64) - 128.0) / 128.0
    else:
        x = data.astype(np.float64)
    if x.ndim == 1:
        x = x[:, None]
    return sr, x


def width_series(x, sr, win_ms=WIN_MS):
    """W (dB) per window; also mid/side RMS per window."""
    n = int(round(sr * win_ms / 1000.0))
    total = len(x) // n
    y = x[:total * n].reshape(total, n, x.shape[1])
    if x.shape[1] >= 2:
        mid = (y[:, :, 0] + y[:, :, 1]) / 2.0
        side = (y[:, :, 0] - y[:, :, 1]) / 2.0
    else:
        mid, side = y[:, :, 0], np.zeros_like(y[:, :, 0])
    e_mid = np.mean(mid ** 2, axis=1)
    e_side = np.mean(side ** 2, axis=1)
    W = 10.0 * np.log10((e_side + 1e-18) / (e_mid + 1e-18))
    return W, n, total, np.sqrt(e_mid), np.sqrt(e_side)


def pair_dw(W):
    pairs = len(W) // 2
    return W[0:2 * pairs:2] - W[1:2 * pairs:2]


def valid_windows(mid_rms, side_rms):
    """Gain-invariant floor: window usable only if mid RMS within 40 dB
    of the track median and side RMS within 50 dB of it. Excludes
    digital silence (side=0, unscalable, W undefined) and near-silent
    windows whose width is codec/dither noise."""
    mdb = 20 * np.log10(mid_rms + 1e-12)
    sdb = 20 * np.log10(side_rms + 1e-12)
    finite = mdb[mdb > -200]
    if len(finite) == 0:
        return np.zeros(len(mdb), dtype=bool)
    floor = np.median(finite) - 40.0
    return (mdb > floor) & (sdb > floor - 10.0)


def candidates(dw, valid=None):
    return [p for p in range(len(dw)) if abs(dw[p]) <= CAND_DB
            and (valid is None or (valid[2 * p] and valid[2 * p + 1]))]


def channel(x, sr):
    """(W, dw, cand, valid, n, total) for a stereo signal."""
    W, n, total, mid_rms, side_rms = width_series(x, sr)
    dw = pair_dw(W)
    valid = valid_windows(mid_rms, side_rms)
    return W, dw, candidates(dw, valid), valid, n, total


def render(x, sr, gains_db, n, total, xfade_ms=10.0):
    """Apply per-window side gains (dB) with raised-cosine crossfades
    centred on window boundaries. Mid untouched."""
    out = x.copy()
    xf = max(2, int(round(sr * xfade_ms / 1000.0)))
    g = np.repeat(gains_db, n)[:total * n].astype(np.float64)
    # raised-cosine transitions at boundaries k*n
    t = (np.arange(xf) + 0.5) / xf
    ramp = 0.5 - 0.5 * np.cos(np.pi * t)
    for k in range(1, total):
        c = k * n
        lo, hi = c - xf // 2, c - xf // 2 + xf
        if lo < 0 or hi > total * n:
            continue
        g[lo:hi] = gains_db[k - 1] * (1 - ramp) + gains_db[k] * ramp
    seg = out[:total * n]
    mid = (seg[:, 0] + seg[:, 1]) / 2.0
    side = (seg[:, 0] - seg[:, 1]) / 2.0
    side = side * (10.0 ** (g / 20.0))
    seg[:, 0] = mid + side
    seg[:, 1] = mid - side
    out[:total * n] = seg
    return out


def encode(x, sr, payload, key, preset="jabba", target_db=1.0):
    """Returns (stego, info dict). Raises on capacity/convergence."""
    W, dw, cand, valid, n, total = channel(x, sr)
    pairs = len(dw)
    cand_set = set(cand)
    sel = [cand[i] for i in select_indices(key, len(cand), DENSITY_DEN,
                                           b"rancor-select")]
    bits = frame_bits(payload)
    if len(bits) > len(sel):
        raise ValueError(f"payload needs {len(bits)} bits, "
                         f"capacity {len(sel)}")
    payload_pairs = sel[:len(bits)]
    desired = {p: bits[k] for k, p in enumerate(payload_pairs)}

    # target dW per pair (None = leave alone)
    target = {}
    touched = set()
    if preset in ("jabba", "bobafett"):
        if preset == "jabba":
            chaff = uniform_bits(key, pairs, b"rancor-chaff")
        else:
            signs = [1.0 if dw[p] >= 0 else -1.0 for p in cand]
            chaff = markov_bits(key, pairs, b"rancor-chaff-tuned",
                                tuned_p_stay(signs))
        for p in cand:
            want = desired.get(p, chaff[p])
            target[p] = target_db if want else -target_db
            touched.add(p)
        if preset == "bobafett":
            for p in range(pairs):
                if CAND_DB < abs(dw[p]) <= GUARD_DB \
                        and valid[2 * p] and valid[2 * p + 1]:
                    target[p] = GUARD_DB if dw[p] >= 0 else -GUARD_DB
                    touched.add(p)
    elif preset == "lukeskywalker":
        for p in payload_pairs:
            want = desired[p]
            if (1 if dw[p] >= 0 else 0) == want:
                continue  # touch only flips
            mag = max(0.1, abs(dw[p]))
            target[p] = mag if want else -mag
            touched.add(p)
    else:
        raise ValueError(f"unknown preset {preset}")

    gains = np.zeros(total)
    out = x.copy()
    iters = 0
    for it in range(12):
        iters = it + 1
        _, dw2, cand2_list, _, _, _ = channel(out, sr)
        cand2 = set(cand2_list)
        # pairs to fix: target pairs off by >0.02 dB, payload sign wrong,
        # candidate-set drift (restore original dW for drifted pairs)
        fix = {}
        for p, t in target.items():
            if abs(dw2[p] - t) > 0.02:
                fix[p] = t
        for p in payload_pairs:
            if (1 if dw2[p] >= 0 else 0) != desired[p] and p not in fix:
                mag = max(0.1, abs(dw[p])) if preset == "lukeskywalker" \
                    else target_db
                fix[p] = mag if desired[p] else -mag
                target[p] = fix[p]
        for p in cand2 ^ cand_set:
            if p not in fix and p not in target:
                fix[p] = dw[p]  # restore natural dW, undo bleed drift
        if not fix:
            break
        for p, t in fix.items():
            adj = (t - dw2[p]) / 2.0
            gains[2 * p] += adj
            gains[2 * p + 1] -= adj
            touched.add(p)
        out = render(x, sr, gains, n, total)
    else:
        raise RuntimeError("verify-and-repair did not converge")

    _, dw2, cand2, _, _, _ = channel(out, sr)
    if set(cand2) != cand_set:
        raise RuntimeError("candidate set drifted after repair")
    sel2 = [cand2[i] for i in select_indices(key, len(cand2), DENSITY_DEN,
                                             b"rancor-select")]
    got = [1 if dw2[p] >= 0 else 0 for p in sel2]
    if unframe(got) != payload:
        raise RuntimeError("self-decode failed after repair")
    null = 20 * np.log10(np.sqrt(np.mean((out - x) ** 2)) /
                         (np.sqrt(np.mean(x ** 2)) + 1e-18))
    info = dict(capacity=len(sel), candidates=len(cand), pairs=pairs,
                touched_pairs=len(touched), repair_iters=iters,
                null_db=float(null),
                peak_dbfs=float(20 * np.log10(np.max(np.abs(out)) + 1e-18)),
                max_side_gain_db=float(np.max(np.abs(gains))))
    return out, info


def decode(x, sr, key):
    _, dw, cand, _, _, _ = channel(x, sr)
    if not cand:
        return None
    sel = [cand[i] for i in select_indices(key, len(cand), DENSITY_DEN,
                                           b"rancor-select")]
    return unframe([1 if dw[p] >= 0 else 0 for p in sel])


def bit_errors(x, sr, key, payload):
    """Payload-bit error count at selected slots of the RECEIVED
    candidate set (diagnostic when framing fails)."""
    _, dw, cand, _, _, _ = channel(x, sr)
    sel = [cand[i] for i in select_indices(key, len(cand), DENSITY_DEN,
                                           b"rancor-select")]
    bits = frame_bits(payload)
    got = [1 if dw[p] >= 0 else 0 for p in sel[:len(bits)]]
    return sum(g != b for g, b in zip(got, bits)), len(bits), len(cand)
