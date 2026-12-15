#!/usr/bin/env python3
"""Randomized flippable-options interaction sweep (2026-12-15).

Tess's ask: "test random flippable options to see what interactions
are on decodability. Just to have a wide breadth of data."

Pre-registered design (seed 20261215, reproducible):
  Three arms, one per scheme in deathstar.py. Each arm samples
  a preset, then independently flips each flippable option with
  probability 0.6 to a uniformly chosen level (options that
  actually exist for that scheme and pass deathstar.validate();
  no invented flags). The three sign-fix flags are stratified:
  12 differential combos per each of the 8 on/off triples. Width
  geometry is stratified 18 fixed / 18 key. Each combination is run
  on a seeded random subset of carriers. Payload is a seeded random
  12 bytes (168 framed bits) with a seeded random key per job; if
  capacity refuses it, the refusal is recorded and a 4-byte payload
  (104 framed bits) is tried so decodability conditional on fitting
  is still measured (flagged payload_bytes=4).
    differential: 96 combos x 6 carriers (3 if sign-chaff at
      win<=50 ms, greedy chaff cost). Options: preset base
      {stormtrooper,grandmoff,darthvader,sith}, mode, win_ms,
      density_den, ratio_db, chaff, guard, mag_floor, mag_cap,
      min_peak_db, touch, payload_only, mag_mode, and the three
      sign-fix flags independently on/off.
    threshold: 48 combos x 6 carriers. Options: preset base
      {moff}, mode {weak,strong}, win_ms, density_den, margin_db,
      chaff, statistic, channels, candidate_band_db, max_nudge_db,
      touch, payload_only, gain_search_db.
    width: 36 combos x 3 carriers. Options: preset base
      {jabba,bobafett,lukeskywalker}, mode, win_ms, density_den,
      ratio_db, chaff, guard, geometry {fixed,key}; when fixed,
      bands {1,4,8,12}, floor_hz {200,250,400}, order {4,8,12}
      (floor>=200 always, per the below-200 Hz rule).
  Per job: capacity bits, refusal/non-convergence, clean exact
  decode, null dB relative to carrier RMS, peak dBFS, wrong-key
  decode (must fail), and transform decodes: static gain +2.5 dB,
  ride +-2 dB/60 s, mono fold (known-negative control), MP3 320k
  on a seeded ~15% subset (ffmpeg). Width arm: gain/mono/wrongkey
  on all jobs, ride/MP3 on the subset (multiband decode cost).
  Threshold extract uses the embed-side median thresh_db exactly
  (the recorded-thresh workflow), gain search as configured.

Analysis (--analyze): main effects per option level (n, refusal
rate, clean decode rate among embedded, median capacity, median
null, transform survival) and two-way interaction cells (n>=24)
ranked by deviation of clean-decode / transform survival from the
additive marginal expectation, with counts. Capacity cost of every
combination is in the raw JSONL/JSON; medians per level in the
summary. Failures and refusals are results, not exclusions.

Compute: run on bailetaraan only, BLAS/OpenMP threads capped at 1,
--jobs <= 6. Checkpointed JSONL; rerunning resumes.
"""
import argparse, hashlib, itertools, json, os, random, statistics
import subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.io import wavfile
import deathstar as ds

SEED = 20261215


def _flip(rng, opt, key, levels, p=0.6):
    """Independently override a preset option with prob. p."""
    if rng.random() < p:
        opt[key] = rng.choice(levels)


