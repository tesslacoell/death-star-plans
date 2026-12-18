#!/usr/bin/env python3
"""Per-carrier hierarchical fits + SD calibration for win15 fill / payload-fill.
Run on bailetaraan in ~/dynstego-adversaries. Skips flagged sith-multiband 15ms file entirely.
Outputs percarrier-results.json, graphs/percarrier-*.png/.svg
"""
import json, math, os, itertools
import numpy as np
from scipy import stats
from scipy.io import wavfile
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE=os.path.expanduser("~/dynstego-adversaries")
os.chdir(BASE)
EPS=0.005

def fold(a): return max(a,1-a)

def load_rows():
    rows=[]
    d=json.load(open("win15-fill-results.json"))
    for variant,aucs in d["auc"].items():
        scheme,payload=variant.rsplit("-payload",1); payload=int(payload)
        for segname in ["seg30","whole"]:
            per={}
            for clf,x in aucs[segname].items():
                for track,a in x["per_track"].items():
                    per.setdefault(track,[]).append(fold(a))
            for track,vals in per.items():
                tr=d["tracks"][track]; v=tr["variants"].get(variant,{})
                if not v.get("embed_ok"): continue
                dur=tr["duration_s"]
                rows.append(dict(source="win15-fill",scheme=scheme,window_ms=15.0,payload_bytes=payload,
                    track=track,metric=segname,auc=max(vals),auc_mean_clf=float(np.mean(vals)),
                    fill=v.get("fill"),framed_bits=v.get("framed_bits"),
                    framed_per_min=v.get("framed_bits",0)*60/dur,null_db=v.get("null_db"),
                    capacity_bits=v.get("capacity_bits"),duration_s=dur))
    p=json.load(open("payload-fill-results.json"))
    for variant,aucs in p["auc"].items():
        # win15-payload144 etc, sith scheme implied
        w=variant.split("-payload")[0].replace("win",""); payload=int(variant.split("-payload")[1])
        for segname in ["seg30","whole"]:
            if segname not in aucs: continue
            per={}
            for clf,x in aucs[segname].items():
                for track,a in x.get("per_track",{}).items():
                    per.setdefault(track,[]).append(fold(a))
            for track,vals in per.items():
                tr=p["tracks"][track]; v=tr["variants"].get(variant,{})
                if not v.get("embed_ok"): continue
                dur=tr["duration_s"]
                rows.append(dict(source="payload-fill",scheme="sith",window_ms=float(w),payload_bytes=payload,
                    track=track,metric=segname,auc=max(vals),auc_mean_clf=float(np.mean(vals)),
                    fill=(v.get("framed_bits",0)/v["capacity_bits"] if v.get("capacity_bits") else None),
                    framed_bits=v.get("framed_bits"),framed_per_min=v.get("framed_bits",0)*60/dur,
                    null_db=v.get("null_db"),capacity_bits=v.get("capacity_bits"),duration_s=dur))
    return rows

