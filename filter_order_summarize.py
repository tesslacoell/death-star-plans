#!/usr/bin/env python3
"""Summarize filter-order sweep: report, CSV, graphs, stealth classes.
Worst-adversary folded AUC per STEALTH-SCORING-2026-12-17.md.
Coverage here is S/W/A = 3/6 Partial; M/T/G missing -> provisional.
"""
import csv, json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
fold = lambda a: max(a, 1-a) if a is not None else None

def classify(S,W,A):
    if S>0.75 or W>0.85 or A>0.97: return "E_p"
    if S>0.60 or A>0.90: return "D_p"
    if S<=0.55 and W<=0.60 and A<=0.65: return "A_p"
    if S<=0.60 and W<=0.65 and A<=0.75: return "B_p"
    return "C_p"

def sri(S,W,A):
    r=[(2*S-1)/0.20,(2*W-1)/0.30,(2*A-1)/0.50]
    return 100*max(r)+5*float(np.mean([min(x,2) for x in r])), r

def main():
    with open(os.path.join(HERE,"filter-order-results.json")) as fh:
        data=json.load(fh)
    rows=[]
    for name,e in data["configs"].items():
        # parse width8-o12 / fft12-o4
        ch = "width" if name.startswith("width") else "fft"
        rest=name[len(ch):]; bands=int(rest.split("-o")[0]); order=int(rest.split("-o")[1])
        seg={k:v["auc"] for k,v in e["auc_seg"].items()}
        whole={k:v["auc"] for k,v in e["auc_whole"].items()}
        Sraw=max(seg.values(), key=lambda a: fold(a)); Wraw=max(whole.values(), key=lambda a: fold(a))
        S,W=fold(Sraw),fold(Wraw)
        alb=e["album"]["album_5"]; Araw=alb["auc_unpaired"]; A=fold(Araw)
        s,r=sri(S,W,A)
        rows.append(dict(config=name,channel=ch,bands=bands,order=order,
            converged=e["converged"],decode_ok=e["decode_ok"],quant16_ok=e["quant16_ok"],
            bit_errors=e["bit_errors"],repair_iters_median=e["repair_iters_median"],
            capacity_median=e["capacity_median"],capacity_per_min_median=e["capacity_per_min_median"],
            framed_per_min_median=e["framed_per_min_median"],null_db_median=e["null_db_median"],
            cand_drift_median=e.get("cand_drift_median"),sel_drift_median=e.get("sel_drift_median"),
            seg_raw_range=[min(seg.values()),max(seg.values())],seg_worst_raw=Sraw,S=S,
            whole_raw_range=[min(whole.values()),max(whole.values())],whole_worst_raw=Wraw,W=W,
            album5_unpaired_raw=Araw,album5_paired_raw=alb["auc_paired"],A=A,
            track_mean_auc=e["album"].get("track_mean_auc"),
            seg_detail=seg,whole_detail=whole,stealth_class=classify(S,W,A),sri=s,
            coverage="3/6 Partial",functional_ok=(e["decode_ok"]==6)))
    rows.sort(key=lambda x:(x["channel"],x["bands"],x["order"]))
    with open(os.path.join(HERE,"filter-order-summary.json"),"w") as fh:
        json.dump(rows,fh,indent=1)
    with open(os.path.join(HERE,"filter-order.csv"),"w",newline="") as fh:
        w=csv.writer(fh)
        w.writerow(["config","channel","bands","order","converged","decode_ok","quant16_ok","repair_iters_median","capacity_median_bits","slot_bits_per_min_median","framed_bits_per_min_median","null_db_median","seg_worst_folded","whole_worst_folded","album5_unpaired_folded","album5_unpaired_raw","stealth_class","sri","coverage","functional_ok"])
        for x in rows:
            w.writerow([x["config"],x["channel"],x["bands"],x["order"],x["converged"],x["decode_ok"],x["quant16_ok"],x["repair_iters_median"],x["capacity_median"],round(x["capacity_per_min_median"],1),round(x["framed_per_min_median"],1),round(x["null_db_median"],1),round(x["S"],3),round(x["W"],3),round(x["A"],3),round(x["album5_unpaired_raw"],3),x["stealth_class"],round(x["sri"],1),x["coverage"],x["functional_ok"]])
    # graphs
    os.makedirs(os.path.join(HERE,"graphs"),exist_ok=True)
    fig,axes=plt.subplots(2,2,figsize=(11,8),sharex=True)
    styles={("width",8):("o","-"),("width",12):("s","-"),("fft",8):("o","--"),("fft",12):("s","--")}
    for (ch,b), (mk,ls) in styles.items():
        xs=[x for x in rows if x["channel"]==ch and x["bands"]==b]
        o=[x["order"] for x in xs]; lab=f"{ch}{b}"
        axes[0,0].plot(o,[x["decode_ok"] for x in xs],marker=mk,ls=ls,label=lab+" decode")
        axes[0,0].plot(o,[x["converged"] for x in xs],marker=mk,ls=":",alpha=.6)
        axes[0,1].plot(o,[x["S"] for x in xs],marker=mk,ls=ls,label=lab)
        axes[1,0].plot(o,[x["A"] for x in xs],marker=mk,ls=ls,label=lab)
        axes[1,1].plot(o,[x["null_db_median"] for x in xs],marker=mk,ls=ls,label=lab)
    axes[0,0].set_ylabel("tracks /6"); axes[0,0].set_title("Convergence (dotted) and clean decode (solid)"); axes[0,0].set_ylim(-.2,6.4)
    axes[0,1].axhline(.60,color="r",ls=":"); axes[0,1].set_ylabel("worst folded segment AUC"); axes[0,1].set_title("Segment adversary (Class B budget 0.60)")
    axes[1,0].axhline(.75,color="r",ls=":"); axes[1,0].axhline(.65,color="g",ls=":"); axes[1,0].set_ylabel("folded album-5 AUC"); axes[1,0].set_title("Album-5 unpaired, signaware logreg (B 0.75 / A 0.65)")
    axes[1,1].set_ylabel("null median dB"); axes[1,1].set_title("Null (audibility proxy, not ABX)")
    for ax in axes.flat:
        ax.set_xscale("log",base=2); ax.set_xticks([2,4,6,8,10,12,16]); ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
        ax.grid(alpha=.3); ax.legend(fontsize=8)
    axes[1,0].set_xlabel("Butterworth order (filtfilt, effective slope ~2x)"); axes[1,1].set_xlabel("Butterworth order")
    fig.suptitle("Multiband filter-order sweep — width/FFT x bands 8/12, 216-bit frame, 6 carriers")
    fig.tight_layout()
    for ext in ("png","svg"):
        fig.savefig(os.path.join(HERE,"graphs",f"filter-order.{ext}"),dpi=160)
    # report
    usable=[x for x in rows if x["functional_ok"]]
    def best(cls):
        c=[x for x in usable if x["stealth_class"]==cls]
        return min(c,key=lambda x:x["sri"]) if c else None
    lines=[]
    lines.append("# Multiband filter-order sweep — 2026-12-17\n")
    lines.append("Real perm+balance+floor0.02 embeds, 216-bit framed payload, "
      "width/FFT x bands 8/12 x Butterworth orders 2/4/6/8/10/12/16, "
      "250 Hz floor, 6 carriers, fresh series cached per embed. Order is the "
      "sosfiltfilt lowpass order in the cascaded-residual split (effective "
      "slope ~2x order). Bands12/order12 reuses the identical permfix config cache.\n")
    lines.append("Adversaries: 30 s segment leave-one-track-out, sign-aware + full "
      "feature families x logreg/RF/ExtraTrees/HGB; whole-track logreg; "
      "album-5 unpaired/paired from sign-aware logreg track-mean scores "
      "(6 carriers, so album-5 resamples 5 of 6 — noisy, inversion-prone). "
      "Stealth class per `STEALTH-SCORING-2026-12-17.md`: worst folded AUC per "
      "cell, coverage S/W/A = 3/6 Partial (max-segment/transfer/unknown-geometry "
      "missing), hence provisional classes. Null is an audibility proxy, not ABX. "
      "Decode failure is a functional gate separate from class.\n")
    lines.append("## Table\n")
    lines.append("| Config | Conv | Decode | q16 | Iters med | Slot bits/min med | Framed bits/min | Null med dB | S worst folded | W worst folded | A album5 folded (raw) | Class | SRI |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    for x in rows:
        lines.append(f"| {x['config']} | {x['converged']}/6 | {x['decode_ok']}/6 | {x['quant16_ok']}/6 | {x['repair_iters_median']:.0f} | {x['capacity_per_min_median']:.0f} | {x['framed_per_min_median']:.0f} | {x['null_db_median']:.1f} | {x['S']:.3f} | {x['W']:.3f} | {x['A']:.3f} ({x['album5_unpaired_raw']:.3f}) | {x['stealth_class']} | {x['sri']:.1f} |")
    lines.append("\n## Reading\n")
    for cls in ("A_p","B_p","C_p","D_p","E_p"):
        c=[x for x in rows if x["stealth_class"]==cls]
        cu=[x for x in usable if x["stealth_class"]==cls]
        lines.append(f"- Class {cls}: {len(c)}/28 configs, {len(cu)} with 6/6 clean decode"
                     + (f"; best usable {min(cu,key=lambda x:x['sri'])['config']} SRI {min(cu,key=lambda x:x['sri'])['sri']:.1f}" if cu else "") + ".")
    # per-family frontier: lowest order with 6/6 decode, and best SRI usable
    for ch in ("width","fft"):
        for b in (8,12):
            xs=[x for x in rows if x["channel"]==ch and x["bands"]==b]
            ok=[x for x in xs if x["functional_ok"]]
            if ok:
                lo=min(ok,key=lambda x:x["order"]); bs=min(ok,key=lambda x:x["sri"])
                lines.append(f"- {ch}{b}: lowest order with 6/6 decode = o{lo['order']} "
                  f"({lo['stealth_class']}, S {lo['S']:.3f}, A {lo['A']:.3f}, null {lo['null_db_median']:.1f} dB); "
                  f"best-SRI usable = o{bs['order']} ({bs['stealth_class']}, SRI {bs['sri']:.1f}, "
                  f"S {bs['S']:.3f}, W {bs['W']:.3f}, A {bs['A']:.3f}, null {bs['null_db_median']:.1f} dB, "
                  f"slot {bs['capacity_per_min_median']:.0f} bits/min).")
            else:
                lines.append(f"- {ch}{b}: no order reached 6/6 clean decode.")
    lines.append("\nInterpretation: the break is functional first. Order 2 fails "
      "everywhere (0-2/6 decode, null -11 to -31 dB, repair cap hit); bands8 "
      "recovers at o4, width12 at o6, fft12 at o8, with non-monotonic dips "
      "(width12-o8 and fft8-o12 at 5/6). Above the functional threshold, "
      "segment stealth is roughly flat in order (usable S mostly 0.52-0.59; "
      "width8-o16 is the exception at 0.610, Class D_p) and album cells swing "
      "non-monotonically, consistent with 5-of-6 resampling noise dominating "
      "any order trend at n=6. Null improves from o2 to the mid orders then "
      "plateaus; slot capacity falls slightly as order rises. Order 12 is not "
      "a stealth optimum by itself: width12-o12 is the best measured point "
      "(A_p) while fft12-o12 is C_p on a 0.756 album cell. Quant16 survival "
      "is channel-shaped, not order-shaped: fft8 4-6/6, width12 2-3/6.\n")
    lines.append("\nBounds: 6 carriers only; album-5 from sign-aware logreg only and "
      "resampling 5-of-6 tracks, so album cells are the noisiest in the table and "
      "folded inversions are flagged in the raw column. Segment/whole cells are "
      "worst-of-8 / worst-of-2 classifier-feature combos. No CNN adversary, no ABX, "
      "no transfer/unknown-geometry/max-segment cells. Quant16 is a robustness bound, "
      "not a stealth input. Slot bits/min is slot capacity, not filled stealth capacity; "
      "framed bits/min is the 216-bit frame actually carried.\n")
    lines.append("Data: `filter-order-results.json`, `filter-order-summary.json`, "
      "`filter-order.csv`. Graphs: `graphs/filter-order.png` / `.svg`. "
      "Harness: `filter_order_sweep.py`, `filter_order_analyze.py`, `filter_order_summarize.py`.\n")
    with open(os.path.join(HERE,"FILTER-ORDER-2026-12-17.md"),"w") as fh:
        fh.write("\n".join(lines)+"\n")
    for x in rows:
        print(x["config"], f"dec{x['decode_ok']}/6 q16 {x['quant16_ok']}/6",
              f"S{x['S']:.3f} W{x['W']:.3f} A{x['A']:.3f}({x['album5_unpaired_raw']:.3f})",
              x["stealth_class"], f"SRI{x['sri']:.1f}", f"null{x['null_db_median']:.1f}",
              f"slot/min{x['capacity_per_min_median']:.0f}")
if __name__=="__main__":
    main()
