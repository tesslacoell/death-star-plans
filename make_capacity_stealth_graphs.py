#!/usr/bin/env python3
"""Capacity-vs-stealth finalization graphs (STEALTH-SCORING, 2026-12-17).

Inputs
------
1. Curated measured points hard-coded below, transcribed from the public
   repo's STEALTH-SCORING-2026-12-17.md classification table / worked
   examples and README.md findings tables (death-star-plans, 2026-12-17).
   SRI for points without a published SRI is recomputed here from the
   published worst-cell vector V=(S,W,M,A,T,G) with the published formula
       r_i = (2*AUC*_i - 1) / b_i,  b = S .20, W/M/T/G .30, A .50
       SRI = 100*max(r_i) + 5*mean(min(r_i, 2))   over MEASURED cells only
   Missing cells are never imputed; they make the class provisional (_p)
   and are carried in every label as coverage n/6.
2. win15-fill-scored.json (same directory as this script), when present:
   the scored rows written by win15_fill_summarize.py -- a list of dicts
   with scheme/name, payload_bytes, framed_bits_per_min_median, cells{},
   sri, class/base_class, coverage, n_embed/n_tracks, decode_exact.
   A dict wrapping the rows under rows/results/scored/summary is also
   accepted. If the file is absent (sweep still running) the script
   proceeds with curated points only and says so on both figures.
   Rows without a finite SRI/framed rate, or without exact decode of
   every embedded carrier, are excluded from the plots and counted in
   the figure annotation (capacity refusal / decode failure is not
   stealth capacity). If the file contains a full-vector sith 144 B row
   at ~308.2 framed bits/min it supersedes the curated sparse win15
   point, which is then dropped to avoid double-plotting one config.

Outputs (graphs/ beside this script, PNG dpi=200 + SVG)
--------------------------------------------------------
  capacity-vs-stealth.png/.svg  framed bits/min (log) vs SRI (log),
      coloured/shaped by stealth class A-E, hollow = provisional (_p),
      solid = complete coverage, Pareto frontier (lower SRI, higher
      framed) drawn and labelled, coverage in every curated label.
  class-frontier.png/.svg       best framed bits/min by assigned class
      A-E (hatched when the best point is provisional), with the best
      complete-coverage point per class marked where one exists.
  capacity-stealth-points.csv   every plotted point, for audit.

Honesty rules baked in
----------------------
* Framed bits/min only on the capacity axis. Classic methods are plotted
  at their TESTED framed rate (216-bit frame, 54.4 framed bits/min at
  238 s median carrier), never at slot capacity (240/120 slot bits/min;
  phase coding slot rate is off-scale and excluded as a rate).
* SRI is a measured-cells-only index: a sparse-coverage SRI is not
  comparable as a complete score, so coverage travels with the point.
* Class bars use the ASSIGNED class only (an A_p point is not also
  counted as the B bar, even though it meets B gates on measured
  cells); the caption states the capacity-at-B consequence explicitly.
* ABX audibility and a data-rich/CNN adversary are unmeasured for every
  point; null dB is a separate axis and is not plotted here.

Run (matplotlib required; stdlib + matplotlib only, no numpy/pandas):
  ~/dynstego-venv/bin/python make_capacity_stealth_graphs.py
  # ~/steg-strong-venv has no matplotlib as of 2026-12-18; the script
  # runs unchanged under it once matplotlib is installed there.
Options: --input PATH --outdir DIR --dpi N
"""
import argparse
import csv
import json
import math
import os
import sys
from dataclasses import dataclass, field

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

HERE = os.path.dirname(os.path.abspath(__file__))
BUDGET_LEAK = {"S": 0.20, "W": 0.30, "M": 0.30, "A": 0.50, "T": 0.30, "G": 0.30}
CELLS = "SWMATG"  # V=(S,W,M,A,T,G) order
CLASSES = ["A", "B", "C", "D", "E"]
# Okabe-Ito colourblind-safe palette; shape is a redundant encoding.
CLASS_COLOR = {"A": "#009E73", "B": "#0072B2", "C": "#E69F00",
               "D": "#D55E00", "E": "#CC79A7"}