def design():
    rng = random.Random(SEED)
    combos = []
    # stratify the three sign-fix flags: 12 combos per each of 8
    # on/off triples, shuffled; other options flipped independently
    triples = [(a, b, c) for a in (False, True)
               for b in (False, True) for c in (False, True)] * 12
    rng.shuffle(triples)
    for i in range(96):
        opt = dict(preset=rng.choice(
            ["stormtrooper", "grandmoff", "darthvader", "sith"]))
        _flip(rng, opt, "mode", ["weak", "strong", "stealth"])
        _flip(rng, opt, "win_ms", [50.0, 100.0, 200.0])
        _flip(rng, opt, "density_den", [1, 2, 4])
        _flip(rng, opt, "ratio_db", [0.75, 1.0, 1.5, 2.0])
        _flip(rng, opt, "chaff",
              ["markov", "tuned", "carrier", "uniform", "none"])
        _flip(rng, opt, "guard", ["on", "off", "sampled"])
        _flip(rng, opt, "mag_floor", [0.0, 0.3])
        _flip(rng, opt, "mag_cap", [1.2, 1.8, 2.5])
        _flip(rng, opt, "min_peak_db", [-50.0, -40.0, -30.0])
        _flip(rng, opt, "touch", ["all", "flips"])
        _flip(rng, opt, "payload_only", [True, False])
        _flip(rng, opt, "mag_mode", ["sample", "preserve"])
        (opt["sign_chaff"], opt["codeword_balance"],
         opt["matrix_embedding"]) = triples[i]
        combos.append(("differential", i, opt))
    for i in range(48):
        opt = dict(preset="moff")
        _flip(rng, opt, "mode", ["weak", "strong"])
        _flip(rng, opt, "win_ms", [50.0, 100.0, 200.0])
        _flip(rng, opt, "density_den", [2, 4, 8])
        _flip(rng, opt, "margin_db", [0.25, 0.5, 1.0])
        _flip(rng, opt, "chaff",
              ["markov", "tuned", "carrier", "uniform", "none"])
        _flip(rng, opt, "statistic", ["peak", "rms"])
        _flip(rng, opt, "channels", ["max", "per", "mid"])
        _flip(rng, opt, "candidate_band_db", [1.5, 3.0, 6.0, None])
        _flip(rng, opt, "max_nudge_db", [3.5, 6.0])
        _flip(rng, opt, "touch", ["all", "flips"])
        _flip(rng, opt, "payload_only", [True, False])
        _flip(rng, opt, "gain_search_db", [0.0, 3.0])
        combos.append(("threshold", i, opt))
    geoms = ["fixed", "key"] * 18
    rng.shuffle(geoms)
    for i in range(36):
        opt = dict(preset=rng.choice(
            ["jabba", "bobafett", "lukeskywalker"]),
            geometry=geoms[i])
        _flip(rng, opt, "mode", ["weak", "strong", "stealth"])
        _flip(rng, opt, "win_ms", [50.0, 100.0, 200.0])
        _flip(rng, opt, "density_den", [1, 2, 4])
        _flip(rng, opt, "ratio_db", [0.75, 1.0, 1.5])
        _flip(rng, opt, "chaff",
              ["markov", "tuned", "carrier", "uniform", "none"])
        _flip(rng, opt, "guard", ["on", "off", "sampled"])
        if geoms[i] == "fixed":
            opt["bands"] = rng.choice([1, 4, 8, 12, 12])
            _flip(rng, opt, "floor_hz", [200.0, 250.0, 400.0])
            _flip(rng, opt, "order", [4, 8, 12])
        combos.append(("width", i, opt))
    return combos


def job_plan(carriers):
    rng = random.Random(SEED + 1)
    jobs = []
    for scheme, idx, opt in design():
        cfg = ds.resolve_config(opt)
        errs = ds.validate(cfg, opt)
        if scheme == "differential":
            n = 3 if (opt["sign_chaff"] and cfg["win_ms"] <= 50) else 6
        elif scheme == "threshold":
            n = 6
        else:
            n = 3
        chosen = rng.sample(carriers, min(n, len(carriers)))
        for c in chosen:
            h = hashlib.sha256(
                f"{SEED}|{scheme}|{idx}|{c}".encode()).digest()
            jr = random.Random(int.from_bytes(h[:8], "big"))
            jobs.append(dict(
                job_id=f"{scheme}-{idx:03d}-{os.path.basename(c)}",
                scheme=scheme, combo=idx, carrier=c, options=opt,
                validate_errors=errs,
                key=bytes(jr.randrange(256) for _ in range(16)).hex(),
                payload=bytes(jr.randrange(256)
                              for _ in range(12)).hex(),
                mp3_subset=jr.random() < 0.15,
            ))
    return jobs


