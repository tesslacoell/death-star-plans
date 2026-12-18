#!/usr/bin/env python3
import json, os, statistics
HERE = os.path.dirname(os.path.abspath(__file__))
j = json.load(open(os.path.join(HERE, "payload-fill-results.json")))
order = ["win7.5-payload18", "win10-payload18"] + [
    f"win{w:g}-payload{n}" for w in (7.5, 10, 15, 25, 35) for n in (36, 72, 144)]
lines = []
lines.append("# Sith payload-fill break at small windows (2026-12-17)\n")
lines.append("Real embeds, 18 carriers, fresh payload+key/track paired "
             "(param-sweep/window-break protocol), density 2, "
             "matrix+balance+chaff. Known-geometry rich+sign-aware seg30 "
             "LOTO logreg/rf/extratrees/hgb; whole logreg; album5 "
             "unpaired. Null dB is an audibility proxy only, not ABX. "
             "Tolerable threshold carried from param sweep: segment "
             "max-classifier AUC <= 0.60 and album5 unpaired <= 0.75. "
             "Survivability measured as bound only elsewhere; not "
             "optimized or hardened here.\n")
lines.append("| variant | embed | decode | wrong-key | cap bits med | cap/min | framed bits | framed/min | fill med | seg30 AUC range | seg max | album5u range | album5u max | whole LR | null dB med | median duration s | tolerable |")
lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for name in order:
    s = j["summary"][name]
    seg = [v["auc_pooled"] for v in j["auc"].get(name, {}).get("seg30", {}).values()]
    alb = [v["album_5"]["auc_unpaired"] for v in j["aggregation"].get(name, {}).values()
           if "album_5" in v]
    whole = j["auc"].get(name, {}).get("whole", {}).get("logreg", {}).get("auc_pooled")
    recs = [i["variants"][name] for i in j["tracks"].values() if name in i["variants"]]
    ok = [r for r in recs if r.get("embed_ok")]
    framed = recs[0]["framed_bits"] if recs else None
    fill = statistics.median([r["framed_bits"] / r["capacity_bits"] for r in ok]) if ok else None
    def fmt(v, n=3):
        return "-" if v is None else f"{v:.{n}f}"
    seg_r = f"{min(seg):.3f}-{max(seg):.3f}" if seg else "-"
    alb_r = f"{min(alb):.3f}-{max(alb):.3f}" if alb else "-"
    tol = "yes" if seg and alb and max(seg) <= 0.60 and max(alb) <= 0.75 else "no"
    if not seg or not alb:
        tol = "n/a"
    lines.append(
        f"| {name} | {s['n_embed']}/{s['n_tracks']} | {s['decode_exact']} | "
        f"{s['wrong_key_decode']} | {fmt(statistics.median([r['capacity_bits'] for r in recs]),0)} | "
        f"{fmt(s['capacity_bits_per_min_all_median'],1)} | {framed} | "
        f"{fmt(s['framed_bits_per_min_median'],1)} | {fmt(fill,2)} | {seg_r} | "
        f"{fmt(max(seg) if seg else None)} | {alb_r} | "
        f"{fmt(max(alb) if alb else None)} | {fmt(whole)} | "
        f"{fmt(s['null_db_median'],1)} | {fmt(s['duration_s_median'],1)} | {tol} |")
lines.append("")
lines.append("Bounds: n=18 carriers (fewer embedded where capacity refuses); "
             "AUCs on embedded subset only; LOTO, fixed hyperparameters, "
             "adversary-scoped lower bounds; album CIs overlap; no CNN "
             "adversary; known geometry. Capacity/min is slot capacity; "
             "framed/min and fill are the filled stealth payload. Null dB "
             "audibility proxy only.")
out = "\n".join(lines) + "\n"
open(os.path.join(HERE, "PAYLOAD-FILL-2026-12-17.md"), "w").write(out)
print(out)
