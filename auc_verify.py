#!/usr/bin/env python3
"""Verify darthvader per-channel AUC 0.499, 2026-12-15.

Tess asked for another test to verify the per-channel darthvader AUC
0.499 measured on the six confirmation masters (per-channel-fft-
2026-12-15.md). Two arms, all compute on bailetaraan, fresh embeds
(no cache reuse):

  replication : the original 6 confirmation masters, same payloads/
                keys/features as per_channel_fft.py. Deterministic
                encoder + classifier, so this must reproduce
                0.499259... exactly or something changed.
  independent : the 12 repro-corpus tracks (6 other-artists + 6 unused
                siblings), never used in the 0.499 measurement and
                never embedded per-channel before.

Method per track: darthvader differential preset embedded separately
into L and R (payloads "Left Death Star!!!" / "Right Death Star!!",
keys rebellion-key-left / rebellion-key-right, as the original),
decode each channel back out of the recombined stereo signal,
wrong-key and cross-channel-key controls must fail.

Classifier: leave-one-track-out logistic (multiband_classifier.loto,
L2=1.0), 30 s segments, adversary knows scheme. Feature sets:
  pooled : exact original -- |pair-ratio| histogram (10 bins) per
           channel, concatenated L+R (20 dims).
  mb_pooled / full : multiband_classifier.segment_features applied to
           the dynamics series per channel (base = window peak dB,
           delta = pair ratio): finer histogram, sign balance/
           autocorrelation, spike fractions at 1.0/3.0 dB, guard-zone
           and candidate fractions, base stats; "full" adds per-series
           center/spike/candidate fractions. Concatenated L+R. A
           stronger adversary than the original histogram.

Random arm: independent set again with per-track random 18-byte
payloads and keys (seeded by slug), to separate an inherent sign-
sequence leak from a fixed-payload sign-balance artifact. Feature-
group ablation on the mbpooled set pinpoints the leaking family.

Positive control: stormtrooper per-channel on the independent set,
same pooled features -- classifier must find it (AUC ~1.0) or a
near-chance darthvader result would be meaningless.

Uncertainty: cluster bootstrap over tracks (resample held-out tracks'
LOTO scores with replacement, 4000 reps) for a 95% CI on pooled AUC
per set. Segments within a track are correlated, so track is the
resampling unit.
"""
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

SETS = {
    "replication": (os.path.expanduser("~/dynstego/confirm-corpus"),
                    ["catch-master", "hearts-master",
                     "midnightride-master", "psyop-master",
                     "whatitsounds-master", "velvetmind"]),
    "independent": (os.path.expanduser("~/dynstego/repro-corpus"),
                    ["caustic-buggy", "heatsync-continuum",
                     "male-tears-talk-to-me", "neon-funeral-avolition",
                     "hyperestis-o-diva", "matt-hart-decimate",
                     "caustic-hold-that-tiger", "heatsync-far-beyond",
                     "male-tears-leave-it-alone",
                     "neon-funeral-high-tech-low-life",
                     "hyperestis-safe-house", "matt-hart-i-am-overlord"]),
}
PAYLOADS = [b"Left Death Star!!!", b"Right Death Star!!"]
KEYS = [b"rebellion-key-left", b"rebellion-key-right"]
# Random arm: per-track payloads/keys, to separate an inherent sign
# leak from a fixed-payload sign-balance artifact.
SETS["independent_rand"] = SETS["independent"]
WRONG = b"empire-key"


def null_db(y, x):
    return float(20 * np.log10(np.sqrt(np.mean((y - x) ** 2)) /
                                (np.sqrt(np.mean(x ** 2)) + 1e-18)))


def hist_feats(x, sr):
    """Exact original dyn_hist_feats from per_channel_fft.py."""
    import deathstar as ds
    edges = np.array([0, 0.1, 0.3, 0.5, 0.8, 1.0, 1.2, 1.5, 2.0, 3.0, 1e9])
    vals, _, _ = ds.window_peaks(x, sr, 100.0)
    ratio = np.abs(ds.pair_ratios(vals))
    seg = 150
    rows = []
    for i in range(0, len(ratio) - seg + 1, seg):
        h, _ = np.histogram(ratio[i:i + seg], bins=edges)
        rows.append((h / h.sum()).tolist())
    return np.array(rows)


def mb_feats(x, sr, cfg):
    """segment_features on the dynamics series of one channel."""
    import deathstar as ds
    import multiband_classifier as mb
    vals, _, _ = ds.window_peaks(x, sr, 100.0)
    ratio = ds.pair_ratios(vals)
    base = 20 * np.log10(np.maximum(vals, 1e-6))
    floor = 10 ** (cfg["min_peak_db"] / 20)
    valid = vals >= floor
    pooled, full = mb.segment_features([(base, ratio, valid)])
    return pooled, full