CLASS_MARKER = {"A": "o", "B": "s", "C": "^", "D": "D", "E": "X"}
CLASS_NAME = {"A": "A album-stealth", "B": "B tolerable",
              "C": "C excerpt / aggregation-exposed", "D": "D detectable",
              "E": "E exposed"}


def sri_from_cells(cells):
    """Published SRI over measured cells only; None if no cell measured."""
    risks = [(2.0 * max(v, 1.0 - v) - 1.0) / BUDGET_LEAK[k]
             for k, v in cells.items() if v is not None]
    if not risks:
        return None
    return 100.0 * max(risks) + 5.0 * sum(min(r, 2.0) for r in risks) / len(risks)


@dataclass
class Point:
    label: str
    base_class: str                 # A-E, assigned class only
    provisional: bool
    coverage: int                   # measured cells / 6
    framed: float                   # framed bits/min (never slot)
    sri: float
    payload_b: float = None
    source: str = "curated"
    note: str = ""
    cells: dict = field(default_factory=dict)
    label_offset: tuple = (6, 6)

    @property
    def cls(self):
        return self.base_class + ("_p" if self.provisional else "")

    @property
    def display(self):
        return f"{self.label} {self.cls} {self.coverage}/6"


def curated_points():
    """Transcribed measured points; cells are worst folded AUC per cell."""
    pts = []

    def add(label, base, prov, framed, cells, payload=None, sri=None,
            note="", offset=(6, 6)):
        cov = sum(1 for v in cells.values() if v is not None)
        pts.append(Point(label, base, prov, cov, framed,
                         sri if sri is not None else sri_from_cells(cells),
                         payload, "curated", note, cells, offset))

    # Complete-coverage anchor. Published SRI 95.8 (worked example);
    # 216-bit frame = 54.4 framed bits/min at 238 s median carrier.
    add("sith baseline 18B", "B", False, 54.4,
        {"S": .555, "W": .550, "M": .607, "A": .732, "T": .570, "G": .583},
        payload=18, sri=95.8, note="album cell binding; 17/18 embed",
        offset=(-128, -4))
    # Sparse frontier point; published SRI_measured 50.6. Superseded by a
    # full-vector row for the same config if win15-fill-scored.json has one.
    add("win15 sith 144B", "A", True, 308.2,
        {"S": .525, "A": .622}, payload=144, sri=50.6,
        note="fill 0.56; 18/18; W/M/T/G missing", offset=(6, 6))
    # Randomized-interaction bests (segment/album cells only).
    add("dyn37 111B", "B", True, 241.7, {"S": .562, "A": .656},
        payload=111, note="win16.14ms density2; 18/18", offset=(6, 6))
    add("mb23 42B", "B", True, 117.3, {"S": .538, "A": .696},
        payload=42, note="FFT12 order12 density2; 6 carriers only",
        offset=(6, -14))
    # Width12 order-12 perm+balance+floor, 216-bit frame, ~62 framed.
    # Measured cells pass A gates; album/max/transfer missing, so A_p at
    # best. Filter-order report: S/W/A 0.531/0.556/0.610 (album folded
    # from 0.390 inversion), A_p, SRI 45.7, coverage 3/6.
    add("width12-o12 ~18B", "A", True, 62.0,
        {"S": .531, "W": .556, "A": .610}, payload=18,
        note="max/transfer/geometry missing; album folded inversion", offset=(6, 6))
    # Supplementary C point so the A-E chart is not silently empty at C:
    # fix32 stereo, excerpt-stealth / album-exposed (STEALTH-SCORING §7-8).
    add("fix32 ~18B", "C", True, 54.4,
        {"S": .592, "W": .600, "A": .821}, payload=18,
        note="album-exposed", offset=(6, 6))
    # Combined arms: capacity bought with detectability.
    add("sith+FFT18 26B", "D", True, 164.2,
        {"S": .640, "W": .735, "A": .936, "G": .541}, payload=26,
        note="17/18; wrong-geometry near chance does not rescue",
        offset=(6, 6))
    # Classics at TESTED framed rate 54.4 (18B, 216-bit frame), not slot.
    for label, cells, slot, off in [
        ("spread-spectrum", {"S": .899, "W": .835, "A": 1.000}, "240 slot", (-30, 24)),
        ("patchwork", {"S": .889, "W": .781, "A": 1.000}, "240 slot", (-110, -26)),
        ("echo hiding", {"S": .896, "W": .860, "A": 1.000}, "120 slot", (-60, 36)),
        ("phase coding", {"S": .964, "W": .880, "A": 1.000}, "slot off-scale", (8, -26)),
        ("block QIM", {"S": .772, "W": .832, "A": .998}, "240 slot", (8, 10)),
    ]:
        add(label + " 18B", "E", True, 54.4, cells, payload=18,
            note="tested framed rate, not slot",
            offset=off)
    return pts


