#!/usr/bin/env python3
"""Retest prior schemes at win15/win25 vs win100 (2026-12-17).
Stealth+capacity objective; survivability bound only, no hardening.
18 carriers, fresh 18B payload+key/track paired. Known-geometry
rich+sign-aware seg30 LOTO logreg/rf/et/hgb, whole logreg, album5u.
Multiband12 arm separate. Cache cache-window-retest/ resumable.
"""
import argparse, hashlib, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np
BASE=os.path.expanduser("~/dynstego"); sys.path.insert(0,BASE)
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
import param_sweep as ps
CACHE=os.path.join(HERE,"cache-window-retest")
WINDOWS=[15.0,25.0,100.0]
SCHEMES=["stormtrooper","grandmoff","darthvader","fix32","sith","moff","moff_mid","jabba1","bobafett1","lukeskywalker1","darthvader_perchan","fix32_perchan","sith_perchan","darthvader_mono","fix32_mono","sith_mono","spread_spectrum","patchwork","echo_hiding","phase_coding","block_qim"]
OTHER=("spread_spectrum","patchwork","echo_hiding","phase_coding","block_qim")
def pk(slug,n=18,tag=""):
    seed=int.from_bytes(hashlib.sha256(f"sliceB-2026-12-17|{slug}|rand18{tag}".encode()).digest()[:8],"big")
    rng=np.random.default_rng(seed); stream=rng.integers(0,256,96,dtype=np.uint8).tobytes(); key=rng.integers(0,256,16,dtype=np.uint8).tobytes()
    return stream[:n],key
def cfg_for(scheme,win):
    import deathstar as ds
    base=scheme.replace("_perchan","").replace("_mono","")
    if base=="fix32": return ds.resolve_config({"preset":"darthvader","sign_chaff":True,"codeword_balance":True,"matrix_embedding":False,"win_ms":win})
    if scheme in ("jabba1","bobafett1","lukeskywalker1"): return ds.resolve_config({"preset":scheme[:-1],"bands":1,"win_ms":win})
    if scheme=="moff_mid": return ds.resolve_config({"preset":"moff","channels":"mid","win_ms":win})
    return ds.resolve_config({"preset":base,"win_ms":win})
def diff_embed(x,sr,payload,key,cfg):
    import deathstar as ds
    cap=int(ds.diff_capacity(x,sr,cfg,key=key)); y=ds.diff_encode(x.copy(),sr,payload,key,cfg)
    return y,cap,bool(ds.diff_decode(y,sr,key,cfg)==payload),bool(ds.diff_decode(y,sr,b"wrong-key-retest",cfg))