def carrier_features(tracks):
    feats={}
    for slug in tracks:
        path=os.path.join(BASE,"carriers-all",slug+".wav")
        if not os.path.exists(path):
            # search corpora
            for dname in ["corpus","confirm-corpus","repro-corpus","mono-native-corpus"]:
                q=os.path.expanduser(f"~/dynstego/{dname}/{slug}.wav")
                if os.path.exists(q): path=q;break
        sr,raw=wavfile.read(path)
        if np.issubdtype(raw.dtype,np.integer):
            x=raw.astype(np.float64)/float(np.iinfo(raw.dtype).max)
            # 24-bit in int32 container: values occupy high bits or low bits depending on writer
            if np.max(np.abs(x))<0.01: x=x*256.0
        else:
            x=raw.astype(np.float64)
        if x.ndim==1: x=x[:,None]
        mono=x.mean(axis=1); peak=np.max(np.abs(x)); rms=np.sqrt(np.mean(x**2))
        crest=peak/(rms+1e-12)
        # 15ms window peaks (mono and per channel max)
        win=int(sr*0.015); n=len(mono)//win
        seg=np.abs(mono[:n*win]).reshape(n,win); wp=seg.max(axis=1)
        wr=np.sqrt((seg**2).mean(axis=1))
        ratio=np.log((wp[1:]+1e-9)/(wp[:-1]+1e-9))
        # entropy of ratio histogram
        hist,_=np.histogram(ratio,bins=50,range=(-2,2),density=True); hist=hist[hist>0]
        pp=hist*(4/50); ent=-np.sum(pp*np.log(pp+1e-20))
        # spectral (Welch-ish FFT of chunks)
        N=8192; specs=[]
        for i in range(0,min(len(mono)-N, sr*60), N*4):
            s=np.abs(np.fft.rfft(mono[i:i+N]*np.hanning(N)))**2; specs.append(s)
        S=np.mean(specs,axis=0); freqs=np.fft.rfftfreq(N,1/sr); S=S[1:]; freqs=freqs[1:]
        p=S/S.sum(); centroid=np.sum(freqs*p); bw=np.sqrt(np.sum(((freqs-centroid)**2)*p))
        roll=freqs[np.searchsorted(np.cumsum(p),0.85)]
        flat=np.exp(np.mean(np.log(S+1e-20)))/np.mean(S)
        spec_ent=-np.sum(p*np.log(p+1e-20))/np.log(len(p))
        if x.shape[1]>=2:
            L,R=x[:,0],x[:,1]; mid=(L+R)/2; side=(L-R)/2
            width=np.sqrt(np.mean(side**2))/(np.sqrt(np.mean(mid**2))+1e-12)
            corr=np.corrcoef(L,R)[0,1]
            # window side/mid ratio stats
            ms=np.abs(mid[:n*win]).reshape(n,win).max(axis=1); ss=np.abs(side[:n*win]).reshape(n,win).max(axis=1)
            smr=np.log((ss+1e-9)/(ms+1e-9))
            smr_sd=float(np.std(smr)); smr_iqr=float(np.percentile(smr,75)-np.percentile(smr,25))
        else:
            width=0;corr=1;smr_sd=0;smr_iqr=0
        feats[slug]=dict(duration_s=len(mono)/sr,crest_factor=float(crest),crest_db=float(20*np.log10(crest)),
            rms_db=float(20*np.log10(rms+1e-12)),peak_db=float(20*np.log10(peak+1e-12)),
            winpeak_ratio_sd=float(np.std(ratio)),winpeak_ratio_iqr=float(np.percentile(ratio,75)-np.percentile(ratio,25)),
            winpeak_ratio_entropy=float(ent),winpeak_near_unity_frac=float(np.mean(np.abs(ratio)<0.05)),
            winpeak_sign_balance=float(np.mean(ratio>0)),winrms_cv=float(np.std(wr)/(np.mean(wr)+1e-12)),
            spectral_centroid_hz=float(centroid),spectral_bandwidth_hz=float(bw),spectral_rolloff85_hz=float(roll),
            spectral_flatness=float(flat),spectral_entropy=float(spec_ent),
            stereo_width=float(width),stereo_corr=float(corr),side_mid_logratio_sd=smr_sd,side_mid_logratio_iqr=smr_iqr)
    return feats

def ols(X,y,lam=0.0):
    X=np.asarray(X,float);y=np.asarray(y,float)
    A=X.T@X+lam*np.eye(X.shape[1]); 
    if lam: A[0,0]-=lam
    beta=np.linalg.solve(A,X.T@y); pred=X@beta; resid=y-pred
    return beta,pred,resid

def r2(y,p):
    ss=np.sum((y-np.mean(y))**2); return float(1-np.sum((y-p)**2)/ss) if ss>0 else None

