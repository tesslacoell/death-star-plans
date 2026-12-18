import json,os
os.chdir(os.path.expanduser('~/death-star-plans-parabolic'))
res=json.load(open('parabolic-fits-results.json'));cv=json.load(open('parabolic-cv-results.json'))
multi=json.load(open('parabolic-multivariate-cv.json'));grp=json.load(open('parabolic-group-cv.json'))
L=[]
L.append('# Parabolic and general equations — 2026-12-18\n')
L.append('Question: are the apparently parabolic AUC relationships reproducible as general equations, and can they predict unseen profiles?\n')
L.append('Method: worst-classifier folded AUC (`max(AUC,1-AUC)`), segment and album-5 separately. Four model families per series: linear, quadratic (parabola), bounded logistic `0.5+0.5/(1+exp(-(a+bz)))`, and power-law excess `0.5+a*x^b`. Selection by AICc in-sample and leave-one-out (LOO) RMSE out-of-sample; 90% prediction intervals are conformal-style LOO residual quantiles. Full coefficients/residuals: `parabolic-fits-results.json`, `parabolic-cv-results.json`. Graph: `graphs/parabolic-fits.png`.\n')
L.append('## Headline\n')
L.append('- **Within a fixed scheme/window, AUC vs framed rate is smooth and near-parabolic/power-law, and reproducible.** Win15 darthvader segment: quadratic R²=0.993, LOO RMSE 0.003, PI90 ±0.004. Album: power-law R²=0.964, LOO 0.022, PI90 ±0.030.')
L.append('- **Across randomized profiles, no single-parameter equation predicts album AUC.** Best univariate LOO RMSE ≈0.11–0.12 with PI90 ±0.15–0.22 — wider than a stealth class. Segment is better (LOO ≈0.03–0.04 dynamics/multiband framed) but still class-width.')
L.append('- **Multivariate parameter models barely help album:** repeated 5-fold CV RMSE dynamics album 0.125 (quadratic features) vs outcome SD 0.113 — worse than predicting the mean out-of-fold in RMSE terms once fold noise is included; multiband album 0.109 vs SD 0.146 (modest skill). Segment: dynamics 0.030 vs SD 0.030 (no skill), multiband 0.037 vs SD 0.052 (real skill).')
L.append('- **Class prediction from parameters alone is weak:** LOO exact-class accuracy dynamics 23%, multiband 51%; within-one-class 77–78%. Equations rank/screen; they do not certify a class. Album must be measured per config.')
L.append('- **Transfer across schemes/windows:** leave-one-scheme-out (win15 fill, framed rate) segment RMSE 0.017–0.021, album 0.053–0.059 — usable screening. Leave-one-window-out (payload fill) segment 0.018, album 0.132 — album does not transfer across windows.')
L.append('- Parabolas are local approximations, not laws: several quadratic fits turn down/up outside their domain (negative leading coefficient = predicted stealth recovery at extreme fill), which is an artifact. Bounded logistic/power forms are safer for extrapolation, and even they are only valid inside measured domains below.\n')
L.append('## Best equations by series\n')
L.append('| Series | n | x domain | Spearman ρ | Best (AICc) | Equation | R² | RMSE | LOO RMSE | PI90 | Quadratic R² |')
L.append('|---|---:|---|---:|---|---|---:|---:|---:|---:|---:|')
for name in sorted(res):
    r=res[name];best=min(r['models'].items(),key=lambda kv:kv[1]['aicc'])
    loo=cv[name][best[0]]
    L.append(f"| {name} | {r['n']} | {r['x_min']:.4g}–{r['x_max']:.4g} {r['xlabel']} | {r['spearman_rho']:+.2f} | {best[0]} | `{best[1]['eq']}` | {best[1]['r2']:.3f} | {best[1]['rmse']:.3f} | {loo['loo_rmse']:.3f} | ±{loo['pi90_halfwidth']:.3f} | {r['models']['quadratic']['r2']:.3f} |")
L.append('\n## Model-family comparison (selected)\n')
L.append('| Series | Linear R²/LOO | Quadratic R²/LOO | Logistic R²/LOO | Power R²/LOO |')
L.append('|---|---|---|---|---|')
sel=['win15-fill darthvader framed :: segment','win15-fill darthvader framed :: album-5','win15-fill fix32 framed :: album-5','randomized multiband framed :: segment','randomized multiband framed :: album-5','randomized dynamics framed :: album-5','randomized multiband chaff-frac :: segment','chaff sith frac-of-current :: segment','chaff sith frac-of-current :: album-5','window-break sith 18B :: segment','window-break sith 18B :: album-5','filter-order width12 :: album-5','randomized dynamics density :: album-5','randomized multiband bands :: segment']
for name in sel:
    r=res[name];cells=[]
    for m in ['linear','quadratic','logistic','power']:
        cells.append(f"{r['models'][m]['r2']:.3f}/{cv[name][m]['loo_rmse']:.3f}" if m in r['models'] else '—')
    L.append(f"| {name} | {' | '.join(cells)} |")