def track_job(job):
    try:
        return _track_job(job)
    except Exception as exc:  # encoder refuses loudly; record, drop from AUC
        setname, slug, preset = job
        out = {"set": setname, "slug": slug, "preset": preset,
               "error": f"{type(exc).__name__}: {exc}",
               "channels": [{"decode_exact": False},
                            {"decode_exact": False}],
               "capacity_total": None, "null_db": None, "segments": 0}
        return job, out, {}


def _track_job(job):
    setname, slug, preset = job
    import deathstar as ds
    import rancor as R
    corpus = SETS[setname][0]
    sr, x = R.load(os.path.join(corpus, slug + ".wav"))
    cfg = ds.resolve_config({"preset": preset})
    payloads, keys = PAYLOADS, KEYS
    if setname.endswith("_rand"):
        import hashlib
        payloads = [hashlib.shake_256(
            f"auc-verify-{slug}-{ch}".encode()).digest(18)
            for ch in (0, 1)]
        keys = [hashlib.shake_256(
            f"auc-verify-key-{slug}-{ch}".encode()).digest(16)
            for ch in (0, 1)]
    y = np.zeros_like(x)
    chans, feats = [], {}
    for ch in (0, 1):
        mono = x[:, ch:ch + 1].copy()
        cap = int(ds.diff_capacity(mono, sr, cfg))
        ych = ds.diff_encode(mono, sr, payloads[ch], keys[ch], cfg)
        y[:, ch:ch + 1] = ych
        chans.append({"capacity": cap, "null_db": null_db(ych, mono)})
        feats[f"clean_{ch}_pooled"] = hist_feats(mono, sr)
        feats[f"emb_{ch}_pooled"] = hist_feats(ych, sr)
        cp, cf = mb_feats(mono, sr, cfg)
        ep, ef = mb_feats(ych, sr, cfg)
        feats[f"clean_{ch}_mbpooled"] = cp
        feats[f"emb_{ch}_mbpooled"] = ep
        feats[f"clean_{ch}_full"] = cf
        feats[f"emb_{ch}_full"] = ef
    for ch in (0, 1):
        mono = y[:, ch:ch + 1]
        chans[ch].update(
            decode_exact=bool(ds.diff_decode(mono, sr, keys[ch], cfg)
                              == payloads[ch]),
            wrong_key_ok=bool(ds.diff_decode(mono, sr, WRONG, cfg)
                              == payloads[ch]),
            cross_key_ok=bool(ds.diff_decode(mono, sr, keys[1 - ch], cfg)
                              == payloads[ch]))
    out = {"set": setname, "slug": slug, "preset": preset, "sr": int(sr),
           "duration_s": round(len(x) / sr, 1), "channels": chans,
           "capacity_total": int(sum(c["capacity"] for c in chans)),
           "null_db": null_db(y, x),
           "peak_dbfs": float(20 * np.log10(np.max(np.abs(y)) + 1e-18)),
           "segments": int(len(feats["clean_0_pooled"]))}
    return job, out, feats


def concat(feats, kind, which):
    n = min(len(feats[f"{which}_0_{kind}"]), len(feats[f"{which}_1_{kind}"]))
    return np.hstack([feats[f"{which}_0_{kind}"][:n],
                      feats[f"{which}_1_{kind}"][:n]])


def loto_scores(clean, emb, tracks):
    """Same as multiband_classifier.loto but keeps held-out scores."""
    import multiband_classifier as mb
    per, scores = {}, {}
    for held in tracks:
        rest = [t for t in tracks if t != held]
        Xtr = np.vstack([clean[t] for t in rest] + [emb[t] for t in rest])
        ytr = np.array([0] * sum(len(clean[t]) for t in rest) +
                       [1] * sum(len(emb[t]) for t in rest), float)
        w, b, mu, sd = mb.train_logreg(Xtr, ytr)
        Xte = np.vstack([clean[held], emb[held]])
        yte = np.array([0] * len(clean[held]) + [1] * len(emb[held]))
        s = ((Xte - mu) / sd) @ w + b
        per[held] = mb.auc(s, yte)
        scores[held] = (s, yte)
    all_s = np.concatenate([scores[t][0] for t in tracks])
    all_y = np.concatenate([scores[t][1] for t in tracks])
    return mb.auc(all_s, all_y), per, scores


