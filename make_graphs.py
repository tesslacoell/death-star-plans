import os, json, csv, math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
os.chdir(os.path.expanduser('~/dynstego-adversaries'))
OUT='graphs'; os.makedirs(OUT,exist_ok=True)
# Measured table-ready points from committed reports 2026-12-17
window=[(15,543.8,.514,.550,-42.4),(25,333.2,.523,.618,-40.4),(35,238.8,.510,.553,-38.8),(40,207.8,.522,.581,-38.2),(50,168.6,.533,.651,-36.9),(65,127.5,.547,.732,-36.8),(80,103,.540,.686,-35.5),(100,82,.543,.680,-34.4)]
chaff=[(0,.550,.775),(0.09,.537,.703),(0.46,.585,.897),(0.79,.562,.777),(1,.555,.732)] # max seg/album
combined=[(26,.640,.936),(36,.690,.972),(44,.714,.987),(62,.746,.996)]
other=[('spread',240,.899),('patchwork',240,.889),('echo',120,.896),('QIM',240,.772),('sith win100',82,.555),('sith win50',169,.533),('sith win15 slot',544,.514)]
multiband=[('width36',103.5,.576,.137),('fft36',103.5,.536,.700),('width72',186.3,.692,.917),('fft72',186.3,.676,.808)]
def save(fig,name):
 fig.tight_layout(); fig.savefig(f'{OUT}/{name}.png',dpi=200); fig.savefig(f'{OUT}/{name}.svg'); plt.close(fig)
def fits(x,y):
 x=np.array(x,float); y=np.array(y,float); out={}
 for deg in [1,2]:
  c=np.polyfit(x,y,deg); p=np.polyval(c,x); ss=1-((y-p)**2).sum()/((y-y.mean())**2).sum() if ((y-y.mean())**2).sum() else 0
  out[f'deg{deg}']={'coef':c.tolist(),'r2':float(ss),'rmse':float(np.sqrt(((y-p)**2).mean()))}
 return out
results={}
# 1 window
fig,ax=plt.subplots(1,2,figsize=(11,4.5))
w=[r[0] for r in window]
ax[0].plot(w,[r[1] for r in window],'o-'); ax[0].set_xscale('log'); ax[0].set_xlabel('window ms (log)'); ax[0].set_ylabel('slot capacity bits/min'); ax[0].set_title('Smaller windows: more slots'); ax[0].grid(alpha=.3)
ax[1].plot(w,[r[2] for r in window],'o-',label='segment max AUC'); ax[1].plot(w,[r[3] for r in window],'s-',label='album5 max AUC'); ax[1].axhline(.5,color='gray',ls='--'); ax[1].set_xscale('log'); ax[1].set_xlabel('window ms (log)'); ax[1].set_ylabel('AUC'); ax[1].set_title('Fixed 18B: smaller = stealthier'); ax[1].legend(); ax[1].grid(alpha=.3)
save(fig,'window-frontier'); results['window_seg_vs_logw']=fits(np.log(w),[r[2] for r in window]); results['window_album_vs_logw']=fits(np.log(w),[r[3] for r in window])
# 2 capacity frontier scatter
fig,ax=plt.subplots(figsize=(8,5))
for name,x,y in other: ax.scatter(x,y,s=90); ax.annotate(name,(x,y),fontsize=8,xytext=(4,4),textcoords='offset points')
ax.axhline(.6,color='gray',ls='--',label='tolerable seg .60'); ax.set_xlabel('capacity bits/min (slot where noted)'); ax.set_ylabel('segment AUC max'); ax.set_title('Capacity vs stealth frontier'); ax.grid(alpha=.3); ax.legend(); save(fig,'capacity-auc-frontier')
# 3 chaff parabola
fig,ax=plt.subplots(figsize=(8,5)); x=[r[0] for r in chaff]
for i,lab in [(1,'segment max'),(2,'album max')]:
 y=[r[i] for r in chaff]; ax.plot(x,y,'o',label=lab); c=np.polyfit(x,y,2); xs=np.linspace(0,1,100); ax.plot(xs,np.polyval(c,xs),'--',label=lab+' quadratic')
