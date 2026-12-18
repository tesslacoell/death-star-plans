#!/usr/bin/env python3
"""deathstar.py — unified steganography tool, two co-equal channels.

Could We Transmit the Plans to the Death Star Over Bandcamp?
Tess LaCoell design, 2026-12-14. Channel 1: music dynamics
(threshold + differential schemes). Channel 2: Rancor stereo width
(mid/side width-ratio differential, single- and multiband).
Single-file consolidation; original modules (dynstego.py,
dynstego_differential.py, rancor.py, fftband_probe.py) are kept
unchanged in the repository for report-level reproducibility; this
file exposes every measured option through one CLI.

Encode AFTER final mastering/dither, as the last step. WAV in/out
(scipy); use ffmpeg to convert FLAC/MP3/etc. to WAV before extract.

Presets (explicit options override preset values individually):
  ctf      differential weak, ratio 1.5 dB, 100 ms — survives MP3 320k
           (8/8 + 6/6 other-artist carriers); detectable by design.
  empire   differential stealth (strong, chaff none, guard off,
           touch-flips-only, payload-only, preserve magnitudes) —
           AUC ~0.54 vs magnitude adversary, 0.63-0.69 segment /
           0.79-0.82 whole-track vs sign-aware adversary; fragile.
  sith     darthvader + sign-preservation fixes 3+2+1 (compensating
           chaff, codeword balance, (3,2) matrix embedding) —
           sign-aware segment AUC 0.50-0.55 stereo / 0.64-0.67
           per-channel, whole-track 0.47-0.52 / 0.53-0.60;
           capacity 2/3 of darthvader. Stealthiest measured.
  robust   differential strong, chaff tuned, guard on — survives static
           and time-varying gain; detectable (AUC 1.000).
  capacity threshold strong, density 1/4, candidate band +/-3 dB,
           gain-search decoder — most bits, stealthiest threshold mode
           (AUC 0.754), audible to a trained ear.
  jabba    width weak, uniform chaff — detectable, fragile to MP3.
  bobafett width strong, tuned chaff + guard — survives MP3 320k
           joint stereo; multiband --bands 8/12/16 --order 12.
  lukeskywalker width stealth, payload-only touch-flips —
           classifier AUC ~0.57 single-band, 0.514 pooled at 12 bands
           order12 (2026-12-15), codec-fragile, mono kills it.

Width multiband geometry can be key-derived (--geometry key):
HMAC(key, "geometry-v1") seeds bands {8,10,12}, floor 200-400 Hz
log-uniform (below floor untouched; never below 200 Hz above 4 bands),
log-spaced edges jittered +/-15% with min edge ratio 1.25, crossover
order {8,12}, window {80,100,125} ms. Same key re-derives the same
geometry at extract; geometry is part of the secret. Explicit
--bands/--floor-hz/--order/--win-ms override individual derived values.

Default (no preset) is the ctf configuration: differential weak,
ratio 1.5 dB, 100 ms windows.

Extract must use the same scheme / window / density / ratio (hence
candidate band) / threshold as embed. Mode, chaff and guard are
embed-side choices, but passing the same --preset to extract is the
easy way to match everything.

Test suite: `deathstar.py selftest FILE.wav [...] [--quick] [--jobs 8]`
runs every preset/channel config on each carrier with transforms
(MP3 320k, mono, wrong key, gain, rides) and prints a summary matrix;
published negative results are marked (exp FAIL). FFT amplitude-band
channel is in fftband_probe.py, not covered by selftest.
"""
import argparse
import hashlib
import hmac
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt

MAGIC = b"DS1"
FFT_MAGIC = b"FB1"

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


def derive_geometry(key: bytes) -> dict:
    """Key-derived width multiband geometry (geometry-v1).

    HMAC-SHA256(key, b"geometry-v1") seeds a deterministic PRNG stream.
    bands in {8,10,12}; floor log-uniform 200-400 Hz (below-floor
    component untouched, so nothing below 200 Hz is ever modulated
    above 4 bands); interior log edges jittered +/-15% (multiplicative)
    subject to min successive-edge ratio 1.25 (floor and 16 kHz top
    included); crossover order in {8,12}; window in {80,100,125} ms.
    Pure function of the key: embed and extract derive identically.
    """
    seed = hmac.new(key, b"geometry-v1", hashlib.sha256).digest()
    stream = hmac_stream(seed, b"geometry-v1-prng", 8 * 40)
    u = [struct.unpack(">Q", stream[i * 8:i * 8 + 8])[0] / 2**64
         for i in range(40)]
    bands = (8, 10, 12)[min(2, int(u[0] * 3))]
    floor = float(np.exp(np.log(200.0) + u[1] * np.log(400.0 / 200.0)))
    order = (8, 12)[min(1, int(u[2] * 2))]
    win_ms = (80.0, 100.0, 125.0)[min(2, int(u[3] * 3))]
    base = np.geomspace(floor, 16000.0, bands + 1)
    edges = base.copy()
    for i in range(1, bands):
        jitter = np.exp(np.log(0.85) + u[3 + i] * np.log(1.15 / 0.85))
        edges[i] = base[i] * jitter
    # Project onto min-ratio constraints in log domain (deterministic
    # forward/backward passes; feasible since 1.25**12 < 16000/400).
    log_e = np.log(edges)
    step = np.log(1.25)
    for _ in range(200):
        for i in range(1, bands + 1):
            log_e[i] = max(log_e[i], log_e[i - 1] + step)
        log_e[bands] = np.log(16000.0)
        for i in range(bands - 1, -1, -1):
            log_e[i] = min(log_e[i], log_e[i + 1] - step)
        log_e[0] = np.log(floor)
        if np.all(np.diff(log_e) >= step - 1e-12):
            break
    edges = np.exp(log_e)
    edges[0], edges[-1] = floor, 16000.0
    return dict(bands=bands, floor_hz=floor, order=order,
                win_ms=win_ms, edges=[float(e) for e in edges])


def apply_key_geometry(cfg, key, explicit=()):
    """Fill cfg geometry fields from derive_geometry(key); fields named
    in explicit keep their explicitly-passed values. Idempotent."""
    if cfg.get("_geometry_applied"):
        return cfg
    geo = derive_geometry(key)
    for k in ("bands", "floor_hz", "order", "win_ms"):
        if k not in explicit:
            cfg[k] = geo[k]
    if "edges" not in explicit:
        # Jittered edges only match the derived band count/floor; if the
        # user overrode either, fall back to plain log-spaced edges.
        if cfg["bands"] == geo["bands"] and cfg["floor_hz"] == geo["floor_hz"]:
            cfg["edges"] = geo["edges"]
        else:
            cfg["edges"] = None
    cfg["_geometry_applied"] = True
    return cfg


def _ensure_geometry(cfg, key):
    if cfg.get("geometry") == "key" and not cfg.get("_geometry_applied"):
        apply_key_geometry(cfg, key)
    return cfg


