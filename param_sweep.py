#!/usr/bin/env python3
"""Sith parameter-tweak sweep, single-band + multiband (2026-12-17).

Tess: what does tweaking density / window-block size / payload
allocation / chaff-slot reuse / literal segmentation (window size,
offset/phase, pair grouping, segment boundaries) buy or lose, in
both single-band sith and multiband modes? Maximize stealth data
per file; capacity bits/min is the measure.

Single-band sith: REAL embeds, 18 carriers, fresh payload+key/track
paired across variants (chaff-sweep protocol). Variants:
  base        win100 den2 matrix+balance+chaff, 18 B (216 framed)
  den1/3/4    selection density 1, 1/3, 1/4 (den1 = chaff-slot
              reuse: every candidate is a payload slot; key-protection
              check via wrong-key decode)
  win50/80/125/200  window/block size ms
  off25/off50 offset/phase: embed grid shifted 25/50 ms
  phaseflip   offset 100 ms = pair regrouping (pairs re-formed)
  chaffblk10/60     sign-chaff restoration block 10 s / 60 s (30 base)
  matrix-strided    (3,2) matrix blocks formed from strided slots
              (pair/slot grouping variant; decoder matched)
  nomatrix    fix32 allocation (direct slots, capacity x1.5)
  payload36   fill up: 36 B (360 framed) where it fits
Adversary: known-geometry (variant window/offset) rich+sign-aware
features seg30 LOTO logreg/rf/extratrees/hgb, whole logreg, album
aggregation from segment scores. Segment-boundary adversary variants
(seg15/seg60) for base/den1/win50/off50. Capacity bits/min, null,
decode exact, wrong-key.

Multiband width/fft perm+balance+floor0.02: series SIM validated
against real permfix embeds (chaff sweep), 6 tracks. Variants per
channel: bands 4/8/12, density den1/2/3/4, payload 9/18/36/72 B,
slot order keyedperm/roundrobin/bandmajor, matrix (3,2) allocation,
pair-phase shift 1 pair, adversary segment boundaries seg15/30/60
and segment offset 75 pairs. Adversary signaware/full seg LOTO
logreg/rf/hgb, whole logreg, album5 unpaired (logreg signaware).
Null/decode: construction decode; null only where real permfix
measured (base12) -- sim rows null unmeasured, labelled.

Run on bailetaraan (queue behind other suites; do not kill them):
  ~/steg-strong-venv/bin/python param_sweep.py --jobs 12
Cache cache-param/ (not committed). Writes param-sweep-results.json.
"""
import argparse, hashlib, inspect, json, os, struct, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np

BASE = os.path.expanduser("~/dynstego")
sys.path.insert(0, BASE)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CACHE = os.path.join(HERE, "cache-param")
SLICEB = os.path.join(HERE, "cache-sliceB")
SLICEC = os.path.join(HERE, "sliceC-cache")
GROUPS = ["ratio", "autocorr", "spectral", "boundary", "xchan"]
MB_TRACKS = ["digitalghost-master", "golden-master", "innocente-master",
             "more-master", "nightclub-premaster", "sabrina-premaster"]