def cluster_bootstrap_ci(scores, tracks, reps=4000, seed=20261215):
    import multiband_classifier as mb
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(reps):
        pick = rng.choice(len(tracks), size=len(tracks), replace=True)
        s = np.concatenate([scores[tracks[i]][0] for i in pick])
        y = np.concatenate([scores[tracks[i]][1] for i in pick])
        vals.append(mb.auc(s, y))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return [float(lo), float(hi)]


def auc_block(results, feats_by_key, setname, preset, slugs=None):
    tracks_all = slugs or SETS[setname][1]
    ok = [t for t in tracks_all
          if all(c["decode_exact"]
                 for c in results[(setname, t, preset)]["channels"])]
    entry = {"tracks_decode_ok": ok,
             "tracks_dropped": [t for t in tracks_all if t not in ok],
             "segments_per_track": {
                 t: results[(setname, t, preset)]["segments"]
                 for t in tracks_all}}
    for kind in ("pooled", "mbpooled", "full"):
        clean = {t: concat(feats_by_key[(setname, t, preset)], kind,
                           "clean") for t in ok}
        emb = {t: concat(feats_by_key[(setname, t, preset)], kind,
                         "emb") for t in ok}
        a, per, scores = loto_scores(clean, emb, ok)
        entry[f"auc_{kind}"] = a
        entry[f"auc_{kind}_per_track"] = per
        entry[f"auc_{kind}_ci95_cluster_bootstrap"] = \
            cluster_bootstrap_ci(scores, ok)
        entry[f"feature_dim_{kind}"] = int(clean[ok[0]].shape[1])
    return entry


