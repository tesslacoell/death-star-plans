#!/usr/bin/env python3
"""FFT/amplitude-band dynamics probe (Tess idea 2026-12-14).

Per-frequency-band amplitude dynamics: complementary zero-phase crossover
split (Butterworth order 4, cascaded-residual, sums exactly), per band
per 100 ms window statistic A = 10log10(E_L + E_R). Differential bit =
which adjacent window is louder in that band. Candidates |dA|<=2 dB
forced to +/-1.0 dB (jabba-equivalent), uniform chaff on all candidates,
keyed selection density 1/2, framing magic+len+payload+CRC32 (rancor
helpers). Embedding: per-band gain envelope applied equally to every channel's
band components (stereo width preserved; mono files embed natively in
the single channel), analytic component-domain
initial solve, then verify-and-repair measuring the re-split summed
signal (coupling/leakage included, damping 0.85, tol 0.1 dB,
candidate-set stability required).

Modes: floor250 = bands split 250 Hz..16 kHz, below-250 component
untouched; full = bands split 20 Hz..16 kHz, no untouched component.
"""
import argparse, json, os, subprocess, sys, tempfile, time
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt, fftconvolve

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rancor as R

KEY = b"rebellion-key"
PAYLOAD = b"Death Star plans!!"
ORDER = int(os.environ.get("FFTBAND_ORDER", "4"))
MAX_ITERS = int(os.environ.get("FFTBAND_MAX_ITERS", "30"))
DAMPING = 0.85
TOL = 0.1
MAGIC = b"FB1"

def frame_bits(payload):
    import struct, zlib
    data = MAGIC + struct.pack(">H", len(payload)) + payload + struct.pack(">I", zlib.crc32(payload))
    return [(b >> j) & 1 for b in data for j in range(7, -1, -1)]

def unframe(bits):
    import struct, zlib
    by = bytearray()
    for i in range(0, len(bits) - 7, 8):
        v = 0
        for j in range(8): v = (v << 1) | bits[i + j]
        by.append(v)
    if bytes(by[:3]) != MAGIC or len(by) < 9: return None
    ln = struct.unpack(">H", bytes(by[3:5]))[0]
    payload = bytes(by[5:5+ln])
    if len(payload) < ln or len(by) < 5+ln+4: return None
    crc = struct.unpack(">I", bytes(by[5+ln:9+ln]))[0]
    return payload if zlib.crc32(payload) == crc else None

def crossovers(nbands, floor):
    if nbands == 1: return []
    return list(np.geomspace(floor, 16000.0, nbands + 1)[1:-1])

_SOS = {}
def sos(c, sr):
    if (c, sr) not in _SOS:
        _SOS[(c, sr)] = butter(ORDER, c, btype="low", fs=sr, output="sos")
    return _SOS[(c, sr)]

def split_iter(sig, sr, nbands, floor, untouched):
    rem = sig
    if untouched:
        lo = sosfiltfilt(sos(floor, sr), rem)
        yield lo
        rem = rem - lo
    for c in crossovers(nbands, floor):
        lo = sosfiltfilt(sos(c, sr), rem)
        yield lo
        rem = rem - lo
    yield rem

def ncomp(nbands, untouched):
    return nbands + 1 if untouched else nbands

class Track:
    def __init__(self, path):
        self.sr, self.x = R.load(path)
        self.n = int(round(self.sr * R.WIN_MS / 1000.0))
        self.total = len(self.x) // self.n
        self.pairs = self.total // 2
    def win_energy(self, sig):
        y = sig[:self.total*self.n].reshape(self.total, self.n)
        return np.einsum('ij,ij->i', y, y, dtype=np.float64) / self.n

def measure(tr, x, nbands, floor, untouched):
    """Per-component A (dB), dA, band RMS dB from mono/stereo signal x."""
    if x.ndim == 1:
        x = x[:, None]
    comps = [list(split_iter(x[:, ch], tr.sr, nbands, floor, untouched))
             for ch in range(x.shape[1])]
    out = []
    for band_comps in zip(*comps):
        e = sum(tr.win_energy(c) for c in band_comps)
        A = 10.0*np.log10(e + 1e-18)
        out.append((A, R.pair_dw(A),
                    10.0*np.log10(e / x.shape[1] + 1e-18)))
    return out

def valid(rms_db):
    finite = rms_db[rms_db > -200]
    if len(finite) == 0: return np.zeros(len(rms_db), bool)
    return rms_db > np.median(finite) - 40.0

