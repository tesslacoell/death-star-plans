#!/usr/bin/env python3
"""Diagnose rancor multiband repair convergence failure.
Sabrina 8-band, 250 Hz floor untouched-low, order-2 crossover (failing
config). Instruments per-band per-iteration width error, gains, sign
errors, candidate drift; side-energy/leakage distribution; variants:
damping, gain cap, leakage-based candidate exclusion."""
import argparse, json, os, sys
os.environ.setdefault("RANCOR_FLOOR_HZ", "250")
os.environ.setdefault("RANCOR_UNTOUCHED_LOW", "1")
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rancor as R
import rancor_band_sweep as S

def encode_diag(tr, nbands, damping=0.85, gain_cap=np.inf,
                excl_db=None, max_iters=60):
    mid_bands, side_bands, mid_energy, bands = S.setup(tr, nbands)
    ncomp = S.n_components(nbands)
    # leakage: component side energy vs measured (refiltered) band side energy
    meas0 = S.measure_bands(tr, tr.side, nbands, mid_energy)
    leak_db = []  # per band per window: 10log10(E_component/E_measured)
    for b in range(ncomp):
        e_comp = tr.window_energy(side_bands[b].astype(np.float64))
        e_meas = meas0[b][3] ** 2
        leak_db.append(10*np.log10((e_comp+1e-18)/(e_meas+1e-18)))
    excluded = [set() for _ in range(ncomp)]
    if excl_db is not None:
        for b in range(ncomp):
            if bands[b].get("inactive"): continue
            for p in bands[b]["cand"]:
                if min(leak_db[b][2*p], leak_db[b][2*p+1]) < -excl_db:
                    excluded[b].add(p)
            bands[b]["cand"] = [p for p in bands[b]["cand"]
                                if p not in excluded[b]]
            bands[b]["sel"] = [bands[b]["cand"][i] for i in
                R.select_indices(S.KEY, len(bands[b]["cand"]),
                                 R.DENSITY_DEN, b"rancor-select-%d" % b)]
    bits = R.frame_bits(S.PAYLOAD)
    capacity = sum(len(b["sel"]) for b in bands)
    desired = [dict() for _ in range(ncomp)]; k = 0
    for b in range(ncomp):
        for p in bands[b]["sel"]:
            if k < len(bits): desired[b][p] = bits[k]; k += 1
    targets = []
    for b in range(ncomp):
        if bands[b].get("inactive"): targets.append({}); continue
        chaff = R.uniform_bits(S.KEY, tr.pairs, b"rancor-chaff-%d" % b)
        t = {}
        for p in bands[b]["cand"]:
            want = desired[b].get(p, chaff[p])
            t[p] = 1.0 if want else -1.0
        targets.append(t)
    gains = [np.zeros(tr.total) for _ in range(ncomp)]
    cand_sets = [set(b["cand"]) for b in bands]
    traj = []
    converged = False
    for it in range(max_iters):
        side_stego = np.zeros_like(tr.side)
        for b in range(ncomp):
            env = np.ones(len(tr.side))
            env[:tr.total*tr.n] = S.envelope(gains[b], tr)
            side_stego += side_bands[b] * env
        meas = S.measure_bands(tr, side_stego, nbands, mid_energy)
        row = dict(it=it, bands=[])
        any_fix = False
        for b in range(ncomp):
            if bands[b].get("inactive"):
                row["bands"].append(None); continue
            _, dw2, mid_rms2, side_rms2 = meas[b]
            valid2 = R.valid_windows(mid_rms2, side_rms2)
            cand2 = set(R.candidates(dw2, valid2))
            if excl_db is not None:
                cand2 -= excluded[b]
            errs = np.array([dw2[p]-t for p, t in targets[b].items()])
            sign_err = sum(1 for p, w in desired[b].items()
                           if (1 if dw2[p] >= 0 else 0) != w)
            row["bands"].append(dict(
                rms_err=float(np.sqrt(np.mean(errs**2))) if len(errs) else 0,
                max_err=float(np.max(np.abs(errs))) if len(errs) else 0,
                sign_err=int(sign_err),
                max_gain=float(np.max(np.abs(gains[b]))),
                cand_drift=int(len(cand2 ^ cand_sets[b]))))
            fix = {p: t for p, t in targets[b].items()
                   if abs(dw2[p]-t) > S.TOL}
            for p, want in desired[b].items():
                if (1 if dw2[p] >= 0 else 0) != want and p not in fix:
                    fix[p] = 1.0 if want else -1.0
            for p in cand2 ^ cand_sets[b]:
                if p not in fix and p not in targets[b]:
                    fix[p] = bands[b]["dw"][p]
            if fix:
                any_fix = True
                for p, t in fix.items():
                    adj = damping * (t - dw2[p]) / 2.0
                    gains[b][2*p] = np.clip(gains[b][2*p]+adj,
                                            -gain_cap, gain_cap)
                    gains[b][2*p+1] = np.clip(gains[b][2*p+1]-adj,
                                              -gain_cap, gain_cap)
        traj.append(row)
        if not any_fix:
            converged = True; break
    side_stego = np.zeros_like(tr.side)
    for b in range(ncomp):
        env = np.ones(len(tr.side))
        env[:tr.total*tr.n] = S.envelope(gains[b], tr)
        side_stego += side_bands[b] * env
    out = np.empty_like(tr.x)
    out[:, 0] = tr.mid + side_stego; out[:, 1] = tr.mid - side_stego
    # decode with same exclusion (decoder must know exclusion rule)
    dec, errors, _ = decode_excl(tr, out, nbands, excl_db, leak_db)
    null = 20*np.log10(np.sqrt(np.mean((out-tr.x)**2)) /
                       (np.sqrt(np.mean(tr.x**2))+1e-18))
    # gain magnitude distribution + unreachable stats
    allg = np.concatenate([np.abs(g) for g in gains[1:]])
    leak_stats = []
    for b in range(1, ncomp):
        cand = bands[b]["cand"]
        vals = np.array([min(leak_db[b][2*p], leak_db[b][2*p+1])
                         for p in cand]) if cand else np.array([0.])
        leak_stats.append(dict(
            band=b, edges=S.band_edges(nbands, tr.sr)[b],
            W_median=float(np.median(bands[b]["W"])),
            cand=len(cand), excluded=len(excluded[b]),
            leak_db_p5=float(np.percentile(vals, 5)),
            leak_db_median=float(np.median(vals)),
            frac_leak_below_minus12=float(np.mean(vals < -12)),
            frac_leak_below_minus6=float(np.mean(vals < -6))))
    return dict(capacity=int(capacity), null_db=float(null),
                converged=bool(converged), iters=len(traj),
                decode_ok=bool(dec == S.PAYLOAD), bit_errors=int(errors),
                gain_p50=float(np.percentile(allg, 50)),
                gain_p95=float(np.percentile(allg, 95)),
                gain_p99=float(np.percentile(allg, 99)),
                gain_max=float(np.max(allg)),
                frac_gain_over_6=float(np.mean(allg > 6)),
                frac_gain_over_12=float(np.mean(allg > 12)),
                leak_stats=leak_stats, traj=traj)

