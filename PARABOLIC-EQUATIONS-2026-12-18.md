# Parabolic and general equations — 2026-12-18

Question: are the apparently parabolic AUC relationships reproducible as general equations, and can they predict unseen profiles?

Method: worst-classifier folded AUC (`max(AUC,1-AUC)`), segment and album-5 separately. Four model families per series: linear, quadratic (parabola), bounded logistic `0.5+0.5/(1+exp(-(a+bz)))`, and power-law excess `0.5+a*x^b`. Selection by AICc in-sample and leave-one-out (LOO) RMSE out-of-sample; 90% prediction intervals are conformal-style LOO residual quantiles. Full coefficients/residuals: `parabolic-fits-results.json`, `parabolic-cv-results.json`. Graph: `graphs/parabolic-fits.png`.

## Headline

- **Within a fixed scheme/window, AUC vs framed rate is smooth and near-parabolic/power-law, and reproducible.** Win15 darthvader segment: quadratic R²=0.993, LOO RMSE 0.003, PI90 ±0.004. Album: power-law R²=0.964, LOO 0.022, PI90 ±0.030.
- **Across randomized profiles, no single-parameter equation predicts album AUC.** Best univariate LOO RMSE ≈0.11–0.12 with PI90 ±0.15–0.22 — wider than a stealth class. Segment is better (LOO ≈0.03–0.04 dynamics/multiband framed) but still class-width.
- **Multivariate parameter models barely help album:** repeated 5-fold CV RMSE dynamics album 0.125 (quadratic features) vs outcome SD 0.113 — worse than predicting the mean out-of-fold in RMSE terms once fold noise is included; multiband album 0.109 vs SD 0.146 (modest skill). Segment: dynamics 0.030 vs SD 0.030 (no skill), multiband 0.037 vs SD 0.052 (real skill).
- **Class prediction from parameters alone is weak:** LOO exact-class accuracy dynamics 23%, multiband 51%; within-one-class 77–78%. Equations rank/screen; they do not certify a class. Album must be measured per config.
- **Transfer across schemes/windows:** leave-one-scheme-out (win15 fill, framed rate) segment RMSE 0.017–0.021, album 0.053–0.059 — usable screening. Leave-one-window-out (payload fill) segment 0.018, album 0.132 — album does not transfer across windows.
- Parabolas are local approximations, not laws: several quadratic fits turn down/up outside their domain (negative leading coefficient = predicted stealth recovery at extreme fill), which is an artifact. Bounded logistic/power forms are safer for extrapolation, and even they are only valid inside measured domains below.

## Best equations by series

