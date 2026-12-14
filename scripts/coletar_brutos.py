#!/usr/bin/env python3
"""Coleta os dados brutos oficiais de Gaurama/RS para conferência (roda no GitHub Actions).

- API sys523 da prefeitura (porta 8181): empenhos e licitações, respeitando 1 chamada/min.
- Páginas públicas do portal (para conferir parâmetros, entidades e opções de exportação).
- TCE-RS (dados.tce.rs.gov.br, CKAN): catálogo de conjuntos de Gaurama e CSVs de despesa.

Privacidade: CPF de pessoa física é mascarado ANTES de salvar (só os 6 dígitos do meio, como no
padrão de divulgação do governo). Nomes de pessoas físicas só ficam em diárias e serviços de PF.
"""
import csv, io, json, os, re, socket, ssl, subprocess, time, urllib.parse, urllib.request

OUT = 'coleta'
HOST, PORT = 'sistema.gaurama.rs.gov.br', 8181
BASE = f'https://{HOST}:{PORT}/sys523'
CKAN = 'https://dados.tce.rs.gov.br/api/3/action'
UA = 'OlhoVivoGaurama/1.0 (+https://github.com/gabrielseibel/olho-vivo-gaurama)'
ANOS = [2026, 2025]
os.makedirs(OUT, exist_ok=True)
LOG = open(f'{OUT}/log.txt', 'w', encoding='utf-8')


def log(*a):
    msg = ' '.join(str(x) for x in a)
    print(msg, flush=True)
    LOG.write(msg + '\n')
    LOG.flush()


def mascarar_cpf(d):
    """'12345678901' -> '00045678900' (aparece como ***.456.789-**)."""
    return '000' + d[3:9] + '00'


# ----------------------------------------------------------------------------- diagnóstico
def diagnostico():
    """Testa DNS + conexão TCP rápida a cada servidor, para saber o que está alcançável daqui."""
    alvos = [(HOST, PORT), (HOST, 443), ('www.gaurama.rs.gov.br', 443), ('portal.gaurama.rs.gov.br', 8090),
             ('dados.tce.rs.gov.br', 443)]
    ok = {}
    for h, p in alvos:
        t0 = time.time()
        try:
            ip = socket.gethostbyname(h)
            with socket.create_connection((h, p), timeout=12):
                pass
            ok[(h, p)] = True
            log(f'  conecta  {h}:{p} ({ip}) em {time.time() - t0:.1f}s')
        except Exception as e:
            ok[(h, p)] = False
            log(f'  FALHA    {h}:{p} :: {e!r} após {time.time() - t0:.1f}s')
    try:
        ip_runner = urllib.request.urlopen('https://api.ipify.org', timeout=10).read().decode()
        log('  IP de saída deste servidor:', ip_runner)
    except Exception:
        pass
    return ok


# ----------------------------------------------------------------------------- TLS
def contexto_tls():
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((HOST, PORT), timeout=25) as s, ctx.wrap_socket(s, server_hostname=HOST) as t:
            log('TLS 8181: ok com as raízes padrão,', t.version())
        return ctx
    except ssl.SSLCertVerificationError as e:
        log('TLS 8181: verificação falhou ->', e.verify_message, '| tentando completar a cadeia pelo AIA')
    except Exception as e:  # rede
        log('TLS 8181: sem conexão ->', repr(e))
        return ctx
    saida = subprocess.run(['bash', '-c', f'echo | openssl s_client -connect {HOST}:{PORT} -servername {HOST} -showcerts 2>/dev/null'],
                           capture_output=True, text=True).stdout
    open(f'{OUT}/tls-cadeia.txt', 'w').write(saida)
    certs = re.findall(r'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----', saida, re.S)
    extras, atual = [], certs[-1] if certs else None
    for _ in range(3):
        if not atual:
            break
        txt = subprocess.run(['openssl', 'x509', '-noout', '-text'], input=atual, capture_output=True, text=True).stdout
        m = re.search(r'CA Issuers - URI:(\S+)', txt)
        if not m:
            break
        der = urllib.request.urlopen(m.group(1), timeout=30).read()
        pem = subprocess.run(['openssl', 'x509', '-inform', 'PEM' if der.startswith(b'-----') else 'DER'], input=der, capture_output=True).stdout.decode()
        if not pem or pem in extras:
            break
        extras.append(pem)
        log('  intermediário obtido de', m.group(1))
        atual = pem
    ctx = ssl.create_default_context()
    if extras:  # usados só para montar o caminho; a raiz continua sendo a do sistema
        ctx.load_verify_locations(cadata='\n'.join(extras))
        open(f'{OUT}/ca-extra.pem', 'w').write('\n'.join(extras))
    return ctx


