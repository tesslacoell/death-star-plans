import json, math, os
os.chdir(os.path.expanduser("~/dynstego-adversaries"))
lock=json.load(open("prospective-locked-predictions.json")); d=json.load(open("prospective-results.json"))
fold=lambda x:max(x,1-x)
def cls(s,w,m,a,t,g):
    if s>0.75 or max(w,m,t,g)>0.85 or (a is not None and a>0.97): return "E"
    if s<=0.55 and w<=0.60 and m<=0.60 and a is not None and a<=0.65 and t<=0.60 and g<=0.60: return "A"
    if s<=0.60 and w<=0.65 and m<=0.65 and a is not None and a<=0.75 and t<=0.65 and g<=0.65: return "B"
    if s<=0.60: return "C"
    return "D"
rows=[]
for p in lock["predictions"]:
    name=f"{p['scheme']}-payload{p['payload_bytes']}"
    seg=max(fold(v["auc_pooled"]) for v in d["auc"][name]["seg30"].values())
    whole=max(fold(v["auc_pooled"]) for v in d["auc"][name]["whole"].values())
    albs=[fold(a["album_5"]["auc_unpaired"]) for a in d["aggregation"][name].values() if "album_5" in a]
    alb=max(albs) if albs else None
    mx=max(fold(a["max_segment"]["auc"]) for a in d["aggregation"][name].values())
    unk=max(fold(v["auc_pooled"]) for g in d["unknown_geometry"][name].values() for v in g.values())
    tr=max(fold(v["auc_pooled"]) for k in d["transfer"][name].values() for v in k.values())
    s=d["summary"][name]
    meas_cls_sa = ("A_p" if seg<=0.55 and alb is not None and alb<=0.65 else
                   "B_p" if seg<=0.60 and alb is not None and alb<=0.75 else
                   "C_p" if seg<=0.60 else "D_p")
    rows.append({**p,"name":name,"meas_segment_auc":seg,"meas_album5_auc":alb,
        "whole_auc":whole,"max_segment_auc":mx,"transfer_auc":tr,"unknown_geometry_auc":unk,
        "z_segment":(seg-p["pred_segment_auc"])/p["sd_segment"],
        "z_album":((alb-p["pred_album5_auc"])/p["sd_album"] if alb is not None else None),
        "meas_class_seg_album":meas_cls_sa,"meas_class_full_vector":cls(seg,whole,mx,alb,tr,unk),
        "n_embed":s["n_embed"],"n_tracks":s["n_tracks"],"decode_exact":s["decode_exact"],
        "wrong_key_decode":s["wrong_key_decode"],"framed_bits_per_min_median_meas":s["framed_bits_per_min_median"],
        "null_db_median":s["null_db_median"],"fill_median":s["fill_median"]})
def cov(key):
    z=[abs(r[key]) for r in rows if r[key] is not None]
    return {"n":len(z),"within_1sd":sum(v<=1 for v in z),"within_2sd":sum(v<=2 for v in z),
            "coverage_1sd":sum(v<=1 for v in z)/len(z),"coverage_2sd":sum(v<=2 for v in z)/len(z),
            "bias_z":sum(r[key] for r in rows if r[key] is not None)/len(z),
            "rmse_z":math.sqrt(sum(r[key]**2 for r in rows if r[key] is not None)/len(z)),
            "mae_auc":sum(abs(r[key])*(r["sd_segment"] if key=="z_segment" else r["sd_album"]) for r in rows if r[key] is not None)/len(z)}
out={"rows":rows,"coverage_segment":cov("z_segment"),"coverage_album":cov("z_album")}
zs=[abs(r["z_segment"]) for r in rows]+[abs(r["z_album"]) for r in rows if r["z_album"] is not None]
out["coverage_all"]={"n":len(zs),"within_1sd":sum(v<=1 for v in zs),"within_2sd":sum(v<=2 for v in zs),
                     "coverage_1sd":sum(v<=1 for v in zs)/len(zs),"coverage_2sd":sum(v<=2 for v in zs)/len(zs)}
out["class_exact_seg_album"]=sum(r["pred_class_seg_album"].startswith(r["meas_class_seg_album"]) for r in rows)
json.dump(out,open("prospective-scored.json","w"),indent=1)
for r in rows:
    print(r["name"],f"seg {r['pred_segment_auc']:.3f}->{r['meas_segment_auc']:.3f} z={r['z_segment']:+.2f}",
          (f"alb {r['pred_album5_auc']:.3f}->{r['meas_album5_auc']:.3f} z={r['z_album']:+.2f}" if r["meas_album5_auc"] else "alb n/a (4 tracks)"),
          f"W{r['whole_auc']:.3f} M{r['max_segment_auc']:.3f} T{r['transfer_auc']:.3f} G{r['unknown_geometry_auc']:.3f}",
          r["pred_class_seg_album"],"->",r["meas_class_seg_album"],"/full",r["meas_class_full_vector"],
          "embed",r["n_embed"],"dec",r["decode_exact"],"wk",r["wrong_key_decode"])
print(json.dumps({k:out[k] for k in out if k!="rows"},indent=1))
