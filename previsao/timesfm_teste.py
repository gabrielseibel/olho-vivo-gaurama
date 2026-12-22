import json, numpy as np, timesfm
D = json.load(open('previsao/series.json'))
m = timesfm.TimesFM_2p5_200M_torch.from_pretrained('google/timesfm-2.5-200m-pytorch', torch_compile=False)
m.compile(timesfm.ForecastConfig(max_context=128, max_horizon=128, normalize_inputs=True, per_core_batch_size=16, use_continuous_quantile_head=True, fix_quantile_crossing=True, infer_is_positive=True))
ano0 = {'reg': 2020, 'tot': 2020, 'fol': 2024}
for k, ini in (('reg', 60), ('tot', 60), ('fol', 13)):   # testa de 2025-01 em diante (folha: 2025-02)
    y = [D[k][x] for x in sorted(D[k])]
    for H in (1, 6):
        o = list(range(ini, len(y) - H + 1))
        p, _ = m.forecast(horizon=H, inputs=[np.array(y[:t], dtype=np.float32) for t in o])
        r = np.array([y[t:t+H] for t in o])
        print(k, 'h', H, 'n', len(o), 'erro %.1f%%' % (100 * np.abs(p[:, :H] - r).sum() / r.sum()))
