#!/usr/bin/env python3
"""Stealth multiband steganalysis AUC + unknown-geometry test, 2026-12-15.

Question (Tess): forced multiband (jabba/bobafett/FFT jabba-equivalent)
measured AUC 1.000 at order12. Does stealth survive multiband?
Configs (floor 250 Hz, order 12, key rebellion-key,
payload "Death Star plans!!", 6-track corpus ~/dynstego/corpus):
  width lukeskywalker (guard-none, touch-only-flips, payload-only,
    preserve magnitudes) at 4/8/12 bands -- deathstar.py width scheme
  FFT amplitude stealth equivalent (same rules, per-band amplitude
    differential) at 4/8/12 bands -- implemented here on fftband_probe
Unknown-geometry adversary: true embedding is 12-band order12 floor250
(width stealth, FFT stealth, and width jabba as detectable control);
adversary extracts features at wrong geometry (1 band; 8 bands order4;
12 bands order4; 12 bands order12 floor100; 16 bands order12) and
(a) trains+tests LOTO at the wrong geometry, (b) transfer: trains pooled
features at true geometry, tests pooled at wrong geometry (pooled
feature dimension is geometry-independent).

Same classifier methodology as multiband_classifier.py: LOTO logistic
(numpy, L2=1.0), 30 s segments, pooled 37 features + full per-band.
Embeddings decode-verified; failures dropped from LOTO and reported.
Cache: ~/dynstego/stealth-auc-cache (resumable).
"""
import os, sys, json, time
os.environ.setdefault("FFTBAND_ORDER", "12")
import numpy as np
from concurrent.futures import ProcessPoolExecutor, as_completed

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import multiband_classifier as mb

CACHE = os.environ.get("DYNS_CACHE",
                       os.path.expanduser("~/dynstego/stealth-auc-cache"))
KEY, MSG, TRACKS = mb.KEY, mb.MSG, mb.TRACKS
TRUE_GEOM = (12, 12, 250.0)  # bands, order, floor
WRONG_GEOMS = [
    ("1band", 1, 12, 250.0),
    ("8band-o4", 8, 4, 250.0),
    ("12band-o4", 12, 4, 250.0),
    ("12band-o12-floor100", 12, 12, 100.0),
    ("16band-o12", 16, 12, 250.0),
]
# name, channel, kind
CONFIGS = [
    ("width-stealth-4band-o12", "width", "stealth", 4),
    ("width-stealth-8band-o12", "width", "stealth", 8),
    ("width-stealth-12band-o12", "width", "stealth", 12),
    ("fft-stealth-4band-o12", "fft", "stealth", 4),
    ("fft-stealth-8band-o12", "fft", "stealth", 8),
    ("fft-stealth-12band-o12", "fft", "stealth", 12),
    ("width-jabba-12band-o12-ctl", "width", "jabba", 12),
]
UNKNOWN_SOURCES = ["width-stealth-12band-o12", "fft-stealth-12band-o12",
                   "width-jabba-12band-o12-ctl"]


def width_bands_geom(x, sr, bands, order, floor):
    import deathstar as ds
    cfg = ds.resolve_config({"preset": "jabba", "bands": bands,
                             "order": order, "floor_hz": floor})
    return mb.width_bands(x, sr, cfg)


def fft_bands_geom(tr, x, bands, order, floor):
    import fftband_probe as fb
    fb.ORDER = order
    fb._SOS.clear()
    meas = fb.measure(tr, x, bands, floor, bands > 1)
    out = []
    for b, (A, dA, rms_db) in enumerate(meas):
        if bands > 1 and b == 0:
            continue
        out.append((A, dA, fb.valid(rms_db)))
    return out


