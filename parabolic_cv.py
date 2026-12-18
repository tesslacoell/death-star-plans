import json,csv,math,os
import numpy as np
from scipy.optimize import curve_fit
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
os.chdir(os.path.expanduser('~/death-star-plans-parabolic'))
rng=np.random.default_rng(20261218)
fold=lambda a:max(a,1-a)
res=json.load(open('parabolic-fits-results.json'))

def predict(model,coef,x,mu=None,sd=None):
    x=np.asarray(x,float)
    if model=='linear': return coef[0]*x+coef[1]
    if model=='quadratic': return coef[0]*x*x+coef[1]*x+coef[2]
    if model=='power': return 0.5+coef[0]*np.power(np.maximum(x,1e-12),coef[1])
    if model=='logistic':
        z=(x-mu)/sd; return 0.5+0.5/(1+np.exp(-(coef[0]+coef[1]*z)))
def refit(model,x,y):
    x=np.array(x,float);y=np.array(y,float)
    if model in('linear','quadratic'):
        deg=1 if model=='linear' else 2; return np.polyfit(x,y,deg),None,None
    if model=='power':
        if np.any(x<=0): return None,None,None
        p,_=curve_fit(lambda t,a,b:0.5+a*t**b,x,y,p0=[.001,.5],bounds=([0,-2],[10,3]),maxfev=20000);return p,None,None
    if model=='logistic':
        mu,sd=x.mean(),x.std() or 1; z=(x-mu)/sd
        p,_=curve_fit(lambda t,a,b:0.5+0.5/(1+np.exp(-(a+b*t))),z,y,p0=[-2,.5],maxfev=20000);return p,mu,sd

# LOO + conformal PI for every series/model
cv={}
for name,r in res.items():
    x=np.array(r['x']);y=np.array(r['y']); cv[name]={}
    for model in r['models']:
        errs=[];preds=[]
        for i in range(len(x)):
            m=np.ones(len(x),bool);m[i]=False
            try:
                c,mu,sd=refit(model,x[m],y[m])
                if c is None: continue
                p=float(predict(model,c,[x[i]],mu,sd)[0]);preds.append(p);errs.append(y[i]-p)
            except Exception: pass
        if len(errs)>=4:
            errs=np.array(errs); q=np.quantile(np.abs(errs),0.90)
            cv[name][model]={'loo_rmse':float(np.sqrt(np.mean(errs**2))),'loo_mae':float(np.mean(np.abs(errs))),'pi90_halfwidth':float(q),'pi90_coverage_loo':float(np.mean(np.abs(errs)<=q)),'n':len(errs)}
json.dump(cv,open('parabolic-cv-results.json','w'),indent=1)
for k in sorted(cv):
    b=min(cv[k].items(),key=lambda kv:kv[1]['loo_rmse'])
    print(f"LOO {k:55s} best={b[0]} rmse={b[1]['loo_rmse']:.3f} PI90=±{b[1]['pi90_halfwidth']:.3f}")

# Multivariate randomized prediction
rows=list(csv.DictReader(open('randomized-interactions.csv')))
def feats(r,arm,quad=False):
    framed=float(r['framed_per_min']);cap=float(r['capacity_per_min']);fill=framed/cap
    base=[np.log1p(framed),fill,np.log(float(r['win_ms'])),float(r['density_den'])]
    if arm=='dynamics': base+=[np.log1p(float(r['chaff_lambda'] or 0)),1.0 if r['matrix']=='True' else 0]
    else: base+=[float(r['chaff_frac'] or 0),float(r['bands']),float(r['order'])]
    if quad: base=base+[v*v for v in base]+[base[0]*base[1],base[0]*base[2]]
    return base
def ridge_fit(X,y,lam=1.0):
    mu,sd=X.mean(0),X.std(0);sd[sd==0]=1;Z=(X-mu)/sd
    A=np.c_[np.ones(len(Z)),Z]; coef=np.linalg.solve(A.T@A+lam*np.diag([0]+[1]*Z.shape[1]),A.T@y)
    return coef,mu,sd
def ridge_pred(model,X):
    coef,mu,sd=model;return np.c_[np.ones(len(X)),(X-mu)/sd]@coef
def klass(seg,alb):
    if seg<=0.55 and alb<=0.65:return 'A'
    if seg<=0.60 and alb<=0.75:return 'B'
    if seg<=0.60:return 'C'
    if seg<=0.70 and alb<=0.90:return 'D'
    return 'E'
