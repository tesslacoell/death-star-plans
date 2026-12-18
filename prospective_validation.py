#!/usr/bin/env python3
"""Prospective validation on held-out corpus carriers. Predictions locked in
prospective-locked-predictions.json (commit 909fda4) BEFORE this run."""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
sys.path.insert(0,os.path.expanduser("~/dynstego"))
import win15_fill as wf
wf.CACHE=os.path.join(HERE,"cache-prospective")
wf.CLFCACHE=os.path.join(HERE,"cache-prospective-clf")
wf.SCHEMES=["darthvader","fix32","sith"]
wf.SINGLE=wf.SCHEMES; wf.PERCHAN=[]
wf.LEVELS={s:[36,72,144,216] for s in wf.SCHEMES}
TRACKS=[("corpus",s) for s in ["digitalghost-master","golden-master","innocente-master","more-master","nightclub-premaster","sabrina-premaster"]]
# monkeypatch set path in job via sign_fixes
import sign_fixes as sf
sf.SETS["corpus"]=(os.path.expanduser("~/dynstego/corpus"),[t[1] for t in TRACKS])

def main():
    t0=time.time(); infos={}
    with ProcessPoolExecutor(max_workers=6) as ex:
        futs={ex.submit(wf.job,t):t for t in TRACKS}
        for fut in as_completed(futs):
            slug,info,cached=fut.result(); infos[slug]=info
            print(slug,"cached" if cached else "done",round(time.time()-t0),flush=True)
    slugs=[t[1] for t in TRACKS]
    feats=wf.load_feats(slugs)
    names=[f"{s}-payload{n}" for s in wf.SCHEMES for n in wf.LEVELS[s]]
    present={name:[s for s in slugs if infos[s]["variants"][name].get("embed_ok")] for name in names}
    print("present",present,flush=True)
    jobs=[(feats,name,scale,clf,present[name]) for name in names if len(present[name])>=3
          for scale in ("seg30","whole") for clf in wf.CLFS]
    auc,agg={},{}
    with ProcessPoolExecutor(max_workers=12) as ex:
        for name,scale,clf,res,a in ex.map(wf.clf_job,jobs):
            auc.setdefault(name,{}).setdefault(scale,{})[clf]=res
            if a: agg.setdefault(name,{})[clf]=a
            print(name,scale,clf,round(res["auc_pooled"],3),round(time.time()-t0),flush=True)
    ujobs=[(feats,name,win,off,clf,present[name]) for name in names if len(present[name])>=3
           for win,off in wf.GUESSES for clf in ("logreg","rf")]
    unk={}
    with ProcessPoolExecutor(max_workers=12) as ex:
        for name,geom,clf,res in ex.map(wf.unk_job,ujobs):
            unk.setdefault(name,{}).setdefault(geom,{})[clf]=res
    print("unk done",round(time.time()-t0),flush=True)
    tjobs=[]
    for scheme in wf.SCHEMES:
        for n in wf.LEVELS[scheme]:
            target=f"{scheme}-payload{n}"
            srcs=[]
            if n!=36: srcs.append((f"{scheme}-payload36","payload-transfer"))
            other="fix32" if scheme=="darthvader" else "darthvader"
            srcs.append((f"{other}-payload{n}","config-transfer"))
            for source,kind in srcs:
                tr=[s for s in present[target] if s in present[source]]
                if len(tr)>=3:
                    for clf in ("logreg","rf"): tjobs.append((feats,target,source,kind,clf,tr))
    transfer={}
    with ProcessPoolExecutor(max_workers=12) as ex:
        for target,kind,source,clf,res in ex.map(wf.transfer_job,tjobs):
            transfer.setdefault(target,{}).setdefault(kind,{})[clf]={**res,"source":source}
    print("transfer done",round(time.time()-t0),flush=True)
    out={"generated":"2026-12-18","win_ms":15.0,"schemes":wf.SCHEMES,"levels":wf.LEVELS,
         "tracks":infos,"summary":wf.summarize(infos),"auc":auc,"aggregation":agg,
         "unknown_geometry":unk,"transfer":transfer,"runtime_s":round(time.time()-t0,1)}
    json.dump(out,open(os.path.join(HERE,"prospective-results.json"),"w"),indent=1)
    print("wrote prospective-results.json",out["runtime_s"],flush=True)
if __name__=="__main__":
    main()
