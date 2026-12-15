#!/usr/bin/env python3
"""Stronger steganalysis arm vs darthvader, 2026-12-15.

Tess asked whether darthvader AUC ~0.499 (per-channel, |pair-ratio|
histogram + logistic, 30 s segments) rivals strong steganography, and
directed running the stronger tests. This arm attacks darthvader in
both configurations -- stereo (one payload, identical gains both
channels) and per-channel (independent payload/key per channel) --
with feature sets and classifiers an adversary who knows the scheme
might plausibly use, beyond the original histogram:

  ratio      signed/abs pair-ratio distribution: fine histograms,
             moments, quantiles, center-hole and spike fractions,
             candidate/guard fractions, sign balance/runs/autocorr,
             sign-vs-magnitude and sign-vs-neighbour conditionals
             (known geometry: 100 ms windows, peak statistic, pair
             alignment as embedded)
  autocorr   window peak/RMS envelope autocorrelation lags 1..32,
             diff/second-diff smoothness, modulation spectrum of the
             100 ms and 10 ms envelopes (incl. 5 Hz pair-alternation
             power), crest-factor series stats
  spectral   frame spectral centroid/flatness/rolloff/band energies,
             spectral flux, HF energy, zero-crossing rate
  boundary   gain-step trace at the known 100 ms grid: 1 ms log-RMS
             and highpassed-energy steps at pair-inner vs pair-outer
             boundaries vs off-boundary baseline
  xchan      L/R relationship: peak-series correlation, width series,
             pair-sign agreement between channels (overall and on
             joint candidates), candidate overlap, envelope corr.
             Per-channel embedding flips L and R signs independently;
             stereo embedding applies identical gains and preserves
             these exactly. The original AUC arm had no xchan features.
  unknown    ratio+autocorr features at guessed geometries (window
             50/80/125/200 ms, offsets, RMS statistic, flipped pair
             phase) and boundary steps at wrong grid offsets; each
             guess separately and all guesses concatenated.

Classifiers (scikit-learn, isolated ~/steg-strong-venv on
bailetaraan; dynstego-venv has no sklearn): L2 logistic, random
forest, extra trees, histogram gradient boosting. Leave-one-track-out
over 18 tracks (6 confirmation masters + 12 repro-corpus), 30 s
segments primary (comparable to prior arms), whole-track secondary.
Positive control: stormtrooper stereo + per-channel, same features --
classifiers must find it or near-chance darthvader means nothing.
Cluster-bootstrap (over tracks) 95% CIs on primary sets; label-swap
permutation null for all_known logistic/HGB.

Primary (pre-registered before running): all_known, seg30, both
darthvader configs, all four classifiers. Everything else exploratory;
with this many AUCs the maximum exceeds chance by selection alone.

Note: the concurrent auc_verify.py arm (auc-verify-2026-12-15.md)
found a sign-balance (sign_mean) leak vs a sign-aware logistic
adversary (AUC ~0.69 per-channel fixed payload, 0.585 random) while
this arm was running. Ratio features here include sign balance, so
this arm is not a discovery claim for that leak; it measures whether
nonlinear classifiers and the spectral/boundary/xchan/unknown-
geometry families find anything beyond it, and how stereo compares.

Reproduction (bailetaraan):
  ~/steg-strong-venv/bin/python steganalysis_strong.py
  # feature cache ~/dynstego/steg-strong-cache; STEG_STRONG_REUSE=1
  # reuses it. Cap BLAS/OpenMP threads (OMP_NUM_THREADS=1 etc.) or
  # the classifier pool oversubscribes.

Distinct filenames/cache (steg-strong-*) to avoid colliding with the
concurrent auc_verify.py run.
"""
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
CACHE = os.path.expanduser("~/dynstego/steg-strong-cache")

SETS = {
    "confirm": (os.path.expanduser("~/dynstego/confirm-corpus"),
                ["catch-master", "hearts-master", "midnightride-master",
                 "psyop-master", "whatitsounds-master", "velvetmind"]),
    "repro": (os.path.expanduser("~/dynstego/repro-corpus"),
              ["caustic-buggy", "heatsync-continuum",
               "male-tears-talk-to-me", "neon-funeral-avolition",
               "hyperestis-o-diva", "matt-hart-decimate",
               "caustic-hold-that-tiger", "heatsync-far-beyond",
               "male-tears-leave-it-alone",
               "neon-funeral-high-tech-low-life",
               "hyperestis-safe-house", "matt-hart-i-am-overlord"]),
}
TRACKS = [(s, t) for s, (_, ts) in SETS.items() for t in ts]
PAYLOADS_PC = [b"Left Death Star!!!", b"Right Death Star!!"]
KEYS_PC = [b"rebellion-key-left", b"rebellion-key-right"]
PAYLOAD_ST = b"Death Star plans!!"
KEY_ST = b"rebellion-key"
CONFIGS = ["darthvader_perchan", "darthvader_stereo",
           "stormtrooper_perchan", "stormtrooper_stereo"]
