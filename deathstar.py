#!/usr/bin/env python3
"""deathstar.py — unified dynamics-steganography tool.

Could We Transmit the Plans to the Death Star Over Bandcamp?
Tess LaCoell design, 2026-12-14. Single-file consolidation of dynstego.py
(threshold scheme) and dynstego_differential.py (differential scheme,
chaff variants, stealth guard-none variant). Original modules are kept
unchanged in the repository for report-level reproducibility; this file
exposes every measured option through one CLI.

Encode AFTER final mastering/dither, as the last step. WAV in/out
(scipy); use ffmpeg to convert FLAC/MP3/etc. to WAV before extract.

Presets (explicit options override preset values individually):
  ctf      differential weak, ratio 1.5 dB, 100 ms — survives MP3 320k
           (8/8 + 6/6 other-artist carriers); detectable by design.
  empire   differential stealth (strong, chaff none, guard off,
           touch-flips-only, payload-only, preserve magnitudes) —
           classifier AUC ~0.54, quietest nulls; fragile to rides/dither.
  robust   differential strong, chaff tuned, guard on — survives static
           and time-varying gain; detectable (AUC 1.000).
  capacity threshold strong, density 1/4, candidate band +/-3 dB,
           gain-search decoder — most bits, stealthiest threshold mode
           (AUC 0.754), audible to a trained ear.

Default (no preset) is the ctf configuration: differential weak,
ratio 1.5 dB, 100 ms windows.

Extract must use the same scheme / window / density / ratio (hence
candidate band) / threshold as embed. Mode, chaff and guard are
embed-side choices, but passing the same --preset to extract is the
easy way to match everything.
"""
import argparse
import hashlib
import hmac
import struct
import sys
import zlib

import numpy as np
from scipy.io import wavfile

MAGIC = b"DS1"

# --------------------------------------------------------------------------
# Common framing / keyed selection
# --------------------------------------------------------------------------

def hmac_stream(key: bytes, domain: bytes, n: int) -> bytes:
    out = b""
    ctr = 0
    while len(out) < n:
        out += hmac.new(key, domain + struct.pack(">Q", ctr),
                        hashlib.sha256).digest()
        ctr += 1
    return out[:n]


