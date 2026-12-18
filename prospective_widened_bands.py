#!/usr/bin/env python3
"""Widened-SD recalibration of the locked prospective validation.

Reads prospective-scored.json (locked predictions vs held-out measurements)
and asks: what multiplicative widening k of the locked SD, what additive
carrier-set variance tau^2, and what recalibrated sigma laws would have
given nominal 68/95 coverage?  Recalibration is in-sample on the
prospective set by construction -- it sizes the missing variance term,
it does not validate it.  Also reports excess-AUC ratios and measured
log-log slopes for the bag-gain / square-root-law shape check.
"""
import json
import math
import statistics as st

ROWS = json.load(open("prospective-scored.json"))["rows"]


def cells(kind):
    out = []
    for r in ROWS:
        if kind == "album" and r.get("meas_album5_auc") is None:
            continue
        pred = r["pred_segment_auc"] if kind == "segment" else r["pred_album5_auc"]
        meas = r["meas_segment_auc"] if kind == "segment" else r["meas_album5_auc"]
        sd = r["sd_segment"] if kind == "segment" else r["sd_album"]
        out.append({
            "scheme": r["scheme"],
            "x": r["framed_bits_per_min_at_median_duration"],
            "pred": pred, "meas": meas, "resid": meas - pred, "sd": sd,
            "z": (meas - pred) / sd,
        })
    return out


def coverage(resids, sigmas):
    n = len(resids)
    c1 = sum(abs(r) <= s for r, s in zip(resids, sigmas))
    c2 = sum(abs(r) <= 2 * s for r, s in zip(resids, sigmas))
    return {"within_1sd": [c1, n, round(c1 / n, 4)],
            "within_2sd": [c2, n, round(c2 / n, 4)]}