def _num(row, *keys):
    for k in keys:
        v = row.get(k)
        if isinstance(v, (int, float)) and math.isfinite(v):
            return float(v)
    return None


def load_win15(path):
    """Return (points, status_note, n_excluded). Missing file is normal."""
    if not os.path.exists(path):
        return [], (f"{os.path.basename(path)} not present at generation "
                    f"-- curated points only; rerun when the sweep lands"), 0
    with open(path) as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        rows = next((data[k] for k in ("rows", "results", "scored", "summary")
                     if isinstance(data.get(k), list)), [])
    else:
        rows = data if isinstance(data, list) else []
    pts, excluded = [], 0
    for row in rows:
        if not isinstance(row, dict):
            excluded += 1
            continue
        framed = _num(row, "framed_bits_per_min_median", "framed_bits_per_min",
                      "framed_bits_min", "framed")
        cells = {k: row.get("cells", {}).get(k) for k in CELLS} \
            if isinstance(row.get("cells"), dict) else {}
        sri = _num(row, "sri", "SRI")
        if sri is None:
            sri = sri_from_cells(cells)
        cls_raw = str(row.get("class") or row.get("base_class") or "")
        base = (row.get("base_class") or cls_raw[:1] or "").upper()
        n_embed, n_tracks = _num(row, "n_embed"), _num(row, "n_tracks")
        decode = _num(row, "decode_exact", "decode")
        usable = (framed and framed > 0 and sri and sri > 0
                  and base in CLASSES
                  and (n_embed is None or n_embed > 0)
                  and (decode is None or n_embed is None or decode == n_embed))
        if not usable:
            excluded += 1
            continue
        coverage = _num(row, "coverage")
        if coverage is None:
            coverage = sum(1 for v in cells.values() if v is not None)
        provisional = cls_raw.endswith("_p") or coverage < 5 or (
            n_embed is not None and n_tracks is not None and n_embed < n_tracks)
        scheme = row.get("scheme") or row.get("name") or "win15"
        payload = _num(row, "payload_bytes", "payload_b")
        label = f"{scheme} {payload:g}B" if payload else str(scheme)
        note = ""
        if n_embed is not None and n_tracks is not None and n_embed < n_tracks:
            note = f"embedded subset {n_embed:g}/{n_tracks:g}"
        pts.append(Point(label, base, bool(provisional), int(coverage),
                         framed, sri, payload, "win15-fill-scored.json",
                         note, cells))
    note = f"{os.path.basename(path)}: {len(pts)} usable rows plotted"
    if excluded:
        note += f", {excluded} excluded (no SRI/framed, or decode/embed failure)"
    return pts, note, excluded


def merge(curated, win15):
    """Drop the curated sparse win15 point if a full-vector row replaces it."""
    superseded = any(
        p.payload_b == 144 and abs(p.framed - 308.2) / 308.2 < 0.01
        and "sith" in p.label.lower() for p in win15)
    kept = [p for p in curated
            if not (superseded and p.label.startswith("win15 sith"))]
    return kept + win15, superseded


def pareto_frontier(points):
    """Non-dominated points: no other point with SRI <= and framed >=."""
    frontier, best_framed = [], -math.inf
    for p in sorted(points, key=lambda q: (q.sri, -q.framed)):
        if p.framed > best_framed:
            frontier.append(p)
            best_framed = p.framed
    return frontier