| Series | n | x domain | Spearman ρ | Best (AICc) | Equation | R² | RMSE | LOO RMSE | PI90 | Quadratic R² |
|---|---:|---|---:|---|---|---:|---:|---:|---:|---:|
| chaff sith frac-of-current :: album-5 | 6 | 0–1 chaff fraction of current | +0.14 | logistic | `AUC = 0.5+0.5/(1+exp(-(0.214704+0.0125554*z))), z=(x-0.555596)/0.405728` | 0.001 | 0.061 | 0.083 | ±0.133 | 0.493 |
| chaff sith frac-of-current :: segment | 6 | 0–1 chaff fraction of current | +0.49 | linear | `AUC = 0.0154112*x + 0.550579` | 0.174 | 0.014 | 0.018 | ±0.029 | 0.574 |
| filter-order fft12 :: album-5 | 4 | 8–16 filter order | -0.40 | quadratic | `AUC = -0.0123807*x^2 + 0.289202*x + -0.8829` | 0.830 | 0.043 | 0.480 | ±0.714 | 0.830 |
| filter-order fft12 :: segment | 4 | 8–16 filter order | -0.80 | quadratic | `AUC = -0.000596591*x^2 + 0.0102886*x + 0.5063` | 0.657 | 0.009 | 0.107 | ±0.159 | 0.657 |
| filter-order fft8 :: album-5 | 5 | 4–16 filter order | +0.05 | linear | `AUC = -0.0029717*x + 0.706151` | 0.113 | 0.034 | 0.066 | ±0.092 | 0.502 |
| filter-order fft8 :: segment | 5 | 4–16 filter order | +0.40 | logistic | `AUC = 0.5+0.5/(1+exp(-(-2.1744+0.137018*z))), z=(x-8.8)/4.11825` | 0.275 | 0.010 | 0.017 | ±0.023 | 0.301 |
| filter-order width12 :: album-5 | 4 | 6–16 filter order | +0.95 | quadratic | `AUC = 0.00472917*x^2 + -0.0725224*x + 0.788788` | 0.996 | 0.008 | 0.079 | ±0.109 | 0.996 |
| filter-order width12 :: segment | 4 | 6–16 filter order | +0.00 | quadratic | `AUC = -0.0004375*x^2 + 0.00864423*x + 0.519788` | 0.081 | 0.021 | 0.221 | ±0.307 | 0.081 |
| filter-order width8 :: album-5 | 6 | 4–16 filter order | -0.54 | linear | `AUC = -0.00799286*x + 0.7751` | 0.515 | 0.031 | 0.059 | ±0.090 | 0.824 |
| filter-order width8 :: segment | 6 | 4–16 filter order | +0.94 | linear | `AUC = 0.00618571*x + 0.5131` | 0.903 | 0.008 | 0.010 | ±0.014 | 0.903 |
| payload-fill win10 fill :: album-5 | 4 | 0.06862–0.3888 fill fraction | +0.80 | quadratic | `AUC = 1.49547*x^2 + -0.10637*x + 0.550284` | 0.953 | 0.017 | 0.298 | ±0.434 | 0.953 |
| payload-fill win10 fill :: segment | 4 | 0.06862–0.3888 fill fraction | +0.80 | quadratic | `AUC = 0.357012*x^2 + -0.0508905*x + 0.50896` | 0.992 | 0.001 | 0.024 | ±0.036 | 0.992 |
| payload-fill win10 framed :: album-5 | 4 | 54.39–308.2 framed bits/min | +0.80 | quadratic | `AUC = 2.3802e-06*x^2 + -0.000134196*x + 0.550284` | 0.953 | 0.017 | 0.298 | ±0.434 | 0.953 |
| payload-fill win10 framed :: segment | 4 | 54.39–308.2 framed bits/min | +0.80 | quadratic | `AUC = 5.68221e-07*x^2 + -6.42028e-05*x + 0.50896` | 0.992 | 0.001 | 0.024 | ±0.036 | 0.992 |
| payload-fill win7.5 fill :: album-5 | 4 | 0.05368–0.3042 fill fraction | +0.80 | quadratic | `AUC = -7.66104*x^2 + 3.27879*x + 0.478567` | 0.821 | 0.031 | 0.553 | ±0.805 | 0.821 |
| payload-fill win7.5 fill :: segment | 4 | 0.05368–0.3042 fill fraction | +0.80 | quadratic | `AUC = -0.998024*x^2 + 0.463901*x + 0.495609` | 1.000 | 0.000 | 0.001 | ±0.001 | 1.000 |
| payload-fill win7.5 framed :: album-5 | 4 | 54.39–308.2 framed bits/min | +0.80 | quadratic | `AUC = -7.46219e-06*x^2 + 0.00323596*x + 0.478567` | 0.821 | 0.031 | 0.553 | ±0.805 | 0.821 |
| payload-fill win7.5 framed :: segment | 4 | 54.39–308.2 framed bits/min | +0.80 | quadratic | `AUC = -9.72119e-07*x^2 + 0.000457841*x + 0.495609` | 1.000 | 0.000 | 0.001 | ±0.001 | 1.000 |
| randomized dynamics chaff-lambda :: album-5 | 27 | 0.6411–96.23 chaff lambda | +0.00 | power | `AUC = 0.5+0.225594*x^-0.0279577` | 0.005 | 0.111 | 0.120 | ±0.168 | 0.005 |
| randomized dynamics chaff-lambda :: segment | 27 | 0.6411–96.23 chaff lambda | -0.02 | logistic | `AUC = 0.5+0.5/(1+exp(-(-1.91515+0.014988*z))), z=(x-17.4885)/22.684` | 0.001 | 0.030 | 0.032 | ±0.057 | 0.001 |
| randomized dynamics density :: album-5 | 31 | 1–4 density denominator | -0.16 | quadratic | `AUC = 0.048238*x^2 + -0.240152*x + 0.937841` | 0.180 | 0.102 | 0.112 | ±0.166 | 0.180 |
| randomized dynamics density :: segment | 31 | 1–4 density denominator | -0.05 | power | `AUC = 0.5+0.063414*x^-0.081934` | 0.006 | 0.030 | 0.032 | ±0.055 | 0.054 |
| randomized dynamics fill :: album-5 | 31 | 0.05463–0.6149 fill fraction | +0.23 | power | `AUC = 0.5+0.246594*x^0.15778` | 0.030 | 0.111 | 0.119 | ±0.159 | 0.030 |
| randomized dynamics fill :: segment | 31 | 0.05463–0.6149 fill fraction | +0.37 | logistic | `AUC = 0.5+0.5/(1+exp(-(-2.00194+0.208002*z))), z=(x-0.28238)/0.155146` | 0.138 | 0.028 | 0.029 | ±0.043 | 0.146 |
| randomized dynamics framed :: album-5 | 31 | 36.3–274 framed bits/min | +0.43 | power | `AUC = 0.5+0.0432112*x^0.3446` | 0.122 | 0.106 | 0.113 | ±0.147 | 0.125 |
| randomized dynamics framed :: segment | 31 | 36.3–274 framed bits/min | +0.36 | power | `AUC = 0.5+0.016278*x^0.297873` | 0.114 | 0.028 | 0.030 | ±0.047 | 0.114 |
| randomized dynamics window :: album-5 | 31 | 12.56–121.6 window ms | +0.05 | quadratic | `AUC = -4.91064e-05*x^2 + 0.00546134*x + 0.596436` | 0.143 | 0.105 | 0.114 | ±0.184 | 0.143 |
| randomized dynamics window :: segment | 31 | 12.56–121.6 window ms | +0.19 | power | `AUC = 0.5+0.0400091*x^0.11712` | 0.028 | 0.029 | 0.031 | ±0.046 | 0.085 |
| randomized multiband bands :: album-5 | 55 | 4–12 bands | +0.07 | power | `AUC = 0.5+0.400548*x^-0.0298995` | 0.001 | 0.145 | 0.151 | ±0.259 | 0.012 |
| randomized multiband bands :: segment | 55 | 4–12 bands | +0.01 | power | `AUC = 0.5+0.112619*x^-0.0906287` | 0.004 | 0.052 | 0.054 | ±0.075 | 0.042 |
| randomized multiband chaff-frac :: album-5 | 55 | 0.0002335–0.9848 chaff fraction | +0.57 | power | `AUC = 0.5+0.474805*x^0.165563` | 0.315 | 0.120 | 0.124 | ±0.164 | 0.288 |
| randomized multiband chaff-frac :: segment | 55 | 0.0002335–0.9848 chaff fraction | +0.50 | quadratic | `AUC = -0.220013*x^2 + 0.268392*x + 0.541568` | 0.282 | 0.044 | 0.046 | ±0.072 | 0.282 |
| randomized multiband density :: album-5 | 55 | 1–4 density denominator | -0.27 | linear | `AUC = -0.0379173*x + 0.963174` | 0.086 | 0.139 | 0.145 | ±0.216 | 0.086 |
| randomized multiband density :: segment | 55 | 1–4 density denominator | -0.10 | power | `AUC = 0.5+0.105013*x^-0.178221` | 0.029 | 0.051 | 0.053 | ±0.079 | 0.038 |
| randomized multiband fill :: album-5 | 55 | 0.04789–0.6743 fill fraction | +0.35 | linear | `AUC = 0.247402*x + 0.802294` | 0.080 | 0.140 | 0.144 | ±0.241 | 0.090 |
| randomized multiband fill :: segment | 55 | 0.04789–0.6743 fill fraction | +0.48 | logistic | `AUC = 0.5+0.5/(1+exp(-(-1.51323+0.352734*z))), z=(x-0.299167)/0.166743` | 0.284 | 0.044 | 0.045 | ±0.058 | 0.288 |
| randomized multiband framed :: album-5 | 55 | 41.4–315.1 framed bits/min | +0.74 | logistic | `AUC = 0.5+0.5/(1+exp(-(2.02777+2.268*z))), z=(x-109.145)/70.5941` | 0.403 | 0.112 | 0.118 | ±0.224 | 0.388 |
| randomized multiband framed :: segment | 55 | 41.4–315.1 framed bits/min | +0.65 | power | `AUC = 0.5+0.00553567*x^0.611139` | 0.476 | 0.038 | 0.039 | ±0.058 | 0.477 |
| randomized multiband order :: album-5 | 55 | 2–16 filter order | -0.07 | logistic | `AUC = 0.5+0.5/(1+exp(-(1.12877+-0.247257*z))), z=(x-11.2364)/2.73671` | 0.018 | 0.144 | 0.148 | ±0.254 | 0.018 |
| randomized multiband order :: segment | 55 | 2–16 filter order | -0.04 | power | `AUC = 0.5+0.0769069*x^0.0815711` | 0.004 | 0.052 | 0.053 | ±0.073 | 0.028 |
| win15-fill darthvader fill :: album-5 | 6 | 0.06624–0.7262 fill fraction | +1.00 | power | `AUC = 0.5+0.3387*x^0.561402` | 0.965 | 0.015 | 0.022 | ±0.030 | 0.954 |
| win15-fill darthvader fill :: segment | 6 | 0.06624–0.7262 fill fraction | +0.94 | quadratic | `AUC = -0.166678*x^2 + 0.212807*x + 0.49244` | 0.993 | 0.002 | 0.003 | ±0.004 | 0.993 |
| win15-fill darthvader framed :: album-5 | 6 | 54.39–583.5 framed bits/min | +1.00 | power | `AUC = 0.5+0.00762516*x^0.566592` | 0.964 | 0.015 | 0.022 | ±0.030 | 0.953 |
| win15-fill darthvader framed :: segment | 6 | 54.39–583.5 framed bits/min | +0.94 | quadratic | `AUC = -2.50737e-07*x^2 + 0.000260795*x + 0.492321` | 0.993 | 0.002 | 0.003 | ±0.004 | 0.993 |
| win15-fill darthvader_perchan fill :: album-5 | 6 | 0.06965–0.7642 fill fraction | +1.00 | logistic | `AUC = 0.5+0.5/(1+exp(-(1.24256+2.35277*z))), z=(x-0.355676)/0.251547` | 0.967 | 0.029 | 0.047 | ±0.067 | 0.981 |
| win15-fill darthvader_perchan fill :: segment | 6 | 0.06965–0.7642 fill fraction | +1.00 | linear | `AUC = 0.27798*x + 0.494476` | 0.999 | 0.003 | 0.004 | ±0.006 | 0.999 |
| win15-fill darthvader_perchan framed :: album-5 | 6 | 108.8–1167 framed bits/min | +1.00 | logistic | `AUC = 0.5+0.5/(1+exp(-(1.21545+2.30937*z))), z=(x-551.061)/385.749` | 0.967 | 0.029 | 0.047 | ±0.067 | 0.982 |
| win15-fill darthvader_perchan framed :: segment | 6 | 108.8–1167 framed bits/min | +1.00 | linear | `AUC = 0.000181241*x + 0.493472` | 0.998 | 0.003 | 0.005 | ±0.006 | 0.998 |
| win15-fill fix32 fill :: album-5 | 6 | 0.06624–0.7262 fill fraction | +0.94 | power | `AUC = 0.5+0.276972*x^0.503872` | 0.855 | 0.025 | 0.035 | ±0.056 | 0.832 |
| win15-fill fix32 fill :: segment | 6 | 0.06624–0.7262 fill fraction | +1.00 | power | `AUC = 0.5+0.0783962*x^0.70614` | 0.974 | 0.003 | 0.005 | ±0.007 | 0.980 |
| win15-fill fix32 framed :: album-5 | 6 | 54.39–583.5 framed bits/min | +0.94 | power | `AUC = 0.5+0.00922392*x^0.508053` | 0.854 | 0.025 | 0.036 | ±0.056 | 0.831 |
| win15-fill fix32 framed :: segment | 6 | 54.39–583.5 framed bits/min | +1.00 | power | `AUC = 0.5+0.000647749*x^0.716808` | 0.977 | 0.003 | 0.005 | ±0.006 | 0.980 |
| win15-fill fix32_perchan fill :: album-5 | 6 | 0.06965–0.7642 fill fraction | +1.00 | power | `AUC = 0.5+0.554424*x^0.53598` | 0.934 | 0.035 | 0.050 | ±0.059 | 0.964 |
| win15-fill fix32_perchan fill :: segment | 6 | 0.06965–0.7642 fill fraction | +1.00 | power | `AUC = 0.5+0.221537*x^0.878704` | 0.984 | 0.007 | 0.013 | ±0.019 | 0.984 |
| win15-fill fix32_perchan framed :: album-5 | 6 | 108.8–1167 framed bits/min | +1.00 | power | `AUC = 0.5+0.0103773*x^0.542279` | 0.936 | 0.034 | 0.048 | ±0.058 | 0.965 |
| win15-fill fix32_perchan framed :: segment | 6 | 108.8–1167 framed bits/min | +1.00 | power | `AUC = 0.5+0.000321394*x^0.890961` | 0.982 | 0.008 | 0.014 | ±0.020 | 0.981 |
| win15-fill lukeskywalker1 fill :: album-5 | 6 | 0.08438–0.8856 fill fraction | +1.00 | linear | `AUC = 0.473217*x + 0.514309` | 0.954 | 0.030 | 0.045 | ±0.062 | 0.955 |
| win15-fill lukeskywalker1 fill :: segment | 6 | 0.08438–0.8856 fill fraction | +0.94 | logistic | `AUC = 0.5+0.5/(1+exp(-(-2.42924+0.927482*z))), z=(x-0.422603)/0.292578` | 0.936 | 0.011 | 0.025 | ±0.039 | 0.931 |
| win15-fill lukeskywalker1 framed :: album-5 | 6 | 54.86–563.5 framed bits/min | +1.00 | linear | `AUC = 0.000737023*x + 0.513029` | 0.949 | 0.032 | 0.049 | ±0.071 | 0.950 |
| win15-fill lukeskywalker1 framed :: segment | 6 | 54.86–563.5 framed bits/min | +0.94 | logistic | `AUC = 0.5+0.5/(1+exp(-(-2.44058+0.941027*z))), z=(x-273.075)/187.356` | 0.923 | 0.013 | 0.027 | ±0.043 | 0.919 |
| win15-fill sith_perchan fill :: album-5 | 5 | 0.1045–0.8508 fill fraction | +0.90 | logistic | `AUC = 0.5+0.5/(1+exp(-(0.0331552+1.70152*z))), z=(x-0.407077)/0.277735` | 0.970 | 0.027 | 0.042 | ±0.057 | 0.976 |
| win15-fill sith_perchan fill :: segment | 6 | 0.1045–0.9177 fill fraction | +0.83 | power | `AUC = 0.5+0.101523*x^0.635916` | 0.524 | 0.029 | 0.047 | ±0.072 | 0.788 |
| win15-fill sith_perchan framed :: album-5 | 5 | 108.8–853.8 framed bits/min | +0.90 | logistic | `AUC = 0.5+0.5/(1+exp(-(-0.00116556+1.65236*z))), z=(x-417.323)/279.032` | 0.973 | 0.026 | 0.040 | ±0.056 | 0.976 |
| win15-fill sith_perchan framed :: segment | 6 | 108.8–1025 framed bits/min | +0.83 | power | `AUC = 0.5+0.00178088*x^0.575862` | 0.477 | 0.030 | 0.053 | ±0.080 | 0.874 |
| window-break sith 18B :: album-5 | 6 | 15–65 window ms | +0.83 | logistic | `AUC = 0.5+0.5/(1+exp(-(-1.36429+0.688029*z))), z=(x-38.3333)/16.2447` | 0.782 | 0.030 | 0.046 | ±0.066 | 0.825 |
| window-break sith 18B :: segment | 6 | 15–65 window ms | +0.71 | logistic | `AUC = 0.5+0.5/(1+exp(-(-3.05315+0.46296*z))), z=(x-38.3333)/16.2447` | 0.791 | 0.006 | 0.008 | ±0.012 | 0.830 |

