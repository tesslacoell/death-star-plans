#!/usr/bin/env python3
"""Post-hoc tables for options-interaction-sweep-2026-12-15.md.

Reads options-interaction-results.jsonl (951 jobs, seed 20261215)
and prints: arm outcomes/transforms, failure modes, the inert-
options prediction test (sign-fix flag reroutes differential
encoding to signfix_encode, which ignores mode/chaff/guard/touch/
payload_only/mag_floor/mag_cap/mag_mode), width guard x mode,
density_den=1 wrong-key, and capacity medians per option level.
Light JSON statistics only; no audio compute.
"""
import json, statistics, sys
from collections import Counter, defaultdict

rows = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1
                                    else "options-interaction-results.jsonl")
        if l.strip()]
emb = [r for r in rows if r.get("outcome") == "embedded"]


def rate(sub, field):
    v = [r[field] for r in sub if r.get(field) is not None]
    return f"{sum(v)}/{len(v)}" + (f"={sum(v)/len(v):.3f}" if v else "")


def med(sub, field):
    v = [r[field] for r in sub if r.get(field) is not None]
    return round(statistics.median(v), 2) if v else None


print(f"jobs={len(rows)} embedded={len(emb)}")
for s in ("differential", "threshold", "width"):
    arm = [r for r in rows if r["scheme"] == s]
    e = [r for r in arm if r.get("outcome") == "embedded"]
    print(f"\n== {s}: n={len(arm)} outcomes="
          f"{dict(Counter(r.get('outcome') for r in arm))}")
    print(f"  payload4={sum(1 for r in e if r.get('payload_bytes')==4)}"
          f" clean={rate(e,'clean')} wrongkey={rate(e,'wrongkey_decoded')}"
          f" gain={rate(e,'gain')} ride2={rate(e,'ride2')}"
          f" mono={rate(e,'mono')} mp3={rate(e,'mp3')}")
    print(f"  capacity med={med(arm,'capacity_bits')}"
          f" min={min((r['capacity_bits'] for r in arm if 'capacity_bits' in r), default=None)}"
          f" max={max((r['capacity_bits'] for r in arm if 'capacity_bits' in r), default=None)}"
          f" null med={med(e,'null_db_rel')} peak max="
          f"{max((r['peak_dbfs'] for r in e if 'peak_dbfs' in r), default=None)}")
    print(f"  seconds med={med(arm,'seconds')} max={max((r['seconds'] for r in arm), default=None)}")

print("\n== failures (non-embedded) ==")
fc = Counter()
for r in rows:
    if r.get("outcome") != "embedded":
        err = str(r.get("error", ""))
        kind = ("capacity<104b fallback" if "payload needs 104" in err
                else "nonconvergence" if r["outcome"] == "nonconvergence"
                else err[:80])
        fc[(r["scheme"], r["combo"], kind)] += 1
for (s, c, k), n in sorted(fc.items()):
    print(f"  {s}-{c:03d} x{n}: {k}")
print("clean=False embedded:",
      [(r["job_id"], r["options"]) for r in emb if not r.get("clean")])

print("\n== wrong-key by density_den ==")
for s in ("differential", "threshold", "width"):
    for d in sorted({str(r["resolved"].get("density_den"))
                     for r in emb if r["scheme"] == s}):
        sub = [r for r in emb if r["scheme"] == s
               and str(r["resolved"].get("density_den")) == d]
        print(f"  {s} density_den={d}: wrongkey {rate(sub,'wrongkey_decoded')}")
d1 = [r for r in emb if r["scheme"] == "differential"
      and r["resolved"].get("density_den") == 1]
for trip in sorted({(r["resolved"].get("sign_chaff"),
                     r["resolved"].get("codeword_balance"),
                     r["resolved"].get("matrix_embedding")) for r in d1}):
    sub = [r for r in d1 if (r["resolved"].get("sign_chaff"),
                             r["resolved"].get("codeword_balance"),
                             r["resolved"].get("matrix_embedding")) == trip]
    print(f"  diff density1 sign-trip={trip}: wrongkey "
          f"{rate(sub,'wrongkey_decoded')}")