def fft_stealth_encode(tr, nbands, floor=250.0):
    """Guard-none touch-only-flips payload-only FFT amplitude stealth."""
    import fftband_probe as fb
    import rancor as R
    fb.ORDER = 12
    fb._SOS.clear()
    untouched = nbands > 1
    comps = [[c.astype(np.float32) for c in
              fb.split_iter(tr.x[:, ch], tr.sr, nbands, floor, untouched)]
             for ch in range(2)]
    meas = fb.measure(tr, tr.x, nbands, floor, untouched)
    bands = []
    for b in range(fb.ncomp(nbands, untouched)):
        A, dA, rms_db = meas[b]
        if untouched and b == 0:
            bands.append(dict(dA=dA, cand=[], sel=[], inactive=True))
            continue
        cand = R.candidates(dA, fb.valid(rms_db))
        sel = [cand[i] for i in R.select_indices(
            KEY, len(cand), R.DENSITY_DEN, b"fftband-select-%d" % b)]
        bands.append(dict(dA=dA, cand=cand, sel=sel))
    capacity = sum(len(b["sel"]) for b in bands)
    bits = fb.frame_bits(MSG)
    if len(bits) > capacity:
        raise ValueError(f"capacity {capacity} < {len(bits)}")
    desired = [dict() for _ in bands]
    k = 0
    for b in range(len(bands)):
        for p in bands[b]["sel"]:
            if k < len(bits):
                desired[b][p] = bits[k]
                k += 1
    targets = []
    flips = 0
    for b in range(len(bands)):
        t = {}
        if not bands[b].get("inactive"):
            for p, want in desired[b].items():
                if (1 if bands[b]["dA"][p] >= 0 else 0) == want:
                    continue
                mag = max(0.1, abs(bands[b]["dA"][p]))
                t[p] = mag if want else -mag
                flips += 1
        targets.append(t)
    gains = [np.zeros(tr.total) for _ in bands]
    for b in range(len(bands)):
        for p, t in targets[b].items():
            adj = (t - bands[b]["dA"][p]) / 2.0
            gains[b][2 * p] += adj
            gains[b][2 * p + 1] -= adj
    cand_sets = [set(b["cand"]) for b in bands]
    converged, iters = False, 0
    for it in range(60):
        iters = it + 1
        out = fb.render(tr, comps, gains)
        meas2 = fb.measure(tr, out, nbands, floor, untouched)
        any_fix = False
        for b in range(len(bands)):
            if bands[b].get("inactive"):
                continue
            A2, dA2, rms2 = meas2[b]
            cand2 = set(R.candidates(dA2, fb.valid(rms2)))
            fix = {p: t for p, t in targets[b].items()
                   if abs(dA2[p] - t) > 0.1}
            for p, want in desired[b].items():
                if (1 if dA2[p] >= 0 else 0) != want and p not in fix:
                    mag = max(0.1, abs(bands[b]["dA"][p]))
                    fix[p] = mag if want else -mag
                    targets[b][p] = fix[p]
            for p in cand2 ^ cand_sets[b]:
                if p not in fix and p not in targets[b]:
                    fix[p] = bands[b]["dA"][p]
            if fix:
                any_fix = True
                for p, t in fix.items():
                    adj = 0.85 * (t - dA2[p]) / 2.0
                    gains[b][2 * p] += adj
                    gains[b][2 * p + 1] -= adj
        if not any_fix:
            converged = True
            break
    out = fb.render(tr, comps, gains)
    dec, errors, drift = fb.decode_signal(
        tr, out, nbands, floor, untouched, [b["cand"] for b in bands])
    null_rel = 20 * np.log10(np.sqrt(np.mean((out - tr.x) ** 2)) /
                             (np.sqrt(np.mean(tr.x ** 2)) + 1e-18))
    info = dict(capacity=int(capacity), null_db=float(null_rel),
                converged=bool(converged), repair_iters=int(iters),
                decode_ok=bool(dec == MSG), bit_errors=int(errors),
                cand_drift=int(drift), flips=int(flips),
                payload_bits=len(bits),
                bands_touched=[b for b in range(len(bands)) if desired[b]],
                max_gain_db=float(max(np.max(np.abs(g)) for g in gains)))
    return out, info