## Model-family comparison (selected)

| Series | Linear R²/LOO | Quadratic R²/LOO | Logistic R²/LOO | Power R²/LOO |
|---|---|---|---|---|
| win15-fill darthvader framed :: segment | 0.896/0.012 | 0.993/0.003 | 0.786/0.019 | 0.932/0.010 |
| win15-fill darthvader framed :: album-5 | 0.937/0.030 | 0.953/0.049 | 0.914/0.032 | 0.964/0.022 |
| win15-fill fix32 framed :: album-5 | 0.808/0.041 | 0.831/0.061 | 0.781/0.043 | 0.854/0.036 |
| randomized multiband framed :: segment | 0.470/0.039 | 0.477/0.039 | 0.453/0.040 | 0.476/0.039 |
| randomized multiband framed :: album-5 | 0.308/0.125 | 0.388/0.118 | 0.403/0.118 | 0.356/0.120 |
| randomized dynamics framed :: album-5 | 0.096/0.115 | 0.125/0.125 | 0.093/0.115 | 0.122/0.113 |
| randomized multiband chaff-frac :: segment | 0.171/0.049 | 0.282/0.046 | 0.152/0.049 | 0.201/0.048 |
| chaff sith frac-of-current :: segment | 0.174/0.018 | 0.574/0.022 | 0.161/0.019 | — |
| chaff sith frac-of-current :: album-5 | 0.001/0.083 | 0.493/0.096 | 0.001/0.083 | — |
| window-break sith 18B :: segment | 0.696/0.010 | 0.830/0.009 | 0.791/0.008 | 0.699/0.011 |
| window-break sith 18B :: album-5 | 0.697/0.053 | 0.825/0.057 | 0.782/0.046 | 0.723/0.057 |
| filter-order width12 :: album-5 | 0.798/0.159 | 0.996/0.079 | 0.989/0.046 | 0.943/0.064 |
| randomized dynamics density :: album-5 | 0.010/0.120 | 0.180/0.112 | 0.011/0.121 | 0.039/0.119 |
| randomized multiband bands :: segment | 0.001/0.054 | 0.042/0.054 | 0.001/0.054 | 0.004/0.054 |

