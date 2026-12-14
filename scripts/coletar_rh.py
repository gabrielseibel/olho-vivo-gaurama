#!/usr/bin/env python3
"""Coleta a relação de servidores e remunerações do portal de Gaurama (roda no GitHub Actions).

1. Relação de Servidores/Remunerações (folha do mês mais recente): todas as linhas da tabela.
2. Detalhe de cada linha (expansão): só para identificar Função Gratificada (FG) e cargo em comissão.
   Descontos pessoais (pensão, empréstimos etc.) NÃO são salvos; das rubricas só se guarda a contagem.
3. Página de Funções Gratificadas em alguns meses, para ver se tem dados.
"""
import collections, http.cookiejar, json, os, re, ssl, time, urllib.parse, urllib.request
from bs4 import BeautifulSoup

OUT = 'coleta/rh'
BASE = 'https://sistema.gaurama.rs.gov.br:8181/sys523/publico'
UA = 'Mozilla/5.0 (X11; Linux x86_64) OlhoVivoGaurama/1.0 (+https://github.com/gabrielseibel/olho-vivo-gaurama)'
os.makedirs(OUT, exist_ok=True)
LOG = open(f'{OUT}/log.txt', 'w', encoding='utf-8')
CPF = re.compile(r'\b(\d{3})[.\s]?(\d{3})[.\s]?(\d{3})-?(\d{2})\b')
FG_RE = re.compile(r'fun[cç][aã]o gratif|gratifica[cç][aã]o (de|p/|por|pela)? ?fun|\bf\.? ?g\.?\b|\bfg ?\d|cargo em comiss|\bc\.?c\.?\b|\bcc ?\d|comissionad|fun[cç][aã]o de confian', re.I)


def log(*a):
    m = ' '.join(str(x) for x in a)
    print(m, flush=True)
    LOG.write(m + '\n')
    LOG.flush()


def mascarar(t):
    return CPF.sub(lambda m: f'***.{m.group(2)}.{m.group(3)}-**', t)


jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), urllib.request.HTTPSHandler(context=ssl.create_default_context()))


def req(url, dados=None, ajax=False, silencioso=False):
    h = {'User-Agent': UA, 'Accept': '*/*', 'Accept-Language': 'pt-BR', 'Referer': url}
    if ajax:
        h.update({'Faces-Request': 'partial/ajax', 'X-Requested-With': 'XMLHttpRequest'})
    corpo = urllib.parse.urlencode(dados).encode() if dados is not None else None
    if corpo:
        h['Content-Type'] = 'application/x-www-form-urlencoded; charset=UTF-8'
    for t in range(3):
        t0 = time.time()
        try:
            with op.open(urllib.request.Request(url, corpo, h), timeout=180) as r:
                b = r.read().decode('utf-8', 'replace')
                if not silencioso:
                    log(f'  {r.status} {len(b):>8}b {time.time()-t0:.1f}s {"AJAX" if ajax else "POST" if corpo else "GET"} {url}')
                return b
        except Exception as e:
            log(f'  ERRO {url} :: {e!r}')
            time.sleep(4 * (t + 1))
    return ''


def campos(html, form='form1'):
    s = BeautifulSoup(html, 'html.parser')
    f = s.find('form', id=form)
    d = {}
    for el in f.find_all(['input', 'select', 'textarea']):
        n = el.get('name')
        if not n or el.get('type') in ('submit', 'button', 'image', 'reset', 'file'):
            continue
        if el.name == 'select':
            o = el.find('option', selected=True) or el.find('option')
            d[n] = o.get('value', '') if o else ''
        else:
            d[n] = el.get('value', '')
    return d


def atualizacao(xml, id_):
    m = re.search(r'<update id="' + re.escape(id_) + r'"><!\[CDATA\[(.*?)\]\]></update>', xml, re.S)
    return m.group(1) if m else ''


def viewstate(xml, d):
    m = re.search(r'<update id="[^"]*ViewState[^"]*"><!\[CDATA\[(.*?)\]\]>', xml, re.S)
    if m:
        d['javax.faces.ViewState'] = m.group(1)


def linhas_tabela(html):
    s = BeautifulSoup(html, 'html.parser')
    out = []
    for tr in s.find_all('tr', attrs={'data-ri': True}):
        c = [td.get_text(' ', strip=True) for td in tr.find_all('td', recursive=False)]
        out.append((int(tr['data-ri']), c))
    return out


def ajax_tabela(url, base, tbl, evento, extra):
    d = dict(base)
    d.update({'javax.faces.partial.ajax': 'true', 'javax.faces.source': tbl, 'javax.faces.partial.execute': tbl,
              'javax.faces.partial.render': tbl, 'javax.faces.behavior.event': evento, 'javax.faces.partial.event': evento,
              f'{tbl}_encodeFeature': 'true', f'{tbl}_skipChildren': 'true', 'form1': 'form1'})
    d.update(extra)
    return d