# ----------------------------------------------------------------------------- HTTP
ultima_sys523 = 0.0


def baixar(url, ctx=None, sys523=False, accept='application/json', tentativas=3, timeout=240):
    global ultima_sys523
    for t in range(1, tentativas + 1):
        if sys523:
            espera = ultima_sys523 + 61 - time.time()
            if espera > 0:
                time.sleep(espera)
            ultima_sys523 = time.time()
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': accept})
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                corpo = r.read()
                log(f'  {r.status} {len(corpo):>9} bytes  {url}')
                return r.status, corpo
        except urllib.error.HTTPError as e:
            corpo = e.read()
            log(f'  HTTP {e.code} {url} :: {corpo[:200]!r}')
            if e.code < 500 and e.code != 429:
                return e.code, corpo
        except Exception as e:
            log(f'  ERRO {url} :: {e!r} (tentativa {t})')
        time.sleep(5 * t)
    return None, b''


def salvar(nome, dados):
    modo = 'wb' if isinstance(dados, bytes) else 'w'
    with open(f'{OUT}/{nome}', modo, **({} if modo == 'wb' else {'encoding': 'utf-8'})) as f:
        f.write(dados)


def json_mascarado(corpo):
    try:
        dados = json.loads(corpo.decode('utf-8-sig'))
    except Exception as e:
        log('  resposta não é JSON:', repr(e), corpo[:300])
        return None
    for r in dados if isinstance(dados, list) else [dados]:
        if isinstance(r, dict):
            for k, v in list(r.items()):
                if 'cpf' in k.lower() and isinstance(v, str):
                    d = re.sub(r'\D', '', v)
                    if len(d) == 11:
                        r[k] = mascarar_cpf(d)
    return dados


# ----------------------------------------------------------------------------- sys523
def coletar_sys523():
    ctx = contexto_tls()
    for pagina in ['dadosPublicos', 'despesas', 'diarias']:
        st, corpo = baixar(f'{BASE}/publico/{pagina}.xhtml', ctx, accept='text/html', tentativas=1, timeout=60)
        if corpo:
            salvar(f'portal-{pagina}.html', corpo)
            texto = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', corpo.decode('utf-8', 'replace')))
            salvar(f'portal-{pagina}.txt', texto)
        time.sleep(3)
    resumo = {}
    for ano in ANOS:
        for ep in ['consultar-empenhos', 'consultar-licitacoes']:
            st, corpo = baixar(f'{BASE}/webresources/api/{ep}?ano={ano}', ctx, sys523=True, tentativas=2, timeout=200)
            dados = json_mascarado(corpo) if st == 200 else None
            if dados is None or dados == []:
                log(f'  {ep} {ano}: vazio ou erro; tentando com entidade=1')
                st, corpo = baixar(f'{BASE}/webresources/api/{ep}?entidade=1&ano={ano}', ctx, sys523=True, tentativas=1, timeout=200)
                dados = json_mascarado(corpo) if st == 200 else None
            if dados is not None:
                salvar(f'sys523-{ep.split("-")[1]}-{ano}.json', json.dumps(dados, ensure_ascii=False))
                lista = dados if isinstance(dados, list) else [dados]
                chaves = sorted({k for r in lista[:200] if isinstance(r, dict) for k in r})
                ents = sorted({r.get('entidade') for r in lista if isinstance(r, dict)}, key=str)
                resumo[f'{ep} {ano}'] = {'registros': len(lista), 'campos': chaves, 'entidades': ents,
                                         'total_valor': round(sum(float(r.get('valor') or 0) for r in lista if isinstance(r, dict)), 2)}
                log(f'  {ep} {ano}: {len(lista)} registros, campos={chaves}, entidades={ents}')
    salvar('sys523-resumo.json', json.dumps(resumo, ensure_ascii=False, indent=1))