## Cross-validation: predicting unseen profiles

Multivariate ridge models on randomized profiles (features: log framed rate, fill, log window, density, chaff, matrix/bands/order; quadratic variant adds squares + framed×fill, framed×window), repeated 5-fold CV (20 repeats):

| Model | n | CV RMSE | CV MAE | PI90 | Outcome SD |
|---|---:|---:|---:|---:|---:|
| dynamics segment linear-features | 31 | 0.032 | 0.026 | ±0.048 | 0.030 |
| dynamics album-5 linear-features | 31 | 0.130 | 0.110 | ±0.186 | 0.113 |
| dynamics segment quadratic-features | 31 | 0.030 | 0.025 | ±0.048 | 0.030 |
| dynamics album-5 quadratic-features | 31 | 0.125 | 0.107 | ±0.178 | 0.113 |
| multiband segment linear-features | 55 | 0.037 | 0.029 | ±0.055 | 0.052 |
| multiband album-5 linear-features | 55 | 0.109 | 0.085 | ±0.165 | 0.146 |
| multiband segment quadratic-features | 55 | 0.037 | 0.028 | ±0.052 | 0.052 |
| multiband album-5 quadratic-features | 55 | 0.109 | 0.085 | ±0.170 | 0.146 |

Class LOO (predicted segment+album → A–E thresholds): dynamics exact 23%, within-one 77%; multiband exact 51%, within-one 78%.

