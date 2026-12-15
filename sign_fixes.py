#!/usr/bin/env python3
"""Sign-preservation fixes for darthvader, in Tess's order 3, 2, 1.

Leak (auc-verify / steganalysis-strong, 2026-12-15): darthvader
preserves |pair-ratio| magnitudes but not pair-sign statistics.
Clean music has positive pair-sign bias; framed payload signs
(~38% ones) drag sign_mean down, and per-channel embedding also
decorrelates L/R sign agreement (0.731 -> 0.676).  Segment AUC
0.71-0.76 per-channel / 0.63-0.69 stereo vs a sign-aware adversary;
whole-track 0.88-0.96 / 0.79-0.82.

Fixes tested, Tess's order:
  (3) compensating chaff -- first line.  After the payload flips,
      flip extra non-payload candidate pairs (magnitude preserved,
      candidate set invariant, decoder untouched) chosen greedily
      per 30 s block to restore per-channel sign_mean, L/R sign
      agreement, candidate sign_mean and sign-transition counts to
      the clean carrier's values.  Cost: extra touches (null).
  (2) codeword balance/inversion -- XOR the framed bits with a
      keyed mask whose density q is chosen from a 17-point grid so
      the embedded ones fraction matches the carrier's natural
      positive-sign fraction at the payload pairs.  q=0 is plain,
      q=1 is inversion; intermediate q is partial inversion.
      Decoder tries all 17 q values, CRC is the oracle: no
      capacity loss, no self-correction loss, breadth unchanged.
      Per-channel q_L/q_R chosen jointly (agreement in objective).
  (1) sign-matched selection -- last resort.  Pure sign-matched
      selection (pick pairs whose natural sign already equals the
      bit) is not decoder-reproducible: the decoder cannot tell
      which pairs were picked.  The reproducible form is matrix
      (syndrome) embedding: blocks of 3 selected slots carry 2
      payload bits as a Hamming syndrome, flipping at most 1 slot
      per block.  Capacity cost is real: 2/3 of slots, so a
      216-bit frame needs 324 slots vs 216.  (7,3) matrix coding
      would need 504 slots -- above the median capacity at
      density 1/2, infeasible; recorded, not run.

Variants per config (stereo / per-channel), same 18 carriers,
payloads and keys as steganalysis_strong.py:
  base, fix3, fix2, fix1, fix32 (3+2), fix321 (3+2+1)
Adversary: same known-geometry feature families (ratio, autocorr,
spectral, boundary, xchan = all_known) imported from
steganalysis_strong.py, LOTO, 30 s segments + whole track,
logreg / random forest / hist-gradient-boosting.

Run on bailetaraan:
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
    ~/steg-strong-venv/bin/python sign_fixes.py [--limit N]
Writes sign-fixes-results.json; feature cache
~/dynstego/sign-fixes-cache-v2.npz (delete to force recompute).
Distinct filenames/cache: does not touch listenability staging.
"""
import argparse
import json
import os
import struct
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
CACHE = os.path.expanduser("~/dynstego/sign-fixes-cache-v2.npz")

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
VARIANTS = ["base", "fix3", "fix2", "fix1", "fix32", "fix321"]
CONFIGS = ["stereo", "perchan"]
Q_GRID = [i / 16 for i in range(17)]
SEG_PAIRS = 150  # 30 s at 100 ms windows, pairs of 200 ms


# ------------------------------------------------------------------ lanes
class Lane:
    """One embedding lane: stereo max-statistic, or one channel."""

    def __init__(self, x, sr, key, cfg, channel=None):
        import deathstar as ds
        self.ds = ds
        self.key = key
        self.cfg = cfg
        self.channel = channel  # None = stereo (gains both channels)
        sig = x if channel is None else x[:, channel:channel + 1]
        self.vals, self.n, self.total = ds.window_peaks(
            sig, sr, cfg["win_ms"])
        self.cand, self.ratio = ds.diff_candidates(
            self.vals, cfg["cand_db"], cfg["min_peak_db"])
        self.cand_set = set(self.cand)
        self.sel = [self.cand[i] for i in ds.select_indices(
            key, len(self.cand), cfg["density_den"], b"diff-select")]
        self.pairs = self.total // 2
        self.sign = np.where(self.ratio >= 0, 1, -1)  # lane sign
        # per-channel ratios/signs (adversary sees channels)
        self.ch_ratio = []
        for c in (0, 1):
            v, _, _ = ds.window_peaks(x[:, c:c + 1], sr, cfg["win_ms"])
            r = ds.pair_ratios(v)
            self.ch_ratio.append(r[:self.pairs])
        self.ch_ratio = np.array(self.ch_ratio)  # (2, pairs)