def fit_group(rows,xkey):
    """log(excess+eps)=alpha_i+beta_i*log(x) per carrier + pooled + partial pooling."""
    tracks=sorted(set(r["track"] for r in rows))
    X0=float(np.median([r[xkey] for r in rows])); X=np.array([math.log(r[xkey]/X0) for r in rows]); y=np.array([math.log(max(r["auc"]-0.5,0)+EPS) for r in rows])
    auc=np.array([r["auc"] for r in rows])
    # pooled
    beta,pred,resid=ols(np.c_[np.ones(len(X)),X],y)
    pooled=dict(x0=X0,alpha=float(beta[0]),beta=float(beta[1]),resid_sd_log=float(np.std(resid,ddof=2)),
                rmse_auc=float(np.sqrt(np.mean((auc-(0.5+np.exp(pred)-EPS))**2))),r2_log=r2(y,pred))
    per={}
    for t in tracks:
        idx=[i for i,r in enumerate(rows) if r["track"]==t]
        if len(idx)>=3 and len(set(X[idx]))>=3:
            b,p,e=ols(np.c_[np.ones(len(idx)),X[idx]],y[idx])
            per[t]=dict(alpha=float(b[0]),beta=float(b[1]),n=len(idx),
                        resid_sd_log=float(np.std(e,ddof=2)) if len(idx)>2 else None,
                        rmse_auc=float(np.sqrt(np.mean((auc[idx]-(0.5+np.exp(p)-EPS))**2))),r2_log=r2(y[idx],p))
    alphas=np.array([v["alpha"] for v in per.values()]) if per else np.array([beta[0]]); betas=np.array([v["beta"] for v in per.values()]) if per else np.array([beta[1]])
    # partial pooling: shrink per-carrier (alpha,beta) toward pooled by empirical variance ratio
    # estimate within var approx sigma2 / Sxx etc; simple James-Stein-ish shrinkage factor per param
    sigma2=pooled["resid_sd_log"]**2
    tau_a=max((np.var(alphas,ddof=1) if len(alphas)>1 else 0)-sigma2/6,1e-6); tau_b=max((np.var(betas,ddof=1) if len(betas)>1 else 0)-sigma2/2,1e-6)
    shrunk={}
    for t,v in per.items():
        ka=tau_a/(tau_a+sigma2/v["n"]); kb=tau_b/(tau_b+sigma2/2)
        shrunk[t]=dict(alpha=float(beta[0]+ka*(v["alpha"]-beta[0])),beta=float(beta[1]+kb*(v["beta"]-beta[1])),
                       shrink_alpha=float(ka),shrink_beta=float(kb))
    # LOCO: population prediction for new carrier; feature model handled outside; also 1-point calibration
    loco=[]; loco_cal=[]
    for t in tracks:
        tr=[r for r in rows if r["track"]!=t]; te=[r for r in rows if r["track"]==t]
        Xtr=np.array([math.log(r[xkey]/X0) for r in tr]); ytr=np.array([math.log(max(r["auc"]-0.5,0)+EPS) for r in tr])
        b,_,_=ols(np.c_[np.ones(len(Xtr)),Xtr],ytr)
        for r in te:
            p=0.5+math.exp(b[0]+b[1]*math.log(r[xkey]/X0))-EPS
            loco.append(dict(track=t,payload=r["payload_bytes"],x=r[xkey],auc=r["auc"],pred=float(p),resid=float(r["auc"]-p)))
        # calibrate alpha from lowest-payload point of held carrier, predict rest
        te_s=sorted(te,key=lambda r:r["payload_bytes"])
        if len(te_s)>=2:
            r0=te_s[0]; a_cal=math.log(max(r0["auc"]-0.5,0)+EPS)-b[1]*math.log(r0[xkey]/X0)
            # shrink calibrated alpha toward population by tau/(tau+sigma2)
            k=tau_a/(tau_a+sigma2); a_use=b[0]+k*(a_cal-b[0])
            for r in te_s[1:]:
                p=0.5+math.exp(a_use+b[1]*math.log(r[xkey]/X0))-EPS
                loco_cal.append(dict(track=t,payload=r["payload_bytes"],x=r[xkey],auc=r["auc"],pred=float(p),resid=float(r["auc"]-p)))
    lolo=[]
    for t in tracks:
        te=sorted([r for r in rows if r["track"]==t],key=lambda r:r["payload_bytes"])
        for i,r in enumerate(te):
            tr=[q for j,q in enumerate(te) if j!=i]
            if len(tr)>=3:
                b,_,_=ols(np.c_[np.ones(len(tr)),[math.log(q[xkey]/X0) for q in tr]],[math.log(max(q["auc"]-0.5,0)+EPS) for q in tr])
                p=0.5+math.exp(b[0]+b[1]*math.log(r[xkey]/X0))-EPS
                lolo.append(dict(track=t,payload=r["payload_bytes"],x=r[xkey],auc=r["auc"],pred=float(p),resid=float(r["auc"]-p)))
    def summ(L):
        if not L: return None
        e=np.array([z["resid"] for z in L])
        return dict(n=len(L),rmse=float(np.sqrt(np.mean(e**2))),mae=float(np.mean(np.abs(e))),
                    resid_sd=float(np.std(e,ddof=1)),bias=float(np.mean(e)),
                    pi90_halfwidth=float(np.percentile(np.abs(e),90)),pi80_halfwidth=float(np.percentile(np.abs(e),80)))
    return dict(xkey=xkey,n=len(rows),tracks=tracks,pooled=pooled,per_carrier=per,shrunk=shrunk,
        alpha_mean=float(np.mean(alphas)),alpha_sd=float(np.std(alphas,ddof=1)) if len(alphas)>1 else 0.0,
        beta_mean=float(np.mean(betas)),beta_sd=float(np.std(betas,ddof=1)) if len(betas)>1 else 0.0,
        alpha_range=[float(np.min(alphas)),float(np.max(alphas))],beta_range=[float(np.min(betas)),float(np.max(betas))],
        tau_alpha=float(math.sqrt(tau_a)),tau_beta=float(math.sqrt(tau_b)),
        loco=summ(loco),loco_rows=loco,loco_1pt_calibration=summ(loco_cal),known_carrier_lolo=summ(lolo))

