#!/usr/bin/env python3
"""Coleta as páginas de Recursos Humanos do portal de Gaurama (roda no GitHub Actions).

Páginas: Relação de Servidores/Remunerações, Remuneração com Funções Gratificadas,
Salários por Cargo e Estagiários. São páginas JSF/PrimeFaces: abre cada uma, salva o HTML,
descreve formulários e botões e tenta a consulta (POST normal e AJAX) para ver a tabela.

Privacidade: qualquer CPF que aparecer é mascarado antes de salvar.
"""
import http.cookiejar, json, os, re, ssl, time, urllib.parse, urllib.request
from bs4 import BeautifulSoup

OUT = 'coleta/rh'
BASE = 'https://sistema.gaurama.rs.gov.br:8181/sys523/publico'
UA = 'Mozilla/5.0 (X11; Linux x86_64) OlhoVivoGaurama/1.0 (+https://github.com/gabrielseibel/olho-vivo-gaurama)'
PAGINAS = ['remuneracao', 'remuneracaoFG', 'rhSalarios', 'remuneracaoEstagiarios']
os.makedirs(OUT, exist_ok=True)
LOG = open(f'{OUT}/log.txt', 'w', encoding='utf-8')
CPF = re.compile(r'\b(\d{3})[.\s]?(\d{3})[.\s]?(\d{3})-?(\d{2})\b')


def log(*a):
    m = ' '.join(str(x) for x in a)
    print(m, flush=True)
    LOG.write(m + '\n')
    LOG.flush()


def mascarar(txt):
    return CPF.sub(lambda m: f'***.{m.group(2)}.{m.group(3)}-**', txt)


jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), urllib.request.HTTPSHandler(context=ssl.create_default_context()))


def req(url, dados=None, ajax=False, referer=None):
    h = {'User-Agent': UA, 'Accept': 'text/html,application/xhtml+xml,application/xml,*/*', 'Accept-Language': 'pt-BR'}
    if referer:
        h['Referer'] = referer
    if ajax:
        h.update({'Faces-Request': 'partial/ajax', 'X-Requested-With': 'XMLHttpRequest'})
    corpo = urllib.parse.urlencode(dados).encode() if dados is not None else None
    if corpo:
        h['Content-Type'] = 'application/x-www-form-urlencoded; charset=UTF-8'
    t0 = time.time()
    try:
        with op.open(urllib.request.Request(url, corpo, h), timeout=180) as r:
            b = r.read()
            ct = r.headers.get('Content-Type', '')
            disp = r.headers.get('Content-Disposition', '')
            log(f'  {r.status} {len(b):>9}b {time.time()-t0:.1f}s {ct} {disp} {"POST" if corpo else "GET"} {url}')
            return b, ct, disp
    except urllib.error.HTTPError as e:
        b = e.read()
        log(f'  HTTP {e.code} {url} :: {b[:300]!r}')
        return b, '', ''
    except Exception as e:
        log(f'  ERRO {url} :: {e!r}')
        return b'', '', ''


def texto(b):
    return mascarar(b.decode('utf-8', 'replace'))


def descrever(html):
    s = BeautifulSoup(html, 'html.parser')
    forms = []
    for f in s.find_all('form'):
        campos = []
        for el in f.find_all(['input', 'select', 'textarea', 'button', 'a']):
            nome, id_ = el.get('name'), el.get('id')
            if el.name == 'a' and not (el.get('onclick') or '').strip():
                continue
            d = {'tag': el.name, 'id': id_, 'name': nome, 'type': el.get('type'), 'value': (el.get('value') or '')[:80],
                 'texto': el.get_text(' ', strip=True)[:80], 'onclick': (el.get('onclick') or '')[:400]}
            if el.name == 'select':
                d['opcoes'] = [(o.get('value'), o.get_text(strip=True), o.has_attr('selected')) for o in el.find_all('option')][:60]
            campos.append(d)
        forms.append({'id': f.get('id'), 'action': f.get('action'), 'campos': campos})
    # widgets PrimeFaces declarados em script (selectOneMenu etc.)
    widgets = re.findall(r'PrimeFaces\.cw\("(\w+)","([^"]+)",\{id:"([^"]+)"', html)
    return forms, widgets


def tabelas(html, n=8):
    s = BeautifulSoup(html, 'html.parser')
    out = []
    for t in s.find_all('table'):
        linhas = [[c.get_text(' ', strip=True) for c in tr.find_all(['th', 'td'])] for tr in t.find_all('tr')]
        linhas = [l for l in linhas if any(l)]
        if len(linhas) >= 2:
            out.append({'id': t.get('id') or (t.find_parent(id=True) or {}).get('id'), 'linhas': len(linhas), 'amostra': linhas[:n]})
    return out