def save_feats(tag, bands):
    pooled, full = mb.segment_features(bands)
    np.savez(os.path.join(CACHE, tag + ".npz"), pooled=pooled, full=full)
    return len(pooled)


def clean_job(args):
    os.makedirs(CACHE, exist_ok=True)
    channel, geom_name, bands, order, floor, track = args
    tag = f"clean-{channel}-{geom_name}-{track}"
    if os.path.exists(os.path.join(CACHE, tag + ".npz")):
        return tag, "cached"
    t0 = time.time()
    sr, x = mb.load_track(track)
    if channel == "width":
        bl = width_bands_geom(x, sr, bands, order, floor)
    else:
        import fftband_probe as fb
        tr = fb.Track(os.path.join(mb.CORPUS, track + ".wav"))
        bl = fft_bands_geom(tr, x, bands, order, floor)
    n = save_feats(tag, bl)
    return tag, f"{n} segs {time.time()-t0:.0f}s"


def embed_job(args):
    os.makedirs(CACHE, exist_ok=True)
    name, channel, kind, nbands, track = args
    tag = f"{name}-{track}"
    js = os.path.join(CACHE, tag + ".json")
    need_wrong = name in UNKNOWN_SOURCES
    wrong_tags = [f"{name}-as-{g[0]}-{track}" for g in WRONG_GEOMS] \
        if need_wrong else []
    if (os.path.exists(os.path.join(CACHE, tag + ".npz"))
            and os.path.exists(js)
            and all(os.path.exists(os.path.join(CACHE, t + ".npz"))
                    for t in wrong_tags)):
        return tag, "cached"
    t0 = time.time()
    sr, x = mb.load_track(track)
    info = {"config": name, "track": track, "channel": channel,
            "kind": kind, "bands": nbands, "order": 12, "floor_hz": 250.0}
    try:
        if channel == "width":
            import deathstar as ds
            preset = "lukeskywalker" if kind == "stealth" else "jabba"
            cfg = ds.resolve_config({"preset": preset, "bands": nbands,
                                     "order": 12, "floor_hz": 250.0})
            info["capacity"] = int(ds.width_capacity(x, sr, cfg, KEY))
            y = ds.width_encode(x, sr, MSG, KEY, cfg)
            info["decode_ok"] = bool(ds.width_decode(y, sr, KEY, cfg) == MSG)
            info["null_db"] = float(20 * np.log10(
                np.sqrt(np.mean((y - x) ** 2)) /
                (np.sqrt(np.mean(x ** 2)) + 1e-18)))
            # touched/flips accounting: desired slots band-major
            bands_info, *_ = ds._width_bands(x, sr, cfg)
            ds._WIDTH_KEY[0] = KEY
            bits = ds._frame_bits_magic(MSG, ds.RANCOR_MAGIC)
            info["payload_bits"] = len(bits)
            k, flips, touched = 0, 0, []
            for b in range(len(bands_info)):
                got = False
                for p in bands_info[b]["sel"]:
                    if k < len(bits):
                        got = True
                        if kind == "stealth" and \
                                (1 if bands_info[b]["dw"][p] >= 0 else 0) != bits[k]:
                            flips += 1
                        k += 1
                if got:
                    touched.append(b)
            info["flips"] = flips if kind == "stealth" else None
            info["bands_touched"] = touched
            save_feats(tag, mb.width_bands(y, sr, cfg))
            if need_wrong:
                for gname, gb, go, gf in WRONG_GEOMS:
                    save_feats(f"{name}-as-{gname}-{track}",
                               width_bands_geom(y, sr, gb, go, gf))
        else:
            import fftband_probe as fb
            tr = fb.Track(os.path.join(mb.CORPUS, track + ".wav"))
            y, einfo = fft_stealth_encode(tr, nbands)
            info.update(einfo)
            save_feats(tag, fft_bands_geom(tr, y, nbands, 12, 250.0))
            if need_wrong:
                for gname, gb, go, gf in WRONG_GEOMS:
                    save_feats(f"{name}-as-{gname}-{track}",
                               fft_bands_geom(tr, y, gb, go, gf))
    except Exception as exc:
        info["decode_ok"] = False
        info["error"] = f"{type(exc).__name__}: {exc}"
        with open(js, "w") as fh:
            json.dump(info, fh, indent=1)
        return tag, f"FAILED {info['error']} {time.time()-t0:.0f}s"
    info["wall_s"] = round(time.time() - t0, 1)
    with open(js, "w") as fh:
        json.dump(info, fh, indent=1)
    return tag, (f"decode_ok={info['decode_ok']} null={info['null_db']:.1f} "
                 f"cap={info['capacity']} flips={info.get('flips')} "
                 f"{time.time()-t0:.0f}s")