def select_indices(key, total, density_den, domain):
    """Deterministic keyed selection: HMAC shuffle, take total//den."""
    if total <= 0:
        return []
    stream = hmac_stream(key, domain, total * 4)
    rnd = [struct.unpack(">I", stream[i * 4:i * 4 + 4])[0]
           for i in range(total)]
    order = sorted(range(total), key=lambda i: rnd[i])
    return sorted(order[: total // density_den])


def frame(payload: bytes) -> bytes:
    return (MAGIC + struct.pack(">H", len(payload)) + payload
            + struct.pack(">I", zlib.crc32(payload)))


def frame_bits(payload: bytes):
    bits = []
    for byte in frame(payload):
        for j in range(7, -1, -1):
            bits.append((byte >> j) & 1)
    return bits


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


def to_float(data):
    if data.dtype == np.int16:
        return data.astype(np.float64) / 32768.0, np.int16, 32768.0
    if data.dtype == np.int32:
        return data.astype(np.float64) / 2147483648.0, np.int32, 2147483648.0
    if data.dtype == np.uint8:
        return (data.astype(np.float64) - 128.0) / 128.0, np.uint8, 128.0
    return data.astype(np.float64), data.dtype, 1.0


def uniform_bits(key, total, domain):
    s = hmac_stream(key, domain, (total + 7) // 8)
    return [(s[i // 8] >> (i % 8)) & 1 for i in range(total)]


def markov_bits(key, total, domain, p_stay):
    if total <= 0:
        return []
    stream = hmac_stream(key, domain, total)
    bit = stream[0] & 1
    out = []
    for i in range(total):
        if stream[i] / 255.0 > p_stay:
            bit ^= 1
        out.append(bit)
    return out


def tuned_p_stay(signs):
    """P(stay) matching measured lag-1 autocorrelation of natural signs."""
    signs = np.asarray(signs, dtype=float)
    if len(signs) > 2 and np.std(signs[:-1]) and np.std(signs[1:]):
        ac = float(np.corrcoef(signs[:-1], signs[1:])[0, 1])
    else:
        ac = 0.0
    return min(0.95, max(0.05, (ac + 1) / 2))


# --------------------------------------------------------------------------
# Threshold scheme (dynstego.py)
# --------------------------------------------------------------------------

def windows(x, sr, win_ms):
    n = int(sr * win_ms / 1000)
    if n <= 0:
        raise ValueError("window size too small for sample rate")
    return n, len(x) // n


def stat_of(seg, mode):
    if mode == "peak":
        return float(np.max(np.abs(seg)))
    return float(np.sqrt(np.mean(seg ** 2)))


def slot_stats(y, sr, win_ms, statistic, channels):
    n, total = windows(y, sr, win_ms)
    lanes = 2 if channels == "per" and y.shape[1] >= 2 else 1
    vals = []
    for slot in range(total * lanes):
        w, lane = divmod(slot, lanes)
        sl = slice(w * n, (w + 1) * n)
        if channels == "per":
            seg = y[sl, lane:lane + 1]
        elif channels == "mid":
            seg = y[sl].mean(axis=1, keepdims=True)
        else:
            seg = y[sl]
        vals.append(stat_of(seg, statistic))
    return np.array(vals), n, total, lanes


def threshold_candidates(vals, thresh_db, candidate_band_db):
    if candidate_band_db is None:
        return list(range(len(vals)))
    t0 = 10 ** (thresh_db / 20)
    return [i for i, v in enumerate(vals)
            if v > 0 and abs(20 * np.log10(v / t0)) <= candidate_band_db]


def threshold_capacity(x, sr, cfg, thresh_db):
    y = x[:, None] if x.ndim == 1 else x
    vals, *_ = slot_stats(y, sr, cfg["win_ms"], cfg["statistic"],
                          cfg["channels"])
    cand = threshold_candidates(vals, thresh_db, cfg["candidate_band_db"])
    return len(cand) // cfg["density_den"]


def threshold_chaff(key, slots, cand, vals, thresh_db, cfg):
    """Chaff bits per slot. markov = original behaviour (weak uniform,
    strong Markov P(stay)=0.7); tuned/carrier/none are the later variants."""
    mode, chaff = cfg["mode"], cfg["chaff"]
    if chaff == "none":
        return [0] * slots
    if chaff == "tuned":
        t = 10 ** (thresh_db / 20)
        signs = [1.0 if vals[p] >= t else -1.0 for p in cand]
        return markov_bits(key, slots, b"chaff-tuned", tuned_p_stay(signs))
    if chaff == "carrier":
        t = 10 ** (thresh_db / 20)
        pool = [1 if vals[p] >= t else 0 for p in cand]
        stream = hmac_stream(key, b"chaff-carrier", slots * 4)
        return [pool[struct.unpack(">I", stream[i * 4:i * 4 + 4])[0]
                     % len(pool)] if pool else 0 for i in range(slots)]
    # markov
    if mode == "strong":
        return markov_bits(key, slots, b"chaff-markov", 0.7)
    return uniform_bits(key, slots, b"chaff")


def threshold_encode(x, sr, payload, key, cfg, thresh_db):
    y = x.copy()
    if y.ndim == 1:
        y = y[:, None]
    win_ms, statistic, channels = cfg["win_ms"], cfg["statistic"], cfg["channels"]
    margin_db, mode = cfg["margin_db"], cfg["mode"]
    max_nudge_db = cfg["max_nudge_db"]
    if max_nudge_db is None:
        max_nudge_db = 6.0 if mode == "strong" else 3.5
    band = cfg["candidate_band_db"]
    vals0, n, total, lanes = slot_stats(y, sr, win_ms, statistic, channels)
    slots = total * lanes
    cand = threshold_candidates(vals0, thresh_db, band)
    cand_set = set(cand)
    sel = [cand[i] for i in select_indices(key, len(cand),
                                           cfg["density_den"], b"select")]
    bits = frame_bits(payload)
    if len(bits) > len(sel):
        raise ValueError(f"payload needs {len(bits)} bits, "
                         f"capacity {len(sel)}")
    chaff = threshold_chaff(key, slots, cand, vals0, thresh_db, cfg)
    desired = {idx: bits[k] if k < len(bits) else chaff[idx]
               for k, idx in enumerate(sel)}
    payload_slots = set(sel[:len(bits)])
    t = 10 ** (thresh_db / 20)
    offset_pool_pos = offset_pool_neg = np.array([])
    if mode == "strong":
        offs = np.array([20 * np.log10(v / t) for v in vals0 if v > 0])
        if band is not None:
            offs = offs[np.abs(offs) <= band]
        offset_pool_pos = np.sort(offs[offs > 0.15])
        offset_pool_neg = np.sort(-offs[offs < -0.15])
    gains = np.ones((len(y), y.shape[1]))
    for slot in range(slots):
        if slot not in cand_set:
            continue
        if cfg["chaff"] == "none" and slot not in desired:
            continue
        if cfg["payload_only"] and slot not in payload_slots:
            continue
        want = desired.get(slot, chaff[slot])
        cur = vals0[slot]
        if cur <= 0:
            continue
        if cfg["touch"] == "flips" and (1 if cur >= t else 0) == want:
            continue
        if mode == "strong":
            r = hmac_stream(key, b"margin" + struct.pack(">Q", slot), 2)
            u = struct.unpack(">H", r)[0] / 65535.0
            pool = offset_pool_pos if want else offset_pool_neg
            m_db = float(pool[min(len(pool) - 1, int(u * len(pool)))]) \
                if len(pool) else margin_db
            m_db = max(0.15, m_db)
            if band is not None:
                m_db = min(m_db, max(0.05, max_nudge_db - band))
        else:
            m_db = margin_db
        m = 10 ** (m_db / 20)
        target = t * m if want else t / m
        gain = target / cur
        if abs(20 * np.log10(gain)) > max_nudge_db:
            continue  # leave; decodes as whatever it is (erasure risk)
        w, lane = divmod(slot, lanes)
        if channels == "per":
            gains[w * n:(w + 1) * n, lane] = gain
        else:
            gains[w * n:(w + 1) * n] = gain
    if mode == "strong":
        k = max(1, int(sr * 0.001))
        kernel = np.ones(k) / k
        for c in range(gains.shape[1]):
            gains[:, c] = np.convolve(
                np.pad(gains[:, c], k // 2, mode="edge"),
                kernel, mode="valid")[:len(y)]
    out = y * gains
    # Verify-and-repair message bits, then candidate-set drift.
    for _ in range(3):
        vals, *_ = slot_stats(out, sr, win_ms, statistic, channels)
        wrong = [idx for idx in sel[:len(bits)]
                 if (1 if vals[idx] >= t else 0) != desired[idx]]
        if not wrong:
            break
        for idx in wrong:
            if vals[idx] <= 0:
                continue
            w, lane = divmod(idx, lanes)
            sl = slice(w * n, (w + 1) * n)
            m = 10 ** (margin_db / 20)
            g = (t * m if desired[idx] else t / m) / vals[idx]
            if channels == "per":
                out[sl, lane] *= g
            else:
                out[sl] *= g
    else:
        raise RuntimeError("verify-and-repair did not converge")
    if band is not None:
        for _ in range(3):
            vals, *_ = slot_stats(out, sr, win_ms, statistic, channels)
            cand2 = threshold_candidates(vals, thresh_db, band)
            if cand2 == cand:
                break
            for idx in set(cand2) ^ cand_set:
                if vals[idx] <= 0 or vals0[idx] <= 0:
                    continue
                w, lane = divmod(idx, lanes)
                sl = slice(w * n, (w + 1) * n)
                g = vals0[idx] / vals[idx]
                if channels == "per":
                    out[sl, lane] *= g
                else:
                    out[sl] *= g
        else:
            raise RuntimeError("candidate set repair did not converge")
    return out


def threshold_decode(x, sr, key, cfg, thresh_db):
    """Static-gain search decoder: threshold offsets, CRC is the oracle."""
    y = x[:, None] if x.ndim == 1 else x
    vals, n, total, lanes = slot_stats(y, sr, cfg["win_ms"],
                                       cfg["statistic"], cfg["channels"])
    slots = total * lanes
    gain_search_db, step = cfg["gain_search_db"], cfg["gain_step_db"]
    offsets = [0.0]
    if gain_search_db and gain_search_db > 0:
        steps = int(round(gain_search_db / step))
        offsets = [0.0] + [s * step for k in range(1, steps + 1)
                           for s in (k, -k)]
    for off in offsets:
        t_db = thresh_db + off
        t = 10 ** (t_db / 20)
        cand = threshold_candidates(vals, t_db, cfg["candidate_band_db"]) \
            if cfg["candidate_band_db"] is not None else list(range(slots))
        if not cand:
            continue
        sel = select_indices(key, len(cand), cfg["density_den"], b"select")
        bits = [1 if vals[cand[i]] >= t else 0 for i in sel]
        payload = unframe(bits)
        if payload is not None:
            return payload
    return None


# --------------------------------------------------------------------------
# Differential scheme (dynstego_differential.py)
# --------------------------------------------------------------------------

def window_peaks(x, sr, win_ms):
    y = x[:, None] if x.ndim == 1 else x
    n = int(sr * win_ms / 1000)
    if n <= 0:
        raise ValueError("window size too small for sample rate")
    total = len(y) // n
    vals = np.array([np.max(np.abs(y[i * n:(i + 1) * n]))
                     for i in range(total)])
    return vals, n, total


def pair_ratios(vals):
    pairs = len(vals) // 2
    ratio = np.full(pairs, 99.0)
    a, b = vals[0:2 * pairs:2], vals[1:2 * pairs:2]
    ok = (a > 0) & (b > 0)
    ratio[ok] = 20 * np.log10(a[ok] / b[ok])
    return ratio


def diff_candidates(vals, cand_db, min_peak_db):
    ratio = pair_ratios(vals)
    floor = 10 ** (min_peak_db / 20)
    cand = [p for p in range(len(ratio))
            if abs(ratio[p]) <= cand_db
            and vals[2 * p] >= floor and vals[2 * p + 1] >= floor]
    return cand, ratio


def diff_capacity(x, sr, cfg):
    vals, _, _ = window_peaks(x, sr, cfg["win_ms"])
    cand, _ = diff_candidates(vals, cfg["cand_db"], cfg["min_peak_db"])
    return len(cand) // cfg["density_den"]


def diff_chaff(key, pairs, cand, ratio, cfg):
    mode = "strong" if cfg["mode"] in ("strong", "stealth") else "weak"
    chaff_mode = cfg["chaff"]
    if chaff_mode == "none":
        return [0] * pairs
    if chaff_mode == "tuned":
        signs = [1.0 if ratio[p] >= 0 else -1.0 for p in cand]
        return markov_bits(key, pairs, b"diff-chaff-tuned",
                           tuned_p_stay(signs))
    if chaff_mode == "carrier":
        cand_set = set(cand)
        pool = [1 if ratio[p] >= 0 else 0 for p in range(pairs)
                if p not in cand_set and abs(ratio[p]) < 90]
        stream = hmac_stream(key, b"diff-chaff-carrier", pairs * 4)
        return [pool[struct.unpack(">I", stream[i * 4:i * 4 + 4])[0]
                     % len(pool)] if pool else 0 for i in range(pairs)]
    # markov: original behaviour (weak uniform, strong Markov P(stay)=0.7)
    if mode == "strong":
        return markov_bits(key, pairs, b"diff-chaff-markov", 0.7)
    return uniform_bits(key, pairs, b"diff-chaff")


def diff_encode(x, sr, payload, key, cfg):
    y = x.copy()
    if y.ndim == 1:
        y = y[:, None]
    mode = "strong" if cfg["mode"] in ("strong", "stealth") else "weak"
    cand_db, guard_db = cfg["cand_db"], cfg["guard_db"]
    vals, n, total = window_peaks(y, sr, cfg["win_ms"])
    pairs = total // 2
    cand, ratio = diff_candidates(vals, cand_db, cfg["min_peak_db"])
    cand_set = set(cand)
    sel = [cand[i] for i in select_indices(key, len(cand),
                                           cfg["density_den"],
                                           b"diff-select")]
    bits = frame_bits(payload)
    if len(bits) > len(sel):
        raise ValueError(f"payload needs {len(bits)} bits, "
                         f"capacity {len(sel)}")
    chaff = diff_chaff(key, pairs, cand, ratio, cfg)
    desired = {p: (bits[k] if k < len(bits) else chaff[p])
               for k, p in enumerate(sel)}
    payload_pairs = set(sel[:len(bits)])
    mag_floor, mag_cap = cfg["mag_floor"], cfg["mag_cap"]
    pool = np.sort(np.abs(ratio[cand])) if cand else np.array([])
    pool = pool[pool >= mag_floor] if len(pool[pool >= mag_floor]) \
        else np.array([cfg["ratio_db"]])
    guard_pool = np.sort(np.abs(ratio[(np.abs(ratio) > cand_db + 0.2)
                                      & (np.abs(ratio) < 90)]))
    target_mag = {}
    gains = np.ones((len(y), y.shape[1]))
    for p in range(pairs):
        a, b = 2 * p, 2 * p + 1
        if vals[a] <= 0 or vals[b] <= 0:
            continue
        gm = np.sqrt(vals[a] * vals[b])
        if p in cand_set:
            if cfg["chaff"] == "none" and p not in desired:
                continue
            if cfg["payload_only"] and p not in payload_pairs:
                continue
            want = desired.get(p, chaff[p])
            if cfg["touch"] == "flips" and \
                    (1 if ratio[p] >= 0 else 0) == want:
                continue
            if mode == "strong":
                r = hmac_stream(key, b"diff-ratio" + struct.pack(">Q", p), 2)
                u = struct.unpack(">H", r)[0] / 65535.0
                mag = float(pool[min(len(pool) - 1, int(u * len(pool)))])
                mag = min(mag_cap, max(mag_floor, mag))
                if cfg["mag_mode"] == "preserve":
                    mag = max(mag_floor, abs(ratio[p]))
            else:
                mag = cfg["ratio_db"]
            target_mag[p] = mag
            rr = 10 ** ((mag / 2) / 20)
            ta, tb = (gm * rr, gm / rr) if want else (gm / rr, gm * rr)
        elif abs(ratio[p]) <= guard_db:
            if cfg["guard"] == "off":
                continue
            if cfg["guard"] == "sampled" and len(guard_pool):
                r = hmac_stream(key, b"diff-guard" + struct.pack(">Q", p), 2)
                u = struct.unpack(">H", r)[0] / 65535.0
                gmag = float(guard_pool[min(len(guard_pool) - 1,
                                            int(u * len(guard_pool)))])
                gmag = min(5.0, max(cand_db + 0.2, gmag))
            else:
                gmag = guard_db
            target_mag[p] = gmag
            rr = 10 ** ((gmag / 2) / 20)
            ta, tb = (gm * rr, gm / rr) if ratio[p] >= 0 \
                else (gm / rr, gm * rr)
        else:
            continue
        gains[a * n:(a + 1) * n] = ta / vals[a]
        gains[b * n:(b + 1) * n] = tb / vals[b]
    if mode == "strong":
        k = max(1, int(sr * 0.001))
        kernel = np.ones(k) / k
        for c in range(gains.shape[1]):
            gains[:, c] = np.convolve(
                np.pad(gains[:, c], k // 2, mode="edge"),
                kernel, mode="valid")[:len(y)]
    out = y * gains
    # Verify-and-repair: message signs, candidate set, guard exclusion.
    # (Guard-off stealth still repairs pairs smoothing drifted across the
    # candidate boundary — that is the measured implementation.)
    for _ in range(5):
        v2, _, _ = window_peaks(out, sr, cfg["win_ms"])
        cand2, _ = diff_candidates(v2, cand_db, cfg["min_peak_db"])
        bad = [p for k, p in enumerate(sel[:len(bits)])
               if (1 if v2[2 * p] >= v2[2 * p + 1] else 0) != bits[k]]
        drift = sorted(set(cand2) ^ cand_set)
        if not bad and not drift:
            return out
        for p in set(bad) | set(drift):
            a, b = 2 * p, 2 * p + 1
            if v2[a] <= 0 or v2[b] <= 0:
                continue
            gm = np.sqrt(v2[a] * v2[b])
            if p in cand_set:
                if cfg["chaff"] == "none" and p not in desired:
                    rr = 10 ** ((abs(ratio[p]) / 2) / 20)
                    ta, tb = (gm * rr, gm / rr) if ratio[p] >= 0 \
                        else (gm / rr, gm * rr)
                else:
                    want = desired.get(p, chaff[p])
                    default_mag = cfg["ratio_db"] if mode == "weak" else 1.0
                    rr = 10 ** ((max(0.05, target_mag.get(p, default_mag))
                                 / 2) / 20)
                    ta, tb = (gm * rr, gm / rr) if want \
                        else (gm / rr, gm * rr)
            else:
                rr = 10 ** ((target_mag.get(p, guard_db) / 2) / 20)
                ta, tb = (gm * rr, gm / rr) if ratio[p] >= 0 \
                    else (gm / rr, gm * rr)
            out[a * n:(a + 1) * n] *= ta / v2[a]
            out[b * n:(b + 1) * n] *= tb / v2[b]
    raise RuntimeError("verify-and-repair did not converge")


def diff_decode(x, sr, key, cfg):
    vals, _, _ = window_peaks(x, sr, cfg["win_ms"])
    cand, _ = diff_candidates(vals, cfg["cand_db"], cfg["min_peak_db"])
    if not cand:
        return None
    sel = [cand[i] for i in select_indices(key, len(cand),
                                           cfg["density_den"],
                                           b"diff-select")]
    return unframe([1 if vals[2 * p] >= vals[2 * p + 1] else 0
                    for p in sel])


# --------------------------------------------------------------------------
# Configuration: defaults, presets, explicit overrides
# --------------------------------------------------------------------------

BASE = dict(
    scheme="differential", mode="weak", win_ms=100.0, density_den=2,
    ratio_db=1.5, margin_db=0.5, chaff="markov", guard="on",
    statistic="peak", channels="max", thresh_db=None,
    gain_search_db=3.0, gain_step_db=0.01,
    cand_db=2.5, guard_db=3.5, candidate_band_db=3.0, max_nudge_db=None,
    mag_floor=0.3, mag_cap=1.8, min_peak_db=-40.0,
    touch="all", payload_only=False, mag_mode="sample",
)

STEALTH = dict(mode="stealth", ratio_db=1.0, cand_db=2.0, guard_db=3.0,
               chaff="none", guard="off", mag_floor=0.0, touch="flips",
               payload_only=True, mag_mode="preserve")

PRESETS = {
    "stormtrooper": dict(), "ctf": dict(),  # BASE is the ctf configuration
    "darthvader": dict(STEALTH), "empire": dict(STEALTH),
    "grandmoff": dict(mode="strong", ratio_db=1.0, cand_db=2.0, guard_db=3.0,
                   chaff="tuned", guard="on"),
    "robust": dict(mode="strong", ratio_db=1.0, cand_db=2.0, guard_db=3.0,
                   chaff="tuned", guard="on"),
    "moff": dict(scheme="threshold", mode="strong", density_den=4,
                   candidate_band_db=3.0, margin_db=0.5, max_nudge_db=6.0),
    "capacity": dict(scheme="threshold", mode="strong", density_den=4,
                     chaff="markov", max_nudge_db=6.0),
}

CONFIG_KEYS = list(BASE.keys())


def resolve_config(explicit):
    """explicit: dict of options the user actually passed (argparse
    SUPPRESS defaults). Preset first, explicit options override it."""
    cfg = dict(BASE)
    preset = explicit.get("preset")
    if preset:
        cfg.update(PRESETS[preset])
    # Stealth mode brings its measured parameter set unless overridden.
    if explicit.get("mode") == "stealth" and preset not in ("empire", "darthvader"):
        for k, v in STEALTH.items():
            if k not in explicit:
                cfg[k] = v
    for k in CONFIG_KEYS:
        if k in explicit:
            cfg[k] = explicit[k]
    # Ratio determines candidate/guard bounds in every measured sweep
    # (1.0->2.0/3.0, 1.5->2.5/3.5, 2.0->3.0/4.0) unless set explicitly.
    if "ratio_db" in explicit:
        if "cand_db" not in explicit:
            cfg["cand_db"] = cfg["ratio_db"] + 1.0
        if "guard_db" not in explicit:
            cfg["guard_db"] = cfg["ratio_db"] + 2.0
    # Threshold scheme measured density is 1/4 of candidates.
    if cfg["scheme"] == "threshold" and "density_den" not in explicit \
            and preset not in ("capacity", "moff"):
        cfg["density_den"] = 4
    return cfg


def validate(cfg, explicit):
    errs = []
    if cfg["scheme"] == "threshold" and cfg["mode"] == "stealth":
        errs.append("--mode stealth is differential-only "
                    "(use --preset darthvader)")
    if cfg["win_ms"] <= 0:
        errs.append("--win-ms must be positive")
    if cfg["density_den"] < 1:
        errs.append("density denominator must be >= 1")
    if cfg["ratio_db"] <= 0 or cfg["margin_db"] <= 0:
        errs.append("--ratio-db/--margin-db must be positive")
    if cfg["cand_db"] <= 0:
        errs.append("--cand-db must be positive")
    if cfg["mag_floor"] < 0 or cfg["mag_cap"] < cfg["mag_floor"]:
        errs.append("--mag-cap must be >= --mag-floor >= 0")
    if cfg["gain_search_db"] < 0 or cfg["gain_step_db"] <= 0:
        errs.append("--gain-search-db >= 0 and --gain-step-db > 0 required")
    if cfg["candidate_band_db"] is not None \
            and cfg["candidate_band_db"] <= 0:
        errs.append("--candidate-band-db must be positive or 'none'")
    # Options that belong to the other scheme: refuse silent mismatch.
    if cfg["scheme"] == "differential":
        for k in ("statistic", "channels"):
            if k in explicit and explicit[k] != BASE[k]:
                errs.append(f"--{k.replace('_', '-')} is threshold-only; "
                            "differential is peak/max")
        for k in ("margin_db", "thresh_db", "gain_search_db",
                  "candidate_band_db", "max_nudge_db"):
            if k in explicit:
                errs.append(f"--{k.replace('_', '-')} is threshold-only")
    else:
        for k in ("ratio_db", "cand_db", "guard_db", "guard",
                  "mag_floor", "mag_cap", "min_peak_db", "mag_mode"):
            if k in explicit:
                errs.append(f"--{k.replace('_', '-')} is differential-only")
    return errs


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def parse_density(s):
    """--density accepts a fraction ('1/4') or a float ('0.25')."""
    try:
        if "/" in s:
            num, den = s.split("/", 1)
            frac = float(num) / float(den)
        else:
            frac = float(s)
    except (ValueError, ZeroDivisionError):
        raise argparse.ArgumentTypeError(
            f"density must be a fraction like 1/4 or float like 0.25: {s}")
    if not (0 < frac <= 1):
        raise argparse.ArgumentTypeError("density must be in (0, 1]")
    return max(1, round(1.0 / frac))


def parse_band(s):
    if s.lower() == "none":
        return None
    try:
        return float(s)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "candidate band must be a dB value or 'none'")


def add_options(p):
    s = argparse.SUPPRESS  # only options actually passed appear in vars()
    p.add_argument("--preset", choices=["stormtrooper", "moff", "grandmoff", "darthvader",
                                        "ctf", "empire", "robust", "capacity"], default=s,
                   help="ctf: diff weak ratio1.5 (MP3 320k, detectable); "
                        "empire: diff stealth guard-none (AUC~0.54, "
                        "fragile); robust: diff strong tuned guard-on "
                        "(gain-ride proof); capacity: threshold strong "
                        "density1/4 gain-search. Explicit options "
                        "override preset values.")
    p.add_argument("--scheme", choices=["threshold", "differential"],
                   default=s)
    p.add_argument("--mode", choices=["weak", "strong", "stealth"],
                   default=s)
    p.add_argument("--win-ms", type=float, default=s,
                   help="window size ms (default 100; swept 25-500)")
    p.add_argument("--density", type=parse_density, dest="density_den",
                   default=s, help="selection density as fraction, "
                                   "e.g. 1/2 differential, 1/4 threshold")
    p.add_argument("--density-den", type=int, default=s,
                   help="selection density denominator (alternative)")
    p.add_argument("--ratio-db", type=float, default=s,
                   help="differential weak ratio magnitude dB "
                        "(cand=ratio+1, guard=ratio+2 unless overridden)")
    p.add_argument("--margin-db", type=float, default=s,
                   help="threshold weak margin dB (default 0.5)")
    p.add_argument("--chaff", choices=["markov", "tuned", "carrier",
                                        "none"], default=s)
    p.add_argument("--guard", choices=["on", "off", "sampled"], default=s,
                   help="differential guard band: on=exact, "
                        "sampled=distribution-matched, off=stealth")
    p.add_argument("--statistic", choices=["peak", "rms"], default=s,
                   help="threshold statistic (default peak)")
    p.add_argument("--channels", choices=["max", "per", "mid"], default=s,
                   help="threshold channel mode (default max)")
    p.add_argument("--thresh-db", type=float, default=s,
                   help="threshold dBFS; default median-derived and "
                        "printed at embed — record it for extract")
    p.add_argument("--gain-search-db", type=float, default=s,
                   help="threshold decoder static-gain search range "
                        "(default 3; 0 disables)")
    p.add_argument("--gain-step-db", type=float, default=s)
    p.add_argument("--cand-db", type=float, default=s,
                   help="differential candidate pair ratio bound dB")
    p.add_argument("--guard-db", type=float, default=s,
                   help="differential guard ratio magnitude dB")
    p.add_argument("--candidate-band-db", type=parse_band, default=s,
                   help="threshold candidate band +/-dB (default 3, "
                        "or 'none')")
    p.add_argument("--max-nudge-db", type=float, default=s,
                   help="threshold nudge cap (default weak 3.5, "
                        "strong 6)")
    p.add_argument("--mag-floor", type=float, default=s,
                   help="strong ratio magnitude floor dB (default 0.3; "
                        "0 = untruncated)")
    p.add_argument("--mag-cap", type=float, default=s,
                   help="strong ratio magnitude cap dB (default 1.8)")
    p.add_argument("--min-peak-db", type=float, default=s,
                   help="differential pair peak floor dBFS "
                        "(default -40)")
    p.add_argument("--touch", choices=["all", "flips"], default=s,
                   help="flips = only modify pairs/windows whose "
                        "natural sign differs from desired bit")
    p.add_argument("--payload-only", action="store_true", default=s,
                   help="force only payload pairs/windows, not chaff")
    p.add_argument("--no-payload-only", action="store_false",
                   dest="payload_only", default=s)
    p.add_argument("--mag-mode", choices=["sample", "preserve"],
                   default=s,
                   help="strong magnitude: sample distribution or "
                        "preserve natural |ratio| (stealth)")


def build_parser():
    ap = argparse.ArgumentParser(
        prog="deathstar.py",
        description="Dynamics steganography: hide a message in music "
                    "dynamics (winnow-and-chaff, key out of band). "
                    "Encode after final mastering/dither. WAV in/out.",
        epilog="Presets: ctf (diff weak 1.5, MP3-320k-proof, "
               "detectable) | empire (diff stealth guard-none, "
               "AUC~0.54, fragile) | robust (diff strong tuned, "
               "gain-ride-proof) | capacity (threshold strong, "
               "gain-search). Default = ctf. Extract with the same "
               "preset/options used to embed. Examples:\n"
               "  deathstar.py embed in.wav --preset ctf --key K "
               "--message 'flag{...}' --out out.wav\n"
               "  deathstar.py extract out.wav --preset ctf --key K\n"
               "  deathstar.py embed in.wav --preset capacity "
               "--key K --message-file msg.bin --out out.wav  "
               "# note printed thresh_db\n"
               "  deathstar.py extract out.wav --preset capacity "
               "--key K --thresh-db -1.02")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pe = sub.add_parser("embed", help="embed a message into a WAV carrier")
    pe.add_argument("inp")
    pe.add_argument("--out", required=True)
    pe.add_argument("--key")
    pe.add_argument("--key-file")
    pe.add_argument("--message")
    pe.add_argument("--message-file")
    pe.add_argument("--out-format", choices=["preserve", "float32",
                                              "float64"],
                    default="preserve",
                    help="preserve input dtype (integer clips at "
                         "0 dBFS); float32 recommended for masters")
    add_options(pe)
    px = sub.add_parser("extract", help="extract a message from a WAV")
    px.add_argument("inp")
    px.add_argument("--out", help="write payload bytes to this file "
                                   "instead of stdout")
    px.add_argument("--key")
    px.add_argument("--key-file")
    add_options(px)
    return ap


def read_key(a):
    if a.key and a.key_file:
        raise SystemExit("use only one of --key / --key-file")
    if a.key_file:
        with open(a.key_file, "rb") as f:
            return f.read().rstrip(b"\r\n")
    if a.key:
        return a.key.encode()
    raise SystemExit("--key or --key-file is required")


def median_thresh(x, sr, cfg):
    y = x[:, None] if x.ndim == 1 else x
    vals, *_ = slot_stats(y, sr, cfg["win_ms"], cfg["statistic"],
                          cfg["channels"])
    pos = vals[vals > 0]
    if len(pos) == 0:
        raise SystemExit("carrier has no positive window statistics")
    return float(20 * np.log10(np.median(pos)))


def config_summary(cfg, preset):
    parts = [f"preset={preset or 'none(default=ctf)'}",
             f"scheme={cfg['scheme']}", f"mode={cfg['mode']}",
             f"win_ms={cfg['win_ms']:g}",
             f"density=1/{cfg['density_den']}"]
    if cfg["scheme"] == "differential":
        parts += [f"ratio_db={cfg['ratio_db']:g}",
                  f"cand_db={cfg['cand_db']:g}",
                  f"guard={cfg['guard']}({cfg['guard_db']:g}dB)",
                  f"chaff={cfg['chaff']}",
                  f"mag_floor={cfg['mag_floor']:g}",
                  f"mag_cap={cfg['mag_cap']:g}",
                  f"touch={cfg['touch']}",
                  f"payload_only={cfg['payload_only']}",
                  f"mag_mode={cfg['mag_mode']}"]
    else:
        parts += [f"statistic={cfg['statistic']}",
                  f"channels={cfg['channels']}",
                  f"margin_db={cfg['margin_db']:g}",
                  f"chaff={cfg['chaff']}",
                  f"candidate_band_db={cfg['candidate_band_db']}",
                  f"gain_search_db={cfg['gain_search_db']:g}"]
    return " ".join(parts)


def main(argv=None):
    ap = build_parser()
    a = ap.parse_args(argv)
    explicit = {k: v for k, v in vars(a).items() if k in CONFIG_KEYS
                or k == "preset"}
    cfg = resolve_config(explicit)
    errs = validate(cfg, explicit)
    if errs:
        for e in errs:
            print(f"error: {e}", file=sys.stderr)
        return 2
    key = read_key(a)
    sr, data = wavfile.read(a.inp)
    x, dtype, scale = to_float(data)
    mono = x.ndim == 1
    if mono:
        x = x[:, None]

    if a.cmd == "embed":
        if bool(a.message) == bool(a.message_file):
            print("error: exactly one of --message / --message-file",
                  file=sys.stderr)
            return 2
        if a.message_file:
            with open(a.message_file, "rb") as f:
                payload = f.read()
        else:
            payload = a.message.encode()
        thresh_db = cfg["thresh_db"]
        thresh_src = "supplied"
        if cfg["scheme"] == "threshold" and thresh_db is None:
            thresh_db = median_thresh(x, sr, cfg)
            thresh_src = "median-derived"
        if cfg["scheme"] == "threshold":
            cap = threshold_capacity(x, sr, cfg, thresh_db)
        else:
            cap = diff_capacity(x, sr, cfg)
        print(config_summary(cfg, explicit.get("preset")))
        print(f"capacity_bits={cap} framed_bits={len(frame_bits(payload))} "
              f"payload_bytes={len(payload)}")
        if cfg["scheme"] == "threshold":
            print(f"thresh_db={thresh_db:.4f} ({thresh_src}) "
                  f"# record for extract")
        try:
            if cfg["scheme"] == "threshold":
                y = threshold_encode(x, sr, payload, key, cfg, thresh_db)
            else:
                y = diff_encode(x, sr, payload, key, cfg)
        except (ValueError, RuntimeError) as e:
            print(f"error: embed failed: {e}", file=sys.stderr)
            return 1
        null_db = 20 * np.log10(np.sqrt(np.mean((y - x) ** 2)) + 1e-12)
        peak_db = 20 * np.log10(np.max(np.abs(y)) + 1e-12)
        out_arr = y[:, 0] if mono else y
        if a.out_format == "float32":
            out = out_arr.astype(np.float32)
        elif a.out_format == "float64":
            out = out_arr.astype(np.float64)
        elif scale > 1:  # integer input: preserve dtype, clip
            clipped = int(np.sum(np.abs(y) > 1.0))
            if clipped:
                print(f"warning: {clipped} samples over 0 dBFS will "
                      "clip in integer output; consider "
                      "--out-format float32", file=sys.stderr)
            if dtype == np.uint8:
                out = np.clip(out_arr * 128.0 + 128.0, 0, 255) \
                    .astype(np.uint8)
            else:
                out = np.clip(out_arr * scale, -scale, scale - 1) \
                    .astype(dtype)
        else:
            out = out_arr.astype(dtype)
        wavfile.write(a.out, sr, out)
        print(f"embedded {len(payload)} bytes -> {a.out} "
              f"null_dbfs={null_db:.1f} peak_dbfs={peak_db:.2f}")
        return 0

    # extract
    print(config_summary(cfg, explicit.get("preset")), file=sys.stderr)
    if cfg["scheme"] == "threshold":
        thresh_db = cfg["thresh_db"]
        if thresh_db is None:
            thresh_db = median_thresh(x, sr, cfg)
            print(f"thresh_db={thresh_db:.4f} (median-derived from "
                  "received file; embed-printed value is exact)",
                  file=sys.stderr)
        else:
            print(f"thresh_db={thresh_db:.4f} (supplied)",
                  file=sys.stderr)
        payload = threshold_decode(x, sr, key, cfg, thresh_db)
    else:
        payload = diff_decode(x, sr, key, cfg)
    if payload is None:
        print("DECODE FAILED (wrong key/options or corrupted)",
              file=sys.stderr)
        return 1
    if a.out:
        with open(a.out, "wb") as f:
            f.write(payload)
        print(f"extracted {len(payload)} bytes -> {a.out}",
              file=sys.stderr)
    else:
        sys.stdout.buffer.write(payload)
        if sys.stdout.isatty() and not payload.endswith(b"\n"):
            sys.stdout.buffer.write(b"\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