def select_indices(key, total, density_den, domain):
    """Deterministic keyed selection: HMAC shuffle, take total//den."""
    if total <= 0:
        return []
    stream = hmac_stream(key, domain, total * 4)
    rnd = [struct.unpack(">I", stream[i * 4:i * 4 + 4])[0]
           for i in range(total)]
    order = sorted(range(total), key=lambda i: rnd[i])
    return sorted(order[: total // density_den])


# --------------------------------------------------------------------------
# Anti-aggregation jitter options (2026-12-17, adversary synthesis).
# Album/full-track aggregators exploit direction-consistent per-track
# score shift from exact sign-statistic restoration (chaff overshoot).
# Two independent on/off options, both default OFF (presets unchanged):
#   chaff_jitter: sign-chaff objective targets are offset per 30 s
#     block by keyed/carrier-seeded amounts within clean sampling
#     noise (std 0.4*sqrt(block pairs) in sign-sum units), so the
#     correction has no consistent direction across blocks/tracks.
#     Embed-only; decoder untouched. Requires sign_chaff.
#   param_jitter: per-track density fraction drawn from
#     {0.40..0.50 step 0.02} and codeword-balance q offset by
#     {-2..+2} grid steps from the objective optimum, seeded by
#     key+carrier fingerprint (varies per track even under a fixed
#     key). Decoder tries the density grid x q grid, CRC oracle,
#     like codeword_balance. Capacity cost: mean density 0.45 vs
#     0.50 (-10%, worst -20%); q offset trades sign-bias match.
# --------------------------------------------------------------------------

JITTER_DENSITY_GRID = [0.40, 0.42, 0.44, 0.46, 0.48, 0.50]
JITTER_Q_STEPS = [-2, -1, 0, 1, 2]


def _carrier_fingerprint(vals):
    """Coarse pre-embed carrier fingerprint (0.5 dB peak bins)."""
    import hashlib
    q = np.round(20 * np.log10(np.maximum(vals, 1e-9)) * 2).astype(int)
    return hashlib.sha256(q.tobytes()).digest()


def _jitter_seed(key, vals):
    return hmac_stream(key, b"jitter-v1" + _carrier_fingerprint(vals), 64)


def _jitter_gauss(stream, offset):
    """Approx standard normal from 4 uniform bytes (Irwin-Hall)."""
    u = [stream[offset + i] / 255.0 for i in range(4)]
    return (sum(u) - 2.0) * 1.732  # var 4/12 -> scale to unit


def jitter_density_frac(key, vals):
    stream = _jitter_seed(key, vals)
    return JITTER_DENSITY_GRID[stream[0] % len(JITTER_DENSITY_GRID)]


def jitter_q_steps(key, vals):
    stream = _jitter_seed(key, vals)
    return JITTER_Q_STEPS[stream[1] % len(JITTER_Q_STEPS)]


def select_indices_frac(key, total, frac, domain):
    if total <= 0:
        return []
    stream = hmac_stream(key, domain, total * 4)
    rnd = [struct.unpack(">I", stream[i * 4:i * 4 + 4])[0]
           for i in range(total)]
    order = sorted(range(total), key=lambda i: rnd[i])
    return sorted(order[: int(total * frac)])


def balance_mask(key, q, count):
    """Keyed mask of density q (0.0 plain, 1.0 inversion) for codeword
    balance. XOR with payload bits to match carrier sign bias."""
    if q <= 0.0:
        return [0] * count
    if q >= 1.0:
        return [1] * count
    stream = hmac_stream(key, b"balance-mask", count * 2)
    u = np.array([struct.unpack(">H", stream[i * 2:i * 2 + 2])[0]
                  for i in range(count)]) / 65535.0
    return (u < q).astype(int).tolist()


def frame(payload: bytes) -> bytes:
    return (MAGIC + struct.pack(">H", len(payload)) + payload
            + struct.pack(">I", zlib.crc32(payload)))


def frame_bits(payload: bytes, magic: bytes = MAGIC):
    """Frame payload with magic header and return bit list."""
    data = (magic + struct.pack(">H", len(payload)) + payload
            + struct.pack(">I", zlib.crc32(payload)))
    bits = []
    for byte in data:
        for j in range(7, -1, -1):
            bits.append((byte >> j) & 1)
    return bits


def frame_bits_fft(payload: bytes):
    """Frame payload with FFT magic (FB1)."""
    return frame_bits(payload, FFT_MAGIC)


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


def diff_capacity(x, sr, cfg, key=None):
    vals, _, _ = window_peaks(x, sr, cfg["win_ms"])
    cand, _ = diff_candidates(vals, cfg["cand_db"], cfg["min_peak_db"])
    if cfg.get("param_jitter"):
        frac = (jitter_density_frac(key, vals) if key is not None
                else min(JITTER_DENSITY_GRID))
        cap = int(len(cand) * frac)
    else:
        cap = len(cand) // cfg["density_den"]
    if cfg.get("matrix_embedding"):
        cap = (cap // 3) * 2  # (3,2) syndrome embedding
    return cap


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
    if cfg.get("sign_chaff") or cfg.get("codeword_balance") \
            or cfg.get("matrix_embedding") \
            or cfg.get("chaff_jitter") or cfg.get("param_jitter"):
        return signfix_encode(x, sr, payload, key, cfg)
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
    if cfg.get("codeword_balance") or cfg.get("matrix_embedding") \
            or cfg.get("param_jitter"):
        return signfix_decode(x, sr, key, cfg)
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
# Sign-preservation fixes (2026-12-15, sign-fixes-2026-12-15.md).
# Darthvader preserves |ratio| magnitudes but not pair-sign statistics:
# clean music has positive pair-sign bias, framed payload signs drag
# sign_mean down, per-channel embedding decorrelates L/R sign
# agreement.  Three fixes, Tess's order 3, 2, 1:
#   sign_chaff (3): compensating flips of non-payload candidate pairs,
#     greedy per 30 s block, restoring per-channel sign_mean, L/R
#     agreement, candidate sign_mean and transition counts.
#     Magnitude preserved, candidate set invariant, decoder untouched.
#   codeword_balance (2): XOR framed bits with a keyed mask of density
#     q chosen from a 17-point grid (q=0 plain, q=1 inversion) so the
#     embedded ones fraction matches the carrier's natural positive
#     fraction.  Decoder tries all q, CRC is the oracle: no capacity
#     or self-correction loss.
#   matrix_embedding (1): (3,2) Hamming syndrome embedding -- the
#     decoder-reproducible form of sign-matched selection; at most
#     one flip per 3 slots, capacity 2/3 of selected slots.
# Preset `sith` combines the measured best set (see report).
# --------------------------------------------------------------------------

SIGNFIX_Q_GRID = [i / 16 for i in range(17)]


def _signfix_mask(key, q, count):
    stream = hmac_stream(key, b"signfix-mask", count * 2)
    u = np.array([struct.unpack(">H", stream[i * 2:i * 2 + 2])[0]
                  for i in range(count)]) / 65535.0
    return (u < q).astype(int)


def _signfix_matrix_plan(bits, slots, lane_sign):
    col = {(1, 0): 0, (0, 1): 1, (1, 1): 2}
    target = {}
    for b in range(len(bits) // 2):
        blk = slots[3 * b:3 * b + 3]
        s = [1 if lane_sign[p] > 0 else 0 for p in blk]
        d = (s[0] ^ s[2] ^ bits[2 * b], s[1] ^ s[2] ^ bits[2 * b + 1])
        for j, p in enumerate(blk):
            target[p] = s[j]
        if d != (0, 0):
            target[blk[col[d]]] ^= 1
    return target


def signfix_encode(x, sr, payload, key, cfg):
    y = x.copy()
    if y.ndim == 1:
        y = y[:, None]
    vals, n, total = window_peaks(y, sr, cfg["win_ms"])
    pairs = total // 2
    cand, ratio = diff_candidates(vals, cfg["cand_db"],
                                  cfg["min_peak_db"])
    cand_set = set(cand)
    if cfg.get("param_jitter"):
        frac = jitter_density_frac(key, vals)
        sel = [cand[i] for i in select_indices_frac(
            key, len(cand), frac, b"diff-select")]
    else:
        sel = [cand[i] for i in select_indices(key, len(cand),
                                               cfg["density_den"],
                                               b"diff-select")]
    bits = frame_bits(payload)
    matrix = bool(cfg.get("matrix_embedding"))
    cap = (len(sel) // 3) * 2 if matrix else len(sel)
    if len(bits) > cap:
        raise ValueError(f"payload needs {len(bits)} bits, "
                         f"capacity {cap}")
    lane_sign = np.where(ratio >= 0, 1, -1)
    # per-channel ratios (mono duplicated: agreement term is inert)
    ch_ratio = []
    for c in range(2):
        cc = min(c, y.shape[1] - 1)
        v, _, _ = window_peaks(y[:, cc:cc + 1], sr, cfg["win_ms"])
        ch_ratio.append(pair_ratios(v)[:pairs])
    ch_ratio = np.array(ch_ratio)
    orig_signs = np.where(ch_ratio >= 0, 1, -1)
    cand_mask = np.zeros(pairs, bool)
    cand_mask[cand] = True

    def predicted(target):
        cr = ch_ratio.copy()
        for p, bit in target.items():
            if lane_sign[p] != (1 if bit else -1):
                cr[:, p] += -2.0 * ratio[p]
        return np.where(cr >= 0, 1, -1), cr

    # chaff-jitter whole-track target offsets (0 when off)
    if cfg.get("chaff_jitter"):
        _js = _jitter_seed(key, vals)
        _sc = 0.4 * np.sqrt(max(pairs, 1))
        _sc_c = 0.4 * np.sqrt(max(len(cand), 1))
        jit_d = np.array([_jitter_gauss(_js, 4 + 4 * c) * _sc
                          for c in (0, 1)])
        jit_agree = _jitter_gauss(_js, 12) * _sc
        jit_trans = np.array([_jitter_gauss(_js, 16 + 4 * c) * _sc
                              for c in (0, 1)])
        jit_cd = np.array([_jitter_gauss(_js, 24 + 4 * c) * _sc_c
                           for c in (0, 1)])
    else:
        jit_d = jit_trans = jit_cd = np.zeros(2)
        jit_agree = 0.0

    def objective(signs):
        d = signs.sum(axis=1) - orig_signs.sum(axis=1) - jit_d
        agree = (np.sum(signs[0] == signs[1])
                 - np.sum(orig_signs[0] == orig_signs[1]) - jit_agree)
        trans = (np.sum(signs[:, 1:] != signs[:, :-1], axis=1)
                 - np.sum(orig_signs[:, 1:] != orig_signs[:, :-1],
                          axis=1) - jit_trans)
        cd = np.array([signs[c][cand_mask].sum()
                       - orig_signs[c][cand_mask].sum()
                       for c in (0, 1)]) - jit_cd
        return float(np.sum(d ** 2) + agree ** 2
                     + 0.5 * np.sum(trans ** 2) + 0.5 * np.sum(cd ** 2))

    def plan(q):
        mb = _signfix_mask(key, q, len(sel))
        masked = [b ^ int(mb[k]) for k, b in enumerate(bits)]
        if matrix:
            return _signfix_matrix_plan(masked, sel, lane_sign)
        return {sel[k]: masked[k] for k in range(len(bits))}

    if cfg.get("codeword_balance"):
        plans = [plan(q) for q in SIGNFIX_Q_GRID]
        objs = [objective(predicted(t)[0]) for t in plans]
        best = int(np.argmin(objs))
        if cfg.get("param_jitter"):
            best = min(len(plans) - 1,
                       max(0, best + jitter_q_steps(key, vals)))
        target = plans[best]
    else:
        target = plan(0.0)
    if cfg.get("sign_chaff"):
        reserved = set(sel[:3 * (len(bits) // 2)]) if matrix \
            else set(sel[:len(bits)])
        signs, cr = predicted(target)
        seg_pairs = max(1, int(round(30000 / cfg["win_ms"] / 2)))
        for start in range(0, pairs, seg_pairs):
            end = min(pairs, start + seg_pairs)
            idx = np.arange(start, end)

            if cfg.get("chaff_jitter"):
                _bs = hmac_stream(
                    key, b"jitter-block-v1"
                    + _carrier_fingerprint(vals)
                    + struct.pack(">Q", start), 64)
                _bsc = 0.4 * np.sqrt(max(end - start, 1))
                _ncand_blk = max(int(cand_mask[idx].sum()), 1)
                _bsc_c = 0.4 * np.sqrt(_ncand_blk)
                bj_d = np.array([_jitter_gauss(_bs, 4 * c) * _bsc
                                 for c in (0, 1)])
                bj_agree = _jitter_gauss(_bs, 8) * _bsc
                bj_trans = np.array(
                    [_jitter_gauss(_bs, 12 + 4 * c) * _bsc
                     for c in (0, 1)])
                bj_cd = np.array(
                    [_jitter_gauss(_bs, 20 + 4 * c) * _bsc_c
                     for c in (0, 1)])
            else:
                bj_d = bj_trans = bj_cd = np.zeros(2)
                bj_agree = 0.0

            def block_obj(sg, start=start, end=end, idx=idx,
                          bj_d=bj_d, bj_agree=bj_agree,
                          bj_trans=bj_trans, bj_cd=bj_cd):
                d = (sg[:, idx].sum(axis=1)
                     - orig_signs[:, idx].sum(axis=1) - bj_d)
                agree = (np.sum(sg[0, idx] == sg[1, idx])
                         - np.sum(orig_signs[0, idx]
                                  == orig_signs[1, idx]) - bj_agree)
                trans = (np.sum(sg[:, start + 1:end]
                                != sg[:, start:end - 1], axis=1)
                         - np.sum(orig_signs[:, start + 1:end]
                                  != orig_signs[:, start:end - 1],
                                  axis=1) - bj_trans)
                cd = np.array([
                    sg[c, idx][cand_mask[idx]].sum()
                    - orig_signs[c, idx][cand_mask[idx]].sum()
                    for c in (0, 1)]) - bj_cd
                return float(np.sum(d ** 2) + agree ** 2
                             + 0.5 * np.sum(trans ** 2)
                             + 0.5 * np.sum(cd ** 2))

            cur = block_obj(signs)
            used = set()
            for _ in range(4 * seg_pairs):
                best = None
                for p in cand:
                    if not (start <= p < end) or p in reserved \
                            or p in used:
                        continue
                    new_signs = signs.copy()
                    nr = cr[:, p] - 2.0 * ratio[p]
                    new_signs[:, p] = np.where(nr >= 0, 1, -1)
                    if np.array_equal(new_signs[:, p], signs[:, p]):
                        continue
                    gain = cur - block_obj(new_signs) \
                        - (0.6 + 0.3 * abs(ratio[p]))
                    if best is None or gain > best[0]:
                        best = (gain, p, new_signs)
                if best is None or best[0] <= 0.25:
                    break
                _, p, signs = best
                cur = block_obj(signs)
                used.add(p)
                cr[:, p] -= 2.0 * ratio[p]
                target[p] = 0 if lane_sign[p] > 0 else 1
    # apply target signs: preserve-magnitude touch-flips + smoothing
    gains = np.ones(len(y))
    for p, bit in target.items():
        want = 1 if bit else -1
        if lane_sign[p] == want:
            continue
        a, b = 2 * p, 2 * p + 1
        if vals[a] <= 0 or vals[b] <= 0:
            continue
        gm = np.sqrt(vals[a] * vals[b])
        mag = max(abs(ratio[p]), 0.005)
        rr = 10 ** ((mag / 2) / 20)
        ta, tb = (gm * rr, gm / rr) if want > 0 else (gm / rr, gm * rr)
        gains[a * n:(a + 1) * n] = ta / vals[a]
        gains[b * n:(b + 1) * n] = tb / vals[b]
    k = max(1, int(sr * 0.001))
    kernel = np.ones(k) / k
    gains = np.convolve(np.pad(gains, k // 2, mode="edge"),
                        kernel, mode="valid")[:len(y)]
    out = y * gains[:, None]
    for _ in range(8):
        v2, _, _ = window_peaks(out, sr, cfg["win_ms"])
        cand2, _ = diff_candidates(v2, cfg["cand_db"],
                                   cfg["min_peak_db"])
        bad = [p for p, bit in target.items()
               if (1 if v2[2 * p] >= v2[2 * p + 1] else 0) != bit]
        drift = sorted(set(cand2) ^ cand_set)
        if not bad and not drift:
            return out
        for p in set(bad) | set(drift):
            a, b = 2 * p, 2 * p + 1
            if v2[a] <= 0 or v2[b] <= 0:
                continue
            gm = np.sqrt(v2[a] * v2[b])
            if p in target:
                want = 1 if target[p] else -1
                mag = max(abs(ratio[p]), 0.02)
            else:
                want = 1 if ratio[p] >= 0 else -1
                mag = max(abs(ratio[p]),
                          cfg["cand_db"] + 0.5 if p not in cand_set
                          else 0.1)
            rr = 10 ** ((mag / 2) / 20)
            ta, tb = (gm * rr, gm / rr) if want > 0 else (gm / rr, gm * rr)
            out[a * n:(a + 1) * n] *= (ta / v2[a])
            out[b * n:(b + 1) * n] *= (tb / v2[b])
    raise RuntimeError("verify-and-repair did not converge")


def signfix_decode(x, sr, key, cfg):
    vals, _, _ = window_peaks(x, sr, cfg["win_ms"])
    cand, ratio = diff_candidates(vals, cfg["cand_db"],
                                  cfg["min_peak_db"])
    if not cand:
        return None
    if cfg.get("param_jitter"):
        fracs = JITTER_DENSITY_GRID
    else:
        fracs = [None]
    qs = SIGNFIX_Q_GRID if cfg.get("codeword_balance") else [0.0]
    for frac in fracs:
        if frac is None:
            sel = [cand[i] for i in select_indices(
                key, len(cand), cfg["density_den"], b"diff-select")]
        else:
            sel = [cand[i] for i in select_indices_frac(
                key, len(cand), frac, b"diff-select")]
        signs = [1 if ratio[p] >= 0 else 0 for p in sel]
        if cfg.get("matrix_embedding"):
            bits = []
            for b in range(len(sel) // 3):
                s = signs[3 * b:3 * b + 3]
                bits += [s[0] ^ s[2], s[1] ^ s[2]]
        else:
            bits = signs
        for q in qs:
            mb = _signfix_mask(key, q, len(sel))
            payload = unframe([b ^ int(mb[k])
                               for k, b in enumerate(bits)])
            if payload is not None:
                return payload
    return None

# --------------------------------------------------------------------------
# Width scheme (Rancor): stereo mid/side width-ratio differential.
# Bit = which adjacent 100 ms window is wider, W = 10log10(E_side/E_mid).
# Single-band (bands=1) is the original rancor.py channel, framing magic
# RC1 and key domains preserved so existing rancor files decode.
# Multiband: complementary zero-phase crossover split of mid and side,
# bands log-spaced floor_hz..16 kHz, below-floor component untouched,
# per-band width bit, payload slots concatenated band-major.
# Presets: jabba (weak, uniform chaff), bobafett (strong, tuned chaff +
# guard band, MP3-320k joint-stereo survivor), lukeskywalker (stealth,
# payload-only touch-flips, preserve magnitudes, AUC ~0.57).
# Mono fold-down destroys this channel by construction.
# --------------------------------------------------------------------------

RANCOR_MAGIC = b"RC1"


def _frame_bits_magic(payload, magic):
    data = (magic + struct.pack(">H", len(payload)) + payload
            + struct.pack(">I", zlib.crc32(payload)))
    return [(b >> j) & 1 for b in data for j in range(7, -1, -1)]


def _unframe_magic(bits, magic):
    by = bytearray()
    for i in range(0, len(bits) - 7, 8):
        v = 0
        for j in range(8):
            v = (v << 1) | bits[i + j]
        by.append(v)
    if bytes(by[:3]) != magic or len(by) < 9:
        return None
    ln = struct.unpack(">H", bytes(by[3:5]))[0]
    payload = bytes(by[5:5 + ln])
    if len(payload) < ln or len(by) < 5 + ln + 4:
        return None
    crc = struct.unpack(">I", bytes(by[5 + ln:9 + ln]))[0]
    return payload if zlib.crc32(payload) == crc else None


def _width_crossovers(nbands, floor_hz, edges=None):
    if nbands == 1:
        return []
    if edges is not None:
        return list(edges[1:-1])
    return list(np.geomspace(floor_hz, 16000.0, nbands + 1)[1:-1])


def _width_split(sig, sr, nbands, floor_hz, order, edges=None):
    """Complementary cascaded-residual split; components sum exactly.
    bands=1: [sig]. bands>1: [below-floor, band0, ..., bandN-1]."""
    if nbands == 1:
        return [sig.copy()]
    def lp(c, s):
        sos = butter(order, c, btype="low", fs=sr, output="sos")
        return sosfiltfilt(sos, s)
    comps, rem = [], sig.copy()
    lo = lp(floor_hz, rem)
    comps.append(lo)
    rem = rem - lo
    for c in _width_crossovers(nbands, floor_hz, edges):
        lo = lp(c, rem)
        comps.append(lo)
        rem = rem - lo
    comps.append(rem)
    return comps


def _width_measure(x, sr, cfg, mid_energy=None):
    """Per-component (W, dW, mid_rms, side_rms)."""
    n = int(round(sr * cfg["win_ms"] / 1000.0))
    total = len(x) // n
    mid = (x[:, 0] + x[:, 1]) / 2.0
    side = (x[:, 0] - x[:, 1]) / 2.0
    if mid_energy is None:
        mid_energy = []
        for comp in _width_split(mid, sr, cfg["bands"], cfg["floor_hz"],
                                 cfg["order"], cfg.get("edges")):
            y = comp[:total * n].reshape(total, n)
            mid_energy.append(np.einsum('ij,ij->i', y, y) / n)
    out = []
    for b, comp in enumerate(_width_split(side, sr, cfg["bands"],
                                          cfg["floor_hz"], cfg["order"],
                                          cfg.get("edges"))):
        y = comp[:total * n].reshape(total, n)
        e_side = np.einsum('ij,ij->i', y, y) / n
        e_mid = mid_energy[b]
        W = 10.0 * np.log10((e_side + 1e-18) / (e_mid + 1e-18))
        pairs = total // 2
        dw = W[0:2 * pairs:2] - W[1:2 * pairs:2]
        out.append((W, dw, np.sqrt(e_mid), np.sqrt(e_side)))
    return out, mid_energy, n, total


def _width_valid(mid_rms, side_rms):
    mdb = 20 * np.log10(mid_rms + 1e-12)
    sdb = 20 * np.log10(side_rms + 1e-12)
    finite = mdb[mdb > -200]
    if len(finite) == 0:
        return np.zeros(len(mdb), dtype=bool)
    floor = np.median(finite) - 40.0
    return (mdb > floor) & (sdb > floor - 10.0)


def _width_bands(x, sr, cfg):
    """Component list with candidate/selection info; component 0 is
    inactive (untouched lows) when bands > 1."""
    meas, mid_energy, n, total = _width_measure(x, sr, cfg)
    bands = []
    for b, (W, dw, mid_rms, side_rms) in enumerate(meas):
        inactive = cfg["bands"] > 1 and b == 0
        valid = _width_valid(mid_rms, side_rms)
        cand = [] if inactive else [
            p for p in range(len(dw))
            if abs(dw[p]) <= cfg["cand_db"]
            and valid[2 * p] and valid[2 * p + 1]]
        domain = (b"rancor-select" if cfg["bands"] == 1
                  else b"rancor-select-%d" % b)
        sel = [cand[i] for i in select_indices(
            _WIDTH_KEY[0], len(cand), cfg["density_den"], domain)] \
            if cand else []
        bands.append(dict(W=W, dw=dw, valid=valid, cand=cand, sel=sel,
                          inactive=inactive))
    return bands, mid_energy, n, total


_WIDTH_KEY = [b""]  # set by width_encode/decode before _width_bands


def width_capacity(x, sr, cfg, key):
    _ensure_geometry(cfg, key)
    _WIDTH_KEY[0] = key
    bands, *_ = _width_bands(x, sr, cfg)
    return sum(len(b["sel"]) for b in bands)


def _envelope(gains_db, n, total, sr, xfade_ms=10.0):
    xf = max(2, int(round(sr * xfade_ms / 1000.0)))
    lin = 10.0 ** (gains_db / 20.0)
    g = np.repeat(lin, n)[:total * n]
    t = (np.arange(xf) + 0.5) / xf
    ramp = 0.5 - 0.5 * np.cos(np.pi * t)
    starts = np.arange(1, total) * n - xf // 2
    idx = starts[:, None] + np.arange(xf)[None, :]
    ok = (starts >= 0) & (starts + xf <= total * n)
    idx = idx[ok]
    g[idx] = (lin[:-1][ok, None] * (1 - ramp)[None, :]
              + lin[1:][ok, None] * ramp[None, :])
    return g


def width_encode(x, sr, payload, key, cfg):
    if x.shape[1] < 2:
        raise ValueError("width scheme needs a stereo carrier")
    _ensure_geometry(cfg, key)
    _WIDTH_KEY[0] = key
    bands, mid_energy, n, total = _width_bands(x, sr, cfg)
    pairs = total // 2
    capacity = sum(len(b["sel"]) for b in bands)
    bits = _frame_bits_magic(payload, RANCOR_MAGIC)
    if len(bits) > capacity:
        raise ValueError(f"payload needs {len(bits)} bits, "
                         f"capacity {capacity}")
    desired = [dict() for _ in bands]
    k = 0
    for b in range(len(bands)):
        for p in bands[b]["sel"]:
            if k < len(bits):
                desired[b][p] = bits[k]
                k += 1
    target_db = cfg["ratio_db"]
    targets = []
    for b in range(len(bands)):
        if bands[b]["inactive"]:
            targets.append({})
            continue
        dw, cand, valid = bands[b]["dw"], bands[b]["cand"], bands[b]["valid"]
        target = {}
        if cfg["mode"] == "stealth":  # lukeskywalker
            for p, want in desired[b].items():
                if (1 if dw[p] >= 0 else 0) == want:
                    continue
                mag = max(0.1, abs(dw[p]))
                target[p] = mag if want else -mag
        else:
            if cfg["chaff"] == "tuned":
                signs = [1.0 if dw[p] >= 0 else -1.0 for p in cand]
                chaff = markov_bits(key, pairs,
                                    b"rancor-chaff-tuned-%d" % b
                                    if cfg["bands"] > 1
                                    else b"rancor-chaff-tuned",
                                    tuned_p_stay(signs))
            elif cfg["chaff"] == "none":
                chaff = [1 if dw[p] >= 0 else 0 for p in range(pairs)]
            else:  # uniform / markov -> uniform for jabba fidelity
                chaff = uniform_bits(key, pairs,
                                     b"rancor-chaff-%d" % b
                                     if cfg["bands"] > 1
                                     else b"rancor-chaff")
            for p in cand:
                want = desired[b].get(p, chaff[p])
                target[p] = target_db if want else -target_db
            if cfg["guard"] == "on" and cfg["mode"] == "strong":
                for p in range(pairs):
                    if cfg["cand_db"] < abs(dw[p]) <= cfg["guard_db"] \
                            and valid[2 * p] and valid[2 * p + 1]:
                        target[p] = cfg["guard_db"] if dw[p] >= 0 \
                            else -cfg["guard_db"]
        targets.append(target)

    mid = (x[:, 0] + x[:, 1]) / 2.0
    side = (x[:, 0] - x[:, 1]) / 2.0
    side_comps = [c.astype(np.float32) for c in
                  _width_split(side, sr, cfg["bands"], cfg["floor_hz"],
                               cfg["order"], cfg.get("edges"))]
    gains = [np.zeros(total) for _ in bands]
    cand_sets = [set(b["cand"]) for b in bands]
    max_iters = 12 if cfg["bands"] == 1 else 60
    damping = 1.0 if cfg["bands"] == 1 else 0.85
    tol = 0.02 if cfg["bands"] == 1 else 0.1
    out = x.copy()
    converged = False
    for _ in range(max_iters):
        side_stego = np.zeros_like(side)
        for b in range(len(bands)):
            env = np.ones(len(side))
            env[:total * n] = _envelope(gains[b], n, total, sr)
            side_stego += side_comps[b].astype(np.float64) * env
        out = np.empty_like(x)
        out[:, 0] = mid + side_stego
        out[:, 1] = mid - side_stego
        meas, *_ = _width_measure(out, sr, cfg, mid_energy)
        any_fix = False
        for b in range(len(bands)):
            if bands[b]["inactive"]:
                continue
            _, dw2, mid_rms2, side_rms2 = meas[b]
            valid2 = _width_valid(mid_rms2, side_rms2)
            cand2 = {p for p in range(pairs)
                     if abs(dw2[p]) <= cfg["cand_db"]
                     and valid2[2 * p] and valid2[2 * p + 1]}
            fix = {p: t for p, t in targets[b].items()
                   if abs(dw2[p] - t) > tol}
            for p, want in desired[b].items():
                if (1 if dw2[p] >= 0 else 0) != want and p not in fix:
                    mag = max(0.1, abs(bands[b]["dw"][p])) \
                        if cfg["mode"] == "stealth" else target_db
                    fix[p] = mag if want else -mag
                    targets[b][p] = fix[p]
            for p in cand2 ^ cand_sets[b]:
                if p not in fix and p not in targets[b]:
                    fix[p] = bands[b]["dw"][p]
            if fix:
                any_fix = True
                for p, t in fix.items():
                    adj = damping * (t - dw2[p]) / 2.0
                    gains[b][2 * p] += adj
                    gains[b][2 * p + 1] -= adj
        if not any_fix:
            converged = True
            break
    if not converged:
        # Decode may still succeed (signs settle before magnitudes);
        # only fail if self-decode fails.
        if width_decode(out, sr, key, cfg) != payload:
            raise RuntimeError("width verify-and-repair did not "
                               "converge and self-decode failed")
    elif width_decode(out, sr, key, cfg) != payload:
        raise RuntimeError("width self-decode failed after repair")
    return out


def width_decode(x, sr, key, cfg):
    if x.shape[1] < 2:
        return None
    _ensure_geometry(cfg, key)
    _WIDTH_KEY[0] = key
    bands, *_ = _width_bands(x, sr, cfg)
    bits = []
    for b in range(len(bands)):
        if bands[b]["inactive"]:
            continue
        dw = bands[b]["dw"]
        bits.extend(1 if dw[p] >= 0 else 0 for p in bands[b]["sel"])
    if not bits:
        return None
    return _unframe_magic(bits, RANCOR_MAGIC)


# --------------------------------------------------------------------------
# FFT scheme (fftband_probe.py integrated into deathstar.py)
# Per-frequency-band amplitude dynamics: complementary zero-phase crossover
# split, per band per 100 ms window statistic A = 10log10(E_L + E_R).
# Differential bit = which adjacent window is louder in that band.
# Supports --fft-channels {max, per, mid}: max=combined, per=L/R
# independent carriers (each with own key/payload), mid=mid/side.
# Sign-preservation fixes (perm+balance+floor0.02) available via
# --sign-chaff/--codeword-balance/--matrix-embedding.
# --------------------------------------------------------------------------

FFT_KEY = [b""]  # set by fft_encode/decode before _fft_bands


def _fft_split(sig, sr, nbands, floor_hz, order):
    """Complementary cascaded-residual split; components sum exactly.
    bands=1: [sig]. bands>1: [below-floor, band0, ..., bandN-1]."""
    if nbands == 1:
        return [sig.copy()]

    def lp(c, s):
        sos = butter(order, c, btype="low", fs=sr, output="sos")
        return sosfiltfilt(sos, s)

    comps, rem = [], sig.copy()
    lo = lp(floor_hz, rem)
    comps.append(lo)
    rem = rem - lo
    for c in np.geomspace(floor_hz, 16000.0, nbands + 1)[1:-1]:
        lo = lp(c, rem)
        comps.append(lo)
        rem = rem - lo
    comps.append(rem)
    return comps


def _fft_bands(x, sr, cfg, key=None):
    """Per-band (A, dA, cand, valid) with keyed selection.
    Component 0 is inactive (untouched lows) when bands > 1."""
    if key is not None:
        FFT_KEY[0] = key
    n = int(round(sr * cfg["win_ms"] / 1000.0))
    total = len(x) // n
    pairs = total // 2
    bands = cfg["bands"]
    floor_hz = cfg["floor_hz"]
    order = cfg["order"]
    cand_db = cfg["cand_db"]
    density_den = cfg["density_den"]

    if x.ndim == 1:
        x = x[:, None]

    # Split into bands per channel
    comps_per_ch = []
    for ch in range(x.shape[1]):
        comps = _fft_split(x[:, ch], sr, bands, floor_hz, order)
        comps_per_ch.append(comps)

    out = []
    ncomp = bands + (1 if bands > 1 else 0)
    for b in range(ncomp):
        inactive = bands > 1 and b == 0
        # Sum energies across channels for this band
        e = np.zeros(total)
        for ch in range(x.shape[1]):
            comp = comps_per_ch[ch][b]
            y = comp[:total * n].reshape(total, n)
            e += np.einsum('ij,ij->i', y, y) / n
        A = 10.0 * np.log10(e + 1e-18)
        dA = A[0:2 * pairs:2] - A[1:2 * pairs:2]
        # valid per pair (already indexed by pair number)
        valid = np.abs(dA) < 90
        if inactive:
            cand = []
            sel = []
        else:
            cand = [p for p in range(len(dA))
                    if abs(dA[p]) <= cand_db and valid[p]]
            domain = (b"fft-select" if bands == 1
                      else b"fft-select-%d" % b)
            sel = [cand[i] for i in select_indices(
                FFT_KEY[0], len(cand), density_den, domain)] \
                if cand else []
        out.append(dict(A=A, dA=dA, valid=valid, cand=cand, sel=sel,
                        inactive=inactive))
    return out, n, total, pairs


def fft_capacity(x, sr, cfg, key=None):
    """FFT multiband capacity in bits."""
    bands, _, n, pairs = _fft_bands(x, sr, cfg, key)
    return sum(len(b["sel"]) for b in bands if not b["inactive"])


def _fft_encode_channel(x_mono, sr, payload, key, cfg):
    """Embed payload into a single channel's FFT band components.
    x_mono must be 1D."""
    x_mono = np.ascontiguousarray(np.asarray(x_mono).ravel())
    bands_cfg = cfg["bands"]
    order = cfg["order"]
    floor_hz = cfg["floor_hz"]
    win_ms = cfg["win_ms"]
    density_den = cfg["density_den"]
    cand_db = cfg["cand_db"]

    n = int(round(sr * win_ms / 1000.0))
    total = len(x_mono) // n
    pairs = total // 2

    # Split into bands
    comps = _fft_split(x_mono, sr, bands_cfg, floor_hz, order)
    ncomp = len(comps)

    # Measure per-band from original
    meas = []
    for b in range(ncomp):
        comp = comps[b]
        y = comp[:total * n].reshape(total, n)
        e = np.einsum('ij,ij->i', y, y) / n
        A = 10.0 * np.log10(e + 1e-18)
        dA = A[0:2 * pairs:2] - A[1:2 * pairs:2]
        valid = np.abs(dA) < 90
        if bands_cfg > 1 and b == 0:
            meas.append(dict(A=A, dA=dA, cand=[], valid=valid, inactive=True))
        else:
            cand = [p for p in range(len(dA))
                    if abs(dA[p]) <= cand_db and valid[p]]
            meas.append(dict(A=A, dA=dA, cand=cand, valid=valid, inactive=False))

    # Keyed selection per band
    FFT_KEY[0] = key
    sels = []
    for b, m in enumerate(meas):
        if m["inactive"]:
            sels.append([])
            continue
        domain = (b"fft-select" if bands_cfg == 1
                  else b"fft-select-%d" % b)
        sel = [m["cand"][i] for i in select_indices(
            FFT_KEY[0], len(m["cand"]), density_den, domain)] \
            if m["cand"] else []
        sels.append(sel)

    # Build bit stream
    bits = frame_bits_fft(payload)
    total_slots = sum(len(s) for s in sels)
    if len(bits) > total_slots:
        raise ValueError(f"payload needs {len(bits)} bits, "
                         f"capacity {total_slots}")

    # Sign-fix options: perm+balance+floor0.02
    use_signfix = cfg.get("sign_chaff") or cfg.get("codeword_balance") \
        or cfg.get("matrix_embedding")

    if use_signfix:
        # Collect all slots across bands
        slots_all = [(b, int(p)) for b, s in enumerate(sels) for p in s]
        # Keyed slot permutation
        stream = hmac_stream(key, b"fft-slotperm-v1", len(slots_all) * 4)
        rnd = [struct.unpack(">I", stream[i * 4:i * 4 + 4])[0]
               for i in range(len(slots_all))]
        slots_all = [slots_all[i] for i in
                     sorted(range(len(slots_all)), key=lambda i: rnd[i])]
        slots = slots_all[:len(bits)]
        if len(slots) < len(bits):
            raise ValueError(f"capacity {len(slots_all)} < {len(bits)}")

        # Natural position of payload signs
        nat_pos = float(np.mean([1 if meas[b]["dA"][p] >= 0 else 0
                                 for b, p in slots]))

        # Codeword balance: XOR with keyed mask
        emb = np.asarray(bits, dtype=int).copy()
        if cfg.get("codeword_balance"):
            best = None
            for qi in range(17):
                q = qi / 16
                masked = emb ^ balance_mask(key, q, len(emb))
                err = abs(float(np.mean(masked)) - nat_pos)
                if best is None or err < best[0]:
                    best = (err, q, masked)
            _, _, emb = best

        # Build desired map from permuted slots
        desired = [dict() for _ in meas]
        for (b, p), bit in zip(slots, emb):
            desired[b][int(p)] = int(bit)
    else:
        # No sign-fix: band-major assignment
        desired = [dict() for _ in meas]
        k = 0
        for b in range(len(meas)):
            for p in sels[b]:
                if k < len(bits):
                    desired[b][p] = bits[k]
                    k += 1

    # Apply targets using gain envelopes per band
    floor = 0.02 if use_signfix else 0.0
    targets = [dict() for _ in meas]
    for b, d in enumerate(desired):
        for p, want in d.items():
            dw = meas[b]["dA"]
            if (1 if dw[p] >= 0 else 0) == want:
                continue
            mag = max(floor, abs(dw[p]))
            targets[b][p] = mag if want else -mag

    # Verify-and-repair with per-band gain envelopes
    gains = [np.zeros(total) for _ in range(ncomp)]
    cand_sets = [set(m["cand"]) for m in meas]
    out = x_mono.copy()
    converged = False

    for it in range(60):
        # Reconstruct signal from original band components with gains
        recon = np.zeros_like(out)
        for b, comp in enumerate(comps):
            env = np.ones(len(out))
            env[:total * n] = _envelope(gains[b], n, total, sr)
            recon += comp.astype(np.float64) * env[:len(out)]
        out = recon

        # Re-measure from current output by re-splitting
        comps_out = _fft_split(out, sr, bands_cfg, floor_hz, order)
        meas2 = []
        for b in range(ncomp):
            comp = comps_out[b]
            y = comp[:total * n].reshape(total, n)
            e = np.einsum('ij,ij->i', y, y) / n
            A = 10.0 * np.log10(e + 1e-18)
            dA = A[0:2 * pairs:2] - A[1:2 * pairs:2]
            meas2.append(dA)

        any_fix = False
        for b in range(ncomp):
            if bands_cfg > 1 and b == 0:
                continue
            dw2 = meas2[b]
            fix = {p: t for p, t in targets[b].items()
                   if abs(dw2[p] - t) > 0.1}
            for p, want in desired[b].items():
                if (1 if dw2[p] >= 0 else 0) != want and p not in fix:
                    mag = max(floor, abs(meas[b]["dA"][p]))
                    fix[p] = mag if want else -mag
                    targets[b][p] = fix[p]
            cand2 = {p for p in range(pairs)
                     if abs(dw2[p]) <= cand_db}
            for p in cand2 ^ cand_sets[b]:
                if p not in fix and p not in targets[b]:
                    fix[p] = meas[b]["dA"][p]
            if fix:
                any_fix = True
                for p, t in fix.items():
                    adj = 0.85 * (t - dw2[p]) / 2.0
                    gains[b][2 * p] += adj
                    gains[b][2 * p + 1] -= adj
        if not any_fix:
            converged = True
            break

    dec_result = fft_decode(out, sr, key, cfg)
    if not converged:
        if dec_result != payload:
            raise RuntimeError("fft verify-and-repair did not converge "
                               "and self-decode failed")
    elif dec_result != payload:
        raise RuntimeError("fft self-decode failed after repair")
    return out


def fft_encode(x, sr, payload, key, cfg):
    """FFT multiband embed. Supports --fft-channels {max, per, mid}."""
    if x.ndim == 1:
        x = x[:, None]
    nch = x.shape[1]
    fft_channels = cfg.get("fft_channels", "max")

    if fft_channels == "per" and nch >= 2:
        # Process L and R as independent carriers
        key_l = hmac.new(key, b"fft-channel-L", hashlib.sha256).digest()
        key_r = hmac.new(key, b"fft-channel-R", hashlib.sha256).digest()
        y_l = _fft_encode_channel(x[:, 0], sr, payload, key_l, cfg)
        y_r = _fft_encode_channel(x[:, 1], sr, payload, key_r, cfg)
        return np.concatenate([y_l[:, None], y_r[:, None]], axis=1)
    else:
        # Combined/mid mode: encode the mono/mid signal, then add only
        # the embed delta to every channel. This preserves the side
        # signal exactly; duplicating y_mono would destroy stereo.
        mono = x.mean(axis=1) if nch > 1 else x[:, 0]
        y_mono = _fft_encode_channel(mono, sr, payload, key, cfg)
        if nch > 1:
            return x + (y_mono - mono)[:, None]
        return y_mono


def fft_decode(x, sr, key, cfg):
    """FFT multiband extract. Supports --fft-channels {max, per, mid}."""
    if x.ndim == 1:
        x = x[:, None]
    nch = x.shape[1]
    fft_channels = cfg.get("fft_channels", "max")

    if fft_channels == "per" and nch >= 2:
        # Try L channel with L key, then R channel with R key
        key_l = hmac.new(key, b"fft-channel-L", hashlib.sha256).digest()
        key_r = hmac.new(key, b"fft-channel-R", hashlib.sha256).digest()
        for ch_key in (key_l, key_r):
            for ch in range(nch):
                result = _fft_decode_channel(x[:, ch], sr, ch_key, cfg)
                if result is not None:
                    return result
        return None
    else:
        return _fft_decode_channel(x.mean(axis=1) if nch > 1 else x[:, 0],
                                   sr, key, cfg)


def _fft_decode_channel(x_mono, sr, key, cfg):
    """Decode FFT multiband from a single channel."""
    bands_cfg = cfg["bands"]
    order = cfg["order"]
    floor_hz = cfg["floor_hz"]
    win_ms = cfg["win_ms"]
    density_den = cfg["density_den"]
    cand_db = cfg["cand_db"]

    x_mono = np.ascontiguousarray(np.asarray(x_mono).ravel())
    n = int(round(sr * win_ms / 1000.0))
    total = len(x_mono) // n
    pairs = total // 2

    # Split into bands
    comps = _fft_split(x_mono, sr, bands_cfg, floor_hz, order)
    ncomp = len(comps)

    # Measure per-band
    meas = []
    for b in range(ncomp):
        comp = comps[b]
        y = comp[:total * n].reshape(total, n)
        e = np.einsum('ij,ij->i', y, y) / n
        A = 10.0 * np.log10(e + 1e-18)
        dA = A[0:2 * pairs:2] - A[1:2 * pairs:2]
        valid = np.abs(dA) < 90
        if bands_cfg > 1 and b == 0:
            meas.append(dict(A=A, dA=dA, cand=[], valid=valid, inactive=True))
        else:
            cand = [p for p in range(len(dA))
                    if abs(dA[p]) <= cand_db and valid[p]]
            meas.append(dict(A=A, dA=dA, cand=cand, valid=valid, inactive=False))

    # Keyed selection per band
    FFT_KEY[0] = key
    sels = []
    for b, m in enumerate(meas):
        if m["inactive"]:
            sels.append([])
            continue
        domain = (b"fft-select" if bands_cfg == 1
                  else b"fft-select-%d" % b)
        sel = [m["cand"][i] for i in select_indices(
            FFT_KEY[0], len(m["cand"]), density_den, domain)] \
            if m["cand"] else []
        sels.append(sel)

    # Collect slots band-major
    slots_all = [(b, int(p)) for b, s in enumerate(sels) for p in s]

    # Apply same keyed slot permutation as embed (if sign-fix used)
    use_signfix = cfg.get("sign_chaff") or cfg.get("codeword_balance") \
        or cfg.get("matrix_embedding")
    if use_signfix:
        stream = hmac_stream(key, b"fft-slotperm-v1", len(slots_all) * 4)
        rnd = [struct.unpack(">I", stream[i * 4:i * 4 + 4])[0]
               for i in range(len(slots_all))]
        slots_all = [slots_all[i] for i in
                     sorted(range(len(slots_all)), key=lambda i: rnd[i])]

    # Read raw signs at (possibly permuted) slot positions — all slots,
    # unframe finds the payload boundary via magic+length+CRC
    raw = np.array([1 if meas[b]["dA"][p] >= 0 else 0 for b, p in slots_all],
                   dtype=int)

    # Sign-fix: codeword balance q-grid-search
    qs = [i / 16 for i in range(17)] if cfg.get("codeword_balance") else [0.0]
    for q in qs:
        bits = raw ^ balance_mask(key, q, len(raw)) if q else raw
        pl = _unframe_magic_fft(list(bits))
        if pl is not None:
            return pl
    return None


def _unframe_magic_fft(bits):
    """Unframe FFT magic (FB1) payload from bit list."""
    by = bytearray()
    for i in range(0, len(bits) - 7, 8):
        v = 0
        for j in range(8):
            v = (v << 1) | bits[i + j]
        by.append(v)
    if bytes(by[:3]) != FFT_MAGIC or len(by) < 9:
        return None
    ln = struct.unpack(">H", bytes(by[3:5]))[0]
    payload = bytes(by[5:5 + ln])
    if len(payload) < ln or len(by) < 5 + ln + 4:
        return None
    crc = struct.unpack(">I", bytes(by[5 + ln:9 + ln]))[0]
    return payload if zlib.crc32(payload) == crc else None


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
    bands=1, floor_hz=250.0, order=12, geometry="fixed", edges=None,
    fft_channels="max",
    sign_chaff=False, codeword_balance=False, matrix_embedding=False,
    chaff_jitter=False, param_jitter=False,
)

STEALTH = dict(mode="stealth", ratio_db=1.0, cand_db=2.0, guard_db=3.0,
               chaff="none", guard="off", mag_floor=0.0, touch="flips",
               payload_only=True, mag_mode="preserve")

SITH = dict(STEALTH, sign_chaff=True, codeword_balance=True,
            matrix_embedding=True)

PRESETS = {
    "sith": dict(SITH),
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
    # Rancor width channel (co-equal second channel)
    "jabba": dict(scheme="width", mode="weak", ratio_db=1.0,
                  cand_db=2.0, guard_db=3.0, chaff="uniform",
                  guard="off", bands=1),
    "bobafett": dict(scheme="width", mode="strong", ratio_db=1.0,
                     cand_db=2.0, guard_db=3.0, chaff="tuned",
                     guard="on", bands=1),
    "lukeskywalker": dict(scheme="width", mode="stealth", ratio_db=1.0,
                          cand_db=2.0, guard_db=3.0, chaff="none",
                          guard="off", bands=1),
    # FFT amplitude-band channel
    "fft-jabba": dict(scheme="fft", mode="weak", ratio_db=1.0,
                      cand_db=2.0, guard_db=3.0, chaff="uniform",
                      guard="off", bands=1, fft_channels="max"),
    "fft-bobafett": dict(scheme="fft", mode="strong", ratio_db=1.0,
                         cand_db=2.0, guard_db=3.0, chaff="tuned",
                         guard="on", bands=12, fft_channels="max"),
    "fft-lukeskywalker": dict(scheme="fft", mode="stealth", ratio_db=1.0,
                              cand_db=2.0, guard_db=3.0, chaff="none",
                              guard="off", bands=12, fft_channels="max"),
    "fft-lukeskywalker-per": dict(scheme="fft", mode="stealth",
                                  cand_db=2.0, guard_db=3.0, chaff="none",
                                  guard="off", bands=12,
                                  fft_channels="per"),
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
    if explicit.get("mode") == "stealth" and preset not in ("empire", "darthvader", "lukeskywalker"):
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
    # FFT scheme measured density is 1/2 (like differential).
    if cfg["scheme"] == "fft" and "density_den" not in explicit:
        cfg["density_den"] = 2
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
    if cfg["bands"] < 1:
        errs.append("--bands must be >= 1")
    if cfg["floor_hz"] <= 0 or cfg["order"] < 1:
        errs.append("--floor-hz must be positive, --order >= 1")
    if cfg["bands"] > 4 and cfg["floor_hz"] < 200.0 \
            and cfg.get("geometry") != "key":
        errs.append("never touch below 200 Hz above 4 bands "
                    "(--floor-hz >= 200 when --bands > 4)")
    if cfg.get("chaff_jitter") and not cfg.get("sign_chaff"):
        errs.append("--chaff-jitter requires --sign-chaff "
                    "(inert otherwise)")
    if cfg.get("param_jitter") and not (
            cfg.get("sign_chaff") or cfg.get("codeword_balance")
            or cfg.get("matrix_embedding")):
        errs.append("--param-jitter requires a sign-fix option "
                    "(--sign-chaff/--codeword-balance/"
                    "--matrix-embedding; inert otherwise)")
    if cfg["scheme"] not in ("differential", "fft"):
        for k in ("sign_chaff", "codeword_balance", "matrix_embedding",
                  "chaff_jitter", "param_jitter"):
            if explicit.get(k):
                errs.append(f"--{k.replace('_', '-')} is "
                            "differential-only")
    if cfg["scheme"] not in ("width", "fft"):
        for k in ("bands", "floor_hz", "order", "geometry"):
            if k in explicit:
                errs.append(f"--{k.replace('_', '-')} is width-only")
    # Options that belong to the other scheme: refuse silent mismatch.
    if cfg["scheme"] == "width":
        for k in ("statistic", "channels", "margin_db", "thresh_db",
                  "gain_search_db", "candidate_band_db", "max_nudge_db",
                  "mag_floor", "mag_cap", "min_peak_db", "mag_mode",
                  "touch", "payload_only"):
            if k in explicit:
                errs.append(f"--{k.replace('_', '-')} is not a width option")
    elif cfg["scheme"] == "differential":
        for k in ("statistic", "channels"):
            if k in explicit and explicit[k] != BASE[k]:
                errs.append(f"--{k.replace('_', '-')} is threshold-only; "
                            "differential is peak/max")
        for k in ("margin_db", "thresh_db", "gain_search_db",
                  "candidate_band_db", "max_nudge_db"):
            if k in explicit:
                errs.append(f"--{k.replace('_', '-')} is threshold-only")
    elif cfg["scheme"] == "fft":
        for k in ("ratio_db", "guard_db", "guard",
                  "mag_floor", "mag_cap", "min_peak_db", "mag_mode"):
            if k in explicit:
                errs.append(f"--{k.replace('_', '-')} is not an FFT option")
    else:
        for k in ("ratio_db", "cand_db", "guard_db", "guard",
                  "mag_floor", "mag_cap", "min_peak_db", "mag_mode"):
            if k in explicit:
                errs.append(f"--{k.replace('_', '-')} is differential-only")
    if cfg["scheme"] == "fft":
        for k in ("statistic", "channels", "margin_db", "thresh_db",
                  "gain_search_db", "candidate_band_db", "max_nudge_db",
                  "geometry", "edges", "guard", "guard_db",
                  "mag_floor", "mag_cap", "min_peak_db", "mag_mode",
                  "touch", "payload_only"):
            if k in explicit:
                errs.append(f"--{k.replace('_', '-')} is not an FFT option")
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
                                        "jabba", "bobafett", "lukeskywalker", "sith",
                                        "ctf", "empire", "robust", "capacity",
                                        "fft-jabba", "fft-bobafett", "fft-lukeskywalker",
                                        "fft-lukeskywalker-per"], default=s,
                   help="ctf: diff weak ratio1.5 (MP3 320k, detectable); "
                        "empire: diff stealth guard-none (AUC~0.54, "
                        "fragile); robust: diff strong tuned guard-on "
                        "(gain-ride proof); capacity: threshold strong "
                        "density1/4 gain-search. Explicit options "
                        "override preset values. Width channel: "
                        "jabba (weak), bobafett (guard, MP3 joint), "
                        "lukeskywalker (stealth AUC~0.57); add "
                        "--bands N --floor-hz 250 --order 12 for "
                        "multiband width.")
    p.add_argument("--scheme", choices=["threshold", "differential", "width"],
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
                                        "uniform", "none"], default=s)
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
    p.add_argument("--sign-chaff", action="store_true", default=s,
                   help="compensating chaff flips restoring pair-sign "
                        "statistics (fix 3; decoder unchanged)")
    p.add_argument("--no-sign-chaff", action="store_false",
                   dest="sign_chaff", default=s)
    p.add_argument("--codeword-balance", action="store_true", default=s,
                   help="keyed mask density chosen to match carrier "
                        "sign bias (fix 2; decoder tries all, CRC "
                        "oracle, no capacity loss)")
    p.add_argument("--no-codeword-balance", action="store_false",
                   dest="codeword_balance", default=s)
    p.add_argument("--matrix-embedding", action="store_true", default=s,
                   help="(3,2) syndrome embedding, at most 1 flip per "
                        "3 slots, capacity 2/3 (fix 1, last resort)")
    p.add_argument("--no-matrix-embedding", action="store_false",
                   dest="matrix_embedding", default=s)
    p.add_argument("--chaff-jitter", action="store_true", default=s,
                   help="anti-aggregation: sign-chaff target offsets "
                        "per 30 s block within clean noise "
                        "(requires --sign-chaff; embed-only)")
    p.add_argument("--no-chaff-jitter", action="store_false",
                   dest="chaff_jitter", default=s)
    p.add_argument("--param-jitter", action="store_true", default=s,
                   help="anti-aggregation: per-track density "
                        "0.40-0.50 + codeword q offset, key/carrier "
                        "seeded; decoder grid-searches, CRC oracle; "
                        "mean capacity -10%%")
    p.add_argument("--no-param-jitter", action="store_false",
                   dest="param_jitter", default=s)
    p.add_argument("--bands", type=int, default=s,
                   help="width multiband count (default 1 = classic "
                        "rancor; 8/12/16 measured, order12)")
    p.add_argument("--floor-hz", type=float, default=s,
                   help="width multiband floor Hz, below untouched "
                        "(default 250)")
    p.add_argument("--order", type=int, default=s,
                   help="width crossover Butterworth order "
                        "(default 12; 4 collapses at 12+ bands)")
    p.add_argument("--geometry", choices=["fixed", "key"], default=s,
                   help="width multiband geometry: fixed (default, "
                        "--bands/--floor-hz/--order/--win-ms as given) "
                        "or key (derived from --key via "
                        "HMAC geometry-v1: bands 8/10/12, floor "
                        "200-400 Hz, jittered edges, order 8/12, "
                        "window 80/100/125 ms; explicit options "
                        "override individual derived values)")
    p.add_argument("--fft-channels", choices=["max", "per", "mid"],
                   default=s,
                   help="FFT channel mode: max=combined (default), "
                        "per=L/R independent carriers with separate "
                        "key derivation, mid=mid/side processing")


# --------------------------------------------------------------------------
# selftest: run the full preset/channel/transform matrix on given files
# --------------------------------------------------------------------------
# Each config: (label, explicit options, transforms). Transform results
# are reported as measured; cells marked exp-fail in SELFTEST_EXPECT_FAIL
# are published negative results (codec/mono fragility by design), so a
# FAIL there confirms the bound rather than indicating a bug.
SELFTEST_CONFIGS = [
    ("stormtrooper", {"preset": "stormtrooper"},
     ("mp3", "mono", "wrongkey")),
    ("moff", {"preset": "moff"}, ("gain", "mp3")),
    ("grandmoff", {"preset": "grandmoff"}, ("ride2", "ride6")),
    ("darthvader", {"preset": "darthvader"}, ("mp3",)),
    ("sith", {"preset": "sith"}, ("mp3", "wrongkey")),
    ("jabba1", {"preset": "jabba"}, ("mp3", "mono")),
    ("bobafett1", {"preset": "bobafett"}, ("mp3", "mono")),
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
    ("fft-jabba1", {"preset": "fft-jabba"}, ()),
    ("fft-bobafett12", {"preset": "fft-bobafett", "bands": 12,
                        "order": 12, "floor_hz": 250.0}, ()),
    ("fft-lukeskywalker12-per", {"preset": "fft-lukeskywalker-per",
                                 "bands": 12, "order": 12,
                                 "floor_hz": 250.0}, ()),
]
SELFTEST_QUICK = [c for c in SELFTEST_CONFIGS
                  if not any(s in c[0] for s in ("12", "geomkey"))]
# (label, transform) cells published as failing; FAIL = bound confirmed
SELFTEST_EXPECT_FAIL = {
    ("stormtrooper", "mono"), ("stormtrooper", "wrongkey"),
    ("moff", "mp3"), ("darthvader", "mp3"),
    ("sith", "mp3"), ("sith", "wrongkey"),
    ("jabba1", "mp3"), ("jabba1", "mono"), ("bobafett1", "mono"),
    ("lukeskywalker1", "mono"), ("jabba12", "mono"),
    ("lukeskywalker-geomkey", "wrongkey"),
    ("bobafett-geomkey", "wrongkey"),
}


def _selftest_mp3(y, sr):
    """MP3 320k round-trip via ffmpeg; None if ffmpeg unavailable."""
    ffmpeg = shutil.which("ffmpeg") or os.path.expanduser(
        "~/dynstego/bin/ffmpeg")
    if not os.path.exists(ffmpeg) and shutil.which("ffmpeg") is None:
        return None
    with tempfile.TemporaryDirectory() as td:
        src, mp3, dec = [os.path.join(td, f)
                         for f in ("in.wav", "in.mp3", "out.wav")]
        wavfile.write(src, sr, y.astype(np.float32))
        subprocess.run([ffmpeg, "-y", "-v", "error", "-i", src,
                        "-codec:a", "libmp3lame", "-b:a", "320k", mp3],
                       check=True)
        subprocess.run([ffmpeg, "-y", "-v", "error", "-i", mp3,
                        "-codec:a", "pcm_f32le", dec], check=True)
        sr2, data = wavfile.read(dec)
    z, _, _ = to_float(data)
    if z.ndim == 1:
        z = z[:, None]
    if z.shape[1] == 1 and y.shape[1] == 2:
        z = np.repeat(z, 2, axis=1)
    out = np.zeros_like(y)
    m = min(len(y), len(z))
    out[:m] = z[:m]
    return out


def _selftest_job(args):
    path, label, explicit, transforms, key, msg = args
    sr, data = wavfile.read(path)
    x, _, _ = to_float(data)
    if x.ndim == 1:
        x = x[:, None]
    cfg = resolve_config(explicit)
    if cfg["scheme"] == "width" and cfg.get("geometry") == "key":
        apply_key_geometry(cfg, key, explicit)
    res = {"file": os.path.basename(path), "config": label}
    try:
        thresh = None
        if cfg["scheme"] == "threshold":
            thresh = median_thresh(x, sr, cfg)
            res["capacity"] = int(threshold_capacity(x, sr, cfg, thresh))
            y = threshold_encode(x, sr, msg, key, cfg, thresh)
            decode = lambda s, k=key: threshold_decode(s, sr, k, cfg, thresh)
        elif cfg["scheme"] == "width":
            res["capacity"] = int(width_capacity(x, sr, cfg, key))
            y = width_encode(x, sr, msg, key, cfg)
            decode = lambda s, k=key: width_decode(s, sr, k, cfg)
        elif cfg["scheme"] == "fft":
            res["capacity"] = int(fft_capacity(x, sr, cfg, key))
            y = fft_encode(x, sr, msg, key, cfg)
            decode = lambda s, k=key: fft_decode(s, sr, k, cfg)
        else:
            res["capacity"] = int(diff_capacity(x, sr, cfg))
            y = diff_encode(x, sr, msg, key, cfg)
            decode = lambda s, k=key: diff_decode(s, sr, k, cfg)
        res["null_db"] = float(20 * np.log10(
            np.sqrt(np.mean((y - x) ** 2)) /
            (np.sqrt(np.mean(x ** 2)) + 1e-18)))
        res["clean"] = bool(decode(y) == msg)
        for t in transforms:
            if t == "mp3":
                z = _selftest_mp3(y, sr)
                res[t] = None if z is None else bool(decode(z) == msg)
            elif t == "mono":
                m = np.repeat(y.mean(axis=1, keepdims=True), 2, axis=1)
                res[t] = bool(decode(m) == msg)
            elif t == "wrongkey":
                res[t] = bool(decode(y, b"wrong-key") == msg)
            elif t == "gain":
                res[t] = bool(decode(y * 10 ** (2.5 / 20)) == msg)
            elif t in ("ride2", "ride6"):
                amp, per = (2, 60) if t == "ride2" else (6, 30)
                tt = np.arange(len(y)) / sr
                g = 10 ** ((amp * np.sin(2 * np.pi * tt / per)) / 20)
                res[t] = bool(decode(y * g[:, None]) == msg)
    except Exception as exc:
        res["clean"] = False
        res["error"] = f"{type(exc).__name__}: {exc}"
    return res


def run_selftest(a):
    """deathstar.py selftest FILE.wav [FILE.wav ...] [--quick] [--jobs N]

    Runs every preset/channel config against each carrier: embed the
    test message, decode clean, then apply transforms (MP3 320k via
    ffmpeg if present, mono fold-down, wrong key, static gain, gain
    rides) and decode again. Prints a per-file matrix plus aggregate
    pass counts. Cells published as negative results are marked
    (exp FAIL); a FAIL there confirms the bound. FFT amplitude-band
    channel lives in fftband_probe.py and is not covered here.
    Multiband configs are slow (minutes per file); --quick skips
    12-band and key-geometry configs.
    """
    key = a.key.encode() if a.key else b"rebellion-key"
    msg = a.message.encode()
    configs = SELFTEST_QUICK if a.quick else SELFTEST_CONFIGS
    jobs = [(path, label, explicit, transforms, key, msg)
            for path in a.files
            for label, explicit, transforms in configs]
    results = []
    if a.jobs > 1:
        from concurrent.futures import ProcessPoolExecutor, as_completed
        with ProcessPoolExecutor(max_workers=a.jobs) as pool:
            futs = [pool.submit(_selftest_job, j) for j in jobs]
            for f in as_completed(futs):
                r = f.result()
                results.append(r)
                print(f"done {r['file']} {r['config']}", file=sys.stderr)
    else:
        results = [_selftest_job(j) for j in jobs]
    order = {c[0]: i for i, c in enumerate(configs)}
    results.sort(key=lambda r: (r["file"], order[r["config"]]))
    transforms_all = ["mp3", "mono", "wrongkey", "gain", "ride2", "ride6"]

    def cell(r, t):
        if t not in r:
            return "-"
        if r[t] is None:
            return "SKIP"
        mark = "PASS" if r[t] else "FAIL"
        if (r["config"], t) in SELFTEST_EXPECT_FAIL:
            mark += "*"
        return mark

    hdr = (f"{'file':28} {'config':24} {'cap':>6} {'null':>6} "
           f"{'clean':>6} " + " ".join(f"{t:>9}" for t in transforms_all))
    print(hdr)
    print("-" * len(hdr))
    for r in results:
        print(f"{r['file'][:28]:28} {r['config']:24} "
              f"{r.get('capacity', 0):>6} {r.get('null_db', 0):>6.1f} "
              f"{'PASS' if r.get('clean') else 'FAIL':>6} "
              + " ".join(f"{cell(r, t):>9}" for t in transforms_all)
              + (f"  {r['error']}" if "error" in r else ""))
    print("\nAggregate (PASS/total, * = published negative result, "
          "FAIL confirms bound):")
    for label, _, transforms in configs:
        rows = [r for r in results if r["config"] == label]
        parts = [f"clean {sum(r.get('clean', False) for r in rows)}"
                 f"/{len(rows)}"]
        for t in transforms:
            vals = [r[t] for r in rows if r.get(t) is not None]
            star = "*" if (label, t) in SELFTEST_EXPECT_FAIL else ""
            parts.append(f"{t}{star} {sum(vals)}/{len(vals)}")
        caps = [r["capacity"] for r in rows if "capacity" in r]
        nulls = [r["null_db"] for r in rows if "null_db" in r]
        extra = (f" cap {min(caps)}-{max(caps)} null "
                 f"{min(nulls):.1f}..{max(nulls):.1f}") if caps else ""
        print(f"  {label:24} " + "  ".join(parts) + extra)
    return 0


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
    ps = sub.add_parser(
        "selftest",
        help="run all presets/channels/transforms on WAV files, "
             "print summary matrix")
    ps.add_argument("files", nargs="+", help="carrier WAV files")
    ps.add_argument("--key", default="rebellion-key")
    ps.add_argument("--message", default="Death Star plans!!")
    ps.add_argument("--quick", action="store_true",
                    help="skip slow 12-band and key-geometry configs")
    ps.add_argument("--jobs", type=int, default=1,
                    help="parallel workers (multiband configs are "
                         "minutes per file; 8 recommended)")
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
    if cfg["scheme"] == "width":
        parts += [f"geometry={cfg.get('geometry', 'fixed')}",
                  f"bands={cfg['bands']}",
                  f"floor_hz={cfg['floor_hz']:.1f}",
                  f"order={cfg['order']}",
                  f"target_db={cfg['ratio_db']:g}",
                  f"cand_db={cfg['cand_db']:g}",
                  f"guard={cfg['guard']}({cfg['guard_db']:g}dB)",
                  f"chaff={cfg['chaff']}"]
    elif cfg["scheme"] == "differential":
        parts += [f"ratio_db={cfg['ratio_db']:g}",
                  f"cand_db={cfg['cand_db']:g}",
                  f"guard={cfg['guard']}({cfg['guard_db']:g}dB)",
                  f"chaff={cfg['chaff']}",
                  f"mag_floor={cfg['mag_floor']:g}",
                  f"mag_cap={cfg['mag_cap']:g}",
                  f"touch={cfg['touch']}",
                  f"payload_only={cfg['payload_only']}",
                  f"mag_mode={cfg['mag_mode']}",
                  f"sign_chaff={cfg.get('sign_chaff', False)}",
                  f"codeword_balance={cfg.get('codeword_balance', False)}",
                  f"matrix_embedding={cfg.get('matrix_embedding', False)}"]
    elif cfg["scheme"] == "fft":
        parts += [f"fft_channels={cfg.get('fft_channels', 'max')}",
                  f"bands={cfg['bands']}",
                  f"floor_hz={cfg['floor_hz']:.1f}",
                  f"order={cfg['order']}",
                  f"cand_db={cfg['cand_db']:g}",
                  f"sign_chaff={cfg.get('sign_chaff', False)}",
                  f"codeword_balance={cfg.get('codeword_balance', False)}",
                  f"matrix_embedding={cfg.get('matrix_embedding', False)}"]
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
    if a.cmd == "selftest":
        return run_selftest(a)
    explicit = {k: v for k, v in vars(a).items() if k in CONFIG_KEYS
                or k == "preset"}
    cfg = resolve_config(explicit)
    errs = validate(cfg, explicit)
    if errs:
        for e in errs:
            print(f"error: {e}", file=sys.stderr)
        return 2
    key = read_key(a)
    if cfg["scheme"] == "width" and cfg.get("geometry") == "key":
        apply_key_geometry(cfg, key, explicit)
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
        elif cfg["scheme"] == "width":
            if x.shape[1] < 2:
                print("error: width scheme needs stereo", file=sys.stderr)
                return 2
            cap = width_capacity(x, sr, cfg, key)
        elif cfg["scheme"] == "fft":
            cap = fft_capacity(x, sr, cfg, key)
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
            elif cfg["scheme"] == "width":
                y = width_encode(x, sr, payload, key, cfg)
            elif cfg["scheme"] == "fft":
                y = fft_encode(x, sr, payload, key, cfg)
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
    elif cfg["scheme"] == "width":
        payload = width_decode(x, sr, key, cfg)
    elif cfg["scheme"] == "fft":
        payload = fft_decode(x, sr, key, cfg)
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