# name, cfg overrides, payload_bytes, offset_ms, chaff_block_s, stride
VARIANTS = [
    ("base", {}, 18, 0.0, 30, False),
    ("den1", {"density_den": 1}, 18, 0.0, 30, False),
    ("den3", {"density_den": 3}, 18, 0.0, 30, False),
    ("den4", {"density_den": 4}, 18, 0.0, 30, False),
    ("win50", {"win_ms": 50.0}, 18, 0.0, 30, False),
    ("win80", {"win_ms": 80.0}, 18, 0.0, 30, False),
    ("win125", {"win_ms": 125.0}, 18, 0.0, 30, False),
    ("win200", {"win_ms": 200.0}, 18, 0.0, 30, False),
    ("off25", {}, 18, 25.0, 30, False),
    ("off50", {}, 18, 50.0, 30, False),
    ("phaseflip", {}, 18, 100.0, 30, False),
    ("chaffblk10", {}, 18, 0.0, 10, False),
    ("chaffblk60", {}, 18, 0.0, 60, False),
    ("matrix-strided", {}, 18, 0.0, 30, True),
    ("nomatrix", {"matrix_embedding": False}, 18, 0.0, 30, False),
    ("payload36", {}, 36, 0.0, 30, False),
    # frontier combos: push capacity/min until AUC leaves tolerable
    ("win50-den1", {"win_ms": 50.0, "density_den": 1}, 36, 0.0, 30, False),
    ("win50-nomatrix", {"win_ms": 50.0, "matrix_embedding": False}, 36, 0.0, 30, False),
    ("den1-nomatrix", {"density_den": 1, "matrix_embedding": False}, 36, 0.0, 30, False),
    ("win80-den1", {"win_ms": 80.0, "density_den": 1}, 36, 0.0, 30, False),
    ("win50-payload72", {"win_ms": 50.0}, 72, 0.0, 30, False),
    ("den3-win125", {"density_den": 3, "win_ms": 125.0}, 9, 0.0, 30, False),
]
SEG_VARIANTS = {"base", "den1", "win50", "off50"}


