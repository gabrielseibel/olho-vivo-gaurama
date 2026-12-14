#!/usr/bin/env python3
"""Sondagem do Portal da Transparência de Nonoai/RS (Sinsoft, ASP.NET WebForms), para o projeto Olho Vivo Nonoai.

Salva só a ESTRUTURA: formulários, campos, botões, cabeçalhos de tabelas e até 3 linhas de amostra
(CPF mascarado). Nada de listas completas aqui. Também tenta o botão "Dados abertos por API".
"""
import http.cookiejar, json, os, re, ssl, time, urllib.parse, urllib.request
from bs4 import BeautifulSoup

BASE = 'https://sistema.sinsoft.com.br/portal.nonoai-rs/'
OUT = 'coleta/nonoai'
UA = 'Mozilla/5.0 (X11; Linux x86_64) OlhoVivo/1.0 (+https://github.com/gabrielseibel)'
CPF = re.compile(r'\b(\d{3})[.\s]?(\d{3})[.\s]?(\d{3})-?(\d{2})\b')
os.makedirs(OUT, exist_ok=True)
LOG = open(f'{OUT}/log.txt', 'w', encoding='utf-8')


def log(*a):
    m = ' '.join(str(x) for x in a)
    print(m, flush=True)
    LOG.write(m + '\n')


masc = lambda t: CPF.sub(lambda m: f'***.{m.group(2)}.{m.group(3)}-**', t)
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), urllib.request.HTTPSHandler(context=ssl.create_default_context()))


def req(pagina, dados=None):
    url = BASE + pagina
    corpo = urllib.parse.urlencode(dados).encode() if dados is not None else None
    h = {'User-Agent': UA, 'Accept': '*/*', 'Accept-Language': 'pt-BR', 'Referer': BASE + 'Inicio.aspx'}
    if corpo:
        h['Content-Type'] = 'application/x-www-form-urlencoded'
    t0 = time.time()
    try:
        with op.open(urllib.request.Request(url, corpo, h), timeout=120) as r:
            b = r.read()
            info = (r.status, r.headers.get('Content-Type', ''), r.headers.get('Content-Disposition', ''))
    except urllib.error.HTTPError as e:
        b, info = e.read(), (e.code, '', '')
    except Exception as e:
        log(f'  ERRO {url}: {e!r}')
        return b'', (0, '', '')
    log(f'  {info[0]} {len(b):>9}b {time.time()-t0:.1f}s {info[1]} {info[2]} {"POST" if corpo else "GET"} {pagina}')
    return b, info


def campos(soup):
    f = soup.find('form')
    d = {}
    for el in f.find_all(['input', 'select', 'textarea']):
        n = el.get('name')
        if not n or el.get('type') in ('submit', 'button', 'image', 'reset', 'file', 'checkbox', 'radio'):
            continue
        if el.name == 'select':
            o = el.find('option', selected=True) or el.find('option')
            d[n] = o.get('value', '') if o else ''
        else:
            d[n] = el.get('value', '')
    return d


