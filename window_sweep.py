import subprocess, json, sys, numpy as np
import dynstego as d, dynstego_differential as dd
from scipy.io import wavfile
from steganalysis_classifier import train_logreg, auc
TRACKS=[('whitelines-premaster','whitelines-carrier.wav'),('golden-master','corpus/golden-master.wav'),('sabrina-premaster','corpus/sabrina-premaster.wav'),('innocente-master','corpus/innocente-master.wav')]
MSG=b"Death S"; KEY=b'rebellion-key'
def feats(x,sr,w,seg_s=30):
    vals,n,total=dd.window_peaks(x,sr,w); pairs=total//2
    ratio=dd.pair_ratios(vals)[:pairs]; peak_db=20*np.log10(np.maximum(vals,1e-12))
    seg_pairs=max(10,int(seg_s*1000/(2*w))); out=[]
    edges=[0,.1,.2,.3,.5,.7,.85,.95,1.05,1.2,1.4,1.6,1.8,2.0,2.5,2.9,3.1,4,6,1e9]
    for s in range(0,pairs-seg_pairs+1,seg_pairs):
        r=ratio[s:s+seg_pairs]; ar=np.abs(r); signs=np.where(r>=0,1.,-1.)
        pd=peak_db[2*s:2*(s+seg_pairs)]
        hist,_=np.histogram(ar,bins=edges); hist=hist/len(ar)
        def ac(v,lag):
            return float(np.corrcoef(v[:-lag],v[lag:])[0,1]) if np.std(v[:-lag]) and np.std(v[lag:]) else 0.
        out.append(list(hist)+[float(np.mean(signs)),ac(signs,1),ac(signs,2),ac(signs,4),
          float(np.mean(ar)),float(np.std(ar)),float(np.median(ar)),
          float(np.mean(np.abs(ar-1.0)<0.02)),float(np.mean(np.abs(ar-1.5)<0.02)),
          float(np.mean(np.abs(ar-3.0)<0.02)),float(np.mean((ar>2.0)&(ar<2.9))),
          float(np.mean(ar<=2.0)),float(np.mean(pd)),float(np.std(pd)),
          float(np.percentile(pd,90)-np.percentile(pd,10)),ac(pd,1),ac(pd,2),float(np.std(np.diff(pd)))])
    return np.array(out)
def loto(clean,emb):
    scores=[]; labels=[]
    for held in clean:
        Xtr=[];ytr=[]
        for t in clean:
            if t==held: continue
            Xtr.append(clean[t]); ytr += [0]*len(clean[t])
            Xtr.append(emb[t]); ytr += [1]*len(emb[t])
        X=np.vstack(Xtr); y=np.array(ytr,float)
        w,b,mu,sd=train_logreg(X,y)
        for mat,lab in ((clean[held],0),(emb[held],1)):
            scores += list(1/(1+np.exp(-(((mat-mu)/sd)@w+b)))); labels += [lab]*len(mat)
    return auc(np.array(scores),np.array(labels))
def null(y,x): return round(float(20*np.log10(np.sqrt(np.mean((y-x)**2))+1e-12)),1)
results={}
wins=[int(v) for v in sys.argv[1:]] or [25,50,100,200,250,500]
for w in wins:
  clean_feats={}; emb_feats={'diff-strong':{},'diff-stealth':{}}
  for name,path in TRACKS:
    sr,data=wavfile.read(path); x,_,_=d.to_float(data)
    if x.ndim==1: x=x[:,None]
    n,total=d.windows(x,sr,w)
    vals=np.array([d.stat_of(x[i*n:(i+1)*n],'peak') for i in range(total)])
    th=float(20*np.log10(np.median(vals[vals>0])))
    cand=sum(1 for v in vals if v>0 and abs(20*np.log10(v/10**(th/20)))<=3)
    row={'thrCap':int(cand//4),'diffCap':int(dd.capacity(x,sr,w,2))}
    clean_feats[name]=feats(x,sr,w)
    for mode,cap in (('weak',3.5),('strong',6.0)):
        try:
            y=d.encode(x,sr,MSG,KEY,win_ms=w,statistic='peak',channels='max',thresh_db=th,candidate_band_db=3.0,density_den=4,margin_db=0.5,max_nudge_db=cap,mode=mode)
            p=d.decode(y,sr,KEY,win_ms=w,statistic='peak',channels='max',thresh_db=th,candidate_band_db=3.0,density_den=4)
            row[f'thr-{mode}']=[bool(p==MSG),null(y,x)]
        except Exception as e: row[f'thr-{mode}']=[False,str(e)[:60]]
    # diff weak 1.5
    dd.WEAK_RATIO_DB,dd.CAND_DB,dd.GUARD_DB=1.5,2.5,3.5
    try:
        y=dd.encode(x,sr,MSG,KEY,win_ms=w,mode='weak')
        row['diff-weak']=[bool(dd.decode(y,sr,KEY,win_ms=w)==MSG),null(y,x)]
        wavfile.write('/tmp/ws.wav',sr,y.astype(np.float32))
        subprocess.run(['ffmpeg','-y','-v','error','-i','/tmp/ws.wav','-b:a','320k','/tmp/ws.mp3'],check=True)
        subprocess.run(['ffmpeg','-y','-v','error','-i','/tmp/ws.mp3','/tmp/ws2.wav'],check=True)
        sr2,d2=wavfile.read('/tmp/ws2.wav'); z,_,_=d.to_float(d2)
        row['mp3']=bool(dd.decode(z,sr2,KEY,win_ms=w)==MSG)
    except Exception as e: row['diff-weak']=[False,str(e)[:60]]; row['mp3']=False
    dd.WEAK_RATIO_DB,dd.CAND_DB,dd.GUARD_DB=1.0,2.0,3.0
    for label,kw in [('diff-strong',dict(mode='strong',chaff='tuned')),
                     ('diff-stealth',dict(mode='strong',chaff='none',mag_floor=0.0,guard='none',touch='flips',payload_only=True,mag_mode='preserve'))]:
        try:
            y=dd.encode(x,sr,MSG,KEY,win_ms=w,**kw)
            row[label]=[bool(dd.decode(y,sr,KEY,win_ms=w)==MSG),null(y,x)]
            emb_feats[label][name]=feats(y,sr,w)
            if label=='diff-strong':
                t=np.arange(len(y))/sr
                z=y*(10**((2*np.sin(2*np.pi*t/60))/20))[:,None]
                row['ride']=bool(dd.decode(z,sr,KEY,win_ms=w)==MSG)
        except Exception as e:
            row[label]=[False,str(e)[:60]]; emb_feats[label][name]=clean_feats[name]
            if label=='diff-strong': row['ride']=False
    results[f'{name}@{w}']=row
    print(name,w,row,flush=True)
  for label in emb_feats:
    a=loto(clean_feats,emb_feats[label])
    results[f'AUC-{label}@{w}']=round(float(a),3)
    print('AUC',label,w,round(float(a),3),flush=True)
json.dump(results,open(f'window-sweep-results-{wins[0]}-{wins[-1]}.json','w'),indent=1)