def decode_excl(tr, x, nbands, excl_db, leak_db_orig):
    # NOTE: exclusion computed from ORIGINAL carrier leak; decoder cannot
    # know it exactly from stego -- diagnostic only, flagged in report.
    side = (x[:, 0]-x[:, 1])/2.0; mid = (x[:, 0]+x[:, 1])/2.0
    mid_energy = [tr.window_energy(m) for m in S.split_iter(mid, tr.sr, nbands)]
    meas = S.measure_bands(tr, side, nbands, mid_energy)
    bits_out = []
    for b in range(S.n_components(nbands)):
        if S.UNTOUCHED_LOW and b == 0: continue
        W, dw, mid_rms, side_rms = meas[b]
        valid = R.valid_windows(mid_rms, side_rms)
        cand = R.candidates(dw, valid)
        if excl_db is not None:
            cand = [p for p in cand
                    if min(leak_db_orig[b][2*p],
                           leak_db_orig[b][2*p+1]) >= -excl_db]
        sel = [cand[i] for i in R.select_indices(
            S.KEY, len(cand), R.DENSITY_DEN, b"rancor-select-%d" % b)]
        bits_out.extend(1 if dw[p] >= 0 else 0 for p in sel)
    payload = R.unframe(bits_out)
    frame = R.frame_bits(S.PAYLOAD)
    errors = sum(g != f for g, f in zip(bits_out[:len(frame)], frame))
    return payload, errors, 0

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    tr = S.Track("corpus/sabrina-premaster.wav")
    kw = dict(
        baseline=dict(),
        damp05=dict(damping=0.5),
        damp025=dict(damping=0.25),
        cap12=dict(gain_cap=12.0),
        excl12=dict(excl_db=12.0),
        excl6=dict(excl_db=6.0),
        combo=dict(damping=0.5, gain_cap=12.0, excl_db=12.0),
        order4=dict(),  # env RANCOR_ORDER=4 set by runner
    )[a.variant]
    res = encode_diag(tr, 8, **kw)
    res["variant"] = a.variant
    with open(a.out, "w") as f: json.dump(res, f, indent=1)
    print(a.variant, {k: res[k] for k in
          ("capacity", "null_db", "converged", "iters", "decode_ok",
           "bit_errors", "gain_p95", "gain_max", "frac_gain_over_12")})