def estrutura(html):
    s = BeautifulSoup(html, 'html.parser')
    conteudo = []
    for el in s.find_all(['input', 'select', 'a', 'button']):
        nome = el.get('name') or el.get('id') or ''
        if el.name == 'a' and 'javascript:__doPostBack' not in (el.get('href') or '') and not re.search(r'\.(csv|xls|xml|json|txt|zip)', el.get('href') or '', re.I):
            continue
        if el.name == 'input' and el.get('type') == 'hidden' and not nome.startswith('__'):
            continue
        if nome.startswith('__') and nome not in ('__VIEWSTATE', '__EVENTVALIDATION', '__VIEWSTATEGENERATOR'):
            continue
        d = {'tag': el.name, 'tipo': el.get('type'), 'nome': nome[:90], 'valor': (el.get('value') or '')[:60], 'texto': el.get_text(' ', strip=True)[:60], 'href': (el.get('href') or '')[:160]}
        if el.name == 'select':
            d['opcoes'] = [(o.get('value'), o.get_text(strip=True)[:50]) for o in el.find_all('option')][:40]
        conteudo.append(d)
    tabelas = []
    for t in s.find_all('table'):
        if t.find('table'):
            continue
        linhas = [[masc(c.get_text(' ', strip=True))[:80] for c in tr.find_all(['th', 'td'])] for tr in t.find_all('tr')]
        linhas = [l for l in linhas if any(l)]
        if len(linhas) >= 3 and max(len(l) for l in linhas) >= 3:
            tabelas.append({'id': t.get('id'), 'linhas': len(linhas), 'amostra': linhas[:4]})
    main = s.find(id=re.compile('MainContent')) or s
    links = sorted({(a.get('href') or '')[:160] + ' | ' + a.get_text(' ', strip=True)[:50] for a in main.find_all('a') if a.get('href') and not a.get('href').startswith('#')})
    return {'campos': conteudo, 'tabelas': tabelas[:8], 'links': links[:80], 'texto': masc(' '.join(main.get_text(' ', strip=True).split()))[:2500]}