Group holdout (framed-rate equations):

| Holdout | Model | Segment RMSE | Album RMSE | Album PI90 |
|---|---|---:|---:|---:|
| leave-one-scheme-out win15-fill | linear | 0.017 | 0.059 | ±0.090 |
| leave-one-scheme-out win15-fill | quadratic | 0.018 | 0.053 | ±0.081 |
| leave-one-scheme-out win15-fill | power | 0.018 | 0.053 | ±0.083 |
| leave-one-scheme-out win15-fill | logistic | 0.021 | 0.054 | ±0.093 |
| leave-one-window-out payload-fill | linear | 0.018 | 0.132 | ±0.178 |
| leave-one-window-out payload-fill | quadratic | 0.019 | 0.142 | ±0.202 |
| leave-one-window-out payload-fill | power | 0.018 | 0.135 | ±0.184 |
| leave-one-window-out payload-fill | logistic | 0.018 | 0.135 | ±0.190 |

## Interpretation

- **Framed rate / fill:** the reproducible parabola. Inside one scheme, segment AUC rises smoothly, slightly concave (power exponent ≈0.5–0.9 for album, quadratic segment fits R²>0.98 at win15). This is the dilution law: excess AUC grows sublinearly with framed bits/min until aggregation saturates toward 1.
- **Chaff:** interior optimum is real but shallow in sith (segment quadratic R²=0.574, album 0.493, n=6; LOO album ±0.132) and clearer as harm in randomized multiband (chaff-frac segment quadratic R²=0.282, ρ=+0.50 — more chaff, worse). Do not use chaff equations for prediction; use them as sign/shape evidence.
- **Window:** at fixed 18 B, smaller window = stealthier (segment logistic R²=0.791, album 0.782, n=6), saturating — logistic beats parabola out-of-sample (LOO segment 0.008 vs quadratic worse). No equation here licenses extrapolation below 7.5 ms or above 50 ms.
- **Density:** album shows the predicted U (quadratic R²=0.180 randomized dynamics, minimum near density 2–3); segment flat. Weak, noisy — density 2 remains a design rule, not a fitted optimum.
- **Bands/order:** essentially no univariate law (bands segment R²≤0.042, order R²≤0.028 randomized; filter-order series n=4–6, album swings are resampling noise). Bands buy slots, order buys function; neither buys predictable stealth.
- **Reproducibility limits:** single draws per randomized config; album-5 from 5-of-6/18-track resampling is intrinsically noisy; worst-classifier folding biases AUC upward near chance; equations inherit carrier set, adversary suite, and geometry. Coefficients will move with a stronger adversary (CNN unmeasured) — the *shape* (sublinear framed-rate rise, album-first break, chaff interior optimum, window saturation) is the reproducible part, not the third decimal.


## Per-file dynamics tolerance (hierarchical, 2026-12-18)

Question: exactly what is the relationship once each file's own dynamics differ — i.e. per-carrier coefficients and the tolerance for a *new* file?