def _mp3(y, sr):
    ffmpeg = shutil_which_ffmpeg()
    if not ffmpeg:
        return None
    with tempfile.TemporaryDirectory() as td:
        src, mp3, dec = [os.path.join(td, f)
                         for f in ("in.wav", "in.mp3", "out.wav")]
        wavfile.write(src, sr, y.astype(np.float32))
        subprocess.run([ffmpeg, "-y", "-v", "error", "-i", src,
                        "-codec:a", "libmp3lame", "-b:a", "320k", mp3],
                       check=True, timeout=600)
        subprocess.run([ffmpeg, "-y", "-v", "error", "-i", mp3,
                        "-codec:a", "pcm_f32le", dec],
                       check=True, timeout=600)
        _, data = wavfile.read(dec)
    z, _, _ = ds.to_float(data)
    if z.ndim == 1:
        z = z[:, None]
    if z.shape[1] == 1 and y.shape[1] == 2:
        z = np.repeat(z, 2, axis=1)
    out = np.zeros_like(y)
    m = min(len(y), len(z))
    out[:m] = z[:m]
    return out


def shutil_which_ffmpeg():
    import shutil
    return shutil.which("ffmpeg") or (
        os.path.expanduser("~/dynstego/bin/ffmpeg")
        if os.path.exists(os.path.expanduser("~/dynstego/bin/ffmpeg"))
        else None)


def run_job(job):
    t0 = time.time()
    res = {k: job[k] for k in ("job_id", "scheme", "combo", "options",
                               "validate_errors", "mp3_subset")}
    res["carrier"] = os.path.basename(job["carrier"])
    if job["validate_errors"]:
        res.update(outcome="validate_refusal")
        return res
    key = bytes.fromhex(job["key"])
    payload = bytes.fromhex(job["payload"])
    try:
        sr, data = wavfile.read(job["carrier"])
        x, _, _ = ds.to_float(data)
        if x.ndim == 1:
            x = x[:, None]
        cfg = ds.resolve_config(job["options"])
        if cfg["scheme"] == "width" and cfg.get("geometry") == "key":
            ds.apply_key_geometry(cfg, key, job["options"])
            res["derived_geometry"] = {
                k: cfg.get(k) for k in ("bands", "floor_hz", "order",
                                        "win_ms")}
        res["resolved"] = {k: v for k, v in cfg.items()
                           if k != "edges"}
        thresh = None
        if cfg["scheme"] == "threshold":
            thresh = ds.median_thresh(x, sr, cfg)
            cap = int(ds.threshold_capacity(x, sr, cfg, thresh))
            enc = lambda p: ds.threshold_encode(x, sr, p, key, cfg,
                                                thresh)
            dec = lambda s, k=key: ds.threshold_decode(s, sr, k, cfg,
                                                       thresh)
        elif cfg["scheme"] == "width":
            cap = int(ds.width_capacity(x, sr, cfg, key))
            enc = lambda p: ds.width_encode(x, sr, p, key, cfg)
            dec = lambda s, k=key: ds.width_decode(s, sr, k, cfg)
        else:
            cap = int(ds.diff_capacity(x, sr, cfg))
            enc = lambda p: ds.diff_encode(x, sr, p, key, cfg)
            dec = lambda s, k=key: ds.diff_decode(s, sr, k, cfg)
        res["capacity_bits"] = cap
        res["framed_bits"] = len(ds.frame_bits(payload))
        try:
            y = enc(payload)
            res["payload_bytes"] = len(payload)
        except Exception as exc:
            res["refusal_12b"] = f"{type(exc).__name__}: {exc}"
            payload = payload[:4]
            res["framed_bits_fallback"] = len(ds.frame_bits(payload))
            y = enc(payload)
            res["payload_bytes"] = 4
        res["outcome"] = "embedded"
        res["null_db_rel"] = float(20 * np.log10(
            np.sqrt(np.mean((y - x) ** 2)) /
            (np.sqrt(np.mean(x ** 2)) + 1e-18)))
        res["peak_dbfs"] = float(20 * np.log10(
            np.max(np.abs(y)) + 1e-12))
        res["clean"] = bool(dec(y) == payload)
        res["wrongkey_decoded"] = bool(dec(y, b"wrong-key") == payload)
        res["gain"] = bool(dec(y * 10 ** (2.5 / 20)) == payload)
        mono = np.repeat(y.mean(axis=1, keepdims=True), y.shape[1],
                         axis=1)
        res["mono"] = bool(dec(mono) == payload)
        if job["scheme"] != "width" or job["mp3_subset"]:
            tt = np.arange(len(y)) / sr
            g = 10 ** ((2 * np.sin(2 * np.pi * tt / 60)) / 20)
            res["ride2"] = bool(dec(y * g[:, None]) == payload)
        if job["mp3_subset"]:
            z = _mp3(y, sr)
            res["mp3"] = None if z is None else bool(dec(z) == payload)
    except Exception as exc:
        res["outcome"] = ("nonconvergence"
                          if "did not converge" in str(exc)
                          else "error")
        res["error"] = f"{type(exc).__name__}: {exc}"
    res["seconds"] = round(time.time() - t0, 2)
    return res