def load_feats(tag, kind="pooled"):
    return np.load(os.path.join(CACHE, tag + ".npz"))[kind]


def auc_entry(clean_tags, emb_tags, tracks):
    """clean_tags/emb_tags: dict track->tag. Returns pooled/full/spike."""
    entry = {}
    for kind in ("pooled", "full"):
        clean = {t: load_feats(clean_tags[t], kind) for t in tracks}
        emb = {t: load_feats(emb_tags[t], kind) for t in tracks}
        a, per = mb.loto(clean, emb, tracks)
        entry[f"auc_{kind}"] = a
        entry[f"auc_{kind}_per_track"] = per
        entry[f"n_features_{kind}"] = int(clean[tracks[0]].shape[1])
    idx = len(mb.EDGES) - 1 + 7
    clean = {t: load_feats(clean_tags[t]) for t in tracks}
    emb = {t: load_feats(emb_tags[t]) for t in tracks}
    s = np.concatenate([np.concatenate([clean[t][:, idx] for t in tracks]),
                        np.concatenate([emb[t][:, idx] for t in tracks])])
    y = np.array([0] * sum(len(clean[t]) for t in tracks) +
                 [1] * sum(len(emb[t]) for t in tracks))
    entry["auc_spike1_single_feature"] = mb.auc(s, y)
    entry["spike1_clean_mean"] = float(np.mean(
        np.concatenate([clean[t][:, idx] for t in tracks])))
    entry["spike1_emb_mean"] = float(np.mean(
        np.concatenate([emb[t][:, idx] for t in tracks])))
    entry["center_clean_mean"] = float(np.mean(
        np.concatenate([clean[t][:, 0] for t in tracks])))
    entry["center_emb_mean"] = float(np.mean(
        np.concatenate([emb[t][:, 0] for t in tracks])))
    entry["segments_per_class"] = int(sum(len(clean[t]) for t in tracks))
    return entry


def transfer_auc(train_clean, train_emb, test_clean, test_emb, tracks):
    """Train pooled LOTO on train geometry, test pooled on test geometry."""
    all_s, all_y, per = [], [], {}
    for held in tracks:
        rest = [t for t in tracks if t != held]
        Xtr = np.vstack([load_feats(train_clean[t]) for t in rest] +
                        [load_feats(train_emb[t]) for t in rest])
        ytr = np.array([0] * sum(len(load_feats(train_clean[t]))
                                 for t in rest) +
                       [1] * sum(len(load_feats(train_emb[t]))
                                 for t in rest), float)
        w, b, mu, sd = mb.train_logreg(Xtr, ytr)
        Xte = np.vstack([load_feats(test_clean[held]),
                         load_feats(test_emb[held])])
        yte = np.array([0] * len(load_feats(test_clean[held])) +
                       [1] * len(load_feats(test_emb[held])))
        s = ((Xte - mu) / sd) @ w + b
        per[held] = mb.auc(s, yte)
        all_s.extend(s)
        all_y.extend(yte)
    return mb.auc(np.array(all_s), np.array(all_y)), per