print("\n== inert-options prediction (differential) ==")
print("sign-on = >=1 of sign_chaff/codeword_balance/matrix_embedding;")
print("effect = range across resolved levels of clean rate / median")
print("capacity / median null, sign-on vs sign-off stratum")
diff = [r for r in rows if r["scheme"] == "differential"]
def sign_on(r):
    x = r["resolved"]
    return bool(x.get("sign_chaff") or x.get("codeword_balance")
                or x.get("matrix_embedding"))
for opt in ("mode", "chaff", "guard", "touch", "payload_only",
            "mag_floor", "mag_cap", "mag_mode",
            "win_ms", "density_den", "ratio_db", "min_peak_db"):
    line = f"  {opt}:"
    for label, stratum in (("sign-on", [r for r in diff if sign_on(r)]),
                           ("sign-off", [r for r in diff if not sign_on(r)])):
        levels = defaultdict(list)
        for r in stratum:
            levels[str(r["resolved"].get(opt))].append(r)
        cleans, caps, nulls = [], [], []
        for lv, sub in levels.items():
            e = [r for r in sub if r.get("outcome") == "embedded"]
            if e:
                cleans.append(sum(r["clean"] for r in e) / len(e))
            if med(sub, "capacity_bits") is not None:
                caps.append(med(sub, "capacity_bits"))
            if med(e, "null_db_rel") is not None:
                nulls.append(med(e, "null_db_rel"))
        def rng(v):
            return round(max(v) - min(v), 3) if len(v) > 1 else 0
        line += (f" [{label} n={len(stratum)} clean-range={rng(cleans)}"
                 f" capmed-range={rng(caps)} nullmed-range={rng(nulls)}]")
    print(line)

print("\n== sign triple main effects (differential) ==")
for trip in sorted({(r["resolved"].get("sign_chaff"),
                     r["resolved"].get("codeword_balance"),
                     r["resolved"].get("matrix_embedding")) for r in diff}):
    sub = [r for r in diff if (r["resolved"].get("sign_chaff"),
                               r["resolved"].get("codeword_balance"),
                               r["resolved"].get("matrix_embedding")) == trip]
    e = [r for r in sub if r.get("outcome") == "embedded"]
    print(f"  {trip}: n={len(sub)} emb={len(e)} clean={rate(e,'clean')}"
          f" gain={rate(e,'gain')} ride2={rate(e,'ride2')}"
          f" mp3={rate(e,'mp3')} capmed={med(sub,'capacity_bits')}"
          f" nullmed={med(e,'null_db_rel')}")

print("\n== width guard x mode ==")
width = [r for r in rows if r["scheme"] == "width"]
for mode in sorted({str(r["resolved"].get("mode")) for r in width}):
    for guard in sorted({str(r["resolved"].get("guard")) for r in width}):
        sub = [r for r in width if str(r["resolved"].get("mode")) == mode
               and str(r["resolved"].get("guard")) == guard]
        if not sub:
            continue
        e = [r for r in sub if r.get("outcome") == "embedded"]
        print(f"  mode={mode} guard={guard}: n={len(sub)} emb={len(e)}"
              f" clean={rate(e,'clean')} gain={rate(e,'gain')}"
              f" capmed={med(sub,'capacity_bits')} nullmed={med(e,'null_db_rel')}")
for geo in ("fixed", "key"):
    sub = [r for r in width if r["options"].get("geometry") == geo]
    e = [r for r in sub if r.get("outcome") == "embedded"]
    print(f"  geometry={geo}: n={len(sub)} emb={len(e)} clean={rate(e,'clean')}"
          f" gain={rate(e,'gain')} mp3={rate(e,'mp3')}"
          f" capmed={med(sub,'capacity_bits')} nullmed={med(e,'null_db_rel')}")