def mask_bits(key, q, count):
    import deathstar as ds
    stream = ds.hmac_stream(key, b"signfix-mask", count * 2)
    u = np.array([struct.unpack(">H", stream[i * 2:i * 2 + 2])[0]
                  for i in range(count)]) / 65535.0
    return (u < q).astype(int)


def matrix_plan(bits, slots, lane_sign):
    """(3,2) Hamming syndrome embedding. Returns {pair: target_bit},
    flip count. H columns: pos0=(1,0), pos1=(0,1), pos2=(1,1)."""
    col = {(1, 0): 0, (0, 1): 1, (1, 1): 2}
    target = {}
    flips = 0
    for b in range(len(bits) // 2):
        blk = slots[3 * b:3 * b + 3]
        s = [1 if lane_sign[p] > 0 else 0 for p in blk]
        syn = (s[0] ^ s[2], s[1] ^ s[2])
        d = (syn[0] ^ bits[2 * b], syn[1] ^ bits[2 * b + 1])
        for j, p in enumerate(blk):
            target[p] = s[j]
        if d != (0, 0):
            j = col[d]
            target[blk[j]] = s[j] ^ 1
            flips += 1
    return target, flips


def predicted_signs(lanes, targets):
    """Per-channel sign array (2,pairs) after applying lane targets.
    Per-channel lane: its channel sign toggles on flips. Stereo lane:
    channel ratio shifts by -2*lane_ratio on flipped pairs."""
    pairs = lanes[0].pairs
    ch_ratio = lanes[0].ch_ratio.copy()
    for lane in lanes:
        for p, bit in targets[id(lane)].items():
            want = 1 if bit else -1
            if lane.sign[p] == want:
                continue
            if lane.channel is None:
                ch_ratio[:, p] += -2.0 * lane.ratio[p]
            else:
                ch_ratio[lane.channel, p] = -ch_ratio[lane.channel, p]
    return np.where(ch_ratio >= 0, 1, -1), ch_ratio


def sign_objective(signs, orig, cand_masks):
    """Global objective for q choice: sign sums, agreement, transitions."""
    d = signs.sum(axis=1) - orig.sum(axis=1)
    agree = float(np.mean(signs[0] == signs[1])
                  - np.mean(orig[0] == orig[1])) * signs.shape[1]
    trans = np.sum(signs[:, 1:] != signs[:, :-1], axis=1) \
        - np.sum(orig[:, 1:] != orig[:, :-1], axis=1)
    cand_d = np.array([signs[c][cand_masks[c]].sum()
                       - orig[c][cand_masks[c]].sum() for c in (0, 1)])
    return float(np.sum(d ** 2) + agree ** 2 + 0.5 * np.sum(trans ** 2)
                 + 0.5 * np.sum(cand_d ** 2))


def choose_q(lanes, payloads_bits, use_matrix):
    """Choose mask density per lane jointly. Returns (qs, targets)."""
    orig = np.where(lanes[0].ch_ratio >= 0, 1, -1)
    cand_masks = []
    for c in (0, 1):
        m = np.zeros(lanes[0].pairs, bool)
        lane = lanes[c] if len(lanes) == 2 else lanes[0]
        m[lane.cand] = True
        cand_masks.append(m)
    options = []
    for li, lane in enumerate(lanes):
        bits = payloads_bits[li]
        opts = []
        for q in Q_GRID:
            mb = mask_bits(lane.key, q, len(lane.sel))
            masked = [b ^ int(mb[k]) for k, b in enumerate(bits)]
            if use_matrix:
                tgt, flips = matrix_plan(masked, lane.sel, lane.sign)
            else:
                tgt = {lane.sel[k]: masked[k] for k in range(len(bits))}
                flips = sum(1 for p, b in tgt.items()
                            if (1 if lane.sign[p] > 0 else 0) != b)
            opts.append((q, tgt, flips))
        options.append(opts)
    best = None
    if len(lanes) == 1:
        combos = [(o,) for o in options[0]]
    else:
        combos = [(a, b) for a in options[0] for b in options[1]]
    for combo in combos:
        targets = {id(lanes[i]): combo[i][1] for i in range(len(lanes))}
        signs, _ = predicted_signs(lanes, targets)
        obj = sign_objective(signs, orig, cand_masks)
        if best is None or obj < best[0]:
            best = (obj, [c[0] for c in combo], targets,
                    [c[2] for c in combo])
    return best[1], best[2], best[3]


def greedy_chaff(lanes, targets, reserved):
    """Fix 3: greedy compensating flips per 30 s block.

    reserved: per-lane set of pairs that must not be touched
    (payload / matrix slots).  Returns {lane_id: {pair: target_bit}}
    chaff targets and flip count.  Objective per block: squared
    residual of per-channel sign sum, agreement count, candidate
    sign sum, transition counts, plus a small per-flip penalty
    scaled by |ratio| (null cost)."""
    orig = np.where(lanes[0].ch_ratio >= 0, 1, -1)
    signs, ch_ratio = predicted_signs(lanes, targets)
    pairs = lanes[0].pairs
    cand_masks = []
    for c in (0, 1):
        m = np.zeros(pairs, bool)
        lane = lanes[c] if len(lanes) == 2 else lanes[0]
        m[lane.cand] = True
        cand_masks.append(m)
    # eligible flip options: (lane_index, pair) ; perchan also 'both'
    chaff = {id(l): {} for l in lanes}
    total_flips = 0
    for start in range(0, pairs, SEG_PAIRS):
        end = min(pairs, start + SEG_PAIRS)
        idx = np.arange(start, end)
        # residual state for block
        def block_obj(sg):
            d = sg[:, idx].sum(axis=1) - orig[:, idx].sum(axis=1)
            agree = np.sum(sg[0, idx] == sg[1, idx]) \
                - np.sum(orig[0, idx] == orig[1, idx])
            trans = np.sum(sg[:, start + 1:end] != sg[:, start:end - 1],
                           axis=1) - np.sum(
                               orig[:, start + 1:end]
                               != orig[:, start:end - 1], axis=1)
            cd = np.array([
                sg[c, idx][cand_masks[c][idx]].sum()
                - orig[c, idx][cand_masks[c][idx]].sum()
                for c in (0, 1)])
            return float(np.sum(d ** 2) + agree ** 2
                         + 0.5 * np.sum(trans ** 2)
                         + 0.5 * np.sum(cd ** 2))
        cur = block_obj(signs)
        used = set()  # (lane_index, pair) already flipped as chaff
        for _ in range(4 * SEG_PAIRS):
            best = None
            # build options
            opts = []
            for li, lane in enumerate(lanes):
                for p in lane.cand:
                    if start <= p < end and p not in reserved[li] \
                            and (li, p) not in used:
                        opts.append((li, p))
            if len(lanes) == 2:
                both = [(0, p) for (li, p) in opts if li == 0
                        and (1, p) not in used
                        and p in lanes[1].cand_set
                        and p not in reserved[1]]
                opts += [("both", p) for (_, p) in both]
            for opt in opts:
                li, p = opt
                new_signs = signs.copy()
                if li == "both":
                    new_signs[:, p] *= -1
                    pen = 0.6 + 0.3 * (abs(lanes[0].ratio[p])
                                       + abs(lanes[1].ratio[p])) / 2
                elif lanes[li].channel is None:
                    # chaff pool excludes payload pairs and used pairs,
                    # so current lane ratio is still the original;
                    # flipping it shifts both channel ratios by -2*ratio
                    nr = ch_ratio[:, p] - 2.0 * lanes[li].ratio[p]
                    new_signs[:, p] = np.where(nr >= 0, 1, -1)
                    if np.array_equal(new_signs[:, p], signs[:, p]):
                        continue
                    pen = 0.6 + 0.3 * abs(lanes[li].ratio[p])
                else:
                    new_signs[lanes[li].channel, p] *= -1
                    pen = 0.6 + 0.3 * abs(lanes[li].ratio[p])
                gain = cur - block_obj(new_signs) - pen
                if best is None or gain > best[0]:
                    best = (gain, opt, new_signs)
            if best is None or best[0] <= 0.25:
                break
            gain, (li, p), signs = best
            cur = block_obj(signs)
            if li == "both":
                for l2 in lanes:
                    cur_bit = 1 if l2.sign[p] > 0 else 0
                    if p in chaff[id(l2)]:
                        del chaff[id(l2)][p]
                        used.discard((lanes.index(l2), p))
                    else:
                        chaff[id(l2)][p] = cur_bit ^ 1
                        used.add((lanes.index(l2), p))
                total_flips += 2
            else:
                lane = lanes[li]
                cur_bit = 1 if lane.sign[p] > 0 else 0
                chaff[id(lane)][p] = cur_bit ^ 1
                used.add((li, p))
                total_flips += 1
                if lane.channel is None:
                    ch_ratio[:, p] -= 2.0 * lane.ratio[p]
    return chaff, total_flips


def embed_targets(x, sr, lanes, targets):
    """Apply target signs (payload+chaff) with preserve-magnitude
    touch-flips, 1 ms gain smoothing, verify-and-repair."""
    out = x.copy()
    for lane in lanes:
        tgt = targets[id(lane)]
        gains = np.ones(len(x))
        n = lane.n
        for p, bit in tgt.items():
            want = 1 if bit else -1
            if lane.sign[p] == want:
                continue
            a, b = 2 * p, 2 * p + 1
            if lane.vals[a] <= 0 or lane.vals[b] <= 0:
                continue
            gm = np.sqrt(lane.vals[a] * lane.vals[b])
            mag = max(abs(lane.ratio[p]), 0.005)
            rr = 10 ** ((mag / 2) / 20)
            ta, tb = (gm * rr, gm / rr) if want > 0 else (gm / rr, gm * rr)
            gains[a * n:(a + 1) * n] = ta / lane.vals[a]
            gains[b * n:(b + 1) * n] = tb / lane.vals[b]
        k = max(1, int(sr * 0.001))
        kernel = np.ones(k) / k
        gains = np.convolve(np.pad(gains, k // 2, mode="edge"),
                            kernel, mode="valid")[:len(x)]
        if lane.channel is None:
            out = out * gains[:, None]
        else:
            out[:, lane.channel] *= gains
    # verify-and-repair per lane (signs + candidate set)
    import deathstar as ds
    for _ in range(8):
        ok_all = True
        for lane in lanes:
            sig = out if lane.channel is None \
                else out[:, lane.channel:lane.channel + 1]
            v2, n, _ = ds.window_peaks(sig, sr, lane.cfg["win_ms"])
            cand2, ratio2 = ds.diff_candidates(
                v2, lane.cfg["cand_db"], lane.cfg["min_peak_db"])
            tgt = targets[id(lane)]
            bad = [p for p, bit in tgt.items()
                   if (1 if v2[2 * p] >= v2[2 * p + 1] else 0) != bit]
            drift = sorted(set(cand2) ^ lane.cand_set)
            if not bad and not drift:
                continue
            ok_all = False
            for p in set(bad) | set(drift):
                a, b = 2 * p, 2 * p + 1
                if v2[a] <= 0 or v2[b] <= 0:
                    continue
                gm = np.sqrt(v2[a] * v2[b])
                if p in tgt:
                    want = 1 if tgt[p] else -1
                    mag = max(abs(lane.ratio[p]), 0.02)
                else:
                    want = 1 if lane.ratio[p] >= 0 else -1
                    mag = max(abs(lane.ratio[p]),
                              lane.cfg["cand_db"] + 0.5
                              if p not in lane.cand_set else 0.1)
                rr = 10 ** ((mag / 2) / 20)
                ta, tb = (gm * rr, gm / rr) if want > 0 \
                    else (gm / rr, gm * rr)
                if lane.channel is None:
                    out[a * n:(a + 1) * n] *= (ta / v2[a])
                    out[b * n:(b + 1) * n] *= (tb / v2[b])
                else:
                    out[a * n:(a + 1) * n, lane.channel] *= ta / v2[a]
                    out[b * n:(b + 1) * n, lane.channel] *= tb / v2[b]
        if ok_all:
            return out
    raise RuntimeError("verify-and-repair did not converge")


def decode_variant(y, sr, config, variant, keys=None):
    """Decoder for each variant; CRC oracle over q grid where needed."""
    import deathstar as ds
    cfg = ds.resolve_config({"preset": "darthvader"})
    use_matrix = variant in ("fix1", "fix321")
    use_mask = variant in ("fix2", "fix32", "fix321")
    if config == "perchan":
        lanes_in = [(y[:, c:c + 1], (keys or KEYS_PC)[c])
                    for c in (0, 1)]
    else:
        lanes_in = [(y, (keys or [KEY_ST])[0])]
    out = []
    for sig, key in lanes_in:
        vals, _, _ = ds.window_peaks(sig, sr, cfg["win_ms"])
        cand, ratio = ds.diff_candidates(vals, cfg["cand_db"],
                                         cfg["min_peak_db"])
        sel = [cand[i] for i in ds.select_indices(
            key, len(cand), cfg["density_den"], b"diff-select")]
        signs = [1 if ratio[p] >= 0 else 0 for p in sel]
        if use_matrix:
            bits = []
            for b in range(len(sel) // 3):
                s = signs[3 * b:3 * b + 3]
                bits += [s[0] ^ s[2], s[1] ^ s[2]]
        else:
            bits = signs
        payload = None
        qs = Q_GRID if use_mask else [0.0]
        for q in qs:
            mb = mask_bits(key, q, len(sel))
            trial = [b ^ int(mb[k]) for k, b in enumerate(bits)]
            payload = ds.unframe(trial)
            if payload is not None:
                break
        out.append(payload)
    return out


def embed_variant(x, sr, config, variant):
    import deathstar as ds
    cfg = ds.resolve_config({"preset": "darthvader"})
    if config == "perchan":
        lanes = [Lane(x, sr, KEYS_PC[c], cfg, channel=c) for c in (0, 1)]
        payloads = PAYLOADS_PC
    else:
        lanes = [Lane(x, sr, KEY_ST, cfg, channel=None)]
        payloads = [PAYLOAD_ST]
    bits_list = [ds.frame_bits(p) for p in payloads]
    use_matrix = variant in ("fix1", "fix321")
    use_mask = variant in ("fix2", "fix32", "fix321")
    use_chaff = variant in ("fix3", "fix32", "fix321")
    capacity = []
    for li, lane in enumerate(lanes):
        if use_matrix:
            capacity.append((len(lane.sel) // 3) * 2)
            if capacity[-1] < len(bits_list[li]):
                raise ValueError(
                    f"matrix capacity {capacity[-1]} < frame "
                    f"{len(bits_list[li])}")
        else:
            capacity.append(len(lane.sel))
            if capacity[-1] < len(bits_list[li]):
                raise ValueError("capacity < frame")
    if variant == "base":
        # reference implementation, untouched
        if config == "perchan":
            y = np.zeros_like(x)
            for c in (0, 1):
                y[:, c:c + 1] = ds.diff_encode(
                    x[:, c:c + 1].copy(), sr, PAYLOADS_PC[c],
                    KEYS_PC[c], cfg)
        else:
            y = ds.diff_encode(x.copy(), sr, PAYLOAD_ST, KEY_ST, cfg)
        targets = {}
        for li, lane in enumerate(lanes):
            targets[id(lane)] = {lane.sel[k]: bits_list[li][k]
                                 for k in range(len(bits_list[li]))}
        flips = [sum(1 for p, b in targets[id(lane)].items()
                     if (1 if lane.sign[p] > 0 else 0) != b)
                 for lane in lanes]
        return y, {"capacity": capacity, "payload_flips": flips,
                   "chaff_flips": 0, "q": [0.0] * len(lanes)}
    if use_mask:
        qs, targets, flips = choose_q(lanes, bits_list, use_matrix)
    else:
        qs = [0.0] * len(lanes)
        targets, flips = {}, []
        for li, lane in enumerate(lanes):
            if use_matrix:
                tgt, fl = matrix_plan(bits_list[li], lane.sel, lane.sign)
            else:
                tgt = {lane.sel[k]: bits_list[li][k]
                       for k in range(len(bits_list[li]))}
                fl = sum(1 for p, b in tgt.items()
                         if (1 if lane.sign[p] > 0 else 0) != b)
            targets[id(lane)] = tgt
            flips.append(fl)
    chaff_flips = 0
    if use_chaff:
        reserved = []
        for li, lane in enumerate(lanes):
            if use_matrix:
                reserved.append(set(lane.sel[:3 * (len(bits_list[li]) // 2)]))
            else:
                reserved.append(set(lane.sel[:len(bits_list[li])]))
        chaff, chaff_flips = greedy_chaff(lanes, targets, reserved)
        for lane in lanes:
            targets[id(lane)].update(chaff[id(lane)])
    y = embed_targets(x, sr, lanes, targets)
    return y, {"capacity": capacity, "payload_flips": flips,
               "chaff_flips": chaff_flips, "q": qs}


# ---------------------------------------------------------------- features
def known_groups(x_stereo, sr, start_sample):
    import steganalysis_strong as ss
    per = {"ratio": [], "autocorr": [], "spectral": [], "boundary": []}
    for ch in (0, 1):
        xc = x_stereo[:, ch]
        vp, _ = ss.window_series(xc, sr, 100.0, 0.0, "peak")
        vr, _ = ss.window_series(xc, sr, 100.0, 0.0, "rms")
        per["ratio"].append(ss.ratio_feats(vp))
        per["autocorr"].append(ss.autocorr_feats(xc, sr, vp, vr))
        per["spectral"].append(ss.spectral_feats(xc, sr))
        per["boundary"].append(ss.boundary_feats(xc, sr, start_sample))
    groups = {k: np.concatenate(v) for k, v in per.items()}
    groups["xchan"] = ss.xchan_feats(x_stereo[:, 0], x_stereo[:, 1], sr)
    groups["all_known"] = np.concatenate(
        [groups[k] for k in
         ("ratio", "autocorr", "spectral", "boundary", "xchan")])
    return groups


def extract_known(x_stereo, sr):
    seg_n = int(30 * sr)
    rows = [known_groups(x_stereo[s:s + seg_n], sr, s)
            for s in range(0, len(x_stereo) - seg_n + 1, seg_n)]
    out = {"seg30": {}, "whole": {}}
    for g in rows[0]:
        out["seg30"][g] = np.vstack([r[g] for r in rows])
    whole = known_groups(x_stereo, sr, 0)
    for g, v in whole.items():
        out["whole"][g] = v[None, :]
    return out


def sign_stats(x, sr):
    import deathstar as ds
    cfg = ds.resolve_config({"preset": "darthvader"})
    signs = []
    for c in (0, 1):
        v, _, _ = ds.window_peaks(x[:, c:c + 1], sr, cfg["win_ms"])
        r = ds.pair_ratios(v)
        signs.append(np.where(r >= 0, 1, -1))
    signs = np.array(signs)
    return {"sign_mean": [float(signs[c].mean()) for c in (0, 1)],
            "agreement": float(np.mean(signs[0] == signs[1]))}


def track_job(job):
    setname, slug = job
    import rancor as R
    corpus = SETS[setname][0]
    sr, x = R.load(os.path.join(corpus, slug + ".wav"))
    if x.ndim == 1:
        x = x[:, None]
    info = {"set": setname, "slug": slug, "sr": int(sr),
            "duration_s": round(len(x) / sr, 1),
            "clean_sign": sign_stats(x, sr), "results": {}}
    feats = {"clean": extract_known(x, sr)}
    for config in CONFIGS:
        for variant in VARIANTS:
            name = f"{variant}_{config}"
            try:
                y, meta = embed_variant(x, sr, config, variant)
                dec = decode_variant(y, sr, config, variant)
                want = PAYLOADS_PC if config == "perchan" else [PAYLOAD_ST]
                wrong_keys = [b"wrong-key-left", b"wrong-key-right"] \
                    if config == "perchan" else [b"wrong-key"]
                dec_wrong = decode_variant(y, sr, config, variant,
                                           keys=wrong_keys)
                null = float(20 * np.log10(
                    np.sqrt(np.mean((y - x) ** 2))
                    / (np.sqrt(np.mean(x ** 2)) + 1e-18)))
                info["results"][name] = {
                    "decode": [d == w for d, w in zip(dec, want)],
                    "wrong_key_decode": [d is not None for d in dec_wrong],
                    "null_db": null, "sign": sign_stats(y, sr), **meta}
                feats[name] = extract_known(y, sr)
            except Exception as exc:
                info["results"][name] = {
                    "decode": [False],
                    "error": f"{type(exc).__name__}: {exc}"}
    return job, info, feats


# ---------------------------------------------------------------- classifiers
def clf_job(args):
    name, scale, group, clf_name, clean, emb, tracks = args
    import steganalysis_strong as ss
    res, scores = ss.loto(clean, emb, tracks, clf_name)
    ci = ss.cluster_ci(scores, tracks, reps=1000)
    return name, scale, group, clf_name, {
        "auc_pooled": res["auc_pooled"],
        "auc_per_track_mean": res["auc_per_track_mean"],
        "ci95": ci, "n_tracks": len(tracks)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=6)
    args = ap.parse_args()
    tracks = TRACKS[:args.limit] if args.limit else TRACKS
    t0 = time.time()
    infos, feats_by_track = {}, {}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(track_job, t): t for t in tracks}
        for fut in as_completed(futs):
            job, info, feats = fut.result()
            infos[job[1]] = info
            feats_by_track[job[1]] = feats
            print(f"done {job[1]} {time.time()-t0:.0f}s", flush=True)
    slugs = [t[1] for t in tracks]
    # cache features (for classifier reruns / audit)
    if not args.limit:
        store = {}
        for slug in slugs:
            for name, scales in feats_by_track[slug].items():
                for scale, groups in scales.items():
                    for g, arr in groups.items():
                        store[f"{slug}|{name}|{scale}|{g}"] = arr
        np.savez_compressed(CACHE, **store)
    jobs = []
    for config in CONFIGS:
        for variant in VARIANTS:
            name = f"{variant}_{config}"
            ok = [s for s in slugs
                  if name in feats_by_track[s]
                  and all(infos[s]["results"][name].get("decode", []))]
            if len(ok) < 8:
                print(f"skip AUC {name}: only {len(ok)} decoded tracks")
                continue
            for scale in ("seg30", "whole"):
                for group in ("all_known", "ratio", "xchan"):
                    clean = {s: feats_by_track[s]["clean"][scale][group]
                             for s in ok}
                    emb = {s: feats_by_track[s][name][scale][group]
                           for s in ok}
                    for clf in ("logreg", "rf", "hgb"):
                        jobs.append((name, scale, group, clf,
                                     clean, emb, ok))
    auc = {}
    with ProcessPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(clf_job, j) for j in jobs]
        for fut in as_completed(futs):
            name, scale, group, clf, res = fut.result()
            auc.setdefault(name, {}).setdefault(scale, {}) \
                .setdefault(group, {})[clf] = res
            print(f"AUC {name} {scale} {group} {clf} "
                  f"{res['auc_pooled']:.3f}", flush=True)
    out = {"tracks": infos, "auc": auc,
           "elapsed_s": round(time.time() - t0, 1)}
    with open(os.path.join(BASE, "sign-fixes-results.json"), "w") as f:
        json.dump(out, f, indent=1)
    print("wrote sign-fixes-results.json", out["elapsed_s"], "s")


if __name__ == "__main__":
    main()