SEG_S = 30


# ---------------------------------------------------------------- features
def _ac(v, lag):
    if len(v) <= lag + 2:
        return 0.0
    a, b = v[:-lag], v[lag:]
    if np.std(a) == 0 or np.std(b) == 0:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def _moments(v):
    v = np.asarray(v, float)
    if len(v) == 0:
        return [0.0] * 10
    mu, sd = float(np.mean(v)), float(np.std(v))
    z = (v - mu) / (sd + 1e-12)
    q = np.percentile(v, [10, 25, 50, 75, 90, 95])
    return [mu, sd, float(np.mean(z ** 3)), float(np.mean(z ** 4)),
            *[float(x) for x in q]]


def window_series(x, sr, win_ms=100.0, offset_ms=0.0, stat="peak"):
    """Per-window peak (or RMS) values, mono x."""
    n = int(round(sr * win_ms / 1000.0))
    off = int(round(sr * offset_ms / 1000.0))
    y = x[off:]
    total = len(y) // n
    if total < 4:
        return np.zeros(0), n
    m = y[:total * n].reshape(total, n)
    if stat == "rms":
        vals = np.sqrt(np.mean(m ** 2, axis=1))
    else:
        vals = np.max(np.abs(m), axis=1)
    return vals, n


def pair_ratios(vals):
    pairs = len(vals) // 2
    a, b = vals[0:2 * pairs:2], vals[1:2 * pairs:2]
    ok = (a > 0) & (b > 0)
    r = np.zeros(pairs)
    r[ok] = 20 * np.log10(a[ok] / b[ok])
    return r, ok


ABS_EDGES = [0, .05, .1, .15, .2, .3, .4, .5, .65, .8, .95, 1.05, 1.2,
             1.4, 1.6, 1.8, 2.0, 2.5, 3.0, 4.0, 6.0, 1e9]
SGN_EDGES = [-1e9, -3, -2, -1.5, -1, -.5, -.2, -.1, 0, .1, .2, .5, 1,
             1.5, 2, 3, 1e9]


def ratio_feats(vals):
    r, ok = pair_ratios(vals)
    r = r[ok]
    if len(r) < 8:
        return np.zeros(99)
    ar = np.abs(r)
    signs = np.where(r >= 0, 1.0, -1.0)
    peak_db = 20 * np.log10(np.maximum(vals, 1e-12))
    cand = ar <= 2.0
    hist_a, _ = np.histogram(ar, bins=ABS_EDGES)
    hist_s, _ = np.histogram(r, bins=SGN_EDGES)
    f = list(hist_a / len(ar)) + list(hist_s / len(r))
    f += _moments(ar) + _moments(r)
    f += [float(np.mean(ar < t)) for t in (.02, .05, .1, .2)]
    for c in (1.0, 1.5, 3.0):
        f += [float(np.mean(np.abs(ar - c) < .02)),
              float(np.mean(np.abs(ar - c) < .05))]
    f += [float(np.mean((ar > 2.0) & (ar < 2.9))),
          float(np.mean(cand)), float(np.mean(ar > 3.0)),
          float(np.mean(signs)),
          float(np.mean(signs[cand])) if cand.any() else 0.0,
          float(np.mean(ar[cand])) if cand.any() else 0.0,
          float(np.mean(ar[signs > 0])) if (signs > 0).any() else 0.0,
          float(np.mean(ar[signs < 0])) if (signs < 0).any() else 0.0,
          float(np.corrcoef(signs, ar)[0, 1]) if np.std(ar) else 0.0]
    # sign runs / transitions / agreement with neighbours
    trans = signs[1:] != signs[:-1]
    f += [float(np.mean(trans)),
          float(len(signs) / (1 + trans.sum()))]
    f += [_ac(signs, lag) for lag in (1, 2, 3, 4, 8)]
    f += [_ac(r, lag) for lag in (1, 2, 3, 4)]
    f += [_ac(ar, lag) for lag in (1, 2, 3, 4)]
    # sign vs local envelope trend (peak dB slope across the pair span)
    trend = peak_db[2:2 * len(r):2] - peak_db[0:2 * len(r) - 2:2] \
        if len(peak_db) >= 2 * len(r) else np.zeros(len(r))
    m = min(len(trend), len(r))
    f += [float(np.corrcoef(signs[:m], trend[:m])[0, 1])
          if m > 4 and np.std(trend[:m]) else 0.0,
          float(np.mean(signs[:m] == np.where(trend[:m] >= 0, 1, -1)))
          if m else 0.0]
    f += _moments(peak_db)[:6]
    return np.array(f, float)


