#!/usr/bin/env python3
"""Score/report win15 payload-fill results per STEALTH-SCORING."""
import csv, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
BUDGET = {"S": .60, "W": .65, "M": .65, "A": .75, "T": .65, "G": .65}
AGATE = {"S": .55, "W": .60, "M": .60, "A": .65, "T": .60, "G": .60}

def fold(a): return max(a, 1 - a)
def worst(pairs):
    # pairs: (label, raw auc); worst folded
    return max(pairs, key=lambda p: fold(p[1])) if pairs else (None, None)

def classify(v):
    if any(v[k] is not None and ((k == "S" and v[k] > .75) or
           (k in "WMTG" and v[k] > .85) or (k == "A" and v[k] > .97))
           for k in v):
        return "E"
    if all(v[k] is not None and v[k] <= AGATE[k] for k in v):
        return "A"
    if all(v[k] is not None and v[k] <= BUDGET[k] for k in v):
        return "B"
    if (v["S"] is not None and v["S"] <= .60 and
            all(v[k] is None or v[k] <= .85 for k in "WMTG") and
            (v["A"] is None or v["A"] <= .90)):
        return "C"
    if v["S"] is not None and v["S"] <= .75:
        return "D"
    return "E"

def main():
    d = json.load(open(os.path.join(HERE, "win15-fill-results.json")))
    rows = []
    for name, s in d["summary"].items():
        cells, detail = {}, {}
        seg = [(c, r["auc_pooled"]) for c, r in
               d["auc"].get(name, {}).get("seg30", {}).items()]
        whole = [(c, r["auc_pooled"]) for c, r in
                 d["auc"].get(name, {}).get("whole", {}).items()]
        maxseg = [(c, a["max_segment"]["auc"]) for c, a in
                  d["aggregation"].get(name, {}).items() if "max_segment" in a]
        album = [(c, a["album_5"]["auc_unpaired"]) for c, a in
                 d["aggregation"].get(name, {}).items() if "album_5" in a]
        transfer = [(f"{kind}/{c} from {r['source']}", r["auc_pooled"])
                    for kind, clfs in d["transfer"].get(name, {}).items()
                    for c, r in clfs.items()]
        geom = [(f"win{g}/{c}", r["auc_pooled"])
                for g, clfs in d["unknown_geometry"].get(name, {}).items()
                for c, r in clfs.items()]
        for cell, pairs in [("S", seg), ("W", whole), ("M", maxseg),
                            ("A", album), ("T", transfer), ("G", geom)]:
            label, raw = worst(pairs)
            cells[cell] = fold(raw) if raw is not None else None
            detail[cell] = {"worst": label, "raw_auc": raw,
                            "folded_auc": cells[cell]}
        measured = [k for k, v in cells.items() if v is not None]
        risks = {k: (2 * cells[k] - 1) / (2 * BUDGET[k] - 1)
                 for k in measured}
        sri = (100 * max(risks.values()) +
               5 * sum(min(r, 2) for r in risks.values()) / len(risks)) if risks else None
        cls = classify(cells)
        coverage = len(measured)
        provisional = coverage < 5 or s["n_embed"] < s["n_tracks"]
        rows.append({**s, "name": name, "cells": cells, "detail": detail,
                     "risks": risks, "sri": sri,
                     "class": cls + ("_p" if provisional else ""),
                     "base_class": cls, "coverage": coverage})
    rows.sort(key=lambda r: (d["schemes"].index(r["scheme"]),
                             r["payload_bytes"]))
    json.dump(rows, open(os.path.join(HERE, "win15-fill-scored.json"), "w"),
              indent=1)
    with open(os.path.join(HERE, "win15-fill-summary.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["scheme", "payload_bytes", "embed", "decode", "wrong_key",
                    "slot_bits_per_min", "framed_bits_per_min",
                    "payload_bytes_per_min", "fill_median", "null_db_median",
                    "S", "W", "M", "A", "T", "G", "class", "coverage", "SRI"])
        for r in rows:
            w.writerow([r["scheme"], r["payload_bytes"],
                        f"{r['n_embed']}/{r['n_tracks']}", r["decode_exact"],
                        r["wrong_key_decode"],
                        r["capacity_bits_per_min_median"],
                        r["framed_bits_per_min_median"],
                        r["payload_bytes_per_min_median"], r["fill_median"],
                        r["null_db_median"]] +
                       [r["cells"][k] for k in "SWMTAG".replace("TA", "AT")] +
                       [r["class"], f"{r['coverage']}/6", r["sri"]])
    def f(v, n=3): return "—" if v is None else f"{v:.{n}f}"
    lines = [
        "# Win15 payload-fill adversaries — 2026-12-17", "",
        "Win15 A_p schemes from the prior-scheme window retest, payload-filled",
        "against the full stealth vector. Single-lane payloads 18–288 B;",
        "per-channel total payloads 36–576 B split across lanes. 18 carriers,",
        "fresh paired payload+key/track. Known-geometry rich+sign-aware",
        "seg30/whole leave-one-track-out (logreg/RF/extra-trees/HGB);",
        "max-segment and album-5 unpaired from segment scores; transfer =",
        "train baseline-payload or sibling-config, test target (logreg/RF);",
        "unknown geometry = guessed 10/25/50/100 ms windows and 15 ms at",
        "7.5 ms offset, ratio+boundary+xchan features (logreg/RF).",
        "Each cell is worst folded AUC, never an average. Class/SRI per",
        "`STEALTH-SCORING-2026-12-17.md`. Null is an audibility proxy only;",
        "ABX and data-rich CNN adversary remain unmeasured. Survivability",
        "was not measured in this suite.", "",
        "## Capacity at class", "",
        "| Scheme | Capacity-at-A | Capacity-at-B | First non-B break |",
        "|---|---|---|---|"]
    for scheme in d["schemes"]:
        sr = [r for r in rows if r["scheme"] == scheme]
        first = next((r for r in sr if r["base_class"] not in "AB"), None)
        upto = sr[:sr.index(first)] if first else sr
        def cap(classes):
            ok = [r for r in upto if r["base_class"] in classes and
                  r["decode_exact"] == r["n_embed"] and r["n_embed"] > 0]
            if not ok: return "none measured"
            r = max(ok, key=lambda r: r["payload_bytes"])
            return (f"{r['payload_bytes']} B/track, "
                    f"{r['framed_bits_per_min_median']:.1f} framed bits/min, "
                    f"{r['payload_bytes_per_min_median']:.1f} payload B/min, "
                    f"{r['n_embed']}/{r['n_tracks']} embed")
        first_s = ("none in grid" if first is None else
                   f"{first['payload_bytes']} B: {first['class']}, "
                   f"{first['n_embed']}/{first['n_tracks']} embed")
        lines.append(f"| {scheme} | {cap({'A'})} | {cap({'A','B'})} | {first_s} |")
    lines += ["", "## Full grid", "",
              "| Scheme | Payload B | Embed/decode/WK | Slot bits/min | Framed bits/min | Payload B/min | Fill | Null dB | S | W | M | Album-5 | T | G | Class | SRI |",
              "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|"]
    for r in rows:
        c = r["cells"]
        lines.append(
            f"| {r['scheme']} | {r['payload_bytes']} | "
            f"{r['n_embed']}/{r['n_tracks']}/{r['decode_exact']}/{r['wrong_key_decode']} | "
            f"{f(r['capacity_bits_per_min_median'],1)} | "
            f"{f(r['framed_bits_per_min_median'],1)} | "
            f"{f(r['payload_bytes_per_min_median'],1)} | "
            f"{f(r['fill_median'],2)} | {f(r['null_db_median'],1)} | "
            f"{f(c['S'])} | {f(c['W'])} | {f(c['M'])} | {f(c['A'])} | "
            f"{f(c['T'])} | {f(c['G'])} | {r['class']} ({r['coverage']}/6) | "
            f"{f(r['sri'],1)} |")
    lines += ["", "Embed/decode/WK is embed-fit / carriers / exact decodes /",
              "wrong-key decodes. AUC cells on partial embed fit are",
              "embedded-subset measurements; capacity refusal is not stealth",
              "success. Slot bits/min is an upper bound, not stealth capacity;",
              "framed bits/min and payload B/min are the measured rates at",
              "the stated payload.", "",
              "Non-monotonic cells exist (album/whole noisy at 18 carriers):",
              "fix32 B at 72 B, A at 144 B, C at 216 B (whole 0.699), then",
              "B_p on 16/18 subset at 288 B; capacity-at-class stops at",
              "first non-B break and does not claim the later subset cell.", "",
              f"Final checkpointed classifier pass {d['runtime_s']} s on bailetaraan; extraction/earlier passes checkpointed separately. Harness",
              "`win15_fill.py`, scorer `win15_fill_summarize.py`, results",
              "`win15-fill-results.json`, scored rows `win15-fill-scored.json`,",
              "flat table `win15-fill-summary.csv`."]
    open(os.path.join(HERE, "WIN15-FILL-2026-12-17.md"), "w").write(
        "\n".join(lines) + "\n")
    for r in rows:
        print(r["name"], r["class"], round(r["sri"], 1) if r["sri"] else None,
              {k: round(v, 3) if v else v for k, v in r["cells"].items()})

if __name__ == "__main__":
    main()
