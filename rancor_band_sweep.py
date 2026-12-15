#!/usr/bin/env python3
"""Rancor band-count sweep: how many width bands before it breaks?

Multiband generalization of rancor.py. Complementary zero-phase crossover:
band0 = LP(c1, x); remainder = x - band0; band1 = LP(c2, remainder); ...
Bands sum to the original exactly. LP = 2nd-order Butterworth filtfilt
(24 dB/oct magnitude, zero phase). Crossovers are the interior points of
a log grid 100 Hz..16 kHz with B+1 points.

Per band: W = 10log10(E_side/E_mid) per 100 ms window, differential sign
bit, candidates |dW|<=2 dB above gain-invariant floor, density 1/2 keyed
selection, jabba (forced +/-1 dB, uniform chaff) or bobafett (+ guard
2<|dW|<=3 pushed to 3 dB, tuned-Markov chaff). Payload frame bits occupy
the first selected slots concatenated band-major; chaff fills the rest.
Verify-and-repair measures the re-filtered stego (band leakage included),
damping 0.85, tolerance 0.1 dB on target pairs, candidate-set stability
required for success.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rancor as R

KEY = b"rebellion-key"
PAYLOAD = b"Death Star plans!!"
MAX_ITERS = int(os.environ.get("RANCOR_MAX_ITERS", "40"))
DAMPING = float(os.environ.get("RANCOR_DAMPING", "0.85"))
TOL = 0.1


FLOOR_HZ = float(os.environ.get("RANCOR_FLOOR_HZ", "100"))
UNTOUCHED_LOW = os.environ.get("RANCOR_UNTOUCHED_LOW") == "1"


def crossovers(nbands):
    if nbands == 1:
        return []
    return list(np.geomspace(FLOOR_HZ, 16000.0, nbands + 1)[1:-1])


def n_components(nbands):
    return nbands + 1 if UNTOUCHED_LOW else nbands


def band_edges(nbands, sr):
    cs = crossovers(nbands)
    if UNTOUCHED_LOW:
        edges = [0.0, FLOOR_HZ] + cs + [sr / 2.0]
    else:
        edges = [0.0] + cs + [sr / 2.0]
    return list(zip(edges[:-1], edges[1:]))


_SOS = {}
def _sos(c, sr):
    if (c, sr) not in _SOS:
        _SOS[(c, sr)] = butter(int(os.environ.get("RANCOR_ORDER","2")), c, btype="low", fs=sr, output="sos")
    return _SOS[(c, sr)]


def split_iter(sig, sr, nbands):
    if nbands == 1 and not UNTOUCHED_LOW:
        yield sig.copy()
        return
    rem = sig.copy()
    if UNTOUCHED_LOW:
        lo = sosfiltfilt(_sos(FLOOR_HZ, sr), rem)
        yield lo
        rem = rem - lo
    for c in crossovers(nbands):
        lo = sosfiltfilt(_sos(c, sr), rem)
        yield lo
        rem = rem - lo
    yield rem


def split_bands(sig, sr, nbands):
    return list(split_iter(sig, sr, nbands))


class Track:
    def __init__(self, path):
        self.sr, x = R.load(path)
        self.x = x
        self.mid = (x[:, 0] + x[:, 1]) / 2.0
        self.side = (x[:, 0] - x[:, 1]) / 2.0
        self.n = int(round(self.sr * R.WIN_MS / 1000.0))
        self.total = len(x) // self.n
        self.pairs = self.total // 2

    def window_energy(self, sig):
        y = sig[:self.total * self.n].reshape(self.total, self.n)
        return np.mean(y ** 2, axis=1)


def measure_bands(tr, side_sig, nbands, mid_energy_bands):
    """Per-band W, dW from a (possibly modified) side signal."""
    out = []
    for b, comp in enumerate(split_iter(side_sig, tr.sr, nbands)):
        e_side = tr.window_energy(comp)
        e_mid = mid_energy_bands[b]
        W = 10.0 * np.log10((e_side + 1e-18) / (e_mid + 1e-18))
        out.append((W, R.pair_dw(W), np.sqrt(e_mid), np.sqrt(e_side)))
    return out


def envelope(gains_db, tr, xfade_ms=10.0):
    xf = max(2, int(round(tr.sr * xfade_ms / 1000.0)))
    g = np.repeat(gains_db, tr.n)[:tr.total * tr.n].astype(np.float64)
    t = (np.arange(xf) + 0.5) / xf
    ramp = 0.5 - 0.5 * np.cos(np.pi * t)
    starts = np.arange(1, tr.total) * tr.n - xf // 2
    idx = starts[:, None] + np.arange(xf)[None, :]
    ok = (starts >= 0) & (starts + xf <= tr.total * tr.n)
    idx = idx[ok]
    g[idx] = (gains_db[:-1][ok, None] * (1 - ramp)[None, :]
              + gains_db[1:][ok, None] * ramp[None, :])
    return 10.0 ** (g / 20.0)


def setup(tr, nbands):
    mid_energy = [tr.window_energy(m)
                  for m in split_iter(tr.mid, tr.sr, nbands)]
    side_bands = [c.astype(np.float32)
                  for c in split_iter(tr.side, tr.sr, nbands)]
    mid_bands = None
    meas = measure_bands(tr, tr.side, nbands, mid_energy)
    bands = []
    for b in range(n_components(nbands)):
        W, dw, mid_rms, side_rms = meas[b]
        valid = R.valid_windows(mid_rms, side_rms)
        if UNTOUCHED_LOW and b == 0:
            bands.append(dict(W=W, dw=dw, valid=valid, cand=[], sel=[],
                              inactive=True))
            continue
        cand = R.candidates(dw, valid)
        sel = [cand[i] for i in R.select_indices(
            KEY, len(cand), R.DENSITY_DEN, b"rancor-select-%d" % b)]
        bands.append(dict(W=W, dw=dw, valid=valid, cand=cand, sel=sel))
    return mid_bands, side_bands, mid_energy, bands


def encode(tr, nbands, preset="jabba"):
    mid_bands, side_bands, mid_energy, bands = setup(tr, nbands)
    bits = R.frame_bits(PAYLOAD)
    capacity = sum(len(b["sel"]) for b in bands)
    if len(bits) > capacity:
        raise ValueError(f"capacity {capacity} < {len(bits)}")
    # desired payload bits on first selected slots, band-major
    desired = [dict() for _ in range(n_components(nbands))]
    k = 0
    for b in range(n_components(nbands)):
        for p in bands[b]["sel"]:
            if k < len(bits):
                desired[b][p] = bits[k]
                k += 1
    targets = []
    for b in range(n_components(nbands)):
        if bands[b].get("inactive"):
            targets.append({})
            continue
        dw, cand, valid = bands[b]["dw"], bands[b]["cand"], bands[b]["valid"]
        if preset == "jabba":
            chaff = R.uniform_bits(KEY, tr.pairs, b"rancor-chaff-%d" % b)
        else:
            signs = [1.0 if dw[p] >= 0 else -1.0 for p in cand]
            chaff = R.markov_bits(KEY, tr.pairs, b"rancor-chaff-tuned-%d" % b,
                                  R.tuned_p_stay(signs))
        target = {}
        for p in cand:
            want = desired[b].get(p, chaff[p])
            target[p] = 1.0 if want else -1.0
        if preset == "bobafett":
            for p in range(tr.pairs):
                if R.CAND_DB < abs(dw[p]) <= R.GUARD_DB \
                        and valid[2 * p] and valid[2 * p + 1]:
                    target[p] = R.GUARD_DB if dw[p] >= 0 else -R.GUARD_DB
        targets.append(target)

    gains = [np.zeros(tr.total) for _ in range(n_components(nbands))]
    component_mode = os.environ.get("RANCOR_MEASURE") == "component"
    cand_sets = [set(b["cand"]) for b in bands]
    converged = False
    iters = 0
    side_stego = tr.side.copy()
    for it in range(MAX_ITERS):
        iters = it + 1
        side_stego = np.zeros_like(tr.side)
        for b in range(n_components(nbands)):
            env = np.ones(len(tr.side))
            env[:tr.total * tr.n] = envelope(gains[b], tr)
            side_stego += side_bands[b] * env
        if component_mode:
            meas = []
            for b in range(n_components(nbands)):
                env = np.ones(len(tr.side))
                env[:tr.total * tr.n] = envelope(gains[b], tr)
                comp = side_bands[b].astype(np.float64) * env
                e_side = tr.window_energy(comp)
                W = 10.0 * np.log10((e_side + 1e-18) /
                                    (mid_energy[b] + 1e-18))
                meas.append((W, R.pair_dw(W), np.sqrt(mid_energy[b]),
                             np.sqrt(e_side)))
        else:
            meas = measure_bands(tr, side_stego, nbands, mid_energy)
        any_fix = False
        for b in range(n_components(nbands)):
            if bands[b].get("inactive"):
                continue
            _, dw2, mid_rms2, side_rms2 = meas[b]
            valid2 = R.valid_windows(mid_rms2, side_rms2)
            cand2 = set(R.candidates(dw2, valid2))
            fix = {}
            for p, t in targets[b].items():
                if abs(dw2[p] - t) > TOL:
                    fix[p] = t
            for p, want in desired[b].items():
                if (1 if dw2[p] >= 0 else 0) != want and p not in fix:
                    fix[p] = 1.0 if want else -1.0
            for p in cand2 ^ cand_sets[b]:
                if p not in fix and p not in targets[b]:
                    fix[p] = bands[b]["dw"][p]
            if fix:
                any_fix = True
                for p, t in fix.items():
                    adj = DAMPING * (t - dw2[p]) / 2.0
                    adj_cap = float(os.environ.get("RANCOR_ADJ_CAP", "inf"))
                    adj = float(np.clip(adj, -adj_cap, adj_cap))
                    gains[b][2 * p] += adj
                    gains[b][2 * p + 1] -= adj
                    gain_cap = float(os.environ.get("RANCOR_GAIN_CAP", "inf"))
                    gains[b][2 * p] = np.clip(gains[b][2 * p],
                                              -gain_cap, gain_cap)
                    gains[b][2 * p + 1] = np.clip(gains[b][2 * p + 1],
                                                  -gain_cap, gain_cap)
        if not any_fix:
            converged = True
            break
    # final render + decode check
    side_stego = np.zeros_like(tr.side)
    for b in range(n_components(nbands)):
        env = np.ones(len(tr.side))
        env[:tr.total * tr.n] = envelope(gains[b], tr)
        side_stego += side_bands[b] * env
    out = np.empty_like(tr.x)
    out[:, 0] = tr.mid + side_stego
    out[:, 1] = tr.mid - side_stego
    dec, errors, drift = decode_signal(tr, out, nbands, mid_energy)
    null = 20 * np.log10(np.sqrt(np.mean((out - tr.x) ** 2)) /
                         (np.sqrt(np.mean(tr.x ** 2)) + 1e-18))
    info = dict(
        nbands=nbands, preset=preset, floor_hz=FLOOR_HZ, untouched_low=UNTOUCHED_LOW, order=int(os.environ.get("RANCOR_ORDER","2")), capacity=int(capacity),
        candidates=[len(b["cand"]) for b in bands],
        pairs=int(tr.pairs), null_db=float(null),
        peak_dbfs=float(20 * np.log10(np.max(np.abs(out)) + 1e-18)),
        repair_iters=int(iters), converged=bool(converged),
        decode_ok=bool(dec == PAYLOAD), bit_errors=int(errors),
        cand_drift=int(drift),
        max_side_gain_db=float(max(np.max(np.abs(g)) for g in gains)),
        edges=[[float(a), float(b)] for a, b in band_edges(nbands, tr.sr)],
        band_W_median=[float(np.median(b["W"])) for b in bands],
        band_cand_frac=[len(b["cand"]) / tr.pairs for b in bands],
        band_capacity=[len(b["sel"]) for b in bands],
    )
    return out, info


def decode_signal(tr, x, nbands, mid_energy=None):
    side = (x[:, 0] - x[:, 1]) / 2.0
    if mid_energy is None:
        mid = (x[:, 0] + x[:, 1]) / 2.0
        mid_energy = [tr.window_energy(m)
                      for m in split_iter(mid, tr.sr, nbands)]
    meas = measure_bands(tr, side, nbands, mid_energy)
    bits_out = []
    drift = 0
    orig = None
    for b in range(n_components(nbands)):
        if UNTOUCHED_LOW and b == 0:
            continue
        W, dw, mid_rms, side_rms = meas[b]
        valid = R.valid_windows(mid_rms, side_rms)
        cand = R.candidates(dw, valid)
        sel = [cand[i] for i in R.select_indices(
            KEY, len(cand), R.DENSITY_DEN, b"rancor-select-%d" % b)]
        bits_out.extend(1 if dw[p] >= 0 else 0 for p in sel)
    payload = R.unframe(bits_out)
    frame = R.frame_bits(PAYLOAD)
    errors = sum(g != f for g, f in zip(bits_out[:len(frame)], frame))
    return payload, errors, drift


def mp3_roundtrip(tr, x, nbands):
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "in.wav")
        mp3 = os.path.join(td, "in.mp3")
        dec = os.path.join(td, "out.wav")
        wavfile.write(src, tr.sr, x.astype(np.float32))
        subprocess.run([os.environ.get("FFMPEG", "ffmpeg"), "-y", "-v", "error", "-i", src,
                        "-codec:a", "libmp3lame", "-b:a", "320k", mp3],
                       check=True)
        subprocess.run([os.environ.get("FFMPEG", "ffmpeg"), "-y", "-v", "error", "-i", mp3,
                        "-codec:a", "pcm_f32le", dec], check=True)
        sr2, y = R.load(dec)
        from scipy.signal import fftconvolve
        a = (y[:tr.sr * 10, 0] + y[:tr.sr * 10, 1])
        b = (tr.x[:tr.sr * 10, 0] + tr.x[:tr.sr * 10, 1])[::-1]
        corr = fftconvolve(a, b, mode="full")
        lag = int(np.argmax(corr) - (len(b) - 1))  # y index = x index + lag
        seg = y[max(0, lag):max(0, lag) + len(tr.x)]
        if len(seg) < len(tr.x):
            seg = np.pad(seg, ((0, len(tr.x) - len(seg)), (0, 0)))
        best = (0.0, lag, seg)
        payload, errors, _ = decode_signal(tr, best[2], nbands)
        return dict(mp3_ok=bool(payload == PAYLOAD),
                    mp3_bit_errors=int(errors), mp3_offset=int(best[1]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracks", nargs="+", required=True)
    ap.add_argument("--bands", nargs="+", type=int,
                    default=[1, 2, 3, 4, 6, 8, 12, 16])
    ap.add_argument("--mp3-bands", nargs="+", type=int, default=[4, 8, 12])
    ap.add_argument("--out", default="rancor-band-count-results.json")
    ap.add_argument("--presets", nargs="+", default=["jabba", "bobafett"])
    ap.add_argument("--render", default=None,
                    help="dir to write sabrina 8/12-band jabba wavs")
    args = ap.parse_args()
    results = {}
    for path in args.tracks:
        name = os.path.basename(path).replace(".wav", "")
        tr = Track(path)
        results[name] = {}
        for nb in (args.bands if "jabba" in args.presets else []):
            try:
                out, info = encode(tr, nb, "jabba")
            except Exception as e:
                info = dict(nbands=nb, preset="jabba", error=str(e))
                out = None
            results[name][f"jabba-{nb}"] = info
            print(name, "jabba", nb, {k: info.get(k) for k in
                  ("capacity", "null_db", "repair_iters", "converged",
                   "decode_ok", "bit_errors", "error")}, flush=True)
            with open(args.out, "w") as f:
                json.dump(results, f, indent=1)
            if args.render and "sabrina" in name and nb in tuple(int(v) for v in os.environ.get("RANCOR_RENDER_BANDS","8,12").split(",")) \
                    and out is not None and info.get("decode_ok"):
                os.makedirs(args.render, exist_ok=True)
                p = os.path.join(args.render,
                                 f"sabrina-premaster-jabba-{nb}band-floor{int(FLOOR_HZ)}.wav")
                wavfile.write(p, tr.sr, out.astype(np.float32))
                print("rendered", p, flush=True)
        for nb in (args.mp3_bands if "bobafett" in args.presets else []):
            try:
                out, info = encode(tr, nb, "bobafett")
                info.update(mp3_roundtrip(tr, out, nb))
            except Exception as e:
                info = dict(nbands=nb, preset="bobafett", error=str(e))
            results[name][f"bobafett-{nb}"] = info
            print(name, "bobafett", nb, {k: info.get(k) for k in
                  ("capacity", "null_db", "repair_iters", "converged",
                   "decode_ok", "mp3_ok", "mp3_bit_errors", "error")},
                  flush=True)
            with open(args.out, "w") as f:
                json.dump(results, f, indent=1)
    with open(args.out, "w") as f:
        json.dump(results, f, indent=1)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