# ---------------- analysis ----------------

def rate(rows, field):
    vals = [r[field] for r in rows if r.get(field) is not None]
    return (sum(vals), len(vals),
            round(sum(vals) / len(vals), 3) if vals else None)


def med(rows, field):
    vals = [r[field] for r in rows if r.get(field) is not None]
    return round(statistics.median(vals), 2) if vals else None


def analyze(rows):
    out = {"seed": SEED, "n_jobs": len(rows), "arms": {}}
    for scheme in ("differential", "threshold", "width"):
        arm = [r for r in rows if r["scheme"] == scheme]
        emb = [r for r in arm if r.get("outcome") == "embedded"]
        a = {
            "n": len(arm),
            "outcomes": {o: sum(1 for r in arm
                                if r.get("outcome") == o)
                         for o in sorted({r.get("outcome")
                                          for r in arm})},
            "clean": rate(emb, "clean"),
            "wrongkey_decoded": rate(emb, "wrongkey_decoded"),
            "gain": rate(emb, "gain"), "ride2": rate(emb, "ride2"),
            "mono": rate(emb, "mono"), "mp3": rate(emb, "mp3"),
            "capacity_median": med(arm, "capacity_bits"),
            "capacity_min": min((r["capacity_bits"] for r in arm
                                 if "capacity_bits" in r), default=None),
            "capacity_max": max((r["capacity_bits"] for r in arm
                                 if "capacity_bits" in r), default=None),
            "null_median": med(emb, "null_db_rel"),
            "main_effects": {}, "interactions": [],
        }
        for r in arm:  # analysis over resolved values + preset
            r.setdefault("resolved", {})
            r["resolved"]["preset"] = r["options"].get("preset")
        opt_keys = sorted({k for r in arm for k in r["resolved"]
                           if k not in ("scheme", "thresh_db",
                                        "gain_step_db", "cand_db",
                                        "guard_db")})
        for k in opt_keys:
            levels = {}
            for lv in sorted({str(r["resolved"].get(k)) for r in arm}):
                sub = [r for r in arm
                       if str(r["resolved"].get(k)) == lv]
                semb = [r for r in sub
                        if r.get("outcome") == "embedded"]
                levels[lv] = {
                    "n": len(sub),
                    "embedded": len(semb),
                    "refused_or_failed": len(sub) - len(semb),
                    "clean": rate(semb, "clean"),
                    "gain": rate(semb, "gain"),
                    "ride2": rate(semb, "ride2"),
                    "mp3": rate(semb, "mp3"),
                    "capacity_median": med(sub, "capacity_bits"),
                    "null_median": med(semb, "null_db_rel"),
                }
            a["main_effects"][k] = levels
        # two-way interactions on clean decode and on a transform
        # survival score (gain/ride2/mp3 where present)
        for field in ("clean", "gain", "ride2", "mp3"):
            base_rows = [r for r in emb if r.get(field) is not None]
            if len(base_rows) < 48:
                continue
            overall = sum(r[field] for r in base_rows) / len(base_rows)
            marg = {}
            for k in opt_keys:
                for lv in {str(r["resolved"].get(k))
                           for r in base_rows}:
                    sub = [r for r in base_rows
                           if str(r["resolved"].get(k)) == lv]
                    marg[(k, lv)] = (sum(r[field] for r in sub)
                                     / len(sub))
            for k1, k2 in itertools.combinations(opt_keys, 2):
                cells = {}
                for r in base_rows:
                    cells.setdefault(
                        (str(r["resolved"].get(k1)),
                         str(r["resolved"].get(k2))), []).append(r)
                for (l1, l2), sub in cells.items():
                    if len(sub) < 24:
                        continue
                    obs = sum(r[field] for r in sub) / len(sub)
                    exp = (marg[(k1, l1)] + marg[(k2, l2)] - overall)
                    exp = min(1.0, max(0.0, exp))
                    a["interactions"].append({
                        "field": field, "options": [k1, k2],
                        "levels": [l1, l2], "n": len(sub),
                        "observed": round(obs, 3),
                        "additive_expected": round(exp, 3),
                        "deviation": round(obs - exp, 3),
                    })
        a["interactions"].sort(key=lambda d: -abs(d["deviation"]))
        a["interactions"] = a["interactions"][:40]
        out["arms"][scheme] = a
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--carriers", nargs="+", default=[])
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--out", default="options-interaction-results.jsonl")
    ap.add_argument("--summary",
                    default="options-interaction-summary.json")
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--analyze-only", action="store_true")
    a = ap.parse_args()
    if not a.analyze_only:
        carriers = []
        for c in a.carriers:
            if os.path.isdir(c):
                carriers += sorted(
                    os.path.join(c, f) for f in os.listdir(c)
                    if f.lower().endswith(".wav"))
            else:
                carriers.append(c)
        jobs = job_plan(carriers)
        print(f"carriers={len(carriers)} jobs={len(jobs)} "
              f"by arm=" + str({s: sum(1 for j in jobs
                                       if j['scheme'] == s)
                                for s in ('differential', 'threshold',
                                          'width')}), flush=True)
        if a.plan_only:
            return 0
        done = set()
        if os.path.exists(a.out):
            with open(a.out) as f:
                for line in f:
                    if line.strip():
                        done.add(json.loads(line)["job_id"])
        todo = [j for j in jobs if j["job_id"] not in done]
        print(f"done={len(done)} todo={len(todo)}", flush=True)
        with open(a.out, "a") as fh, ProcessPoolExecutor(
                max_workers=a.jobs) as pool:
            futs = {pool.submit(run_job, j): j["job_id"]
                    for j in todo}
            n = 0
            for fut in as_completed(futs):
                r = fut.result()
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                n += 1
                if n % 25 == 0 or n == len(todo):
                    print(f"{n}/{len(todo)} last={r['job_id']} "
                          f"{r.get('outcome')} clean={r.get('clean')}",
                          flush=True)
    rows = [json.loads(l) for l in open(a.out) if l.strip()]
    summary = analyze(rows)
    with open(a.summary, "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps({s: {k: v for k, v in arm.items()
                          if k not in ("main_effects",
                                       "interactions")}
                      for s, arm in summary["arms"].items()},
                     indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