ax.axhline(.5,color='gray',ls=':'); ax.set_xlabel('chaff fraction of current'); ax.set_ylabel('AUC max'); ax.set_title('Chaff: non-monotonic / overshoot region'); ax.legend(); ax.grid(alpha=.3); save(fig,'chaff-parabola')
results['chaff_seg']=fits(x,[r[1] for r in chaff]); results['chaff_album']=fits(x,[r[2] for r in chaff])
# 4 payload combined + multiband fill
fig,ax=plt.subplots(figsize=(8,5)); x=[r[0] for r in combined]
ax.plot(x,[r[1] for r in combined],'o-',label='combined segment'); ax.plot(x,[r[2] for r in combined],'s-',label='combined album')
c=np.polyfit(x,[r[1] for r in combined],2); xs=np.linspace(26,62,100); ax.plot(xs,np.polyval(c,xs),'--',label='segment quadratic')
ax.set_xlabel('total payload bytes/file'); ax.set_ylabel('AUC'); ax.set_title('Payload fill: aggregation wall'); ax.legend(); ax.grid(alpha=.3); save(fig,'payload-fill')
results['combined_seg_vs_bytes']=fits(x,[r[1] for r in combined])
# 5 interaction heatmap-like: window x payload proxy using measured anchors + model? Avoid synthetic: scatter window/null
fig,ax=plt.subplots(figsize=(8,5)); sc=ax.scatter([r[1] for r in window],[r[2] for r in window],c=[r[4] for r in window],s=110,cmap='viridis')
for r in window: ax.annotate(f'win{r[0]}',(r[1],r[2]),fontsize=8,xytext=(4,4),textcoords='offset points')
plt.colorbar(sc,label='null dB'); ax.set_xlabel('slot capacity bits/min'); ax.set_ylabel('segment AUC max'); ax.set_title('Window interaction: capacity, stealth, null'); ax.grid(alpha=.3); save(fig,'window-interaction')
# tables
with open(f'{OUT}/graph-data.csv','w',newline='') as f:
 wr=csv.writer(f); wr.writerow(['series','x','capacity_per_min','segment_auc_max','album_auc_max','null_db'])
 for r in window: wr.writerow(['window',r[0],r[1],r[2],r[3],r[4]])
 for r in chaff: wr.writerow(['chaff_fraction',r[0],'',r[1],r[2],''])
 for r in combined: wr.writerow(['combined_payload_bytes',r[0],'',r[1],r[2],''])
json.dump(results,open(f'{OUT}/nonlinear-fits.json','w'),indent=2)
md=['# Parameter interaction graphs — 2026-12-17','', 'PNG+SVG in `graphs/`, data `graph-data.csv`, fits `nonlinear-fits.json`.','', '## Reading','- Window: at fixed 18B, smaller windows increase slot capacity and decrease AUC/null — capacity and stealth improve together until payload fill (unmeasured at win15 fill).','- Chaff: quadratic/non-monotonic, partial restoration overshoot; above current saturated.','- Combined payload: segment AUC rises with bytes, album aggregation wall 0.93+.','- Frontier: classics high AUC; sith win15 slot capacity is not filled stealth capacity.','', '## Nonlinear fits']
for k,v in results.items(): md.append(f"- {k}: linear R2={v['deg1']['r2']:.3f} RMSE={v['deg1']['rmse']:.4f}; quadratic R2={v['deg2']['r2']:.3f} RMSE={v['deg2']['rmse']:.4f}")
md += ['', 'Bounds: measured points only, small n, AUC adversary-scoped, slot vs framed capacity distinguished, filter-order/payload-fill sweeps pending at generation.']
open('GRAPHS-2026-12-17.md','w').write('\n'.join(md)+'\n')
print(json.dumps(results,indent=2)); print(os.listdir(OUT))