def envelope(gains_db, tr, xfade_ms=10.0):
    # linear-gain envelope, exp computed at window rate only
    xf = max(2, int(round(tr.sr*xfade_ms/1000.0)))
    lin = 10.0**(gains_db/20.0)
    g = np.repeat(lin, tr.n)[:tr.total*tr.n]
    t = (np.arange(xf)+0.5)/xf
    ramp = 0.5 - 0.5*np.cos(np.pi*t)
    starts = np.arange(1, tr.total)*tr.n - xf//2
    idx = starts[:,None] + np.arange(xf)[None,:]
    ok = (starts >= 0) & (starts+xf <= tr.total*tr.n)
    idx = idx[ok]
    g[idx] = lin[:-1][ok,None]*(1-ramp)[None,:] + lin[1:][ok,None]*ramp[None,:]
    return g

def render(tr, comps, gains):
    out = np.zeros_like(tr.x)
    for ch in range(tr.x.shape[1]):
        acc = np.zeros(len(tr.x))
        for b, comp in enumerate(comps[ch]):
            env = np.ones(len(tr.x))
            env[:tr.total*tr.n] = envelope(gains[b], tr)
            acc += comp.astype(np.float64) * env
        out[:,ch] = acc
    return out

def decode_signal(tr, x, nbands, floor, untouched, orig_cand=None):
    meas = measure(tr, x, nbands, floor, untouched)
    bits, drift = [], 0
    for b in range(ncomp(nbands, untouched)):
        if untouched and b == 0: continue
        A, dA, rms_db = meas[b]
        cand = R.candidates(dA, valid(rms_db))
        if orig_cand is not None:
            drift += len(set(cand) ^ set(orig_cand[b]))
        sel = [cand[i] for i in R.select_indices(KEY, len(cand), R.DENSITY_DEN, b"fftband-select-%d" % b)]
        bits.extend(1 if dA[p] >= 0 else 0 for p in sel)
    frame = frame_bits(PAYLOAD)
    errors = sum(g != f for g, f in zip(bits[:len(frame)], frame))
    return unframe(bits), errors, drift

def encode(tr, nbands, floor, untouched):
    comps = [[c.astype(np.float32) for c in split_iter(tr.x[:,ch], tr.sr, nbands, floor, untouched)]
             for ch in range(tr.x.shape[1])]
    meas = measure(tr, tr.x, nbands, floor, untouched)
    bands = []
    for b in range(ncomp(nbands, untouched)):
        A, dA, rms_db = meas[b]
        if untouched and b == 0:
            bands.append(dict(dA=dA, cand=[], sel=[], inactive=True)); continue
        cand = R.candidates(dA, valid(rms_db))
        sel = [cand[i] for i in R.select_indices(KEY, len(cand), R.DENSITY_DEN, b"fftband-select-%d" % b)]
        bands.append(dict(dA=dA, cand=cand, sel=sel, A_median=float(np.median(A))))
    capacity = sum(len(b["sel"]) for b in bands)
    bits = frame_bits(PAYLOAD)
    if len(bits) > capacity: raise ValueError(f"capacity {capacity} < {len(bits)}")
    desired = [dict() for _ in bands]; k = 0
    for b in range(len(bands)):
        for p in bands[b]["sel"]:
            if k < len(bits): desired[b][p] = bits[k]; k += 1
    targets = []
    for b in range(len(bands)):
        if bands[b].get("inactive"): targets.append({}); continue
        chaff = R.uniform_bits(KEY, tr.pairs, b"fftband-chaff-%d" % b)
        targets.append({p: (1.0 if desired[b].get(p, chaff[p]) else -1.0)
                        for p in bands[b]["cand"]})
    gains = [np.zeros(tr.total) for _ in bands]
    # analytic component-domain initial solve
    for b in range(len(bands)):
        for p, t in targets[b].items():
            adj = (t - bands[b]["dA"][p]) / 2.0
            gains[b][2*p] += adj; gains[b][2*p+1] -= adj
    cand_sets = [set(b["cand"]) for b in bands]
    converged, iters = False, 0
    for it in range(MAX_ITERS):
        iters = it + 1
        out = render(tr, comps, gains)
        meas2 = measure(tr, out, nbands, floor, untouched)
        any_fix = False
        for b in range(len(bands)):
            if bands[b].get("inactive"): continue
            A2, dA2, rms2 = meas2[b]
            cand2 = set(R.candidates(dA2, valid(rms2)))
            fix = {p: t for p, t in targets[b].items() if abs(dA2[p]-t) > TOL}
            for p, want in desired[b].items():
                if (1 if dA2[p] >= 0 else 0) != want and p not in fix:
                    fix[p] = 1.0 if want else -1.0
            for p in cand2 ^ cand_sets[b]:
                if p not in fix and p not in targets[b]:
                    fix[p] = bands[b]["dA"][p]
            if fix:
                any_fix = True
                for p, t in fix.items():
                    adj = DAMPING * (t - dA2[p]) / 2.0
                    gains[b][2*p] += adj; gains[b][2*p+1] -= adj
        if not any_fix:
            converged = True; break
    out = render(tr, comps, gains)
    dec, errors, drift = decode_signal(tr, out, nbands, floor, untouched,
                                       [b["cand"] for b in bands])
    null_rel = 20*np.log10(np.sqrt(np.mean((out-tr.x)**2)) / (np.sqrt(np.mean(tr.x**2))+1e-18))
    info = dict(nbands=nbands, floor_hz=floor, untouched_low=untouched, order=ORDER,
                channels=int(tr.x.shape[1]),
                capacity=int(capacity), candidates=[len(b["cand"]) for b in bands],
                pairs=int(tr.pairs), null_db=float(null_rel),
                peak_dbfs=float(20*np.log10(np.max(np.abs(out))+1e-18)),
                repair_iters=int(iters), converged=bool(converged),
                decode_ok=bool(dec == PAYLOAD), bit_errors=int(errors),
                cand_drift=int(drift),
                max_gain_db=float(max(np.max(np.abs(g)) for g in gains)),
                band_capacity=[len(b["sel"]) for b in bands],
                band_cand_frac=[len(b["cand"])/tr.pairs for b in bands])
    return out, info

