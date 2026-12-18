import re
import json, csv, math, os
import numpy as np
from scipy.optimize import curve_fit
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=os.path.expanduser('~/death-star-plans-parabolic')
os.chdir(ROOT)
fold=lambda a: max(a,1-a) if a is not None and not (isinstance(a,float) and math.isnan(a)) else None

def segmax(auc_entry):
    vals=[]
    for clf,v in auc_entry.get('seg30',{}).items():
        if isinstance(v,dict) and 'auc_pooled' in v: vals.append(fold(v['auc_pooled']))
    return max(vals) if vals else None
def albummax(agg_entry):
    vals=[]
    for clf,v in agg_entry.items():
        if isinstance(v,dict) and 'album_5' in v: vals.append(fold(v['album_5']['auc_unpaired']))
    return max(vals) if vals else None

series={}  # name -> dict x,yseg,yalb,xlabel,source
def add(name,x,seg,alb,xlabel,source):
    s=series.setdefault(name,{'x':[],'seg':[],'alb':[],'xlabel':xlabel,'source':source})
    s['x'].append(float(x)); s['seg'].append(seg); s['alb'].append(alb)

# payload fill per window
d=json.load(open('payload-fill-results.json'))
for k,summ in d['summary'].items():
    if k not in d['auc']: continue
    win=float(k.split('-')[0][3:]); pay=int(k.split('payload')[1])
    framed=summ['framed_bits_per_min_median']; fill=framed/summ['capacity_bits_per_min_median']
    add(f'payload-fill win{win:g} framed',framed,segmax(d['auc'][k]),albummax(d['aggregation'][k]),'framed bits/min','payload-fill')
    add(f'payload-fill win{win:g} fill',fill,segmax(d['auc'][k]),albummax(d['aggregation'][k]),'fill fraction','payload-fill')
# window break fixed 18B
d=json.load(open('window-break-results.json'))
for k,summ in d['summary'].items():
    win=float(k[3:])
    add('window-break sith 18B',win,segmax(d['auc'][k]),albummax(d['aggregation'][k]),'window ms','window-break')
# chaff sith
d=json.load(open('chaff-sweep-results.json'))['sith']
for k,summ in d['summary'].items():
    x=summ['chaff_frac_of_current_median']
    add('chaff sith frac-of-current',x,segmax(d['auc'][k]),albummax(d['aggregation'][k]),'chaff fraction of current','chaff-sweep')
# param sith density variants
d=json.load(open('param-sweep-results.json'))['sith']
for k,summ in d['summary'].items():
    if re.fullmatch(r"den[0-9]+",k) and k in d["auc"]:
        add('param sith density',float(k[3:]),segmax(d['auc'][k]),albummax(d['aggregation'][k]),'density denominator','param-sweep')
# randomized
rows=list(csv.DictReader(open('randomized-interactions.csv')))
for arm in ['dynamics','multiband']:
    rr=[r for r in rows if r['arm']==arm and r['seg_max'] and int(r['n_embed'])==int(r['n_tracks'])]
    for r in rr:
        framed=float(r['framed_per_min']); cap=float(r['capacity_per_min']); fill=framed/cap if cap else None
        seg=fold(float(r['seg_max'])); alb=fold(float(r['album5_unpaired'])) if r['album5_unpaired'] else None
        add(f'randomized {arm} framed',framed,seg,alb,'framed bits/min','randomized')
        if fill is not None: add(f'randomized {arm} fill',fill,seg,alb,'fill fraction','randomized')
        add(f'randomized {arm} window',float(r['win_ms']),seg,alb,'window ms','randomized')
        add(f'randomized {arm} density',float(r['density_den']),seg,alb,'density denominator','randomized')
        if arm=='dynamics' and r['chaff_lambda']:
            add('randomized dynamics chaff-lambda',float(r['chaff_lambda']),seg,alb,'chaff lambda','randomized')
        if arm=='multiband':
            if r['chaff_frac']: add('randomized multiband chaff-frac',float(r['chaff_frac']),seg,alb,'chaff fraction','randomized')
            add('randomized multiband bands',float(r['bands']),seg,alb,'bands','randomized')
            add('randomized multiband order',float(r['order']),seg,alb,'filter order','randomized')
# win15 fill per scheme
rows=list(csv.DictReader(open('win15-fill-summary.csv')))
for scheme in sorted(set(r['scheme'] for r in rows)):
    for r in [x for x in rows if x['scheme']==scheme]:
        seg=fold(float(r[chr(83)])) if r[chr(83)] else None; alb=fold(float(r[chr(65)])) if r[chr(65)] else None
        add(f"win15-fill {scheme} framed",float(r["framed_bits_per_min"]),seg,alb,"framed bits/min","win15-fill")
        add(f"win15-fill {scheme} fill",float(r["fill_median"]),seg,alb,"fill fraction","win15-fill")