**Attribution / prior call:** Tess LaCoell saw and called this relationship before the per-file calibration test was run: the coefficients should let a new set of carriers be predicted within standard deviation, and if measured values fall within the SD — specifically within ±2 SD — the relationship has real predictability. The held-out calibration below bore that out: **68.0% within ±1 SD and 95.9% within ±2 SD**.

Method: per-track worst-classifier folded segment AUC (18 carriers; win15 fill 6 schemes × 6 payloads, plus sith payload-fill windows 7.5–35 ms). Whole-track per-file AUC is degenerate (single pair: 0/0.5/1) and excluded. Model per scheme: `log(AUC-0.5+0.005) = alpha_i + beta_i*log(framed_bits_per_min/x0)`, i.e. `AUC_i(x) = 0.5 - 0.005 + exp(alpha_i)*(x/x0)^beta_i`, with per-carrier (alpha_i,beta_i), empirical partial pooling toward the population, leave-one-carrier-out (LOCO) prediction for a new file, known-carrier leave-one-level-out, and 1-point calibration. Carrier features measured from the clean files: crest factor, RMS/peak, 15 ms window peak-ratio distribution (SD/IQR/entropy/near-unity/sign balance), spectral centroid/bandwidth/rolloff/flatness/entropy, stereo width/correlation, side/mid log-ratio SD/IQR. Full data: `percarrier-results.json`, script `percarrier_hierarchical.py`, graphs `graphs/percarrier-curves.png`, `graphs/percarrier-pred-vs-meas.png`, `graphs/percarrier-residual-sd.png`.

| Group | n | x0 framed/min | excess at x0 | beta mean±SD (per file) | alpha SD | LOCO RMSE | LOCO PI90 | known-file LOLO RMSE | 1-pt cal RMSE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| win15-darthvader-seg30 | 106 | 238 | 0.090 | 0.49±0.35 | 0.34 | 0.066 | ±0.097 | 0.045 | 0.071 |
| win15-fix32-seg30 | 106 | 238 | 0.095 | 0.48±0.25 | 0.34 | 0.059 | ±0.099 | 0.061 | 0.061 |
| win15-lukeskywalker1-seg30 | 94 | 185 | 0.089 | 0.61±0.23 | 0.39 | 0.065 | ±0.107 | 0.055 | 0.069 |
| win15-darthvader_perchan-seg30 | 106 | 476 | 0.132 | 0.64±0.20 | 0.33 | 0.074 | ±0.120 | 0.059 | 0.072 |
| win15-fix32_perchan-seg30 | 106 | 476 | 0.133 | 0.64±0.23 | 0.26 | 0.069 | ±0.109 | 0.062 | 0.071 |
| win15-sith_perchan-seg30 | 87 | 324 | 0.106 | 0.68±0.35 | 0.33 | 0.072 | ±0.121 | 0.087 | 0.079 |
| sith-win7.5-seg30 | 72 | 135 | 0.062 | 0.41±0.42 | 0.41 | 0.045 | ±0.063 | 0.066 | 0.043 |
| sith-win10-seg30 | 72 | 135 | 0.060 | 0.36±0.44 | 0.37 | 0.048 | ±0.071 | 0.079 | 0.052 |
| sith-win15-seg30 | 54 | 166 | 0.081 | 0.48±0.53 | 0.33 | 0.059 | ±0.088 | — | 0.064 |
| sith-win25-seg30 | 47 | 155 | 0.095 | 0.27±0.38 | 0.33 | 0.051 | ±0.080 | — | 0.055 |
| sith-win35-seg30 | 35 | 131 | 0.091 | 0.69±0.00 | 0.00 | 0.042 | ±0.054 | — | 0.033 |

**Exact relationship, with tolerance.** The population exponent is consistently beta ≈ 0.48–0.68 (single-lane dynamics ≈0.48–0.49, width ≈0.61, per-channel ≈0.64–0.68): excess segment AUC grows as roughly the square root of framed rate, per file as in aggregate. Per-file alpha SD ≈0.26–0.39 in log space means a new file's excess AUC at fixed framed rate varies by a factor of about exp(±0.33) ≈ ×/÷1.4 (1 SD) around the population curve before measurement noise. Beta SD 0.21–0.36 is mostly estimation noise from 6 coarse per-file points (partial-pooling tau_beta ≈0 for win15 groups); the data do not establish real per-file exponent differences at win15.

**Why per-file tolerance is wide while aggregate equations are tight.** Per-file segment AUC is computed from ~4–9 segment pairs and then max-folded over 4 classifiers, so its sampling noise alone is SD ≈0.05–0.08. LOCO RMSE for a new file is therefore 0.059–0.074 (win15 schemes), PI90 ±0.10–0.12 — versus ±0.004 for the 18-carrier aggregate darthvader curve. The aggregate equation is exact about the *mean file*; no equation can make a single file's measured segment AUC that precise. Known-file leave-one-level-out improves RMSE only modestly (0.045–0.087), and 1-point calibration at the lowest payload does not beat the population equation (calibration point is itself noise-dominated).

**Normalization.** Framed bits/min and fill are equivalent within a scheme (LOCO RMSE within 0.001); both beat raw payload bytes (worse by 0.006–0.015) because duration/capacity normalization is real. Null amplitude is comparable for width/per-channel (lukeskywalker 0.061 vs 0.065 framed; sith_perchan 0.067 vs 0.072) but worse for single-lane dynamics — null is a useful covariate, not the driver.