def resumo_dados(b, info, nome):
    """Para respostas de dados (JSON/XML/CSV): só chaves, contagem e 3 amostras mascaradas."""
    t = b.decode('utf-8', 'replace')
    r = {'status': info[0], 'tipo': info[1], 'disposicao': info[2], 'bytes': len(b), 'inicio': masc(t[:600])}
    try:
        j = json.loads(t)
        def forma(x, prof=0):
            if isinstance(x, dict):
                return {k: forma(v, prof + 1) for k, v in list(x.items())[:40]} if prof < 4 else '{...}'
            if isinstance(x, list):
                return [f'lista com {len(x)} itens', forma(x[0], prof + 1) if x else None]
            return masc(str(x))[:60]
        r['json'] = forma(j)
    except Exception:
        pass
    json.dump(r, open(f'{OUT}/{nome}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


resumo = {}
req('Inicio.aspx')
for pag in ['DadosAbertos.aspx', 'Despesas.aspx', 'Licitacoes.aspx', 'WebPessoal.aspx', 'Diarias.aspx', 'Contratos_Aditivos.aspx', 'pgto_ordem.aspx', 'WebEstagiario.aspx', 'Identificacao.aspx']:
    log(f'== {pag}')
    b, info = req(pag)
    html = b.decode('utf-8', 'replace')
    resumo[pag] = estrutura(html)
    sp = BeautifulSoup(html, 'html.parser')
    main = sp.find(id=re.compile('MainContent')) or sp.body
    # trecho do conteúdo principal + scripts que redirecionam/carregam dados (para entender as grades DevExpress)
    scripts = [masc(x.get_text())[:1500] for x in sp.find_all('script') if re.search(r'location|Callback|aspx|Export|GridView', x.get_text() or '')]
    open(f'{OUT}/{pag}.trecho.html', 'w', encoding='utf-8').write(masc(str(main))[:60000] + '\n<!-- SCRIPTS -->\n' + '\n----\n'.join(scripts)[:20000])
    json.dump(resumo, open(f'{OUT}/estrutura.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    time.sleep(1)

# páginas para onde Despesas redireciona
b, _ = req('Despesas.aspx')
alvos = sorted(set(re.findall(r'''(?:location(?:\.href)?\s*=\s*|url=|window\.open\()['"]?([A-Za-z0-9_./-]+\.aspx[^'" )>]*)''', b.decode('utf-8', 'replace'))))
log('  Despesas redireciona para:', alvos)
for a in alvos[:4]:
    b2, info2 = req(a.lstrip('/'))
    h2 = b2.decode('utf-8', 'replace')
    resumo['redir:' + a] = estrutura(h2)
    sp2 = BeautifulSoup(h2, 'html.parser'); m2 = sp2.find(id=re.compile('MainContent')) or sp2.body
    open(f'{OUT}/redir-{re.sub(r"[^A-Za-z0-9]+", "_", a)[:40]}.trecho.html', 'w', encoding='utf-8').write(masc(str(m2))[:60000])

# botão "Dados abertos por API": POST com o exercício e o botão; guarda o que voltar (só a forma)
log('== Dados abertos: botão')
b, info = req('DadosAbertos.aspx')
s = BeautifulSoup(b.decode('utf-8', 'replace'), 'html.parser')
base = campos(s)
botoes = [el for el in s.find_all(['input', 'a', 'button']) if re.search(r'dados\s*abertos', (el.get('value') or '') + el.get_text(' ', strip=True) + (el.get('id') or ''), re.I) and (el.get('type') in ('submit', 'button', 'image') or el.name in ('a', 'button'))]
log('  botões:', [(el.name, el.get('name'), el.get('id'), (el.get('href') or el.get('onclick') or '')[:120]) for el in botoes])
for k, el in enumerate(botoes[:3]):
    d = dict(base)
    href = el.get('href') or ''
    m = re.search(r"__doPostBack\('([^']*)','([^']*)'\)", href + (el.get('onclick') or ''))
    if m:
        d['__EVENTTARGET'], d['__EVENTARGUMENT'] = m.group(1), m.group(2)
    elif el.get('name'):
        d[el['name']] = el.get('value', '')
        if el.get('type') == 'image':
            d[el['name'] + '.x'] = '10'; d[el['name'] + '.y'] = '10'
    r, info = req('DadosAbertos.aspx', d)
    if 'html' in info[1]:
        resumo[f'DadosAbertos_post{k}'] = estrutura(r.decode('utf-8', 'replace'))
        json.dump(resumo, open(f'{OUT}/estrutura.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        # procura links para a API dentro da resposta
        links = re.findall(r'https?://[^\s"\'<>]+', r.decode('utf-8', 'replace'))
        log('  links na resposta:', sorted(set(l for l in links if 'sinsoft' in l or 'api' in l.lower()))[:30])
    else:
        resumo_dados(r, info, f'dadosabertos-resposta{k}')
log('== API pagamentos-efetuados')
API = 'https://solucoes.sinsoft.com.br/api/pagamentos-efetuados/porAno/{ano}?banco=NONOAI&numero={n}'
for n in (1,):
    url = API.format(ano=2026, n=n)
    corpo = json.dumps({'banco': {'banco': 'NONOAI', 'numero': n}}).encode()
    try:
        with op.open(urllib.request.Request(url, corpo, {'User-Agent': UA, 'Content-Type': 'application/json', 'Accept': 'application/json'}), timeout=180) as r:
            b = r.read(); info = (r.status, r.headers.get('Content-Type', ''), '')
    except urllib.error.HTTPError as e:
        b = e.read(); info = (e.code, '', '')
    except Exception as e:
        log('  ERRO', url, repr(e)); continue
    log(f'  numero={n}: {info[0]} {len(b)} bytes {info[1]}')
    resumo_dados(b, info, f'api-pagamentos-2026-n{n}')
    try:
        j = json.loads(b.decode('utf-8', 'replace'))
        lista = j if isinstance(j, list) else next((v for v in j.values() if isinstance(v, list)), []) if isinstance(j, dict) else []
        amostra = [{k: masc(str(v))[:80] for k, v in x.items()} for x in lista[:3]] if lista and isinstance(lista[0], dict) else lista[:3]
        json.dump({'total': len(lista), 'chaves': list(lista[0].keys()) if lista and isinstance(lista[0], dict) else None, 'amostra': amostra},
                  open(f'{OUT}/api-pagamentos-2026-n{n}-amostra.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception as e:
        log('  não é JSON:', repr(e))
    time.sleep(2)
log('== fim')