def main():
    t0 = time.time()
    jobs = ([("replication", t, "darthvader") for t in SETS["replication"][1]]
            + [("independent", t, "darthvader")
               for t in SETS["independent"][1]]
            + [("independent", t, "stormtrooper")
               for t in SETS["independent"][1]]
            + [("independent_rand", t, "darthvader")
               for t in SETS["independent"][1]])
    results, feats_by_key = {}, {}
    with ProcessPoolExecutor(max_workers=10) as pool:
        futs = {pool.submit(track_job, j): j for j in jobs}
        for fut in as_completed(futs):
            job, out, feats = fut.result()
            results[job] = out
            feats_by_key[job] = feats
            print(job, "cap", out["capacity_total"], "null",
                  (round(out["null_db"], 2)
                   if out["null_db"] is not None else None), "decode",
                  [c["decode_exact"] for c in out["channels"]],
                  "wrong/cross",
                  [(c.get("wrong_key_ok"), c.get("cross_key_ok"))
                   for c in out["channels"]],
                  out.get("error", ""), flush=True)

    auc = {
        "darthvader_replication6": auc_block(
            results, feats_by_key, "replication", "darthvader"),
        "darthvader_independent12": auc_block(
            results, feats_by_key, "independent", "darthvader"),
        "darthvader_independent_other6": auc_block(
            results, feats_by_key, "independent", "darthvader",
            SETS["independent"][1][:6]),
        "darthvader_independent_unused6": auc_block(
            results, feats_by_key, "independent", "darthvader",
            SETS["independent"][1][6:]),
        "darthvader_independent12_random_payload_key": auc_block(
            results, feats_by_key, "independent_rand", "darthvader"),
        "stormtrooper_independent12_control": auc_block(
            results, feats_by_key, "independent", "stormtrooper"),
    }
    # combined 18-track LOTO (darthvader): pool both sets' features
    combined_results = {}
    combined_feats = {}
    for setname in ("replication", "independent"):
        for t in SETS[setname][1]:
            key = ("combined", f"{setname}:{t}", "darthvader")
            combined_results[key] = results[(setname, t, "darthvader")]
            combined_feats[key] = feats_by_key[(setname, t, "darthvader")]
    all_slugs = [f"{s}:{t}" for s in ("replication", "independent")
                 for t in SETS[s][1]]
    # auc_block indexes SETS[setname]; do combined manually
    ok = [t for t in all_slugs
          if all(c["decode_exact"]
                 for c in combined_results[("combined", t,
                                            "darthvader")]["channels"])]
    entry = {"tracks_decode_ok": ok}
    for kind in ("pooled", "mbpooled", "full"):
        clean = {t: concat(combined_feats[("combined", t, "darthvader")],
                           kind, "clean") for t in ok}
        emb = {t: concat(combined_feats[("combined", t, "darthvader")],
                         kind, "emb") for t in ok}
        a, per, scores = loto_scores(clean, emb, ok)
        entry[f"auc_{kind}"] = a
        entry[f"auc_{kind}_per_track"] = per
        entry[f"auc_{kind}_ci95_cluster_bootstrap"] = \
            cluster_bootstrap_ci(scores, ok)
    auc["darthvader_combined18"] = entry

    # Feature-group ablation on mbpooled (37 dims/channel, L+R concat):
    # which feature family carries the richer adversary's signal?
    groups = {
        "hist": list(range(0, 19)),
        "sign": list(range(19, 23)),
        "absd_stats": list(range(23, 26)),
        "spikes_guard_candidate": list(range(26, 30)),
        "base": list(range(30, 36)),
        "valid_frac": [36],
    }
    groups["hist+sign"] = groups["hist"] + groups["sign"]
    groups["hist+base"] = groups["hist"] + groups["base"]
    groups["all_but_sign"] = [i for i in range(37)
                              if i not in groups["sign"]]
    groups["all_but_base"] = [i for i in range(37)
                              if i not in groups["base"]]
    groups["sign_mean_only"] = [19]
    groups["sign_ac_only"] = [20, 21, 22]

    def ablation(pairs):
        """pairs: list of (feats_key, label); darthvader decode-ok only."""
        res = {}
        for gname, idx in groups.items():
            cols = idx + [i + 37 for i in idx]
            clean, emb, labels = {}, {}, []
            for key, label in pairs:
                if not all(c["decode_exact"]
                           for c in results[key]["channels"]):
                    continue
                labels.append(label)
                clean[label] = concat(feats_by_key[key], "mbpooled",
                                      "clean")[:, cols]
                emb[label] = concat(feats_by_key[key], "mbpooled",
                                    "emb")[:, cols]
            a, per, _ = loto_scores(clean, emb, labels)
            res[gname] = {"auc": a, "per_track": per}
        return res

    abl = {
        "darthvader_replication6": ablation(
            [(("replication", t, "darthvader"), t)
             for t in SETS["replication"][1]]),
        "darthvader_independent12": ablation(
            [(("independent", t, "darthvader"), t)
             for t in SETS["independent"][1]]),
        "darthvader_independent12_random_payload_key": ablation(
            [(("independent_rand", t, "darthvader"), t)
             for t in SETS["independent"][1]]),
        "darthvader_combined18": ablation(
            [(("replication", t, "darthvader"), f"replication:{t}")
             for t in SETS["replication"][1]]
            + [(("independent", t, "darthvader"), f"independent:{t}")
               for t in SETS["independent"][1]]),
    }

    # Clean vs embedded sign-mean (mbpooled col 19 per channel): the
    # leaking statistic, recorded directly.
    sign_means = {}
    for setname, preset in (("replication", "darthvader"),
                            ("independent", "darthvader"),
                            ("independent_rand", "darthvader")):
        cm, em = [], []
        for t in SETS[setname][1]:
            f = feats_by_key[(setname, t, preset)]
            for ch in (0, 1):
                cm.extend(f[f"clean_{ch}_mbpooled"][:, 19].tolist())
                em.extend(f[f"emb_{ch}_mbpooled"][:, 19].tolist())
        sign_means[setname] = {
            "clean_mean": float(np.mean(cm)),
            "emb_mean": float(np.mean(em)),
            "clean_std": float(np.std(cm)),
            "emb_std": float(np.std(em)),
            "segments_x_channels": len(cm)}

    out = {
        "question": "verify darthvader per-channel AUC 0.499",
        "sign_mean_stats": sign_means,
        "ablation_mbpooled_groups": abl,
        "original_auc_pooled_replication6": 0.49925925925925924,
        "tracks": {f"{s}:{t}:{p}": results[(s, t, p)]
                   for (s, t, p) in sorted(results)},
        "auc": auc,
        "wall_s": round(time.time() - t0, 1),
    }
    dst = os.path.join(BASE, "auc-verify-results.json")
    with open(dst, "w") as fh:
        json.dump(out, fh, indent=1)
    for name, e in auc.items():
        print(name, {k: (round(v, 4) if isinstance(v, float) else v)
                     for k, v in e.items()
                     if k.startswith("auc_") and "per_track" not in k})
    print("sign_means", {k: {kk: round(vv, 4) if isinstance(vv, float)
                             else vv for kk, vv in v.items()}
                         for k, v in sign_means.items()})
    for name, e in abl.items():
        print("ablation", name,
              {g: round(v["auc"], 4) for g, v in e.items()})
    print("wrote", dst, "wall", out["wall_s"])


if __name__ == "__main__":
    main()