**Residual SD map and calibration.** LOCO residual SD overall 0.061 AUC (n=885, bias +0.013 from log/folding; bias-correct before use). By payload: 18 B: 0.035, 36 B: 0.043, 72 B: 0.047, 144 B: 0.060, 216 B: 0.080, 288 B: 0.081, 432 B: 0.094, 576 B: 0.108. By scheme/window SD ranges 0.042 (sith win35) to 0.072 (per-channel win15). By carrier SD ranges 0.034 (midnightride-master) to 0.085 (neon-funeral-avolition), with carrier biases -0.014 to +0.061 — some files are systematically more detectable than the population curve at every payload.

Hypothesized SD law `sigma(x)=sqrt(0.021^2+(0.0032*sqrt(x))^2)`, x=framed bits/min (sigma = 0.032 at 54, 0.060 at 308, 0.080 at 583, 0.111 at 1167 framed bits/min), calibrates well on held-out carriers: 68.0% within ±1 SD (expected 68.3%), 95.9% within ±2 SD (expected 95.4%), z SD 1.00. Residuals are right-skewed (z median -0.22, 95th percentile 1.85) from the folding floor at AUC 0.5. A constant global sigma is miscalibrated by payload (too wide at low payload, too narrow at high); the sqrt-rate SD law is the reproducible tolerance statement. Predicted-vs-measured scatter with ±1/2 SD bands: `graphs/percarrier-pred-vs-meas.png`.

**Residual drivers.** Duration is the strongest alpha correlate (Spearman -0.60 darthvader, -0.69 fix32): longer files are stealthier at fixed framed rate, consistent with dilution over more segments and finer AUC granularity. Side/mid log-ratio spread correlates negatively with alpha for fix32 (-0.60 IQR) and crest factor for lukeskywalker (-0.60). But multivariate carrier-feature models do not predict a new file's alpha out-of-sample except fix32 (LOCO skill 0.42; darthvader/lukeskywalker/sith-win15 skill ≤0). With n=18 carriers and ~20 features, feature equations are hypothesis-generating only; duration is the one driver consistent across schemes.

**Bottom line per file:** `AUC_new(x) ≈ 0.5 + a_scheme*(x/x0)^beta_scheme + 0.013 ± sigma(x)`, a≈0.09–0.13 excess at x0, beta≈0.5–0.68, sigma(x) as above — a tolerance band, not a point prediction. Certifying a specific file still requires measuring it; the equation tells you the band it should land in and flags files outside ±2 SD as genuinely different dynamics.


## Relation to the square root law literature

The near-1/2 exponents above are not floating free of prior theory.
They sit in the square-root-law family documented in
`references.md`: Ker's batch steganography / pooled steganalysis
(2006), Filler/Ker/Fridrich's Markov-cover square root law (2009),
Filler/Fridrich's Fisher-information capacity result (2009),
Ker et al.'s laboratory-to-real-world synthesis (2013), Ker's
theory-to-practice extension (2017), and Dworetzky/Fridrich's bag
gain explanation (2023).

Notation must be kept separate. In the literature, beta usually
means embedding/change rate. In our per-file equation,
`AUC_i(x) = 0.495 + exp(alpha_i)*(x/x0)^beta_i`, beta_i is a fitted
exponent and x is framed bits/min. Same Greek letter, different
variable.

The theorem form is: for cover size n, embedding rate beta_lit,
total payload m = n*beta_lit, and Fisher information rate I,
detectability is governed to leading order by

```text
D_KL ~ (1/2) * n * beta_lit^2 * I
deflection d^2 ~ n * beta_lit^2 * I = I * m^2 / n
```

Fixed detectability therefore requires `n*beta_lit^2*I` constant,
so secure total payload scales as `m ~ sqrt(n/I)`: the square root
law, with root rate approximately `1/sqrt(I)`. Album aggregation is
the pooled version: pooling B tracks multiplies the evidence term
by roughly B at fixed per-track rate, so a segment-level signal too
weak to call can become album-detectable; equivalently, secure
payload across a bag grows only as sqrt(B) in the ideal model, not
linearly with the number of tracks. Bag gain is the finite,
detector-dependent non-monotonicity before that asymptotic pooling
term dominates: spreading a fixed rate over more covers can first
reduce pooled detectability, then aggregation wins.

Our measured mapping is empirical and local:

- Single-lane dynamics beta ~= 0.48-0.49 (darthvader 0.49, fix32
  0.48), width ~= 0.61, per-channel ~= 0.64-0.68. The dynamics
  exponent is near 1/2; the others are sublinear but steeper,
  consistent with less effective dilution / stronger pooled leak.
- Album AUC breaking before segment AUC is the pooled-steganalysis
  prediction, not an anomaly.
- Smaller windows at fixed payload improving stealth is dilution:
  more decisions n for the same payload m lowers beta_lit = m/n
  and therefore lowers `I*m^2/n`, until window geometry, repair
  coupling, or aggregation changes I_eff.
- Coefficients are Fisher/root-rate-like, not universal. Alpha/a
  absorbs scheme geometry, sign-preservation fixes, adversary
  feature/classifier efficiency, and carrier dynamics. Per-file
  alpha SD ~0.26-0.39 log units (excess AUC x/div ~1.4 at 1 SD) is
  the measured carrier-to-carrier variation in that effective
  coefficient.
- Residual SD following `sigma(x)=sqrt(0.021^2+(0.0032*sqrt(x))^2)`
  is a tolerance law for our measurement protocol, calibrated
  68.0% within +/-1 SD and 95.9% within +/-2 SD on held-out
  carriers. It should not be conflated with the capacity theorem;
  it is the empirical scatter around the local equation.

