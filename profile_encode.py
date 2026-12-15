#!/usr/bin/env python3
"""Encode-cost microbenchmark, run on bailetaraan.
Times split / measure / render components for fftband and rancor
best configs, single worker, Sabrina premaster."""
import os, time, json
import numpy as np
os.chdir(os.path.expanduser("~/dynstego"))
import fftband_probe as F
import rancor as R
import rancor_band_sweep as RB

def bench(fn, reps=3):
    ts=[]
    for _ in range(reps):
        t=time.time(); fn(); ts.append(time.time()-t)
    return round(min(ts),3)

out={}
tr=F.Track("corpus/sabrina-premaster.wav")
for bands,order in [(6,4),(12,12),(16,12),(20,12)]:
    F.ORDER=order; F._SOS.clear()
    comps=[[c.astype(np.float32) for c in F.split_iter(tr.x[:,ch],tr.sr,bands,250.0,True)] for ch in range(2)]
    gains=[np.zeros(tr.total) for _ in range(bands+1)]
    out[f"fftband-{bands}-o{order}"]=dict(
        split_stereo_s=bench(lambda:[list(F.split_iter(tr.x[:,ch],tr.sr,bands,250.0,True)) for ch in range(2)]),
        measure_s=bench(lambda:F.measure(tr,tr.x,bands,250.0,True)),
        render_s=bench(lambda:F.render(tr,comps,gains)))
    print(out,flush=True)

os.environ["RANCOR_FLOOR_HZ"]="250"; os.environ["RANCOR_UNTOUCHED_LOW"]="1"
RB.FLOOR_HZ=250.0; RB.UNTOUCHED_LOW=True
rtr=RB.Track("corpus/sabrina-premaster.wav")
for bands,order in [(8,4),(16,12)]:
    os.environ["RANCOR_ORDER"]=str(order); RB._SOS.clear()
    mid_e=[rtr.window_energy(m) for m in RB.split_iter(rtr.mid,rtr.sr,bands)]
    side_bands=[c.astype(np.float32) for c in RB.split_iter(rtr.side,rtr.sr,bands)]
    gains=[np.zeros(rtr.total) for _ in range(bands+1)]
    def render_r():
        acc=np.zeros_like(rtr.side)
        for b in range(bands+1):
            env=np.ones(len(rtr.side)); env[:rtr.total*rtr.n]=RB.envelope(gains[b],rtr)
            acc+=side_bands[b]*env
        return acc
    out[f"rancor-{bands}-o{order}"]=dict(
        split_side_s=bench(lambda:list(RB.split_iter(rtr.side,rtr.sr,bands))),
        measure_s=bench(lambda:RB.measure_bands(rtr,rtr.side,bands,mid_e)),
        render_s=bench(render_r))
    print(out,flush=True)
print(json.dumps(out,indent=1))
with open("fftband/profile-encode.json","w") as f: json.dump(out,f,indent=1)