def mp3_roundtrip(tr, x, nbands, floor, untouched):
    with tempfile.TemporaryDirectory() as td:
        src, mp3, dec = [os.path.join(td, f) for f in ("in.wav","in.mp3","out.wav")]
        wavfile.write(src, tr.sr,
                      (x[:, 0] if x.shape[1] == 1 else x).astype(np.float32))
        ff = os.environ.get("FFMPEG") or os.path.expanduser("~/dynstego/bin/ffmpeg")
        if not os.path.exists(ff): ff = "ffmpeg"
        subprocess.run([ff,"-y","-v","error","-i",src,"-codec:a","libmp3lame","-b:a","320k",mp3], check=True)
        subprocess.run([ff,"-y","-v","error","-i",mp3,"-codec:a","pcm_f32le",dec], check=True)
        sr2, y = R.load(dec)
        a = y[:tr.sr*10].sum(axis=1)
        b = tr.x[:tr.sr*10].sum(axis=1)[::-1]
        lag = int(np.argmax(fftconvolve(a, b, mode="full")) - (len(b)-1))
        seg = y[max(0,lag):max(0,lag)+len(tr.x)]
        if seg.shape[1] != tr.x.shape[1]:
            seg = seg[:, :1] if tr.x.shape[1] == 1 else np.repeat(seg, 2, axis=1)
        if len(seg) < len(tr.x):
            seg = np.pad(seg, ((0, len(tr.x)-len(seg)), (0,0)))
        payload, errors, drift = decode_signal(tr, seg, nbands, floor, untouched)
        return dict(mp3_320k_ok=bool(payload == PAYLOAD), mp3_bit_errors=int(errors),
                    mp3_cand_drift=int(drift), mp3_lag=int(lag))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--bands", type=int, required=True)
    ap.add_argument("--mode", choices=["floor250","full"], required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--render")
    ap.add_argument("--mp3", action="store_true")
    a = ap.parse_args()
    floor, untouched = (250.0, True) if a.mode == "floor250" else (20.0, False)
    tr = Track(a.track)
    t0 = time.time()
    out, info = encode(tr, a.bands, floor, untouched)
    info.update(track=os.path.basename(a.track), mode=a.mode, sr=tr.sr,
                seconds=round(time.time()-t0,1))
    if a.mp3 and info["decode_ok"]:
        info.update(mp3_roundtrip(tr, out, a.bands, floor, untouched))
    if a.render:
        os.makedirs(os.path.dirname(a.render), exist_ok=True)
        wavfile.write(a.render, tr.sr,
                      (out[:, 0] if out.shape[1] == 1 else out).astype(np.float32))
        # verify decode from written file
        sr2, y = R.load(a.render)
        dec, err, drift = decode_signal(tr, y, a.bands, floor, untouched)
        info.update(render=a.render, render_decode_ok=bool(dec == PAYLOAD),
                    render_bit_errors=int(err))
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f: json.dump(info, f, indent=1)
    print(json.dumps({k: info[k] for k in
          ("track","mode","nbands","capacity","null_db","converged","decode_ok",
           "bit_errors","cand_drift","max_gain_db","repair_iters","seconds")}, indent=None))

if __name__ == "__main__":
    main()