def campos_do_form(form_html):
    s = BeautifulSoup(form_html, 'html.parser')
    f = s.find('form')
    dados = {}
    for el in f.find_all(['input', 'select', 'textarea']):
        n = el.get('name')
        if not n or el.get('type') in ('submit', 'button', 'image', 'reset', 'file'):
            continue
        if el.get('type') in ('checkbox', 'radio') and not el.has_attr('checked'):
            continue
        if el.name == 'select':
            sel = el.find('option', selected=True) or el.find('option')
            dados[n] = sel.get('value', sel.get_text(strip=True)) if sel else ''
        else:
            dados[n] = el.get('value', '')
    return dados


BOTOES = re.compile(r'consult|pesquis|busca|filtr|gerar|listar|exibir|visualiz|aplicar', re.I)
EXPORT = re.compile(r'csv|xls|planilha|export|excel|json|xml', re.I)

resumo = {}
req(f'{BASE}/index.xhtml')
for p in PAGINAS:
    log(f'== {p} ==')
    url = f'{BASE}/{p}.xhtml'
    b, ct, _ = req(url, referer=f'{BASE}/index.xhtml')
    html = texto(b)
    open(f'{OUT}/{p}.html', 'w', encoding='utf-8').write(html)
    forms, widgets = descrever(html)
    tabs = tabelas(html)
    info = {'forms': [{'id': f['id'], 'action': f['action'], 'campos': [c for c in f['campos'] if c['tag'] != 'input' or c['type'] != 'hidden' or 'ViewState' in (c['name'] or '')]} for f in forms if f['id'] not in ('menuform',)],
            'widgets': widgets, 'tabelas': tabs}
    # tenta as consultas
    tentativas = []
    soup = BeautifulSoup(html, 'html.parser')
    for f in soup.find_all('form'):
        fid = f.get('id') or ''
        if fid in ('menuform',) or not f.get('action'):
            continue
        acao = urllib.parse.urljoin(url, f['action'])
        base = campos_do_form(str(f))
        for el in f.find_all(['button', 'input', 'a']):
            rot = ' '.join([el.get_text(' ', strip=True), el.get('value') or '', el.get('title') or '', el.get('id') or ''])
            if not el.get('id') or not (BOTOES.search(rot) or EXPORT.search(rot)):
                continue
            bid = el['id']
            nome = re.sub(r'\W+', '_', bid)[-40:]
            # 1) POST normal (como o navegador sem AJAX)
            d = dict(base); d[bid] = bid
            r, ct2, disp = req(acao, d, referer=url)
            arq = f'{p}__{nome}__post'
            if 'html' in ct2 or not ct2:
                t2 = texto(r); open(f'{OUT}/{arq}.html', 'w', encoding='utf-8').write(t2)
                tentativas.append({'botao': rot[:120], 'modo': 'post', 'bytes': len(r), 'tabelas': tabelas(t2)})
            else:
                ext = 'csv' if 'csv' in ct2 or '.csv' in disp else 'xls' if 'excel' in ct2 or '.xls' in disp else 'bin'
                conteudo = r
                if ext == 'csv':
                    conteudo = mascarar(r.decode('latin-1')).encode('utf-8')
                open(f'{OUT}/{arq}.{ext}', 'wb').write(conteudo)
                tentativas.append({'botao': rot[:120], 'modo': 'post', 'bytes': len(r), 'arquivo': f'{arq}.{ext}', 'tipo': ct2, 'disp': disp})
            # 2) AJAX PrimeFaces
            d = dict(base)
            d.update({'javax.faces.partial.ajax': 'true', 'javax.faces.source': bid, 'javax.faces.partial.execute': '@all',
                      'javax.faces.partial.render': '@all', bid: bid, fid: fid})
            r, ct2, _ = req(acao, d, ajax=True, referer=url)
            t2 = texto(r)
            open(f'{OUT}/{p}__{nome}__ajax.xml', 'w', encoding='utf-8').write(t2)
            tentativas.append({'botao': rot[:120], 'modo': 'ajax', 'bytes': len(r), 'tabelas': tabelas(t2)})
            time.sleep(2)
    info['tentativas'] = tentativas
    resumo[p] = info
    json.dump(resumo, open(f'{OUT}/resumo.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    time.sleep(3)
log('== fim ==')