def main():
    os.makedirs(CACHE, exist_ok=True)
    workers = int(os.environ.get("MB_WORKERS", "6"))
    order = {t: i for i, t in enumerate(
        ["innocente-master", "sabrina-premaster", "nightclub-premaster",
         "golden-master", "more-master", "digitalghost-master"])}
    clean_geoms = [("width", f"{b}band-o12", b, 12, 250.0)
                   for b in (4, 8, 12)] + \
                  [("fft", f"{b}band-o12", b, 12, 250.0)
                   for b in (4, 8, 12)] + \
                  [(ch, g[0], g[1], g[2], g[3])
                   for ch in ("width", "fft") for g in WRONG_GEOMS]
    clean_jobs = [(ch, gn, b, o, f, t) for ch, gn, b, o, f in clean_geoms
                  for t in TRACKS]
    embed_jobs = [(n, ch, k, nb, t) for n, ch, k, nb in CONFIGS
                  for t in TRACKS]
    embed_jobs.sort(key=lambda j: order[j[4]])
    clean_jobs.sort(key=lambda j: order[j[5]])
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(embed_job, j) for j in embed_jobs]
        futs += [pool.submit(clean_job, j) for j in clean_jobs]
        for fut in as_completed(futs):
            tag, msg = fut.result()
            print(tag, msg, flush=True)

    results = {"configs": {}, "unknown_geometry": {}}
    cfg_tracks = {}
    for name, channel, kind, nbands in CONFIGS:
        infos, tracks = {}, []
        for t in TRACKS:
            with open(os.path.join(CACHE, f"{name}-{t}.json")) as fh:
                infos[t] = json.load(fh)
            if infos[t].get("decode_ok"):
                tracks.append(t)
        cfg_tracks[name] = tracks
        entry = {"channel": channel, "kind": kind, "bands": nbands,
                 "order": 12, "floor_hz": 250.0,
                 "tracks_used": tracks,
                 "tracks_dropped": [t for t in TRACKS if t not in tracks],
                 "per_track_info": infos}
        if len(tracks) >= 3:
            clean_tags = {t: f"clean-{channel}-{nbands}band-o12-{t}"
                          for t in tracks}
            emb_tags = {t: f"{name}-{t}" for t in tracks}
            entry.update(auc_entry(clean_tags, emb_tags, tracks))
        results["configs"][name] = entry
        print(name, "tracks", len(tracks), "AUC pooled",
              entry.get("auc_pooled"), "full", entry.get("auc_full"),
              flush=True)

    for name in UNKNOWN_SOURCES:
        channel = results["configs"][name]["channel"]
        tracks = cfg_tracks[name]
        src = {"true_geometry": "12band-o12-floor250",
               "tracks_used": tracks, "adversary": {}}
        true_clean = {t: f"clean-{channel}-12band-o12-{t}" for t in tracks}
        true_emb = {t: f"{name}-{t}" for t in tracks}
        for gname, gb, go, gf in WRONG_GEOMS:
            clean_tags = {t: f"clean-{channel}-{gname}-{t}" for t in tracks}
            emb_tags = {t: f"{name}-as-{gname}-{t}" for t in tracks}
            e = {"bands": gb, "order": go, "floor_hz": gf}
            e.update(auc_entry(clean_tags, emb_tags, tracks))
            ta, tper = transfer_auc(true_clean, true_emb,
                                    clean_tags, emb_tags, tracks)
            e["auc_transfer_train_true_test_wrong_pooled"] = ta
            e["auc_transfer_per_track"] = tper
            src["adversary"][gname] = e
            print(name, "as", gname, "AUC pooled", e["auc_pooled"],
                  "full", e["auc_full"], "transfer", ta, flush=True)
        results["unknown_geometry"][name] = src

    out = os.path.join(BASE, "stealth-multiband-classifier-results.json")
    with open(out, "w") as fh:
        json.dump(results, fh, indent=1)
    print("wrote", out)


if __name__ == "__main__":
    main()