def scatter_point(ax, p, size=110, alpha=1.0, zorder=3):
    ax.scatter([p.sri], [p.framed], s=size, marker=CLASS_MARKER[p.base_class],
               facecolors="none" if p.provisional else CLASS_COLOR[p.base_class],
               edgecolors=CLASS_COLOR[p.base_class], linewidths=1.8,
               alpha=alpha, zorder=zorder)


def footnote(fig, status, extra=""):
    fig.text(0.01, 0.01,
             "SRI = 100*max(r_i)+5*mean(min(r_i,2)) over measured cells only "
             "(lower better); missing cells never imputed -- coverage n/6 in labels, "
             "hollow = provisional (_p).\n"
             "Framed bits/min only (slot capacity never plotted; classics at tested "
             "18B framed rate). ABX + data-rich/CNN adversary unmeasured for all "
             "points; null is a separate axis.\n" + status + extra,
             fontsize=7.5, color="#444444", va="bottom", ha="left")


def save(fig, outdir, name, dpi):
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    for ext in ("png", "svg"):
        path = os.path.join(outdir, f"{name}.{ext}")
        fig.savefig(path, dpi=dpi)
        print("wrote", path)
    plt.close(fig)


def graph_scatter(points, status, outdir, dpi):
    fig, ax = plt.subplots(figsize=(11, 7))
    frontier = pareto_frontier(points)
    frontier_ids = {id(p) for p in frontier}
    # win15 grid rows first (small), curated points on top (large, labelled).
    for p in points:
        if p.source != "curated":
            scatter_point(ax, p, size=55, alpha=0.75, zorder=2)
    for p in points:
        if p.source == "curated":
            scatter_point(ax, p, size=130, zorder=4)
    if len(frontier) > 1:
        ax.plot([p.sri for p in frontier], [p.framed for p in frontier],
                color="#333333", lw=1.2, ls="--", zorder=1,
                label="Pareto frontier (measured cells only)")
    ax.axvline(100, color="gray", lw=1, ls=":")
    ax.annotate("SRI~100: worst cell at\nClass B budget", (100, 205),
                fontsize=8, color="#555555", xytext=(4, 0),
                textcoords="offset points")
    for p in points:
        if p.source == "curated" or id(p) in frontier_ids:
            ax.annotate(p.display, (p.sri, p.framed), fontsize=8.5,
                        xytext=p.label_offset, textcoords="offset points",
                        fontweight="bold" if id(p) in frontier_ids else "normal")
    ax.set_xlim(30, 900)
    ax.set_ylim(36, 440)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Stealth Risk Index, SRI (log; lower = stealthier, measured cells only)")
    ax.set_ylabel("Framed payload rate, bits/min (log; higher = more capacity)")
    ax.set_title("Capacity vs stealth: framed bits/min against worst-adversary SRI\n"
                 "coloured/shaped by class, hollow = provisional, coverage in label")
    ax.grid(alpha=0.3, which="both")
    handles = [Line2D([], [], marker=CLASS_MARKER[c], color="none",
                      markerfacecolor=CLASS_COLOR[c],
                      markeredgecolor=CLASS_COLOR[c], markersize=9,
                      label=CLASS_NAME[c]) for c in CLASSES]
    handles += [Line2D([], [], marker="o", color="none", markerfacecolor="none",
                       markeredgecolor="#333333", markersize=9,
                       label="hollow = provisional (_p), incomplete coverage"),
                Line2D([], [], color="#333333", ls="--",
                       label="Pareto frontier (provisional points included)")]
    ax.legend(handles=handles, fontsize=8.5, loc="upper right", framealpha=0.95)
    footnote(fig, status,
             "\nFrontier is only as complete as the sparsest point on it: "
             "a low sparse-coverage SRI can move right when W/M/T/G cells land.")
    save(fig, outdir, "capacity-vs-stealth", dpi)
    return frontier


