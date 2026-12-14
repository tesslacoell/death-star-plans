#!/usr/bin/env python3
"""Trained steganalysis classifier, 2026-12-14.

Leave-one-track-out logistic regression (numpy, no sklearn in sandbox) on
30 s segment features derived from 100 ms window peaks / adjacent-pair ratios.
Classes: clean vs each embedding variant. Group CV by track prevents the
classifier learning track identity. Adversary knows the algorithm, so
spike-at-known-ratio features are legitimate; generic histogram features are
included alongside so the classifier can find what hand-picked metrics miss.
"""
import sys, os, json
import numpy as np
from scipy.io import wavfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dynstego_differential as dd

BASE = os.path.dirname(os.path.abspath(__file__))
LIS = os.path.join(BASE, "listenability")
TRACKS = ["whitelines-premaster","whitelines-master","nightclub-premaster",
          "sabrina-premaster","golden-master","more-master",
          "innocente-master","digitalghost-master"]
KEY = b"rebellion-key"; MSG = b"Death Star plans!!"

def load(path):
    sr, data = wavfile.read(path)
    x, _, _ = dd.to_float(data)
    return sr, x

def segment_features(x, sr, seg_s=30):
    """Features per non-overlapping segment, pair-aligned."""
    vals, n, total = dd.window_peaks(x, sr, 100)
    pairs = total // 2
    ratio = dd.pair_ratios(vals)[:pairs]
    peak_db = 20*np.log10(np.maximum(vals, 1e-12))
    seg_pairs = seg_s * 5  # 5 pairs per second
    feats = []
    edges = [0,.1,.2,.3,.5,.7,.85,.95,1.05,1.2,1.4,1.6,1.8,2.0,2.5,2.9,3.1,4,6,1e9]
    for s in range(0, pairs - seg_pairs + 1, seg_pairs):
        r = ratio[s:s+seg_pairs]; ar = np.abs(r)
        signs = np.where(r >= 0, 1.0, -1.0)
        pd = peak_db[2*s:2*(s+seg_pairs)]
        hist, _ = np.histogram(ar, bins=edges)
        hist = hist / len(ar)
        def ac(v, lag):
            if np.std(v[:-lag]) == 0 or np.std(v[lag:]) == 0: return 0.0
            return float(np.corrcoef(v[:-lag], v[lag:])[0,1])
        f = list(hist) + [
            float(np.mean(signs)), ac(signs,1), ac(signs,2), ac(signs,4),
            float(np.mean(ar)), float(np.std(ar)), float(np.median(ar)),
            float(np.mean(np.abs(ar-1.0) < 0.02)),   # spike @1.0 (weak ratio)
            float(np.mean(np.abs(ar-1.5) < 0.02)),   # spike @1.5 (CTF ratio)
            float(np.mean(np.abs(ar-3.0) < 0.02)),   # spike @3.0 (guard)
            float(np.mean((ar > 2.0) & (ar < 2.9))), # guard-zone depletion
            float(np.mean(ar <= 2.0)),               # candidate fraction
            float(np.mean(pd)), float(np.std(pd)),
            float(np.percentile(pd,90)-np.percentile(pd,10)),
            ac(pd,1), ac(pd,2),
            float(np.std(np.diff(pd))),
        ]
        feats.append(f)
    return np.array(feats)

def auc(scores, labels):
    pos = scores[labels==1]; neg = scores[labels==0]
    if len(pos)==0 or len(neg)==0: return float('nan')
    wins = sum((p>neg).sum() + 0.5*(p==neg).sum() for p in pos)
    return float(wins/(len(pos)*len(neg)))

def train_logreg(X, y, l2=1.0, iters=2000, lr=0.1):
    mu, sd = X.mean(0), X.std(0)+1e-9
    Z = (X-mu)/sd
    w = np.zeros(Z.shape[1]); b = 0.0
    for _ in range(iters):
        p = 1/(1+np.exp(-(Z@w+b)))
        g = p-y
        w -= lr*(Z.T@g/len(y) + l2*w/len(y)); b -= lr*g.mean()
    return w, b, mu, sd

def loto(clean, emb):
    """clean, emb: dict track -> feature matrix. Returns pooled/per-track AUC."""
    all_s, all_y, per = [], [], {}
    for held in TRACKS:
        Xtr = np.vstack([clean[t] for t in TRACKS if t!=held] +
                        [emb[t] for t in TRACKS if t!=held])
        ytr = np.array([0]*sum(len(clean[t]) for t in TRACKS if t!=held) +
                       [1]*sum(len(emb[t]) for t in TRACKS if t!=held), float)
        w,b,mu,sd = train_logreg(Xtr,ytr)
        Xte = np.vstack([clean[held], emb[held]])
        yte = np.array([0]*len(clean[held])+[1]*len(emb[held]))
        s = ((Xte-mu)/sd)@w+b
        per[held] = auc(s,yte); all_s.extend(s); all_y.extend(yte)
    return auc(np.array(all_s),np.array(all_y)), per

def main():
    variants = {}
    clean = {}
    audio = {}
    for t in TRACKS:
        sr, x = load(os.path.join(LIS, f"{t}-clean.wav"))
        audio[t] = (sr,x); clean[t] = segment_features(x,sr)
        print(t, "clean segs", len(clean[t]), flush=True)
    # threshold variants from existing listenability files
    for name in ["weak","strong"]:
        variants[f"threshold-{name}"] = {}
        for t in TRACKS:
            sr,x = load(os.path.join(LIS, f"{t}-{name}.wav"))
            variants[f"threshold-{name}"][t] = segment_features(x,sr)
    # differential variants generated in-memory
    for name, mode, chaff in [("diff-weak1.0","weak","markov"),
                              ("diff-strong-tuned","strong","tuned"),
                              ("diff-strong-none","strong","none")]:
        variants[name] = {}
        for t in TRACKS:
            sr,x = audio[t]
            y = dd.encode(x, sr, MSG, KEY, mode=mode, chaff=chaff)
            assert dd.decode(y, sr, KEY) == MSG, (name,t)
            variants[name][t] = segment_features(y,sr)
            print(name,t,"ok",flush=True)
    results = {}
    for name, emb in variants.items():
        pooled, per = loto(clean, emb)
        results[name] = {"pooled_auc": pooled, "per_track": per}
        print(name, "LOTO AUC", round(pooled,3),
              {k:round(v,2) for k,v in per.items()}, flush=True)
    with open(os.path.join(BASE,"steganalysis-classifier-results.json"),"w") as fh:
        json.dump(results, fh, indent=2)

if __name__ == "__main__":
    main()