L.append('\n## Cross-validation: predicting unseen profiles\n')
L.append('Multivariate ridge models on randomized profiles (features: log framed rate, fill, log window, density, chaff, matrix/bands/order; quadratic variant adds squares + framed×fill, framed×window), repeated 5-fold CV (20 repeats):\n')
L.append('| Model | n | CV RMSE | CV MAE | PI90 | Outcome SD |')
L.append('|---|---:|---:|---:|---:|---:|')
for k,v in multi.items():
    if 'class' in k: continue
    L.append(f"| {k} | {v['n']} | {v['cv_rmse']:.3f} | {v['cv_mae']:.3f} | ±{v['pi90_halfwidth']:.3f} | {v['y_sd']:.3f} |")
L.append(f"\nClass LOO (predicted segment+album → A–E thresholds): dynamics exact {multi['dynamics class LOO']['exact_accuracy']:.0%}, within-one {multi['dynamics class LOO']['within_one_class']:.0%}; multiband exact {multi['multiband class LOO']['exact_accuracy']:.0%}, within-one {multi['multiband class LOO']['within_one_class']:.0%}.\n")
L.append('Group holdout (framed-rate equations):\n')
L.append('| Holdout | Model | Segment RMSE | Album RMSE | Album PI90 |')
L.append('|---|---|---:|---:|---:|')
for label,key in [('leave-one-scheme-out win15-fill','leave_one_scheme_out_win15'),('leave-one-window-out payload-fill','leave_one_window_out_payloadfill')]:
    for m in ['linear','quadratic','power','logistic']:
        s=grp[key][f'{m} segment'];a=grp[key][f'{m} album-5']
        L.append(f"| {label} | {m} | {s['rmse']:.3f} | {a['rmse']:.3f} | ±{a['pi90_halfwidth']:.3f} |")
L.append('\n## Interpretation\n')
L.append('- **Framed rate / fill:** the reproducible parabola. Inside one scheme, segment AUC rises smoothly, slightly concave (power exponent ≈0.5–0.9 for album, quadratic segment fits R²>0.98 at win15). This is the dilution law: excess AUC grows sublinearly with framed bits/min until aggregation saturates toward 1.')
L.append('- **Chaff:** interior optimum is real but shallow in sith (segment quadratic R²=0.574, album 0.493, n=6; LOO album ±0.132) and clearer as harm in randomized multiband (chaff-frac segment quadratic R²=0.282, ρ=+0.50 — more chaff, worse). Do not use chaff equations for prediction; use them as sign/shape evidence.')
L.append('- **Window:** at fixed 18 B, smaller window = stealthier (segment logistic R²=0.791, album 0.782, n=6), saturating — logistic beats parabola out-of-sample (LOO segment 0.008 vs quadratic worse). No equation here licenses extrapolation below 7.5 ms or above 50 ms.')
L.append('- **Density:** album shows the predicted U (quadratic R²=0.180 randomized dynamics, minimum near density 2–3); segment flat. Weak, noisy — density 2 remains a design rule, not a fitted optimum.')
L.append('- **Bands/order:** essentially no univariate law (bands segment R²≤0.042, order R²≤0.028 randomized; filter-order series n=4–6, album swings are resampling noise). Bands buy slots, order buys function; neither buys predictable stealth.')
L.append('- **Reproducibility limits:** single draws per randomized config; album-5 from 5-of-6/18-track resampling is intrinsically noisy; worst-classifier folding biases AUC upward near chance; equations inherit carrier set, adversary suite, and geometry. Coefficients will move with a stronger adversary (CNN unmeasured) — the *shape* (sublinear framed-rate rise, album-first break, chaff interior optimum, window saturation) is the reproducible part, not the third decimal.')
L.append('\n## Bottom line\n')
L.append('The math is reproducible as *shape + local equation*: within-scheme framed-rate curves predict segment AUC to ±0.01 and album to ±0.03–0.06. It is not reproducible as a universal profile predictor: across randomized parameters, album PI90 ≈ ±0.17 and exact-class accuracy ≤51%. Screen with equations, certify by measurement.\n')
open('PARABOLIC-EQUATIONS-2026-12-18.md','w').write('\n'.join(L)+'\n')
print('report written',len(L))