multi={}
for arm in ['dynamics','multiband']:
    rr=[r for r in rows if r['arm']==arm and r['seg_max'] and int(r['n_embed'])==int(r['n_tracks'])]
    for quad in [False,True]:
        X=np.array([feats(r,arm,quad) for r in rr])
        for target,key in [('segment','seg_max'),('album-5','album5_unpaired')]:
            y=np.array([fold(float(r[key])) for r in rr])
            # repeated 5-fold
            errs=[]
            for rep in range(20):
                idx=rng.permutation(len(y))
                for f in range(5):
                    te=idx[f::5];tr=np.setdiff1d(idx,te)
                    m=ridge_fit(X[tr],y[tr],10.0 if quad else 1.0)
                    errs.extend(y[te]-ridge_pred(m,X[te]))
            errs=np.array(errs)
            multi[f'{arm} {target} {"quadratic-features" if quad else "linear-features"}']={'n':len(y),'cv_rmse':float(np.sqrt(np.mean(errs**2))),'cv_mae':float(np.mean(np.abs(errs))),'pi90_halfwidth':float(np.quantile(np.abs(errs),.9)),'y_sd':float(y.std())}
    # class prediction linear features, LOO
    Xs=np.array([feats(r,arm,False) for r in rr]); ys=np.array([fold(float(r['seg_max'])) for r in rr]); ya=np.array([fold(float(r['album5_unpaired'])) for r in rr])
    correct=0;within1=0;order='ABCDE'
    for i in range(len(rr)):
        m=np.ones(len(rr),bool);m[i]=False
        ps=float(ridge_pred(ridge_fit(Xs[m],ys[m]),Xs[i:i+1])[0]);pa=float(ridge_pred(ridge_fit(Xs[m],ya[m]),Xs[i:i+1])[0])
        pc,ac=klass(ps,pa),klass(ys[i],ya[i])
        correct+=pc==ac;within1+=abs(order.index(pc)-order.index(ac))<=1
    multi[f'{arm} class LOO']={'n':len(rr),'exact_accuracy':correct/len(rr),'within_one_class':within1/len(rr)}
json.dump(multi,open('parabolic-multivariate-cv.json','w'),indent=1)
print(json.dumps(multi,indent=1))

# Leave-one-scheme-out win15 fill, leave-one-window-out payload fill (framed, quadratic/power)
def group_cv(groups):
    out={}
    for model in ['linear','quadratic','power','logistic']:
        for ti,target in enumerate(['segment','album-5']):
            errs=[]
            for g in groups:
                tr=[p for gg,pts in groups.items() if gg!=g for p in pts];te=groups[g]
                try:
                    c,mu,sd=refit(model,[p[0] for p in tr],[p[1+ti] for p in tr])
                    if c is None:continue
                    pred=predict(model,c,[p[0] for p in te],mu,sd)
                    errs.extend([p[1+ti]-float(q) for p,q in zip(te,pred) if p[1+ti] is not None])
                except Exception:pass
            if errs:out[f'{model} {target}']={'rmse':float(np.sqrt(np.mean(np.square(errs)))),'mae':float(np.mean(np.abs(errs))),'pi90_halfwidth':float(np.quantile(np.abs(errs),.9)),'n':len(errs)}
    return out
rows15=list(csv.DictReader(open('win15-fill-summary.csv')));g={}
for r in rows15:
    if r['S'] and r['A']:g.setdefault(r['scheme'],[]).append((float(r['framed_bits_per_min']),fold(float(r['S'])),fold(float(r['A']))))
loso=group_cv(g);print('LOSO win15',json.dumps(loso,indent=1))
g2={}
for name,r in res.items():
    if name.startswith('payload-fill win') and 'framed :: segment' in name:
        win=name.split()[1];alb=res[name.replace('segment','album-5')]
        g2[win]=list(zip(r['x'],r['y'],alb['y']))
lowo=group_cv(g2);print('LOWO payload',json.dumps(lowo,indent=1))
json.dump({'leave_one_scheme_out_win15':loso,'leave_one_window_out_payloadfill':lowo},open('parabolic-group-cv.json','w'),indent=1)

# Graphs
panels=[('win15-fill darthvader framed :: segment','win15-fill darthvader framed :: album-5'),
('win15-fill fix32 framed :: segment','win15-fill fix32 framed :: album-5'),
('randomized multiband framed :: segment','randomized multiband framed :: album-5'),
('randomized dynamics framed :: segment','randomized dynamics framed :: album-5'),
('chaff sith frac-of-current :: segment','chaff sith frac-of-current :: album-5'),
('window-break sith 18B :: segment','window-break sith 18B :: album-5'),
('filter-order width12 :: segment','filter-order width12 :: album-5'),
('randomized multiband chaff-frac :: segment','randomized multiband chaff-frac :: album-5')]
fig,axes=plt.subplots(4,2,figsize=(13,16))
for ax,(sname,aname) in zip(axes.flat,panels):
    for name,color,label in [(sname,'tab:blue','segment'),(aname,'tab:red','album-5')]:
        r=res[name];x=np.array(r['x']);y=np.array(r['y'])
        ax.scatter(x,y,color=color,label=label,zorder=3)
        best=min(r['models'].items(),key=lambda kv:kv[1]['aicc'])
        xs=np.linspace(x.min(),x.max(),100)
        mu,sd=x.mean(),x.std()
        ys=predict(best[0],best[1]['coef'],xs,mu,sd)
        ax.plot(xs,ys,color=color,label=f"{label} {best[0]} R²={best[1]['r2']:.2f}")
        q=cv[name][best[0]]['pi90_halfwidth'];ax.fill_between(xs,ys-q,ys+q,color=color,alpha=.12)
    ax.axhline(.5,color='gray',ls='--',lw=1);ax.set_title(sname.split(' ::')[0],fontsize=10);ax.set_xlabel(res[sname]['xlabel']);ax.set_ylabel('folded AUC');ax.legend(fontsize=7);ax.grid(alpha=.3)
fig.suptitle('AUC relationships: best-AICc fits with LOO 90% prediction bands',fontsize=14)
fig.tight_layout(rect=[0,0,1,.98]);fig.savefig('graphs/parabolic-fits.png',dpi=160);fig.savefig('graphs/parabolic-fits.svg')
print('graphs done')
