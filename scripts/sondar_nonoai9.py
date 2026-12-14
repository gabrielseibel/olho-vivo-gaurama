import urllib.request, ssl, time, json
for u in ['https://sistema.sinsoft.com.br/portal.nonoai-rs/Inicio.aspx', 'https://sistema.sinsoft.com.br/portal.nonoai-rs/Emp_Empresas.aspx', 'https://www.nonoai.rs.gov.br/']:
    t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 OlhoVivo'}), timeout=60) as r:
            b = r.read(); print(r.status, len(b), f'{time.time()-t:.1f}s', u)
    except Exception as e:
        body = getattr(e, 'read', lambda: b'')()[:300]
        print('ERRO', repr(e)[:120], f'{time.time()-t:.1f}s', u, body)
try:
    req = urllib.request.Request('https://solucoes.sinsoft.com.br/api/pagamentos-efetuados/porAno/2025?banco=NONOAI&numero=1', json.dumps({'banco': {'banco': 'NONOAI', 'numero': 1}}).encode(), {'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=120) as r: print('API', r.status, len(r.read()))
except Exception as e: print('API ERRO', e)