def linfit(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return my - b * mx, b


def analyze(kind):
    d = cells(kind)
    resid = [c["resid"] for c in d]
    sd = [c["sd"] for c in d]
    z = [c["z"] for c in d]
    xs = [c["x"] for c in d]
    az = sorted(abs(v) for v in z)
    n = len(d)
    bias = st.mean(resid)

    def k_threshold(target, mult):
        need = math.ceil(target * n)
        return round(az[need - 1] / mult, 3)

    out = {
        "n": n,
        "bias": round(bias, 4),
        "mae": round(st.mean(abs(v) for v in resid), 4),
        "rms_resid": round(math.sqrt(st.mean(v * v for v in resid)), 4),
        "resid_sd": round(st.pstdev(resid), 4),
        "z_rms": round(math.sqrt(st.mean(v * v for v in z)), 3),
        "median_abs_z": round(st.median(az), 3),
        "k_for_nominal": {
            "k_at_1sd_for_68.3pct": k_threshold(0.683, 1),
            "k_at_2sd_for_95.4pct": k_threshold(0.954, 2),
            "note": "discrete n: thresholds are the smallest k reaching at least nominal coverage",
        },
        "k_grid": {},
        "per_scheme": {},
    }
    for k in [1, 1.5, 2, 2.5, 3, 4, 5, 6]:
        out["k_grid"][str(k)] = coverage(resid, [k * s for s in sd])
    k_rms = math.sqrt(st.mean(v * v for v in z))
    out["k_rms_z"] = {"k": round(k_rms, 3), **coverage(resid, [k_rms * s for s in sd])}
    k_med = st.median(az) / 0.6745
    out["k_median"] = {"k": round(k_med, 3), **coverage(resid, [k_med * s for s in sd])}

    tau = math.sqrt(max(st.mean(v * v for v in resid) - st.mean(s * s for s in sd), 0.0))
    out["additive_tau_rms_match"] = {
        "tau": round(tau, 4),
        **coverage(resid, [math.sqrt(s * s + tau * tau) for s in sd]),
    }
    rms = math.sqrt(st.mean(v * v for v in resid))
    out["const_sigma_rms"] = {"sigma": round(rms, 4), **coverage(resid, [rms] * n)}
    rsd = st.pstdev(resid)
    out["bias_plus_resid_sd"] = {
        "bias": round(bias, 4), "sigma": round(rsd, 4),
        **coverage([v - bias for v in resid], [rsd] * n),
    }
    # sigma laws: resid^2 = A + B*x  =>  sigma(x)=sqrt(A+(b*sqrt(x))^2), b=sqrt(B)
    for label, rr in [("raw", resid), ("bias_corrected", [v - bias for v in resid])]:
        A, B = linfit(xs, [v * v for v in rr])
        sig = [math.sqrt(max(A + B * x, 0.0)) for x in xs]
        out[f"sigma_law_{label}"] = {
            "A": A, "B": B,
            "a": round(math.sqrt(max(A, 0.0)), 4),
            "b": round(math.sqrt(max(B, 0.0)), 5),
            "sigma_at_x": {str(x): round(math.sqrt(max(A + B * x, 0.0)), 4)
                           for x in [54.4, 103, 186, 308, 351, 453, 517]},
            **coverage(rr, sig),
        }
    for scheme in ["darthvader", "fix32", "sith"]:
        dd = [c for c in d if c["scheme"] == scheme]
        if not dd:
            continue
        zz = [c["z"] for c in dd]
        rr = [c["resid"] for c in dd]
        out["per_scheme"][scheme] = {
            "n": len(dd), "bias": round(st.mean(rr), 4),
            "rms_resid": round(math.sqrt(st.mean(v * v for v in rr)), 4),
            "k_rms_z": round(math.sqrt(st.mean(v * v for v in zz)), 2),
            "locked_sd": dd[0]["sd"],
        }
    # excess-AUC ratio (coefficient/Fisher-like shift) and measured slope
    ratios = [(c["meas"] - 0.5) / (c["pred"] - 0.5) for c in d
              if c["pred"] > 0.5 and c["meas"] > 0.5]
    logr = [math.log(v) for v in ratios]
    out["excess_ratio"] = {
        "median": round(st.median(ratios), 3),
        "geomean": round(math.exp(st.mean(logr)), 3),
        "log_sd": round(st.pstdev(logr), 3),
        "range": [round(min(ratios), 3), round(max(ratios), 3)],
    }
    pts = [(math.log(c["x"]), math.log(c["meas"] - 0.5)) for c in d if c["meas"] > 0.5]
    a, slope = linfit([p[0] for p in pts], [p[1] for p in pts])
    ly = [p[1] for p in pts]
    pred = [a + slope * p[0] for p in pts]
    ss = sum((y - p) ** 2 for y, p in zip(ly, pred))
    tt = sum((y - st.mean(ly)) ** 2 for y in ly)
    out["measured_excess_slope_pooled"] = {
        "slope": round(slope, 3), "r2": round(1 - ss / tt, 3), "n": len(pts),
    }
    return out


def main():
    result = {kind: analyze(kind) for kind in ["segment", "album"]}
    gaps = [r["meas_album5_auc"] - r["meas_segment_auc"] for r in ROWS
            if r.get("meas_album5_auc") is not None]
    pgaps = [r["pred_album5_auc"] - r["pred_segment_auc"] for r in ROWS
             if r.get("meas_album5_auc") is not None]
    result["album_minus_segment_gap"] = {
        "measured_mean": round(st.mean(gaps), 3),
        "measured_range": [round(min(gaps), 3), round(max(gaps), 3)],
        "predicted_mean": round(st.mean(pgaps), 3),
        "album_above_segment_cells": f"{sum(g > 0 for g in gaps)}/{len(gaps)}",
    }
    result["note"] = ("Recalibration is in-sample on the prospective set: it sizes the "
                      "missing carrier-set/protocol variance, it does not validate it.")
    with open("prospective-widened-bands.json", "w") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