def valor(t):
    t = t.replace('R$', '').replace('\xa0', '').strip()
    return float(t.replace('.', '').replace(',', '.')) if re.fullmatch(r'-?[\d.]+,\d{2}', t) else None


def ler_expansao(frag):
    """Do detalhe da linha: cabeçalho (cargo/função/classe), proventos por evento e funções gratificadas.
    Descontos não são lidos."""
    info = {'cabecalho': '', 'eventos': [], 'fg': []}
    cab = frag.find(string=re.compile('Informações Detalhadas'))
    if cab:
        bloco = cab.find_parent(['td', 'div', 'table'])
        info['cabecalho'] = mascarar(re.sub(r'\s+', ' ', bloco.get_text(' ', strip=True)))[:600]
    modo = None
    for tr in frag.find_all('tr'):
        c = [re.sub(r'\s+', ' ', td.get_text(' ', strip=True)) for td in tr.find_all(['td', 'th'], recursive=False)]
        if not c or not any(c):
            continue
        if c[:3] == ['Evento', 'Proventos', 'Descontos']:
            modo = 'eventos'; continue
        if c[:3] == ['Data Inicial', 'Data Final', 'Descrição']:
            modo = 'fg'; continue
        if modo == 'eventos' and len(c) >= 2 and c[0] and not c[0].startswith('Total'):
            v = valor(c[1])
            if v is not None:
                info['eventos'].append([c[0][:60], v])
        elif modo == 'fg' and not re.search(r'nenhuma', ' '.join(c), re.I):
            info['fg'].append(c[:4])
    return info


def servidores(pagina, filtros=None, expandir=False, rotulo=''):
    url = f'{BASE}/{pagina}.xhtml'
    html = req(url)
    base = campos(html)
    if filtros:
        d = dict(base); d.update(filtros); d['form1:btnPesquisar:btnPesquisar'] = 'form1:btnPesquisar:btnPesquisar'
        html = req(url, d)
        base = campos(html)
    s = BeautifulSoup(html, 'html.parser')
    pag = s.find(id='form1:tbl_paginator_bottom')
    log(f'  {pagina} {rotulo}: paginador =', pag.get_text(" ", strip=True)[:60] if pag else '(sem)')
    m = re.search(r'rowCount:(\d+)', html)
    total = int(m.group(1)) if m else 0
    if not total:
        vazio = s.find(id='form1:tbl')
        log('   sem linhas:', vazio.get_text(' ', strip=True)[:200] if vazio else '')
        return []
    lista, vistos, rubricas, primeira = [], set(), collections.Counter(), True
    for first in range(0, total, 10):
        xml = req(url, ajax_tabela(url, base, 'form1:tbl', 'page', {'form1:tbl_pagination': 'true', 'form1:tbl_first': str(first), 'form1:tbl_rows': '10'}), ajax=True, silencioso=True)
        viewstate(xml, base)
        rows = linhas_tabela('<table>' + atualizacao(xml, 'form1:tbl') + '</table>')
        if primeira:
            log(f'   página first={first}: {len(rows)} linhas, data-ri {[r[0] for r in rows][:3]}...')
            primeira = False
        for ri, c in rows:
            if len(c) < 8 or ri in vistos:
                continue
            vistos.add(ri)
            sv = {'ri': ri, 'nome': c[1], 'funcao': c[2], 'lotacao': c[3], 'regime': c[4], 'admissao': c[5], 'rescisao': c[6], 'proventos': valor(c[7])}
            if expandir:
                x = req(url, ajax_tabela(url, base, 'form1:tbl', 'rowToggle', {'form1:tbl_rowExpansion': 'true', 'form1:tbl_expandedRowIndex': str(ri)}), ajax=True, silencioso=True)
                viewstate(x, base)
                det = ler_expansao(BeautifulSoup(atualizacao(x, 'form1:tbl'), 'html.parser'))
                sv.update(det)
                for e in det['eventos']:
                    rubricas[e[0]] += 1
                time.sleep(0.2)
            lista.append(sv)
        if first % 50 == 0:
            log(f'   {len(lista)}/{total}')
    json.dump(rubricas.most_common(), open(f'{OUT}/rubricas-proventos.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    return lista


log('== Relação de Servidores/Remunerações (padrão do portal: mês mais recente) ==')
lst = servidores('remuneracao', expandir=True)
json.dump(lst, open(f'{OUT}/servidores-recente.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
log('   regimes:', collections.Counter(s['regime'] for s in lst).most_common())
log('   com função gratificada:', sum(1 for s in lst if s.get('fg')))
log('   exemplo de cabeçalho:', lst[0].get('cabecalho') if lst else '')
log('== fim ==')