def main():
    rows=load_rows()
    tracks=sorted(set(r["track"] for r in rows))
    feats=carrier_features(tracks)
    out=dict(eps=EPS,n_rows=len(rows),tracks=tracks,carrier_features=feats,groups={},sd_map={},calibration={})
    # groups: win15 schemes seg+whole; sith payload-fill by window seg
    groups={}
    for scheme in ["darthvader","fix32","lukeskywalker1","darthvader_perchan","fix32_perchan","sith_perchan"]:
        for metric in ["seg30"]:
            groups[f"win15-{scheme}-{metric}"]=[r for r in rows if r["source"]=="win15-fill" and r["scheme"]==scheme and r["metric"]==metric]
    for w in [7.5,10,15,25,35]:
        groups[f"sith-win{w}-seg30"]=[r for r in rows if r["source"]=="payload-fill" and r["window_ms"]==w and r["metric"]=="seg30"]
    for name,gr in groups.items():
        if len(gr)<10: continue
        out["groups"][name]={}
        for xkey in ["framed_per_min","fill","payload_bytes"]:
            out["groups"][name][xkey]=fit_group(gr,xkey)
        # null normalization: log excess vs null_db (linear, not log x)
        # reuse via transformed rows copy
        gr2=[dict(r,null_lin=10**(r["null_db"]/20)) for r in gr]
        out["groups"][name]["null_amplitude"]=fit_group(gr2,"null_lin")
    # residual SD map from best xkey=framed_per_min LOCO rows, by scheme/window/payload/carrier
    all_loco=[]
    for name,g in out["groups"].items():
        for z in g["framed_per_min"]["loco_rows"]:
            all_loco.append(dict(group=name,**z))
    def sd_by(keyfn):
        buckets={}
        for z in all_loco: buckets.setdefault(keyfn(z),[]).append(z["resid"])
        return {str(k):dict(n=len(v),resid_sd=float(np.std(v,ddof=1)) if len(v)>1 else None,
                rmse=float(np.sqrt(np.mean(np.array(v)**2))),bias=float(np.mean(v)),
                pi90=float(np.percentile(np.abs(v),90))) for k,v in sorted(buckets.items(),key=lambda kv:str(kv[0]))}
    out["sd_map"]["by_group"]=sd_by(lambda z:z["group"])
    out["sd_map"]["by_payload"]=sd_by(lambda z:z["payload"])
    out["sd_map"]["by_carrier"]=sd_by(lambda z:z["track"])
    out["sd_map"]["overall"]=sd_by(lambda z:"all")
    # calibration: hypothesized SD = pooled resid SD in AUC approx? Use LOCO resid SD per group as sigma, check coverage of +-1/2 sigma on held rows (in-sample sigma optimistic) and global sigma
    for label,sigma_fn in [("global_sigma",lambda z: out["sd_map"]["overall"]["all"]["resid_sd"]),
                           ("group_sigma",lambda z: out["sd_map"]["by_group"][z["group"]]["resid_sd"] or 0.05)]:
        cov={}
        for k in [1,2]:
            hits=[abs(z["resid"])<=k*sigma_fn(z) for z in all_loco]
            cov[f"within_{k}sd"]=float(np.mean(hits)); cov[f"expected_{k}sd"]=float(stats.norm.cdf(k)-stats.norm.cdf(-k))
        # z-score calibration
        zs=np.array([z["resid"]/sigma_fn(z) for z in all_loco])
        cov["z_mean"]=float(np.mean(zs));cov["z_sd"]=float(np.std(zs,ddof=1))
        cov["z_quantiles"]={str(q):float(np.percentile(zs,q)) for q in [5,25,50,75,95]}
        out["calibration"][label]=cov
    # hypothesized SD model: sigma^2 = s0^2 + (k*sqrt(framed_per_min))^2 ; fit on LOCO residuals (bias-corrected)
    bias=float(np.mean([z["resid"] for z in all_loco]))
    # attach framed rate approx from payload via group x0? use x field (framed_per_min)
    xs=np.array([z["x"] for z in all_loco]); es=np.array([z["resid"]-bias for z in all_loco])
    # grid fit s0,k minimizing gaussian NLL
    best=None
    for s0 in np.linspace(0.01,0.08,71):
        for k in np.linspace(0,0.01,101):
            sig=np.sqrt(s0**2+(k*np.sqrt(xs))**2)
            nll=np.sum(np.log(sig)+0.5*(es/sig)**2)
            if best is None or nll<best[0]: best=(nll,s0,k)
    _,s0,k=best
    sig_hat=np.sqrt(s0**2+(k*np.sqrt(xs))**2); zs=es/sig_hat
    out["sd_model"]=dict(form="sigma = sqrt(s0^2 + (k*sqrt(framed_bits_per_min))^2)",s0=float(s0),k=float(k),bias_correction=bias,
        bias_corrected_rmse=float(np.sqrt(np.mean(es**2))),pi90_halfwidth=float(np.percentile(np.abs(es),90)),
        within_1sd=float(np.mean(np.abs(zs)<=1)),within_2sd=float(np.mean(np.abs(zs)<=2)),
        z_sd=float(np.std(zs,ddof=1)),z_quantiles={str(q):float(np.percentile(zs,q)) for q in [5,25,50,75,95]},
        sigma_at_framed={str(v):float(np.sqrt(s0**2+(k*np.sqrt(v))**2)) for v in [54,163,308,453,583,1167]})
    # theoretical per-track AUC noise floor: m=floor(duration/30) segments each class
    out["noise_floor"]={t:dict(segments=int(feats[t]["duration_s"]//30),
        auc_sd_null=float(np.sqrt((2*int(feats[t]["duration_s"]//30)+1)/(12*int(feats[t]["duration_s"]//30)**2)))) for t in tracks}
    # residual drivers: per-carrier alpha/beta (darth+fix seg framed) vs features; LOCO ridge alpha~features
    feat_names=list(next(iter(feats.values())).keys())
    drivers={}
    for gname in ["win15-darthvader-seg30","win15-fix32-seg30","win15-lukeskywalker1-seg30","sith-win15-seg30"]:
        if gname not in out["groups"]: continue
        g=out["groups"][gname]["framed_per_min"]; per=g["per_carrier"]
        ts=[t for t in per if t in feats]
        cors=[]
        for fn in feat_names:
            xv=np.array([feats[t][fn] for t in ts],float)
            for param in ["alpha","beta"]:
                yv=np.array([per[t][param] for t in ts])
                if np.std(xv)>0:
                    rho,pv=stats.spearmanr(xv,yv); r,_=stats.pearsonr(xv,yv)
                    cors.append(dict(feature=fn,param=param,spearman=float(rho),pearson=float(r),p=float(pv)))
        cors.sort(key=lambda z:-abs(z["spearman"]))
        drivers[gname]=cors[:12]
        # LOCO ridge predicting alpha from all features
        X=np.array([[feats[t][fn] for fn in feat_names] for t in ts],float)
        yv=np.array([per[t]["alpha"] for t in ts])
        best=None
        for lam in [0.1,1,3,10,30,100,300]:
            errs=[]
            for i in range(len(ts)):
                tr=[j for j in range(len(ts)) if j!=i]
                mu,sd=X[tr].mean(0),X[tr].std(0)+1e-9
                Xtr=np.c_[np.ones(len(tr)),(X[tr]-mu)/sd]; Xte=np.r_[1,(X[i]-mu)/sd]
                b,_,_=ols(Xtr,yv[tr],lam=lam); errs.append(yv[i]-Xte@b)
            rmse=float(np.sqrt(np.mean(np.array(errs)**2)))
            if best is None or rmse<best[1]: best=(lam,rmse)
        drivers[gname+"_alpha_feature_loco"]=dict(best_lambda=best[0],loco_rmse_alpha=best[1],
            alpha_sd=float(np.std(yv,ddof=1)),skill_vs_mean=float(1-best[1]**2/np.var(yv,ddof=1)))
    out["residual_drivers"]=drivers
    out["all_loco_rows"]=all_loco
    json.dump(out,open("percarrier-results.json","w"),indent=1)
    # graphs
    os.makedirs("graphs",exist_ok=True)
    fig,axes=plt.subplots(2,3,figsize=(15,9))
    for ax,scheme in zip(axes.flat,["darthvader","fix32","lukeskywalker1","darthvader_perchan","fix32_perchan","sith_perchan"]):
        gr=[r for r in rows if r["source"]=="win15-fill" and r["scheme"]==scheme and r["metric"]=="seg30"]
        for t in sorted(set(r["track"] for r in gr)):
            pts=sorted([r for r in gr if r["track"]==t],key=lambda r:r["framed_per_min"])
            ax.plot([r["framed_per_min"] for r in pts],[r["auc"] for r in pts],"-o",ms=3,lw=0.8,alpha=0.7)
        g=out["groups"][f"win15-{scheme}-seg30"]["framed_per_min"]["pooled"]
        xs=np.linspace(50,1200,100); ax.plot(xs,0.5+np.exp(g["alpha"]+g["beta"]*np.log(xs/g["x0"]))-EPS,"k-",lw=2,label="population")
        ax.set_xscale("log");ax.set_title(scheme);ax.set_xlabel("framed bits/min");ax.set_ylabel("worst folded seg AUC");ax.grid(alpha=0.3);ax.legend()
    fig.suptitle("Per-carrier win15 fill curves (each line = one file) + population equation")
    fig.tight_layout(); fig.savefig("graphs/percarrier-curves.png",dpi=150); fig.savefig("graphs/percarrier-curves.svg"); plt.close(fig)
    # pred vs measured LOCO with SD bands
    fig,axes=plt.subplots(1,2,figsize=(13,6))
    for ax,sel,title in [(axes[0],[z for z in all_loco if z["group"].endswith("seg30")],"segment LOCO"),
                         (axes[1],[z for z in all_loco if z["group"].startswith("sith-win")],"sith payload-fill windows LOCO")]:
        pred=np.array([z["pred"] for z in sel]); meas=np.array([z["auc"] for z in sel]); resid=meas-pred
        sigma=np.std(resid,ddof=1)
        xs=np.linspace(0.48,0.85,10)
        ax.fill_between(xs,xs-2*sigma,xs+2*sigma,alpha=0.15,label=f"±2SD ({2*sigma:.3f})")
        ax.fill_between(xs,xs-sigma,xs+sigma,alpha=0.25,label=f"±1SD ({sigma:.3f})")
        ax.plot(xs,xs,"k-"); ax.scatter(pred,meas,s=14,alpha=0.7)
        ax.set_xlabel("predicted AUC (new-carrier population eq.)");ax.set_ylabel("measured AUC");ax.set_title(title);ax.legend();ax.grid(alpha=0.3)
    fig.suptitle("Predicted vs measured, leave-one-carrier-out, ±1/2 residual SD bands")
    fig.tight_layout(); fig.savefig("graphs/percarrier-pred-vs-meas.png",dpi=150); fig.savefig("graphs/percarrier-pred-vs-meas.svg"); plt.close(fig)
    # residual SD by payload + carrier
    fig,axes=plt.subplots(1,2,figsize=(13,5))
    bp=out["sd_map"]["by_payload"]; ks=sorted(bp,key=lambda k:int(k))
    axes[0].bar([str(k) for k in ks],[bp[k]["resid_sd"] for k in ks]); axes[0].set_xlabel("payload bytes");axes[0].set_ylabel("LOCO residual SD (AUC)");axes[0].set_title("Residual SD by payload");axes[0].tick_params(axis="x",rotation=45)
    bc=out["sd_map"]["by_carrier"]; ks=sorted(bc,key=lambda k:-bc[k]["resid_sd"])
    axes[1].barh(ks,[bc[k]["resid_sd"] for k in ks]); axes[1].set_xlabel("LOCO residual SD (AUC)");axes[1].set_title("Residual SD by carrier")
    fig.tight_layout(); fig.savefig("graphs/percarrier-residual-sd.png",dpi=150); fig.savefig("graphs/percarrier-residual-sd.svg"); plt.close(fig)
    print(json.dumps({k:{x:{"pooled":v[x]["pooled"],"alpha_sd":v[x]["alpha_sd"],"beta_mean":v[x]["beta_mean"],"beta_sd":v[x]["beta_sd"],"loco":v[x]["loco"],"cal":v[x]["loco_1pt_calibration"],"lolo":v[x]["known_carrier_lolo"]} for x in v} for k,v in out["groups"].items()},indent=1))
    print("SD overall",out["sd_map"]["overall"]); print("calibration",json.dumps(out["calibration"],indent=1))
    print("drivers",json.dumps(drivers,indent=1)[:4000])

if __name__=="__main__": main()