# ----------------------------------------------------------------------------- TCE-RS
def mascarar_csv_tce(corpo):
    texto = None
    for enc in ('utf-8-sig', 'latin-1'):
        try:
            texto = corpo.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    primeira = texto.split('\n', 1)[0]
    sep = ';' if primeira.count(';') >= primeira.count(',') else ','
    leitor = csv.reader(io.StringIO(texto), delimiter=sep)
    cab = next(leitor)
    up = [c.upper().strip() for c in cab]
    col_doc = [i for i, c in enumerate(up) if re.search(r'CPF|CNPJ|CGC', c)]
    col_nome = [i for i, c in enumerate(up) if re.search(r'NM_CREDOR|NOME_CREDOR|^CREDOR$|FAVORECIDO|NM_FAVORECIDO', c)]
    col_el = [i for i, c in enumerate(up) if re.search(r'ELEMENTO|RUBRICA|NATUREZA', c)]
    saida = io.StringIO()
    w = csv.writer(saida, delimiter=sep)
    w.writerow(cab)
    n = 0
    for linha in leitor:
        pf = False
        for i in col_doc:
            if i < len(linha):
                d = re.sub(r'\D', '', linha[i])
                if len(d) == 11:
                    linha[i] = mascarar_cpf(d)
                    pf = True
        if pf:
            el = re.sub(r'\D', '', linha[col_el[0]]) if col_el and col_el[0] < len(linha) else ''
            if not (el.startswith('339014') or el.startswith('339036')):
                for i in col_nome:
                    if i < len(linha):
                        linha[i] = 'PESSOA FISICA'
        w.writerow(linha)
        n += 1
    log(f'    {n} linhas, separador "{sep}", colunas: {cab}')
    return saida.getvalue()


def coletar_tce():
    catalogo = []
    for q in ['gaurama', 'GAURAMA despesa', 'GAURAMA licitacon']:
        st, corpo = baixar(f'{CKAN}/package_search?' + urllib.parse.urlencode({'q': q, 'rows': 1000}), accept='application/json')
        if st != 200:
            continue
        try:
            for p in json.loads(corpo)['result']['results']:
                if p['name'] not in {c['name'] for c in catalogo}:
                    catalogo.append({'name': p['name'], 'title': p.get('title'), 'org': (p.get('organization') or {}).get('title'),
                                     'resources': [{'name': r.get('name'), 'format': r.get('format'), 'url': r.get('url'), 'size': r.get('size')}
                                                   for r in p.get('resources', [])]})
        except Exception as e:
            log('  catálogo TCE ilegível:', repr(e), corpo[:300])
    salvar('tce-catalogo.json', json.dumps(catalogo, ensure_ascii=False, indent=1))
    log(f'  TCE: {len(catalogo)} conjuntos com "gaurama"')
    for c in catalogo:
        log('   -', c['title'], '|', ', '.join(f"{r['format']}" for r in c['resources']))
    alvos = [c for c in catalogo if re.search(r'PM DE GAURAMA|PREFEITURA MUNICIPAL DE GAURAMA', c['title'] or '', re.I)
             and re.search(r'despesa', c['title'] or '', re.I) and re.search(r'(2025|2026)', c['title'] or '')]
    for c in alvos:
        ano = re.search(r'(2025|2026)', c['title']).group(1)
        for r in c['resources']:
            if (r['format'] or '').upper() != 'CSV':
                continue
            st, corpo = baixar(r['url'], accept='text/csv,*/*', timeout=300)
            if st == 200 and corpo:
                nome = re.sub(r'[^a-z0-9]+', '-', (r['name'] or c['name']).lower()).strip('-')
                salvar(f'tce-{ano}-{nome}.csv', mascarar_csv_tce(corpo))


if __name__ == '__main__':
    log('== diagnóstico de conexão ==')
    ok = diagnostico()
    log('== TCE-RS ==')
    if ok.get(('dados.tce.rs.gov.br', 443)):
        try:
            coletar_tce()
        except Exception as e:
            log('falha TCE:', repr(e))
    else:
        log('  pulado: sem conexão com dados.tce.rs.gov.br')
    log('== sys523 (prefeitura) ==')
    if ok.get((HOST, PORT)):
        try:
            coletar_sys523()
        except Exception as e:
            log('falha sys523:', repr(e))
    else:
        log(f'  pulado: a porta {PORT} de {HOST} não aceita conexão a partir deste servidor')
    log('== fim ==')