def _mod_spectrum(p, rate_hz, bands):
    """Band-power fractions of a demeaned envelope series."""
    if len(p) < 16 or np.std(p) == 0:
        return [0.0] * (len(bands) + 3)
    q = (p - np.mean(p)) * np.hanning(len(p))
    pw = np.abs(np.fft.rfft(q)) ** 2
    freqs = np.fft.rfftfreq(len(p), d=1.0 / rate_hz)
    tot = pw[1:].sum() + 1e-18
    out = []
    for lo, hi in bands:
        m = (freqs >= lo) & (freqs < hi)
        out.append(float(pw[m].sum() / tot))
    ent = -np.sum((pw[1:] / tot) * np.log(pw[1:] / tot + 1e-18))
    out += [float(freqs[1 + np.argmax(pw[1:])]),
            float(ent / np.log(max(len(pw) - 1, 2))),
            float(pw[1:].max() / tot)]
    return out


def autocorr_feats(x, sr, vals_peak, vals_rms):
    p = 20 * np.log10(np.maximum(vals_peak, 1e-12))
    e = 20 * np.log10(np.maximum(vals_rms, 1e-12))
    crest = p - e
    f = []
    f += [_ac(p, lag) for lag in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 32)]
    f += [_ac(e, lag) for lag in (1, 2, 3, 4, 6, 8, 12, 16)]
    for v in (p, e):
        d = np.diff(v)
        d2 = np.diff(v, 2)
        f += [float(np.std(d)), float(np.mean(np.abs(d))),
              float(np.percentile(np.abs(d), 90)),
              float(np.std(d2)), float(np.mean(np.abs(d2))),
              float(np.mean(np.abs(d2)) / (np.std(v) + 1e-9)),
              _ac(d, 1), _ac(d, 2), _ac(d, 4)]
    f += _moments(crest)[:6] + [_ac(crest, 1), _ac(crest, 2)]
    # modulation spectrum: 100 ms envelope (rate 10 Hz)
    f += _mod_spectrum(e, 10.0, [(0, .5), (.5, 1), (1, 2), (2, 3),
                                  (3, 4), (4, 5.01)])
    f += _mod_spectrum(p, 10.0, [(0, .5), (.5, 1), (1, 2), (2, 3),
                                  (3, 4), (4, 5.01)])
    # 10 ms RMS envelope (rate 100 Hz)
    v10, _ = window_series(x, sr, 10.0, 0.0, "rms")
    e10 = 20 * np.log10(np.maximum(v10, 1e-12))
    d10 = np.diff(e10)
    f += [_ac(e10, lag) for lag in (1, 2, 5, 10, 20)]
    f += [float(np.std(d10)), float(np.mean(np.abs(d10))),
          float(np.percentile(np.abs(d10), 90)),
          float(np.percentile(np.abs(d10), 99)),
          float(np.std(np.diff(e10, 2)))]
    f += _mod_spectrum(e10, 100.0, [(0, 1), (1, 2.5), (2.5, 5), (5, 10),
                                     (10, 20), (20, 50.01)])
    return np.array(f, float)


BANDS_HZ = [(20, 60), (60, 120), (120, 250), (250, 500), (500, 1000),
            (1000, 2000), (2000, 4000), (4000, 8000), (8000, 12000),
            (12000, 16000), (16000, 22050)]


def spectral_feats(x, sr):
    n_fft, hop = 2048, 1024
    if len(x) < n_fft * 4:
        return np.zeros(11 * 3 + 6 * 3 + 8)
    frames = np.lib.stride_tricks.sliding_window_view(x, n_fft)[::hop]
    spec = np.fft.rfft(frames * np.hanning(n_fft), axis=1)
    pw = np.abs(spec) ** 2
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    tot = pw.sum(axis=1) + 1e-18
    centroid = (pw @ freqs) / tot
    flat = np.exp(np.mean(np.log(pw + 1e-18), axis=1)) / \
        (np.mean(pw, axis=1) + 1e-18)
    cum = np.cumsum(pw, axis=1) / tot[:, None]
    roll = freqs[np.argmax(cum >= 0.85, axis=1)]
    band_frac = []
    for lo, hi in BANDS_HZ:
        m = (freqs >= lo) & (freqs < hi)
        band_frac.append(pw[:, m].sum(axis=1) / tot)
    flux = np.sqrt(np.sum(np.diff(np.sqrt(pw), axis=0) ** 2, axis=1)) / \
        (np.sqrt(tot[:-1]) + 1e-18)
    fr_rms_db = 10 * np.log10(np.mean(frames ** 2, axis=1) + 1e-18)
    zcr = np.mean(np.abs(np.diff(np.sign(frames), axis=1)) > 0, axis=1)
    f = []
    for bf in band_frac:
        f += [float(np.mean(bf)), float(np.std(bf)),
              float(np.percentile(bf, 90))]
    for v in (centroid / 1000.0, np.log10(flat + 1e-12), roll / 1000.0,
              fr_rms_db, zcr * 100):
        f += [float(np.mean(v)), float(np.std(v)),
              float(np.percentile(v, 90))]
    f += [float(np.mean(flux)), float(np.std(flux)),
          float(np.percentile(flux, 90)), float(np.percentile(flux, 99)),
          _ac(centroid, 1), _ac(fr_rms_db, 1),
          float(np.mean(np.log10(tot))), float(np.std(np.log10(tot)))]
    return np.array(f, float)