def embed(scheme,win,x,sr,slug):
    import deathstar as ds
    payload,key=pk(slug)
    if scheme in OTHER:
        import other_methods_bench as om
        bits=list(ds.frame_bits(payload)); scale=win/100.0
        orig_sb=om.spread_blocks; orig_n=om.PHASE_N
        om.spread_blocks=lambda n,s,nbits,block_s: orig_sb(n,s,nbits,block_s*scale)
        om.PHASE_N=max(1024,int(round(orig_n*scale/256))*256)
        try:
            y=om.EMBED[scheme](x.copy(),sr,bits,key); dec=om.DECODE[scheme](y,sr,len(bits),key); wk=om.DECODE[scheme](y,sr,len(bits),b"wrong-key-retest")
            slot={"spread_spectrum":240,"patchwork":240,"echo_hiding":120,"block_qim":240}.get(scheme)
            cap=int(slot/scale*(len(x)/sr/60)) if slot else int((om.PHASE_N//2)*(len(x)//om.PHASE_N))
        finally:
            om.spread_blocks=orig_sb; om.PHASE_N=orig_n
        return y,cap,bool(list(dec)==bits),bool(list(wk)==bits),len(bits)
    cfg=cfg_for(scheme,win)
    if scheme in ("moff","moff_mid"):
        thresh=ds.median_thresh(x,sr,cfg); cap=int(ds.threshold_capacity(x,sr,cfg,thresh)); y=ds.threshold_encode(x.copy(),sr,payload,key,cfg,thresh)
        dec=ds.threshold_decode(y,sr,key,cfg,ds.median_thresh(y,sr,cfg)); wk=ds.threshold_decode(y,sr,b"wrong-key-retest",cfg,thresh)
        return y,cap,bool(dec==payload),bool(wk),len(ds.frame_bits(payload))
    if scheme in ("jabba1","bobafett1","lukeskywalker1"):
        cap=int(ds.width_capacity(x,sr,cfg,key)); y=ds.width_encode(x.copy(),sr,payload,key,cfg)
        return y,cap,bool(ds.width_decode(y,sr,key,cfg)==payload),bool(ds.width_decode(y,sr,b"wrong-key-retest",cfg)),len(ds.frame_bits(payload))
    if scheme.endswith("_perchan"):
        ys=[];cap=0;dec=True;wk=False
        for c in range(2):
            p,k=pk(slug,tag=f"-lane{c}"); y,cp,d,w=diff_embed(x[:,c:c+1],sr,p,k,cfg); ys.append(y);cap+=cp;dec=dec and d;wk=wk or w
        return np.hstack(ys),cap,dec,wk,2*len(ds.frame_bits(payload))
    if scheme.endswith("_mono"):
        xm=x.mean(axis=1,keepdims=True); y,cap,dec,wk=diff_embed(xm,sr,payload,key,cfg)
        return np.repeat(y,2,axis=1),cap,dec,wk,len(ds.frame_bits(payload))
    y,cap,dec,wk=diff_embed(x,sr,payload,key,cfg)
    return y,cap,dec,wk,len(ds.frame_bits(payload))
def survive(scheme,win,y,sr,slug):
    out={}; transforms={"quant16":np.round(y*32767)/32767,"gain_m6":y*10**(-6/20),"mono":np.repeat(y.mean(axis=1,keepdims=True),2,axis=1)}
    for name,ty in transforms.items():
        try:
            import deathstar as ds
            if scheme in OTHER: out[name]=None; continue
            payload,key=pk(slug); cfg=cfg_for(scheme,win)
            if scheme in ("moff","moff_mid"): out[name]=bool(ds.threshold_decode(ty,sr,key,cfg,ds.median_thresh(ty,sr,cfg))==payload)
            elif scheme in ("jabba1","bobafett1","lukeskywalker1"): out[name]=bool(ds.width_decode(ty,sr,key,cfg)==payload)
            elif scheme.endswith("_perchan"):
                ok=True
                for c in range(2):
                    p,k=pk(slug,tag=f"-lane{c}"); ok=ok and bool(ds.diff_decode(ty[:,c:c+1],sr,k,cfg)==p)
                out[name]=bool(ok)
            elif scheme.endswith("_mono"): out[name]=bool(ds.diff_decode(ty[:,:1],sr,key,cfg)==payload)
            else: out[name]=bool(ds.diff_decode(ty,sr,key,cfg)==payload)
        except Exception: out[name]=False
    return out
def job(arg):
    setname,slug=arg; cj=os.path.join(CACHE,slug+".json"); cn=os.path.join(CACHE,slug+".npz")
    if os.path.exists(cj) and os.path.exists(cn): return slug,json.load(open(cj)),True
    import rancor as R, sign_fixes as sf
    sr,x=R.load(os.path.join(sf.SETS[setname][0],slug+".wav"))
    if x.ndim==1: x=x[:,None]
    info={"set":setname,"slug":slug,"sr":int(sr),"duration_s":float(len(x)/sr),"variants":{}}; feats={}
    for win in WINDOWS:
        feats[f"clean{win:g}"]=ps.extract_gen(x,sr,win,0.0,(30,))
        for scheme in SCHEMES:
            name=f"{scheme}-win{win:g}"
            try:
                y,cap,dec,wk,framed=embed(scheme,win,x,sr,slug)
                rec={"embed_ok":True,"capacity_bits":int(cap),"framed_bits":int(framed),"decode_exact":bool(dec),"wrong_key_decode":bool(wk),"null_db":ps.null_db(x,y),"survive":survive(scheme,win,y,sr,slug)}
                feats[name]=ps.extract_gen(y,sr,win,0.0,(30,))
            except Exception as e: rec={"embed_ok":False,"error":f"{type(e).__name__}: {e}"}
            info["variants"][name]=rec
    os.makedirs(CACHE,exist_ok=True); flat={}
    for v,scales in feats.items():
        for sc,groups in scales.items():
            for g,a in groups.items(): flat[f"{v}|{sc}|{g}"]=a
    np.savez_compressed(cn,**flat); json.dump(info,open(cj,"w"),indent=1)
    return slug,info,False
def load_feats(slugs):
    feats={}
    for slug in slugs:
        per={}; z=np.load(os.path.join(CACHE,slug+".npz"))
        for k in z.files:
            v,sc,g=k.split("|"); per.setdefault(v,{}).setdefault(sc,{})[g]=z[k]
        feats[slug]=per
    return feats
def clf_job(args):
    feats,name,scale,clf,tracks,win=args
    import steganalysis_strong as ss, jitter_test as jt
    clean={t:ps.stack(feats,t,f"clean{win:g}",scale) for t in tracks}; emb={t:ps.stack(feats,t,name,scale) for t in tracks}
    res,scores=ss.loto(clean,emb,tracks,clf); res["ci95_cluster"]=ss.cluster_ci(scores,tracks,reps=1000); res["n_tracks"]=len(tracks); agg=None
    if scale=="seg30":
        split={t:(scores[t][0],scores[t][1],len(clean[t])) for t in tracks}; agg=jt.aggregate(split,tracks)
    return name,scale,clf,res,agg
def summarize(infos):
    rows={}
    for win in WINDOWS:
        for scheme in SCHEMES:
            name=f"{scheme}-win{win:g}"; recs=[(s,i["variants"][name]) for s,i in infos.items() if name in i["variants"]]; ok=[(s,r) for s,r in recs if r.get("embed_ok")]
            def med(k):
                v=[r[k] for _,r in ok if r.get(k) is not None]; return float(np.median(v)) if v else None
            rows[name]=dict(scheme=scheme,win_ms=win,n_embed=len(ok),n_tracks=len(recs),decode_exact=int(sum(r["decode_exact"] for _,r in ok)),wrong_key_decode=int(sum(r["wrong_key_decode"] for _,r in ok)),capacity_bits_per_min_median=float(np.median([r["capacity_bits"]/(infos[s]["duration_s"]/60) for s,r in ok])) if ok else None,framed_bits_per_min_median=float(np.median([r["framed_bits"]/(infos[s]["duration_s"]/60) for s,r in ok])) if ok else None,duration_s_median=float(np.median([infos[s]["duration_s"] for s,_ in recs])) if recs else None,null_db_median=med("null_db"),survive={t:int(sum(bool(r.get("survive",{}).get(t)) for _,r in ok)) for t in ("quant16","gain_m6","mono")})
    return rows
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--jobs",type=int,default=6); args=ap.parse_args()
    import sign_fixes as sf; t0=time.time(); infos={}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        futs={ex.submit(job,t):t for t in sf.TRACKS}
        for fut in as_completed(futs):
            slug,info,cached=fut.result(); infos[slug]=info; print(slug,"cached" if cached else "done",round(time.time()-t0),flush=True)
    slugs=[t[1] for t in sf.TRACKS]; feats=load_feats(slugs); jobs=[]
    for win in WINDOWS:
        for scheme in SCHEMES:
            name=f"{scheme}-win{win:g}"; tr=[s for s in slugs if name in feats[s] and "seg30" in feats[s][name]]
            if len(tr)<3: continue
            for scale,clfs in (("seg30",("logreg","rf","extratrees","hgb")),("whole",("logreg",))):
                for clf in clfs: jobs.append((feats,name,scale,clf,tr,win))
    auc={};agg={}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        for name,scale,clf,res,a in ex.map(clf_job,jobs):
            auc.setdefault(name,{}).setdefault(scale,{})[clf]=res
            if a: agg.setdefault(name,{})[clf]=a
            print(name,scale,clf,round(res["auc_pooled"],3),round(time.time()-t0),flush=True)
    out={"generated":"2026-12-17","windows":WINDOWS,"tracks":infos,"summary":summarize(infos),"auc":auc,"aggregation":agg,"runtime_s":round(time.time()-t0,1)}
    json.dump(out,open(os.path.join(HERE,"window-retest-results.json"),"w"),indent=1); print("wrote window-retest-results.json",out["runtime_s"])
if __name__=="__main__": main()
