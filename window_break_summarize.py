#!/usr/bin/env python3
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
j = json.load(open(os.path.join(HERE, "window-break-results.json")))
order = ["win15", "win25", "win35", "win40", "win50", "win65"]
lines = []
lines.append("# Sith window-size break point below win50 (2026-12-17)\n")
lines.append("Real embeds, 18 carriers, fresh 18 B payload+key/track paired "
             "(param-sweep protocol), density 2, matrix+balance+chaff. "
             "Known-geometry rich+sign-aware seg30 LOTO "
             "logreg/rf/extratrees/hgb; whole logreg; album5 unpaired. "
             "Null dB is an audibility proxy only, not an ABX result. "
             "Tolerable threshold carried from param sweep: segment "
             "max-classifier AUC <= 0.60 and album5 unpaired <= 0.75.\n")
lines.append("| variant | embed | decode | wrong-key | cap bits med | cap/min | framed/min | seg30 AUC range | seg max | album5u range | album5u max | whole LR | null dB med | median duration s |")
lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for name in order:
    s = j["summary"][name]
    seg = [v["auc_pooled"] for v in j["auc"].get(name, {}).get("seg30", {}).values()]
    alb = [v["album_5"]["auc_unpaired"] for v in j["aggregation"].get(name, {}).values()
           if "album_5" in v]
    whole = j["auc"].get(name, {}).get("whole", {}).get("logreg", {}).get("auc_pooled")
    def fmt(v, n=3):
        return "-" if v is None else f"{v:.{n}f}"
    seg_r = f"{min(seg):.3f}-{max(seg):.3f}" if seg else "-"
    alb_r = f"{min(alb):.3f}-{max(alb):.3f}" if alb else "-"
    lines.append(
        f"| {name} | {s['n_embed']}/{s['n_tracks']} | {s['decode_exact']} | "
        f"{s['wrong_key_decode']} | {fmt(s['capacity_bits_median'],0)} | "
        f"{fmt(s['capacity_bits_per_min_median'],1)} | "
        f"{fmt(s['framed_bits_per_min_median'],1)} | {seg_r} | "
        f"{fmt(max(seg) if seg else None)} | {alb_r} | "
        f"{fmt(max(alb) if alb else None)} | {fmt(whole)} | "
        f"{fmt(s['null_db_median'],1)} | {fmt(s['duration_s_median'],1)} |")
lines.append("")
lines.append("Bounds: n=18 carriers (fewer embedded where capacity refuses, "
             "if any); LOTO, fixed hyperparameters, adversary-scoped lower "
             "bounds; album CIs overlap; no CNN adversary; payload fixed at "
             "18 B so framed/min is constant across windows and capacity/min "
             "is slot capacity, not filled stealth payload. Smaller windows "
             "raise slot capacity; whether filled payload at that capacity "
             "stays tolerable is a separate fill test. Null dB audibility "
             "proxy only.")
out = "\n".join(lines) + "\n"
open(os.path.join(HERE, "WINDOW-BREAK-2026-12-17.md"), "w").write(out)
print(out)
