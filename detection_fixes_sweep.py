import os, sys, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dynstego_differential as dd
from steganalysis_classifier import segment_features, loto, TRACKS, load, LIS
KEY=b"rebellion-key"; MSG=b"DS plans!"  # 9B payload, 144 framed bits; d4 min cap 134 -> use 7B
MSG=b"DS plan"  # 128 framed bits, fits d4 all tracks
VARIANTS={
 "baseline-tuned-d2": dict(mode="strong",chaff="tuned"),
 "none-d2": dict(mode="strong",chaff="none"),
 "none-d4": dict(mode="strong",chaff="none",density_den=4),
 "none-d2-floor.15": dict(mode="strong",chaff="none",mag_floor=0.15),
 "none-d2-floor.05": dict(mode="strong",chaff="none",mag_floor=0.05),
 "none-d2-untrunc": dict(mode="strong",chaff="none",mag_floor=0.0),
 "tuned-d2-floor.05": dict(mode="strong",chaff="tuned",mag_floor=0.05),
 "none-d2-guard-sampled": dict(mode="strong",chaff="none",guard="sampled"),
 "none-d2-guard-none": dict(mode="strong",chaff="none",guard="none"),
 "none-d2-flips": dict(mode="strong",chaff="none",touch="flips"),
 "kitchen-d2": dict(mode="strong",chaff="none",mag_floor=0.05,guard="sampled",touch="flips",payload_only=True),
 "kitchen-d4": dict(mode="strong",chaff="none",density_den=4,mag_floor=0.05,guard="sampled",touch="flips",payload_only=True),
 "tuned-d2-floor.05-guard-sampled": dict(mode="strong",chaff="tuned",mag_floor=0.05,guard="sampled"),
 "kitchen-d2-untrunc": dict(mode="strong",chaff="none",mag_floor=0.0,guard="sampled",touch="flips",payload_only=True),
 "kitchen-guard-none": dict(mode="strong",chaff="none",mag_floor=0.0,guard="none",touch="flips",payload_only=True),
 "preserve-flips": dict(mode="strong",chaff="none",mag_floor=0.0,guard="sampled",touch="flips",payload_only=True,mag_mode="preserve"),
 "preserve-flips-guard-none": dict(mode="strong",chaff="none",mag_floor=0.0,guard="none",touch="flips",payload_only=True,mag_mode="preserve"),
}
audio={}; clean={}
for t in TRACKS:
 sr,x=load(os.path.join(LIS,f"{t}-clean.wav")); audio[t]=(sr,x); clean[t]=segment_features(x,sr)
def stats(x,y,sr):
 vals,_,_=dd.window_peaks(y,sr); ratio=dd.pair_ratios(vals); ar=np.abs(ratio)
 return dict(null=float(20*np.log10(np.sqrt(np.mean((y-x)**2))+1e-12)),
   center=float(np.mean(ar<0.1)), spike3=float(np.mean(np.abs(ar-3.0)<0.02)),
   guardzone=float(np.mean((ar>2.0)&(ar<2.9))))
clean_stats={t:stats(audio[t][1],audio[t][1],audio[t][0]) for t in TRACKS}
print("clean center",{t:round(v['center'],3) for t,v in clean_stats.items()},flush=True)
results={}
import sys as _s
_items=[(k,VARIANTS[k]) for k in _s.argv[1:]] if len(_s.argv)>1 else list(VARIANTS.items())
for name,kw in _items:
 emb={}; per={}
 for t in TRACKS:
  sr,x=audio[t]; den=kw.get("density_den",2)
  try:
   y=dd.encode(x,sr,MSG,KEY,**kw)
   ok=dd.decode(y,sr,KEY,density_den=den)==MSG
  except Exception as e:
   per[t]=dict(ok=False,err=str(e)); emb[t]=clean[t]; continue
  emb[t]=segment_features(y,sr)
  per[t]=dict(ok=bool(ok),cap=dd.capacity(x,sr,density_den=den),**stats(x,y,sr))
 pooled,pertrack=loto(clean,emb)
 results[name]=dict(auc=pooled,per_track_auc=pertrack,per_track=per,
   mean_null=float(np.mean([v['null'] for v in per.values() if 'null' in v])),
   mean_center=float(np.mean([v['center'] for v in per.values() if 'center' in v])),
   mean_spike3=float(np.mean([v['spike3'] for v in per.values() if 'spike3' in v])))
 print(name,"AUC",round(pooled,3),"null",round(results[name]['mean_null'],1),
   "center",round(results[name]['mean_center'],3),"spike3",round(results[name]['mean_spike3'],4),
   "ok",sum(v.get('ok',False) for v in per.values()),"/8",flush=True)
_p=os.path.join(os.path.dirname(os.path.abspath(__file__)),"detection-fixes-results.json")
_old=json.load(open(_p)) if os.path.exists(_p) else {}
_old.update(results); json.dump(_old,open(_p,"w"),indent=2)