Bound on the claim: the fitted beta ~= 0.48-0.49 is an AUC-response
exponent versus framed rate at fixed window/carrier set/adversary
suite. It is consistent with square-root-law shape and mechanism,
but it is not by itself a proof of the asymptotic theorem, whose
scaling variable is payload versus cover size. The reproducible
statement is narrower and stronger for being narrower: shape and
aggregation behavior match prior theory; coefficients and tolerance
are measured here and remain scheme-, adversary-, and
carrier-scoped.

## Bottom line

The math is reproducible as *shape + local equation*: within-scheme framed-rate curves predict segment AUC to ±0.01 and album to ±0.03–0.06. It is not reproducible as a universal profile predictor: across randomized parameters, album PI90 ≈ ±0.17 and exact-class accuracy ≤51%. Screen with equations, certify by measurement.


## Prospective validation (2026-12-18)

Equations/SD above were locked before measuring win15 darthvader/fix32/sith at 36/72/144/216 B on 6 held-out corpus carriers (fitting used 18 confirm+repro carriers). Segment MAE 0.013 AUC, coverage 5/12 within +/-1 SD and 7/12 within +/-2 SD. Album-5 MAE 0.097 AUC, coverage 2/11 within +/-1 SD and 3/11 within +/-2 SD, measured above prediction in 9/11 cells; exact seg+album class 2/12. The fitted shapes screen; the LOO SD bands do not transfer across carrier sets/protocol (album-5 was 5-of-6 here vs 5-of-18 in fitting). Prospective album SD ~0.10 AUC. Full report: PROSPECTIVE-VALIDATION-2026-12-18.md, graph graphs/prospective-pred-vs-meas.png.

Widened-band recalibration (post-hoc, in-sample on the prospective
set): album needs k ~= 4 widening of the locked SD to restore
nominal coverage (k thresholds 3.99 for 68.3% at +/-1k SD, 3.90
for 95.4% at +/-2k SD; k=4 coverage 72.7% / 100%), but +/-2k SD
is then +/-0.18-0.29 AUC, wider than a stealth class. Segment has
no single k (thresholds 3.65 / 5.91; per-scheme RMS-z k:
darthvader 8.86, fix32 2.30, sith 0.52). Bias-corrected
recalibrated sigma: segment -0.0098 +/- 0.0139, album +0.0759 +/-
0.0820; bias-corrected sigma laws segment
sqrt(0.0120^2+(0.00041*sqrt(x))^2), album
sqrt(0.0466^2+(0.00412*sqrt(x))^2). The shift is coefficient
variance, not exponent change: measured/predicted excess-AUC
geomean 0.72 segment / 1.48 album, album above segment in 11/11
cells -- inside bag-gain/square-root-law shape bounds, outside
point-prediction bounds. Detail: PROSPECTIVE-VALIDATION-2026-12-18.md.

## Extra-credit hypothesis: minimum-deflection costs (untested)

**Status: untested future work; no implementation or measurement is
claimed.** This section states how the hypothesis would enter the
equations above if it were built and measured later.

In deflection form, the literature model used in this report is
`d^2 ~ I * m^2 / n`, where `m` is total payload, `n` is the number of
available decisions/covers, and `I` is an effective Fisher-information
rate. The measured dynamics exponent beta ~= 0.48-0.49 and the
album-first break are consistent with that shape. A
minimum-deflection sender would try to reduce `I_eff`, not repeal the
square-root shape: assign per-frame/bin costs `rho_i`, route payload
with STCs or polar codes to minimize `sum rho_i`, give low cost to
spectrally flat / phase-chaotic / dense transient material, high cost
to predictable tonal or smooth frames, and near-infinite cost to
silence, decay tails, and sparse passages. Stereo costs would be
coupled across channels/mid-side, and cost terms would target
time-domain residual/Markov statistics, mel-cepstral envelope
derivatives, phase/sub-band correlation, and local spectrogram
texture variance.

Translated into this report's empirical equation, success would look
like a smaller coefficient/alpha at the same framed rate `x`, a
downward shift of segment and album curves, and higher
capacity-at-class, with beta remaining near 1/2 unless new data show
otherwise. It would not by itself justify narrower prospective SD
bands. Those bands failed transfer once already: segment coverage was
5/12 within +/-1 SD and album 2/11, with album widening k ~= 4 needed
post-hoc. A cost model earns narrower bands only by predicting
held-out carriers prospectively, with locked costs and locked
equations before measurement.

Measured support is indirect: framed rate drove AUC, dilution helped,
album aggregation bound stealth, per-file alpha varied by about
x/div 1.4 at 1 SD, duration drove residuals, sparse carriers were
frame-starved, per-channel fills leaked more at equal total payload,
and excess chaff degraded stealth. Measured bounds are equally
direct: spectral flatness/phase chaos were not fitted covariates;
MFCC and data-rich CNN adversaries are unmeasured; ABX is unmeasured;
clustering into transients could worsen max-segment/local detection;
and detector-informed costs can overfit the known suite. The existing
(3,2) matrix syndrome embedding is not STC routing and should not be
described as such.

A decisive test would lock the cost function, compare uniform keyed
allocation, psychoacoustic-cost allocation, and minimum-deflection
allocation at identical framed bits/min on fitting and held-out
carriers, then report decode/wrong-key, embed fit, null, full stealth
vector (segment/whole/max-segment/album/transfer/unknown-geometry),
MFCC/CNN adversaries if available, ABX, capacity-at-class, and
prospective SD coverage. Until then, equations screen, measurements
certify, and this remains a hypothesis.