def _ms_log_rms(x, sr, highpass=False):
    y = np.diff(x, prepend=x[:1]) if highpass else x
    n = max(1, int(round(sr / 1000.0)))
    total = len(y) // n
    m = y[:total * n].reshape(total, n)
    return 10 * np.log10(np.mean(m ** 2, axis=1) + 1e-18)


def boundary_feats(x, sr, start_sample=0, offset_ms=0.0, compact=False):
    """Step sizes in 1 ms log-RMS at a 100 ms grid vs off-grid."""
    e = _ms_log_rms(x, sr)
    eh = _ms_log_rms(x, sr, highpass=True)
    start_ms = int(round(start_sample * 1000.0 / sr))
    idx = np.arange(len(e)) + start_ms  # global ms index of each bin
    step = np.abs(np.diff(e, prepend=e[:1]))
    steph = np.abs(np.diff(eh, prepend=eh[:1]))
    phase = (idx - offset_ms) % 100
    on = phase == 0
    # exclude +-2 ms around grid from baseline
    near = np.isin(phase, [0, 1, 2, 98, 99])
    inner = on & (((idx - offset_ms) // 100) % 2 == 1)  # pair middle
    outer = on & (((idx - offset_ms) // 100) % 2 == 0)  # pair edge

    def stats(v, mask):
        if mask.sum() < 4:
            return [0.0, 0.0, 0.0]
        s = v[mask]
        return [float(np.mean(s)), float(np.percentile(s, 90)),
                float(np.mean(s > 3.0))]

    f = []
    for v in (step, steph):
        base = stats(v, ~near)
        for mask in (on, inner, outer):
            s = stats(v, mask)
            f += s + [s[0] - base[0], s[1] - base[1]]
        f += base
    if compact:
        return np.array(f[:10], float)
    # signed boundary steps: alternation across consecutive boundaries
    signed = np.diff(e, prepend=e[:1])[on]
    f += [float(np.mean(signed)), float(np.std(signed)),
          _ac(signed, 1), _ac(signed, 2),
          float(np.mean(np.abs(signed) > 1.0)),
          float(np.mean(np.abs(signed) > 6.0))]
    return np.array(f, float)


def xchan_feats(L, R, sr):
    vpL, _ = window_series(L, sr, 100.0, 0.0, "peak")
    vpR, _ = window_series(R, sr, 100.0, 0.0, "peak")
    vrL, _ = window_series(L, sr, 100.0, 0.0, "rms")
    vrR, _ = window_series(R, sr, 100.0, 0.0, "rms")
    m = min(len(vpL), len(vpR), len(vrL), len(vrR))
    vpL, vpR, vrL, vrR = vpL[:m], vpR[:m], vrL[:m], vrR[:m]
    pL = 20 * np.log10(np.maximum(vpL, 1e-12))
    pR = 20 * np.log10(np.maximum(vpR, 1e-12))
    rL, okL = pair_ratios(vpL)
    rR, okR = pair_ratios(vpR)
    k = min(len(rL), len(rR))
    rL, rR = rL[:k], rR[:k]
    sL, sR = rL >= 0, rR >= 0
    candL, candR = np.abs(rL) <= 2.0, np.abs(rR) <= 2.0
    both = candL & candR
    # width series from window energies
    f = [
        float(np.corrcoef(pL, pR)[0, 1]) if np.std(pL) and np.std(pR) else 0,
        float(np.mean(np.abs(pL - pR))), float(np.std(pL - pR)),
        _ac(pL - pR, 1), _ac(pL - pR, 2),
        float(np.mean(sL == sR)),
        float(np.mean(sL[both] == sR[both])) if both.any() else 0.0,
        float(np.mean(sL[candL] == sR[candL])) if candL.any() else 0.0,
        float(np.mean(sL[candR] == sR[candR])) if candR.any() else 0.0,
        float(np.mean(both)), float(np.mean(candL == candR)),
        float(np.corrcoef(rL, rR)[0, 1]) if np.std(rL) and np.std(rR) else 0,
        float(np.mean(np.abs(rL - rR))), float(np.std(rL - rR)),
        float(np.corrcoef(np.abs(rL), np.abs(rR))[0, 1])
        if np.std(np.abs(rL)) and np.std(np.abs(rR)) else 0,
    ]
    # sample-level correlation / side-mid
    n = min(len(L), len(R))
    l, r = L[:n], R[:n]
    mid, side = (l + r) / 2, (l - r) / 2
    f += [float(np.corrcoef(l, r)[0, 1]) if np.std(l) and np.std(r) else 0,
          float(10 * np.log10((np.mean(side ** 2) + 1e-18) /
                              (np.mean(mid ** 2) + 1e-18))),
          float(10 * np.log10((np.mean(r ** 2) + 1e-18) /
                              (np.mean(l ** 2) + 1e-18)))]
    # per-window width from exact energies
    win = int(round(sr * 0.1))
    tw = n // win
    mw = mid[:tw * win].reshape(tw, win)
    sw = side[:tw * win].reshape(tw, win)
    W = 10 * np.log10((np.mean(sw ** 2, axis=1) + 1e-18) /
                      (np.mean(mw ** 2, axis=1) + 1e-18))
    dw, _ = pair_ratios(np.sqrt(np.maximum(
        np.mean(sw ** 2, axis=1), 1e-18)) /
        np.sqrt(np.maximum(np.mean(mw ** 2, axis=1), 1e-18)))
    f += _moments(W)[:6] + [_ac(W, 1), _ac(W, 2),
                            float(np.std(np.diff(W))),
                            float(np.mean(np.abs(dw) < 0.1)),
                            float(np.mean(np.abs(dw) <= 2.0))]
    # 10 ms envelope correlation
    eL, _ = window_series(L, sr, 10.0, 0.0, "rms")
    eR, _ = window_series(R, sr, 10.0, 0.0, "rms")
    mm = min(len(eL), len(eR))
    lL = 20 * np.log10(np.maximum(eL[:mm], 1e-12))
    lR = 20 * np.log10(np.maximum(eR[:mm], 1e-12))
    f += [float(np.corrcoef(lL, lR)[0, 1])
          if np.std(lL) and np.std(lR) else 0,
          float(np.mean(np.abs(lL - lR))), float(np.std(lL - lR)),
          _ac(lL - lR, 1), _ac(lL - lR, 10)]
    return np.array(f, float)


UNKNOWN_GEOMS = [
    # name, win_ms, offset_ms, stat, pair_phase_flip
    ("win50", 50.0, 0.0, "peak", False),
    ("win80", 80.0, 0.0, "peak", False),
    ("win125", 125.0, 0.0, "peak", False),
    ("win200", 200.0, 0.0, "peak", False),
    ("off25", 100.0, 25.0, "peak", False),
    ("off50", 100.0, 50.0, "peak", False),
    ("rms100", 100.0, 0.0, "rms", False),
    ("phaseflip", 100.0, 100.0, "peak", True),
]


def segment_feature_groups(x_stereo, sr, start_sample):
    """x_stereo: (n,2) segment. Returns dict group -> 1d array."""
    groups = {}
    per = {"ratio": [], "autocorr": [], "spectral": [], "boundary": []}
    unk = {g[0]: [] for g in UNKNOWN_GEOMS}
    unk_bound = []
    for ch in (0, 1):
        x = x_stereo[:, ch]
        vp, _ = window_series(x, sr, 100.0, 0.0, "peak")
        vr, _ = window_series(x, sr, 100.0, 0.0, "rms")
        per["ratio"].append(ratio_feats(vp))
        per["autocorr"].append(autocorr_feats(x, sr, vp, vr))
        per["spectral"].append(spectral_feats(x, sr))
        per["boundary"].append(boundary_feats(x, sr, start_sample))
        for name, win, off, stat, _flip in UNKNOWN_GEOMS:
            v, _ = window_series(x, sr, win, off, stat)
            vr_g, _ = window_series(x, sr, win, off, "rms")
            unk[name].append(np.concatenate(
                [ratio_feats(v),
                 autocorr_feats(x, sr, v if stat == "peak" else vp,
                                vr_g)[:24]]))
        for off in (25.0, 50.0, 75.0):
            unk_bound.append(boundary_feats(x, sr, start_sample,
                                            offset_ms=off, compact=True))
    for k, parts in per.items():
        groups[k] = np.concatenate(parts)
    groups["xchan"] = xchan_feats(x_stereo[:, 0], x_stereo[:, 1], sr)
    for name, parts in unk.items():
        groups[f"unk_{name}"] = np.concatenate(parts)
    groups["unk_boundary"] = np.concatenate(unk_bound)
    return groups


def extract_all(x_stereo, sr):
    """Returns {scale: {group: (n_seg, dim)}} for seg30 and whole."""
    seg_n = int(SEG_S * sr)
    out = {"seg30": {}, "whole": {}}
    rows = []
    for s in range(0, len(x_stereo) - seg_n + 1, seg_n):
        rows.append(segment_feature_groups(
            x_stereo[s:s + seg_n], sr, s))
    for g in rows[0]:
        out["seg30"][g] = np.vstack([r[g] for r in rows])
    whole = segment_feature_groups(x_stereo, sr, 0)
    for g, v in whole.items():
        out["whole"][g] = v[None, :]
    return out


# ---------------------------------------------------------------- embedding
def embed_config(x, sr, config):
    import deathstar as ds
    preset = config.split("_")[0]
    cfg = ds.resolve_config({"preset": preset})
    if config.endswith("_perchan"):
        y = np.zeros_like(x)
        dec = []
        for ch in (0, 1):
            mono = x[:, ch:ch + 1].copy()
            ych = ds.diff_encode(mono, sr, PAYLOADS_PC[ch],
                                 KEYS_PC[ch], cfg)
            y[:, ch:ch + 1] = ych
            dec.append(bool(ds.diff_decode(
                y[:, ch:ch + 1], sr, KEYS_PC[ch], cfg)
                == PAYLOADS_PC[ch]))
        return y, dec
    y = ds.diff_encode(x.copy(), sr, PAYLOAD_ST, KEY_ST, cfg)
    dec = [bool(ds.diff_decode(y, sr, KEY_ST, cfg) == PAYLOAD_ST)]
    return y, dec


def track_job(job):
    setname, slug = job
    import rancor as R
    corpus = SETS[setname][0]
    sr, x = R.load(os.path.join(corpus, slug + ".wav"))
    if x.ndim == 1:
        x = x[:, None]
    info = {"set": setname, "slug": slug, "sr": int(sr),
            "duration_s": round(len(x) / sr, 1), "configs": {}}
    feats = {"clean": extract_all(x, sr)}
    for config in CONFIGS:
        try:
            y, dec = embed_config(x, sr, config)
            null = float(20 * np.log10(
                np.sqrt(np.mean((y - x) ** 2)) /
                (np.sqrt(np.mean(x ** 2)) + 1e-18)))
            info["configs"][config] = {"decode": dec, "null_db": null}
            feats[config] = extract_all(y, sr)
        except Exception as exc:
            info["configs"][config] = {
                "decode": [False], "error": f"{type(exc).__name__}: {exc}"}
    return job, info, feats


# ---------------------------------------------------------------- classifiers
def make_clf(name, seed=20261215):
    from sklearn.ensemble import (ExtraTreesClassifier,
                                  HistGradientBoostingClassifier,
                                  RandomForestClassifier)
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    if name == "logreg":
        return make_pipeline(StandardScaler(),
                             LogisticRegression(C=1.0, max_iter=3000))
    if name == "rf":
        return RandomForestClassifier(
            n_estimators=400, min_samples_leaf=2, max_features="sqrt",
            n_jobs=1, random_state=seed)
    if name == "extratrees":
        return ExtraTreesClassifier(
            n_estimators=400, min_samples_leaf=2, max_features="sqrt",
            n_jobs=1, random_state=seed)
    if name == "hgb":
        return HistGradientBoostingClassifier(
            max_iter=300, learning_rate=0.05, max_depth=3,
            min_samples_leaf=10, l2_regularization=1.0,
            random_state=seed)
    raise ValueError(name)


CLFS = ["logreg", "rf", "extratrees", "hgb"]


def auc_score(scores, labels):
    from sklearn.metrics import roc_auc_score
    if len(np.unique(labels)) < 2:
        return float("nan")
    return float(roc_auc_score(labels, scores))


def loto(clean, emb, tracks, clf_name, seed=20261215):
    per, scores = {}, {}
    for held in tracks:
        rest = [t for t in tracks if t != held]
        Xtr = np.vstack([clean[t] for t in rest] + [emb[t] for t in rest])
        ytr = np.array([0] * sum(len(clean[t]) for t in rest) +
                       [1] * sum(len(emb[t]) for t in rest))
        Xtr = np.nan_to_num(Xtr, nan=0.0, posinf=0.0, neginf=0.0)
        clf = make_clf(clf_name, seed)
        clf.fit(Xtr, ytr)
        Xte = np.nan_to_num(np.vstack([clean[held], emb[held]]),
                            nan=0.0, posinf=0.0, neginf=0.0)
        yte = np.array([0] * len(clean[held]) + [1] * len(emb[held]))
        if hasattr(clf, "predict_proba"):
            s = clf.predict_proba(Xte)[:, 1]
        else:
            s = clf.decision_function(Xte)
        per[held] = auc_score(s, yte)
        scores[held] = (s, yte)
    all_s = np.concatenate([scores[t][0] for t in tracks])
    all_y = np.concatenate([scores[t][1] for t in tracks])
    return {"auc_pooled": auc_score(all_s, all_y),
            "auc_per_track_mean": float(np.mean(list(per.values()))),
            "per_track": per}, scores


def cluster_ci(scores, tracks, reps=4000, seed=20261215):
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(reps):
        pick = rng.choice(len(tracks), size=len(tracks), replace=True)
        s = np.concatenate([scores[tracks[i]][0] for i in pick])
        y = np.concatenate([scores[tracks[i]][1] for i in pick])
        vals.append(auc_score(s, y))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return [float(lo), float(hi)]


FEATURE_SETS = {
    "ratio": ["ratio"],
    "autocorr": ["autocorr"],
    "spectral": ["spectral"],
    "boundary": ["boundary"],
    "xchan": ["xchan"],
    "ratio+autocorr": ["ratio", "autocorr"],
    "nonratio": ["spectral", "boundary", "xchan"],
    "all_known": ["ratio", "autocorr", "spectral", "boundary", "xchan"],
    "unk_win50": ["unk_win50"],
    "unk_win80": ["unk_win80"],
    "unk_win125": ["unk_win125"],
    "unk_win200": ["unk_win200"],
    "unk_off25": ["unk_off25"],
    "unk_off50": ["unk_off50"],
    "unk_rms100": ["unk_rms100"],
    "unk_phaseflip": ["unk_phaseflip"],
    "unk_boundary": ["unk_boundary"],
    "unk_all": [f"unk_{g[0]}" for g in UNKNOWN_GEOMS] + ["unk_boundary"],
    "all+unk": ["ratio", "autocorr", "spectral", "boundary", "xchan"]
               + [f"unk_{g[0]}" for g in UNKNOWN_GEOMS] + ["unk_boundary"],
}


def assemble(feats_by_track, config, scale, groups, tracks):
    clean, emb = {}, {}
    for t in tracks:
        clean[t] = np.hstack([feats_by_track[t]["clean"][scale][g]
                              for g in groups])
        emb[t] = np.hstack([feats_by_track[t][config][scale][g]
                            for g in groups])
    return clean, emb


def clf_job(args):
    (feats_by_track, config, scale, setname, clf_name, tracks,
     want_ci) = args
    clean, emb = assemble(feats_by_track, config, scale,
                          FEATURE_SETS[setname], tracks)
    res, scores = loto(clean, emb, tracks, clf_name)
    res["dim"] = int(clean[tracks[0]].shape[1])
    res["n_segments"] = int(sum(len(clean[t]) for t in tracks))
    if want_ci:
        res["ci95_cluster_bootstrap"] = cluster_ci(scores, tracks)
    return (config, scale, setname, clf_name), res


def main():
    t0 = time.time()
    os.makedirs(CACHE, exist_ok=True)
    cache_path = os.path.join(CACHE, "features.npz")
    meta_path = os.path.join(CACHE, "meta.json")
    if os.path.exists(cache_path) and os.environ.get("STEG_STRONG_REUSE"):
        print("reusing cache", cache_path, flush=True)
        data = np.load(cache_path)
        feats_by_track = {}
        for key in data.files:
            setname, slug, config, scale, group = key.split("|")
            t = f"{setname}:{slug}"
            feats_by_track.setdefault(t, {}).setdefault(
                config, {}).setdefault(scale, {})[group] = data[key]
        with open(meta_path) as fh:
            infos = json.load(fh)
    else:
        infos, feats_by_track = {}, {}
        with ProcessPoolExecutor(max_workers=6) as pool:
            futs = {pool.submit(track_job, j): j for j in TRACKS}
            for fut in as_completed(futs):
                job, info, feats = fut.result()
                t = f"{job[0]}:{job[1]}"
                infos[t] = info
                feats_by_track[t] = feats
                print(t, info["duration_s"], "s",
                      {c: v.get("decode") for c, v in
                       info["configs"].items()}, flush=True)
        flat = {}
        for t, by_cfg in feats_by_track.items():
            setname, slug = t.split(":", 1)
            for config, by_scale in by_cfg.items():
                for scale, by_group in by_scale.items():
                    for group, arr in by_group.items():
                        flat[f"{setname}|{slug}|{config}|{scale}|{group}"] \
                            = arr
        np.savez_compressed(cache_path, **flat)
        with open(meta_path, "w") as fh:
            json.dump(infos, fh, indent=1)

    tracks_all = [f"{s}:{t}" for s, t in TRACKS]
    usable = {}
    for config in CONFIGS:
        usable[config] = [t for t in tracks_all
                          if all(infos[t]["configs"].get(config, {})
                                 .get("decode", [False]))]
        print(config, "decode-ok tracks", len(usable[config]),
              "dropped", [t for t in tracks_all
                          if t not in usable[config]], flush=True)

    jobs = []
    # primary + exploratory, seg30, darthvader both configs, all sets/clfs
    for config in ("darthvader_perchan", "darthvader_stereo"):
        for setname in FEATURE_SETS:
            for clf_name in CLFS:
                want_ci = setname in ("all_known", "xchan", "ratio",
                                      "unk_all")
                jobs.append((feats_by_track, config, "seg30", setname,
                             clf_name, usable[config], want_ci))
    # whole-track secondary, darthvader, key sets
    for config in ("darthvader_perchan", "darthvader_stereo"):
        for setname in ("ratio", "autocorr", "xchan", "boundary",
                        "all_known", "unk_all"):
            for clf_name in CLFS:
                jobs.append((feats_by_track, config, "whole", setname,
                             clf_name, usable[config],
                             setname == "all_known"))
    # stormtrooper positive control, seg30
    for config in ("stormtrooper_perchan", "stormtrooper_stereo"):
        for setname in ("ratio", "xchan", "all_known", "unk_all",
                        "spectral", "boundary"):
            for clf_name in CLFS:
                jobs.append((feats_by_track, config, "seg30", setname,
                             clf_name, usable[config], False))

    results = {}
    with ProcessPoolExecutor(max_workers=12) as pool:
        futs = {pool.submit(clf_job, j): j for j in jobs}
        done = 0
        for fut in as_completed(futs):
            key, res = fut.result()
            results["|".join(key)] = res
            done += 1
            if done % 10 == 0 or done == len(jobs):
                print(f"clf {done}/{len(jobs)}", flush=True)

    # permutation null: swap clean/emb labels per track at random,
    # all_known seg30, logreg + hgb, both darthvader configs, 12 reps
    perm = {}
    rng = np.random.default_rng(20261215)
    for config in ("darthvader_perchan", "darthvader_stereo"):
        tracks = usable[config]
        clean, emb = assemble(feats_by_track, config, "seg30",
                              FEATURE_SETS["all_known"], tracks)
        for clf_name in ("logreg", "hgb"):
            vals = []
            for rep in range(12):
                swap = {t: bool(rng.integers(0, 2)) for t in tracks}
                c2 = {t: (emb[t] if swap[t] else clean[t]) for t in tracks}
                e2 = {t: (clean[t] if swap[t] else emb[t]) for t in tracks}
                res, _ = loto(c2, e2, tracks, clf_name,
                              seed=20261215 + rep)
                vals.append(res["auc_pooled"])
            perm[f"{config}|{clf_name}"] = {
                "reps": vals, "mean": float(np.mean(vals)),
                "sd": float(np.std(vals)),
                "min": float(np.min(vals)), "max": float(np.max(vals))}
            print("perm", config, clf_name,
                  round(float(np.mean(vals)), 3),
                  round(float(np.std(vals)), 3), flush=True)

    out = {
        "question": "stronger steganalysis vs darthvader per-channel "
                    "+ stereo",
        "tracks": infos,
        "usable_tracks": usable,
        "feature_sets": FEATURE_SETS,
        "classifiers": CLFS,
        "results": results,
        "permutation_null_all_known_seg30": perm,
        "wall_s": round(time.time() - t0, 1),
    }
    dst = os.path.join(BASE, "steganalysis-strong-results.json")
    with open(dst, "w") as fh:
        json.dump(out, fh, indent=1)
    for config in CONFIGS:
        for setname in ("ratio", "xchan", "all_known", "unk_all"):
            row = {c: round(results[f"{config}|seg30|{setname}|{c}"]
                            ["auc_pooled"], 3) for c in CLFS
                   if f"{config}|seg30|{setname}|{c}" in results}
            print(config, setname, row, flush=True)
    print("wrote", dst, "wall", out["wall_s"])


if __name__ == "__main__":
    main()