def graph_class_frontier(points, status, outdir, dpi):
    fig, ax = plt.subplots(figsize=(11, 6.5))
    for i, cls in enumerate(CLASSES):
        in_class = [p for p in points if p.base_class == cls]
        if not in_class:
            ax.annotate("no measured\npoint", (i, 8), ha="center", fontsize=9,
                        color="#888888")
            continue
        best = max(in_class, key=lambda p: p.framed)
        ties = sum(1 for p in in_class if p.framed == best.framed)
        ax.bar(i, best.framed, color=CLASS_COLOR[cls], alpha=0.85,
               hatch="///" if best.provisional else None,
               edgecolor="#333333", linewidth=0.8)
        note = best.note
        if ties > 1:
            note = (note + f" (tie x{ties} at this rate)").strip()
        ax.annotate(f"{best.framed:.1f}\n{best.display}"
                    + (f"\n{note}" if note else ""),
                    (i, best.framed), ha="center", va="bottom", fontsize=8.5,
                    xytext=(0, 4), textcoords="offset points")
        complete = [p for p in in_class if not p.provisional]
        if complete:
            cb = max(complete, key=lambda p: p.framed)
            ax.plot([i - 0.4, i + 0.4], [cb.framed, cb.framed],
                    color="black", lw=2.5)
            ax.annotate(f"complete-coverage best {cb.framed:.1f} ({cb.label})",
                        (i, cb.framed), ha="center", va="top", fontsize=8,
                        xytext=(0, -4), textcoords="offset points",
                        bbox=dict(facecolor="white", alpha=0.85, edgecolor="none", pad=1.5))
    ax.set_xticks(range(len(CLASSES)))
    ax.set_xticklabels([CLASS_NAME[c] for c in CLASSES], fontsize=9)
    ax.set_ylabel("Best framed bits/min in assigned class")
    ax.set_title("Capacity-at-class frontier: best framed rate by assigned stealth class\n"
                 "hatched = provisional best; black tick = best complete-coverage point")
    ax.grid(axis="y", alpha=0.3)
    top = max((p.framed for p in points), default=1)
    ax.set_ylim(0, top * 1.28)
    footnote(fig, status,
             "\nAssigned class only: the A_p bar also meets B gates on measured "
             "cells, so provisional capacity-at-B is at least the A_p rate;\n"
             "complete-coverage B is the black tick. E bar is tested framed "
             "rate, not slot capacity.")
    save(fig, outdir, "class-frontier", dpi)


def write_csv(points, frontier, outdir):
    frontier_ids = {id(p) for p in frontier}
    path = os.path.join(outdir, "capacity-stealth-points.csv")
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["label", "class", "coverage", "framed_bits_per_min",
                    "sri", "payload_bytes", "source", "on_frontier", "note"]
                   + [f"cell_{k}" for k in CELLS])
        for p in sorted(points, key=lambda q: q.sri):
            w.writerow([p.label, p.cls, f"{p.coverage}/6",
                        f"{p.framed:.1f}", f"{p.sri:.1f}", p.payload_b or "",
                        p.source, id(p) in frontier_ids, p.note]
                       + [p.cells.get(k, "") for k in CELLS])
    print("wrote", path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", default=os.path.join(HERE, "win15-fill-scored.json"))
    ap.add_argument("--outdir", default=os.path.join(HERE, "graphs"))
    ap.add_argument("--dpi", type=int, default=200)
    args = ap.parse_args(argv)
    os.makedirs(args.outdir, exist_ok=True)
    win15, status, _ = load_win15(args.input)
    points, superseded = merge(curated_points(), win15)
    if superseded:
        status += "; curated sparse win15 144B point superseded by full-vector row"
    print(status)
    print(f"{len(points)} points "
          f"({sum(p.provisional for p in points)} provisional, "
          f"{sum(not p.provisional for p in points)} complete)")
    frontier = graph_scatter(points, status, args.outdir, args.dpi)
    print("frontier:", " -> ".join(
        f"{p.display} SRI {p.sri:.1f} {p.framed:.1f} framed" for p in frontier))
    graph_class_frontier(points, status, args.outdir, args.dpi)
    write_csv(points, frontier, args.outdir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