print("\n== capacity/null medians per level (all arms, key options) ==")
for s, opts in (("differential", ("preset", "mode", "win_ms", "density_den",
                                  "ratio_db", "chaff", "guard")),
                ("threshold", ("mode", "win_ms", "density_den", "statistic",
                               "channels", "candidate_band_db", "chaff")),
                ("width", ("preset", "mode", "win_ms", "density_den",
                           "bands", "order"))):
    arm = [r for r in rows if r["scheme"] == s]
    for opt in opts:
        levels = defaultdict(list)
        for r in arm:
            v = (r["options"].get("preset") if opt == "preset"
                 else r["resolved"].get(opt))
            levels[str(v)].append(r)
        parts = []
        for lv in sorted(levels):
            sub = levels[lv]
            e = [r for r in sub if r.get("outcome") == "embedded"]
            parts.append(f"{lv}: n={len(sub)} emb={len(e)}"
                         f" clean={rate(e,'clean')} gain={rate(e,'gain')}"
                         f" ride={rate(e,'ride2')} mp3={rate(e,'mp3')}"
                         f" cap={med(sub,'capacity_bits')}"
                         f" null={med(e,'null_db_rel')}")
        print(f"  {s}.{opt} | " + " | ".join(parts))

print("\n== sign-on vs sign-off overall (differential embedded) ==")
for label, stratum in (("sign-on", [r for r in diff if sign_on(r)]),
                       ("sign-off", [r for r in diff if not sign_on(r)])):
    e = [r for r in stratum if r.get("outcome") == "embedded"]
    print(f"  {label}: n={len(stratum)} emb={len(e)} clean={rate(e,'clean')}"
          f" gain={rate(e,'gain')} ride2={rate(e,'ride2')} mp3={rate(e,'mp3')}"
          f" capmed={med(stratum,'capacity_bits')} nullmed={med(e,'null_db_rel')}")

print("\n== inert options: gain/ride range across levels ==")
for opt in ("mode", "chaff", "guard", "touch", "payload_only",
            "mag_floor", "mag_cap", "mag_mode"):
    line = f"  {opt}:"
    for label, stratum in (("sign-on", [r for r in diff if sign_on(r)]),
                           ("sign-off", [r for r in diff if not sign_on(r)])):
        levels = defaultdict(list)
        for r in stratum:
            if r.get("outcome") == "embedded":
                levels[str(r["resolved"].get(opt))].append(r)
        for field in ("gain", "ride2"):
            vals = [sum(r[field] for r in sub) / len(sub)
                    for sub in levels.values() if sub]
            rng = round(max(vals) - min(vals), 3) if len(vals) > 1 else 0
            line += f" [{label} {field}-range={rng}]"
    print(line)

print("\n== threshold mono/peak/gain-search ==")
thr = [r for r in rows if r["scheme"] == "threshold"]
for opt in ("channels", "statistic", "gain_search_db", "candidate_band_db",
            "max_nudge_db", "margin_db"):
    levels = defaultdict(list)
    for r in thr:
        levels[str(r["resolved"].get(opt))].append(r)
    parts = []
    for lv in sorted(levels):
        sub = levels[lv]
        e = [r for r in sub if r.get("outcome") == "embedded"]
        parts.append(f"{lv}: n={len(sub)} clean={rate(e,'clean')}"
                     f" gain={rate(e,'gain')} mono={rate(e,'mono')}"
                     f" mp3={rate(e,'mp3')} cap={med(sub,'capacity_bits')}"
                     f" null={med(e,'null_db_rel')}"
                     f" peakmax={max((r['peak_dbfs'] for r in e), default=None)}")
    print(f"  threshold.{opt} | " + " | ".join(parts))
for r in sorted(emb, key=lambda r: -r.get("peak_dbfs", -99))[:5]:
    print(f"  peak outlier {r['job_id']} {r['peak_dbfs']:.2f} dBFS"
          f" null={r['null_db_rel']:.1f} {r['options']}")

print("\n== width transforms by mode/guard/bands (subset n small) ==")
for opt in ("mode", "guard", "bands", "density_den"):
    levels = defaultdict(list)
    for r in width:
        levels[str(r["resolved"].get(opt))].append(r)
    parts = []
    for lv in sorted(levels):
        e = [r for r in levels[lv] if r.get("outcome") == "embedded"]
        parts.append(f"{lv}: ride={rate(e,'ride2')} mp3={rate(e,'mp3')}")
    print(f"  width.{opt} | " + " | ".join(parts))