def payload_key(slug, nbytes=18):
    seed = int.from_bytes(hashlib.sha256(
        f"sliceB-2026-12-17|{slug}|rand18".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    stream = rng.integers(0, 256, 96, dtype=np.uint8).tobytes()
    key = rng.integers(0, 256, 16, dtype=np.uint8).tobytes()
    return stream[:nbytes], key


def null_db(x, y):
    return float(20 * np.log10(np.sqrt(np.mean((y - x) ** 2)) /
                                (np.sqrt(np.mean(x ** 2)) + 1e-18)))


def patched_codec(ds, chaff_block_s=30, stride=False):
    """signfix_encode/decode with chaff-block size and optional
    strided matrix-slot grouping. Defaults bit-identical to shipped."""
    enc_src = inspect.getsource(ds.signfix_encode)
    enc_src = enc_src.replace(
        "def signfix_encode(x, sr, payload, key, cfg):",
        "def enc_p(x, sr, payload, key, cfg):")
    old = "seg_pairs = max(1, int(round(30000 / cfg[\"win_ms\"] / 2)))"
    assert old in enc_src
    enc_src = enc_src.replace(
        old, f"seg_pairs = max(1, int(round({chaff_block_s * 1000} "
             f"/ cfg[\"win_ms\"] / 2)))")
    dec_src = inspect.getsource(ds.signfix_decode)
    dec_src = dec_src.replace(
        "def signfix_decode(x, sr, key, cfg):",
        "def dec_p(x, sr, key, cfg):")
    if stride:
        # reorder selected slots strided before matrix planning/reading;
        # encode: after sel built in else-branch; decode: after sel built
        e_old = ("        sel = [cand[i] for i in select_indices(key, len(cand),\n"
                 "                                               cfg[\"density_den\"],\n"
                 "                                               b\"diff-select\")]")
        assert e_old in enc_src, "enc sel anchor"
        enc_src = enc_src.replace(
            e_old, e_old + "\n        sel = sel[::2] + sel[1::2]")
        d_old = ("            sel = [cand[i] for i in select_indices(\n"
                 "                key, len(cand), cfg[\"density_den\"], "
                 "b\"diff-select\")]")
        assert d_old in dec_src, "dec sel anchor"
        dec_src = dec_src.replace(
            d_old, d_old + "\n            sel = sel[::2] + sel[1::2]")
    ns = dict(ds.__dict__)
    exec(compile(enc_src, "enc_p", "exec"), ns)
    exec(compile(dec_src, "dec_p", "exec"), ns)
    return ns["enc_p"], ns["dec_p"]


def boundary_feats_gen(x, sr, win_ms, offset_ms=0.0):
    """ss.boundary_feats generalized to window grid win_ms."""
    import steganalysis_strong as ss
    e = ss._ms_log_rms(x, sr, False)
    eh = ss._ms_log_rms(x, sr, True)
    idx = np.arange(len(e), dtype=float)
    step = np.abs(np.diff(e, prepend=e[:1]))
    steph = np.abs(np.diff(eh, prepend=eh[:1]))
    phase = (idx - offset_ms) % win_ms
    on = phase < 1.0
    inner = on & (((idx - offset_ms) // win_ms) % 2 == 1)
    outer = on & (((idx - offset_ms) // win_ms) % 2 == 0)
    base_mask = (phase > 2) & (phase < win_ms - 2)
    def stats(v, mask):
        if mask.sum() < 4:
            return [0.0] * 4
        return [float(np.mean(v[mask])), float(np.median(v[mask])),
                float(np.percentile(v[mask], 90)),
                float(np.mean(v[mask] > np.percentile(v[base_mask], 90)))
                if base_mask.sum() > 4 else 0.0]
    f = []
    for v in (step, steph):
        f += stats(v, inner) + stats(v, outer) + stats(v, base_mask)
    # signed alternation at boundaries
    d = np.diff(e, prepend=e[:1])
    db = d[on]
    f += [float(np.mean(db)) if len(db) else 0.0,
          float(np.std(db)) if len(db) else 0.0,
          ss._ac(db, 1) if len(db) > 4 else 0.0,
          ss._ac(db, 2) if len(db) > 4 else 0.0]
    return np.array(f, float)


def xchan_feats_gen(x, sr, win_ms, offset_ms=0.0):
    import steganalysis_strong as ss
    vpL, _ = ss.window_series(x[:, 0], sr, win_ms, offset_ms, "peak")
    vpR, _ = ss.window_series(x[:, 1], sr, win_ms, offset_ms, "peak")
    vrL, _ = ss.window_series(x[:, 0], sr, win_ms, offset_ms, "rms")
    vrR, _ = ss.window_series(x[:, 1], sr, win_ms, offset_ms, "rms")
    def ratios(v):
        r, ok = ss.pair_ratios(v)
        return r, ok
    rL, okL = ratios(vpL); rR, okR = ratios(vpR)
    m = min(len(rL), len(rR)); rL, rR = rL[:m], rR[:m]
    ok = okL[:m] & okR[:m]
    sL = np.where(rL >= 0, 1.0, -1.0); sR = np.where(rR >= 0, 1.0, -1.0)
    cand = ok & (np.abs(rL) <= 2.0) & (np.abs(rR) <= 2.0)
    width = 20 * np.log10((np.abs(vpL - vpR) + 1e-12) /
                          (np.abs(vpL + vpR) + 1e-12))
    f = [float(np.corrcoef(vpL, vpR)[0, 1]) if np.std(vpL) and np.std(vpR) else 0.0,
         float(np.corrcoef(vrL, vrR)[0, 1]) if np.std(vrL) and np.std(vrR) else 0.0,
         float(np.mean(sL[ok] == sR[ok])) if ok.any() else 0.0,
         float(np.mean(sL[cand] == sR[cand])) if cand.any() else 0.0,
         float(np.mean(cand)),
         float(np.mean(width)), float(np.std(width)),
         ss._ac(width, 1), ss._ac(width, 2),
         float(np.corrcoef(rL[ok], rR[ok])[0, 1]) if ok.sum() > 4 else 0.0]
    return np.array(f, float)


def known_groups_gen(x, sr, win_ms, offset_ms=0.0):
    import steganalysis_strong as ss
    per = {"ratio": [], "autocorr": [], "spectral": [], "boundary": []}
    for ch in (0, 1):
        xc = x[:, ch]
        vp, _ = ss.window_series(xc, sr, win_ms, offset_ms, "peak")
        vr, _ = ss.window_series(xc, sr, win_ms, offset_ms, "rms")
        per["ratio"].append(ss.ratio_feats(vp))
        per["autocorr"].append(ss.autocorr_feats(xc, sr, vp, vr))
        per["spectral"].append(ss.spectral_feats(xc, sr))
        per["boundary"].append(boundary_feats_gen(xc, sr, win_ms, offset_ms))
    groups = {k: np.concatenate(v) for k, v in per.items()}
    groups["xchan"] = xchan_feats_gen(x, sr, win_ms, offset_ms)
    return groups


def extract_gen(x, sr, win_ms, offset_ms=0.0, seg_lens=(30,)):
    out = {}
    for seg_s in seg_lens:
        seg_n = int(seg_s * sr)
        rows = [known_groups_gen(x[s:s + seg_n], sr, win_ms, offset_ms)
                for s in range(0, len(x) - seg_n + 1, seg_n)]
        if not rows:
            continue
        out[f"seg{seg_s}"] = {g: np.vstack([r[g] for r in rows])
                              for g in GROUPS}
    whole = known_groups_gen(x, sr, win_ms, offset_ms)
    out["whole"] = {g: v[None, :] for g, v in whole.items()}
    return out


def sith_track_job(job):
    setname, slug = job
    import deathstar as ds, rancor as R, sign_fixes as sf
    cj = os.path.join(CACHE, slug + ".json")
    cn = os.path.join(CACHE, slug + ".npz")
    if os.path.exists(cj) and os.path.exists(cn):
        with open(cj) as fh:
            return slug, json.load(fh), True
    sr, x = R.load(os.path.join(sf.SETS[setname][0], slug + ".wav"))
    if x.ndim == 1:
        x = x[:, None]
    info = {"set": setname, "slug": slug, "sr": int(sr),
            "duration_s": float(len(x) / sr), "variants": {}}
    feats = {}
    clean_geoms = {}
    for name, over, nbytes, off_ms, blk_s, stride in VARIANTS:
        payload, key = payload_key(slug, nbytes)
        expl = {"preset": "sith", **over}
        cfg = ds.resolve_config(expl)
        off = int(round(sr * off_ms / 1000.0))
        xs = x[off:]
        rec = {"capacity_bits": int(ds.diff_capacity(xs, sr, cfg, key=key)),
               "framed_bits": int(len(ds.frame_bits(payload))),
               "payload_bytes": nbytes, "win_ms": cfg["win_ms"],
               "density_den": cfg["density_den"], "offset_ms": off_ms}
        enc, dec = patched_codec(ds, blk_s, stride)
        try:
            ys = enc(xs.copy(), sr, payload, key, cfg)
        except Exception as exc:
            rec.update(embed_ok=False,
                       error=f"{type(exc).__name__}: {exc}")
            info["variants"][name] = rec
            continue
        y = x.copy(); y[off:off + len(ys)] = ys
        rec.update(
            embed_ok=True,
            decode_exact=bool(dec(ys, sr, key, cfg) == payload),
            wrong_key_decode=bool(dec(ys, sr, b"wrong-key-param", cfg)),
            null_db=null_db(x, y))
        info["variants"][name] = rec
        seg_lens = (15, 30, 60) if name in SEG_VARIANTS else (30,)
        feats[name] = extract_gen(ys, sr, cfg["win_ms"], 0.0, seg_lens)
        geom = (cfg["win_ms"], off_ms)
        if geom not in clean_geoms:
            clean_geoms[geom] = extract_gen(
                xs, sr, cfg["win_ms"], 0.0, (15, 30, 60))
    os.makedirs(CACHE, exist_ok=True)
    flat = {}
    for v, scales in feats.items():
        for sc, groups in scales.items():
            for g, a in groups.items():
                flat[f"{v}|{sc}|{g}"] = a
    for (win, off), scales in clean_geoms.items():
        for sc, groups in scales.items():
            for g, a in groups.items():
                flat[f"clean{win:g}_{off:g}|{sc}|{g}"] = a
    np.savez_compressed(cn, **flat)
    with open(cj, "w") as fh:
        json.dump(info, fh, indent=1)
    return slug, info, False


def load_feats(slugs):
    feats = {}
    for slug in slugs:
        per = {}
        z = np.load(os.path.join(CACHE, slug + ".npz"))
        for k in z.files:
            v, sc, g = k.split("|")
            per.setdefault(v, {}).setdefault(sc, {})[g] = z[k]
        feats[slug] = per
    return feats


def stack(feats, slug, variant, scale):
    return np.hstack([feats[slug][variant][scale][g] for g in GROUPS])


def clf_job(args):
    feats, name, scale, clf, tracks, geom = args
    import steganalysis_strong as ss
    import jitter_test as jt
    clean_key = f"clean{geom[0]:g}_{geom[1]:g}"
    clean = {t: stack(feats, t, clean_key, scale) for t in tracks}
    emb = {t: stack(feats, t, name, scale) for t in tracks}
    res, scores = ss.loto(clean, emb, tracks, clf)
    res["ci95_cluster"] = ss.cluster_ci(scores, tracks, reps=1000)
    res["n_tracks"] = len(tracks)
    agg = None
    if scale == "seg30":
        split = {t: (scores[t][0], scores[t][1], len(clean[t]))
                 for t in tracks}
        if len(tracks) >= 9:
            agg = jt.aggregate(split, tracks)
        else:
            sc = {t: (np.concatenate([scores[t][0][:len(clean[t])],
                                      scores[t][0][len(clean[t]):]]),
                      np.array([0]*len(clean[t]) +
                               [1]*(len(scores[t][0])-len(clean[t]))))
                  for t in tracks}
            agg = mb_album(sc, tracks)
    return name, scale, clf, res, agg


def summarize_sith(infos):
    rows = {}
    for name, *_ in VARIANTS:
        recs = [(s, i["variants"][name]) for s, i in infos.items()
                if name in i["variants"]]
        ok = [(s, r) for s, r in recs if r.get("embed_ok")]
        def med(key, pairs=ok):
            vals = [r[key] for _, r in pairs if r.get(key) is not None]
            return float(np.median(vals)) if vals else None
        rows[name] = dict(
            n_embed=len(ok), n_tracks=len(recs),
            decode_exact=int(sum(r["decode_exact"] for _, r in ok)),
            wrong_key_decode=int(sum(r["wrong_key_decode"]
                                     for _, r in ok)),
            capacity_bits_median=med("capacity_bits"),
            capacity_bits_per_min_median=float(np.median(
                [r["capacity_bits"] / (infos[s]["duration_s"] / 60)
                 for s, r in ok])) if ok else None,
            capacity_bits_per_min_all_median=float(np.median(
                [r["capacity_bits"] / (infos[s]["duration_s"] / 60)
                 for s, r in recs])) if recs else None,
            framed_bits_per_min_median=float(np.median(
                [r["framed_bits"] / (infos[s]["duration_s"] / 60)
                 for s, r in ok])) if ok else None,
            duration_s_median=float(np.median(
                [infos[s]["duration_s"] for s, _ in recs])) if recs else None,
            null_db_median=med("null_db"))
    return rows


# ------------------------------------------------------------- multiband
def sel_per_band_den(cand, channel, nbands, den):
    import sliceC_common as C
    sels = []
    for b in range(cand.shape[0]):
        cand_idx = np.flatnonzero(cand[b])
        if channel == "width" and nbands == 1:
            domain = b"rancor-select"
        elif channel == "width":
            domain = b"rancor-select-%d" % (b + 1)
        else:
            domain = b"fftband-select-%d" % (b + 1)
        pick = C.select_indices(C.KEY, len(cand_idx), den, domain)
        sels.append(cand_idx[pick] if len(cand_idx) else cand_idx)
    return sels


def matrix_sim(delta, base, cand, sels, bits):
    """(3,2) syndrome allocation over keyed-perm slots + balance."""
    import sliceC_common as C
    slots = C.slot_order(sels, "keyedperm")[:3 * (len(bits) // 2)]
    if len(slots) < 3 * (len(bits) // 2):
        raise ValueError("capacity")
    nat = float(np.mean([delta[b, p] >= 0 for b, p in slots]))
    best = None
    for qi in range(17):
        q = qi / 16
        masked = np.asarray(bits) ^ C.balance_mask(C.KEY, q, len(bits))
        err = abs(float(np.mean(masked)) - nat)
        if best is None or err < best[0]:
            best = (err, q, masked)
    _, q, masked = best
    col = {(1, 0): 0, (0, 1): 1, (1, 1): 2}
    d2 = delta.astype(np.float64).copy()
    b2 = base.astype(np.float64).copy()
    flips = 0
    for blk_i in range(len(bits) // 2):
        blk = slots[3 * blk_i:3 * blk_i + 3]
        s = [1 if delta[b, p] >= 0 else 0 for b, p in blk]
        d = (s[0] ^ s[2] ^ masked[2 * blk_i],
             s[1] ^ s[2] ^ masked[2 * blk_i + 1])
        if d == (0, 0):
            continue
        b, p = blk[col[d]]
        mag = max(0.02, abs(delta[b, p]))
        target = -mag if delta[b, p] >= 0 else mag
        adj = (target - delta[b, p]) / 2.0
        d2[b, p] = target
        if 2 * p + 1 < b2.shape[1]:
            b2[b, 2 * p] += adj; b2[b, 2 * p + 1] -= adj
        flips += 1
    read = []
    for blk_i in range(len(bits) // 2):
        blk = slots[3 * blk_i:3 * blk_i + 3]
        s = [1 if d2[b, p] >= 0 else 0 for b, p in blk]
        read += [s[0] ^ s[2], s[1] ^ s[2]]
    info = dict(flips=int(flips), q=float(q),
                decode_ok=bool(np.array_equal(read, masked)),
                capacity=int(sum(len(s) for s in sels)) // 3 * 2,
                n_bits=int(len(bits)))
    return d2, b2, info


def mb_variant_series(ch, bands, track, den=2, nbytes=18,
                      order="keyedperm", matrix=False, phase_shift=0):
    import sliceC_common as C
    z = np.load(os.path.join(SLICEC, f"band-{ch}{bands}-{track}.npz"))
    delta = z["clean_delta"].astype(np.float64)[1:]  # drop band0 (permfix)
    base = z["clean_base"].astype(np.float64)[1:]
    cand = z["clean_cand"][1:]
    valid = z["clean_valid"][1:]
    if phase_shift:
        delta = delta[:, phase_shift:]; cand = cand[:, phase_shift:]
        valid = valid[:, phase_shift:]
        base = base[:, 2 * phase_shift:]
    magic = b"RC1" if ch == "width" else b"FB1"
    payload = (C.MSG * 8)[:nbytes]
    bits = C.frame_bits(payload, magic)
    sels = sel_per_band_den(cand, ch, bands, den)
    if matrix:
        d2, b2, info = matrix_sim(delta, base, cand, sels, bits)
    else:
        d2, b2, info = C.simulate(delta, base, cand, sels, bits,
                                  order=order, balance=True,
                                  mag_floor=0.02)
    duration_s = delta.shape[1] * 0.2
    info.update(duration_s=duration_s, framed_bits=int(len(bits)),
                capacity_bits=int(info["capacity"]))
    return (delta, base, cand, valid), (d2, b2), info


MB_VARIANTS = [
    # name, kwargs, seg_pairs, seg_offset_pairs
    ("base12", {}, 150, 0),
    ("bands4", {"bands": 4}, 150, 0),
    ("bands8", {"bands": 8}, 150, 0),
    ("den1", {"den": 1}, 150, 0),
    ("den3", {"den": 3}, 150, 0),
    ("den4", {"den": 4}, 150, 0),
    ("payload9", {"nbytes": 9}, 150, 0),
    ("payload36", {"nbytes": 36}, 150, 0),
    ("payload72", {"nbytes": 72}, 150, 0),
    ("roundrobin", {"order": "roundrobin"}, 150, 0),
    ("bandmajor", {"order": "bandmajor"}, 150, 0),
    ("matrix32", {"matrix": True}, 150, 0),
    ("phase1pair", {"phase_shift": 1}, 150, 0),
    ("seg15", {}, 75, 0),
    ("seg60", {}, 300, 0),
    ("segoff75", {}, 150, 75),
    ("den1-payload72", {"den": 1, "nbytes": 72}, 150, 0),
    ("den1-matrix32", {"den": 1, "matrix": True}, 150, 0),
    ("bands8-den1-payload36", {"bands": 8, "den": 1, "nbytes": 36}, 150, 0),
    ("bands4-payload9", {"bands": 4, "nbytes": 9}, 150, 0),
]


def mb_album(scores, tracks, seed=20261217):
    import steganalysis_strong as ss
    rng = np.random.default_rng(seed)
    clean, emb = {}, {}
    for t in tracks:
        s, y = scores[t]
        clean[t] = s[y == 0]; emb[t] = s[y == 1]
    cm = np.array([clean[t].mean() for t in tracks])
    em = np.array([emb[t].mean() for t in tracks])
    out = {}
    for m in (3, 5):
        if m > len(tracks):
            continue
        paired, unpaired = [], []
        for _ in range(20000):
            idx = rng.choice(len(tracks), size=m, replace=False)
            paired.append(em[idx].mean() > cm[idx].mean())
            idx2 = rng.choice(len(tracks), size=m, replace=False)
            unpaired.append(em[idx].mean() > cm[idx2].mean())
        out[f"album_{m}"] = {"auc_paired": float(np.mean(paired)),
                             "auc_unpaired": float(np.mean(unpaired))}
    out["track_mean_auc"] = ss.auc_score(
        np.concatenate([cm, em]),
        np.array([0] * len(tracks) + [1] * len(tracks)))
    return out


def multiband():
    import sliceC_common as C
    out = {}
    for ch in ("width", "fft"):
        for name, kw, seg_pairs, seg_off in MB_VARIANTS:
            kw = dict(kw); bands = kw.pop("bands", 12)
            rows, clean_f, emb_f, clean_w, emb_w = [], {}, {}, {}, {}
            for t in MB_TRACKS:
                try:
                    (delta, base, cand, valid), (d2, b2), info = \
                        mb_variant_series(ch, bands, t, **kw)
                except Exception as exc:
                    rows.append(dict(track=t, embed_ok=False,
                                     error=f"{type(exc).__name__}: {exc}"))
                    continue
                info.update(track=t, embed_ok=True)
                rows.append(info)
                def seg_groups(d, b):
                    if seg_off:
                        return C.segment_groups(
                            d[:, seg_off:], b[:, 2 * seg_off:],
                            cand[:, seg_off:], valid[:, seg_off:],
                            seg_pairs=seg_pairs)
                    return C.segment_groups(d, b, cand, valid,
                                            seg_pairs=seg_pairs)
                clean_f[t] = seg_groups(delta, base)
                emb_f[t] = seg_groups(d2, b2)
                clean_w[t] = C.segment_groups(delta, base, cand, valid,
                                              seg_pairs=None)
                emb_w[t] = C.segment_groups(d2, b2, cand, valid,
                                            seg_pairs=None)
            tracks = [t for t in MB_TRACKS if t in emb_f]
            entry = {"rows": rows, "auc_seg": {}, "auc_whole": {},
                     "album": {}, "seg_pairs": seg_pairs,
                     "seg_offset_pairs": seg_off, "bands": bands}
            if len(tracks) >= 3:
                for g in ("signaware", "full"):
                    clean = {t: clean_f[t][g] for t in tracks}
                    emb = {t: emb_f[t][g] for t in tracks}
                    for clf in ("logreg", "rf", "hgb"):
                        r = C.loto(clean, emb, tracks, clf,
                                   return_scores=True)
                        e = dict(auc=r["auc"],
                                 mean_per_track=r["mean_per_track"],
                                 n_seg_per_class=r["n_seg_per_class"])
                        if clf == "logreg":
                            e["bootstrap_ci95"] = \
                                C.cluster_bootstrap_ci(r["_scores"], tracks)
                            if g == "signaware":
                                entry["album"][g] = mb_album(
                                    r["_scores"], tracks)
                        entry["auc_seg"][f"{g}_{clf}"] = e
                    cleanw = {t: clean_w[t][g] for t in tracks}
                    embw = {t: emb_w[t][g] for t in tracks}
                    r = C.loto(cleanw, embw, tracks, "logreg")
                    entry["auc_whole"][f"{g}_logreg"] = dict(
                        auc=r["auc"], mean_per_track=r["mean_per_track"])
            out[f"{ch}-{name}"] = entry
            sa = entry["auc_seg"].get("signaware_logreg", {}).get("auc")
            print(f"mb {ch}-{name}: signaware {sa} "
                  f"embed {len(tracks)}/6", flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--skip-multiband", action="store_true")
    ap.add_argument("--skip-single", action="store_true")
    args = ap.parse_args()
    import sign_fixes as sf
    t0 = time.time()
    out = {"generated": "2026-12-17"}
    if not args.skip_single:
        infos = {}
        with ProcessPoolExecutor(max_workers=args.jobs) as ex:
            futs = {ex.submit(sith_track_job, t): t for t in sf.TRACKS}
            for fut in as_completed(futs):
                slug, info, cached = fut.result()
                infos[slug] = info
                print(f"sith track {slug} {'cached' if cached else 'done'}"
                      f" {time.time()-t0:.0f}s", flush=True)
        slugs = [t[1] for t in sf.TRACKS]
        feats = load_feats(slugs)
        jobs = []
        for name, over, nbytes, off_ms, blk_s, stride in VARIANTS:
            cfg_win = over.get("win_ms", 100.0)
            geom = (cfg_win, off_ms)
            tr = [s for s in slugs if name in feats[s]
                  and "seg30" in feats[s][name]]
            if len(tr) < 3:
                continue
            scales = ["seg30", "whole"]
            if name in SEG_VARIANTS:
                scales += ["seg15", "seg60"]
            for scale in scales:
                clfs = ("logreg", "rf", "extratrees", "hgb") \
                    if scale == "seg30" else ("logreg",)
                for clf in clfs:
                    jobs.append((feats, name, scale, clf, tr, geom))
        auc, agg = {}, {}
        with ProcessPoolExecutor(max_workers=args.jobs) as ex:
            for name, scale, clf, res, a in ex.map(clf_job, jobs):
                auc.setdefault(name, {}).setdefault(scale, {})[clf] = res
                if a:
                    agg.setdefault(name, {})[clf] = a
                print("sith", name, scale, clf,
                      round(res["auc_pooled"], 3),
                      f"{time.time()-t0:.0f}s", flush=True)
        out["sith"] = {"tracks": infos, "summary": summarize_sith(infos),
                       "auc": auc, "aggregation": agg}
    if not args.skip_multiband:
        out["multiband"] = multiband()
    out["runtime_s"] = round(time.time() - t0, 1)
    with open(os.path.join(HERE, "param-sweep-results.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote param-sweep-results.json", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