# filter order functional only
rows=list(csv.DictReader(open('filter-order.csv')))
for ch in ['width','fft']:
 for bands in ['8','12']:
    for r in [x for x in rows if x['channel']==ch and x['bands']==bands and x['functional_ok']=='True']:
        add(f'filter-order {ch}{bands}',float(r['order']),fold(float(r['seg_worst_folded'])),fold(float(r['album5_unpaired_folded'])),'filter order','filter-order')

# models
def fit_models(x,y):
    x=np.array(x,float); y=np.array(y,float)
    ok=np.isfinite(x)&np.isfinite(y); x,y=x[ok],y[ok]
    if len(x)<4 or len(set(x))<3: return None
    out={}
    def metrics(name,pred,k,coef,eq):
        resid=y-pred; ss=np.sum(resid**2); tt=np.sum((y-y.mean())**2)
        r2=1-ss/tt if tt>0 else float('nan'); rmse=float(np.sqrt(np.mean(resid**2)))
        n=len(y); aicc=n*np.log(ss/n)+2*k+(2*k*(k+1)/(n-k-1) if n-k-1>0 else 0) if ss>0 else -1e9
        out[name]={'coef':[float(c) for c in coef],'eq':eq,'r2':float(r2),'rmse':rmse,'aicc':float(aicc),'max_abs_resid':float(np.max(np.abs(resid))),'resid':[float(r) for r in resid]}
    # linear / quad on scaled x for conditioning, report raw coef via polyfit
    for deg,name in [(1,'linear'),(2,'quadratic')]:
        c=np.polyfit(x,y,deg); pred=np.polyval(c,x)
        eq=' + '.join(f'{c[i]:.6g}'+(f'*x^{deg-i}' if deg-i>1 else '*x' if deg-i==1 else '') for i in range(len(c)))
        metrics(name,pred,deg+1,c,f'AUC = {eq}')
    # logistic bounded 0.5..1
    try:
        xs=(x-x.mean())/(x.std() or 1)
        f=lambda t,a,b: 0.5+0.5/(1+np.exp(-(a+b*t)))
        p,_=curve_fit(f,xs,y,p0=[-2,0.5],maxfev=20000)
        metrics('logistic',f(xs,*p),2,p,f'AUC = 0.5+0.5/(1+exp(-({p[0]:.6g}+{p[1]:.6g}*z))), z=(x-{x.mean():.6g})/{x.std():.6g}')
    except Exception as e: pass
    # power excess
    if np.all(x>0):
        try:
            f=lambda t,a,b: 0.5+a*np.power(t,b)
            p,_=curve_fit(f,x,y,p0=[0.001,0.5],bounds=([0,-2],[10,3]),maxfev=20000)
            metrics('power',f(x,*p),2,p,f'AUC = 0.5+{p[0]:.6g}*x^{p[1]:.6g}')
        except Exception: pass
    # LOO for linear/quad
    for deg,name in [(1,'linear'),(2,'quadratic')]:
        if len(x)>deg+2:
            errs=[]
            for i in range(len(x)):
                m=np.ones(len(x),bool); m[i]=False
                c=np.polyfit(x[m],y[m],deg); errs.append(y[i]-np.polyval(c,x[i]))
            out[name]['loo_rmse']=float(np.sqrt(np.mean(np.square(errs))))
    rho=stats.spearmanr(x,y)
    return {'n':len(x),'x_min':float(x.min()),'x_max':float(x.max()),'y_min':float(y.min()),'y_max':float(y.max()),'spearman_rho':float(rho.statistic),'spearman_p':float(rho.pvalue),'models':out,'x':[float(v) for v in x],'y':[float(v) for v in y]}

results={}
for name,s in series.items():
    for target in ['seg','alb']:
        pairs=[(x,y) for x,y in zip(s['x'],s[target]) if y is not None]
        if len(pairs)>=4:
            r=fit_models([p[0] for p in pairs],[p[1] for p in pairs])
            if r: results[f'{name} :: {"segment" if target=="seg" else "album-5"}']={**r,'xlabel':s['xlabel'],'source':s['source']}
json.dump(results,open('parabolic-fits-results.json','w'),indent=1)
for k,r in sorted(results.items()):
    best=min(r['models'].items(),key=lambda kv:kv[1]['aicc'])
    quad=r['models'].get('quadratic',{})
    print(f"{k:55s} n={r['n']:3d} rho={r['spearman_rho']:+.2f} quadR2={quad.get('r2',float('nan')):+.3f} best={best[0]} R2={best[1]['r2']:+.3f} rmse={best[1]['rmse']:.3f} | {best[1]['eq']}")
