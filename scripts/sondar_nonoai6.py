#!/usr/bin/env python3
"""Sondagem 6 de Nonoai: paginação por postback, export da grade 3 após escolher a secretaria,
drill-down por função/órgão e o botão 'Abrir' dos arquivos de pessoal."""
import http.cookiejar, json, os, re, ssl, urllib.parse, urllib.request
from bs4 import BeautifulSoup
BASE = 'https://sistema.sinsoft.com.br/portal.nonoai-rs/'
OUT = 'coleta/nonoai'
UA = 'Mozilla/5.0 (X11; Linux x86_64) OlhoVivo/1.0'
CPF = re.compile(r'\b(\d{3})[.\s]?(\d{3})[.\s]?(\d{3})-?(\d{2})\b')
masc = lambda t: CPF.sub(lambda m: f'***.{m.group(2)}.{m.group(3)}-**', t)
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
LOG = open(f'{OUT}/log6.txt', 'w', encoding='utf-8')
PRE = 'ctl00$MainContent$ASPxPageControl1$'
def p(*a):
    m = ' '.join(str(x) for x in a); print(m, flush=True); LOG.write(m + '\n')
def req(url, dados=None):
    url = url if url.startswith('http') else BASE + url
    corpo = urllib.parse.urlencode(dados).encode() if dados is not None else None
    h = {'User-Agent': UA, 'Referer': url}
    if corpo: h['Content-Type'] = 'application/x-www-form-urlencoded'
    try:
        with op.open(urllib.request.Request(url, corpo, h), timeout=90) as r:
            b = r.read(); ct = r.headers.get('Content-Type', ''); cd = r.headers.get('Content-Disposition', '')
    except Exception as e:
        p('  ERRO', url[len(BASE):][:80], repr(e)[:200]); return b'', '', ''
    try: cd = cd.encode('latin-1').decode('utf-8')
    except Exception: pass
    p(f'  {len(b):>9}b {ct[:24]} {cd} {"POST" if corpo else "GET"} {url[len(BASE):][:60]}')
    return b, ct, cd
def campos(html):
    s = BeautifulSoup(html, 'html.parser'); f = s.find('form'); d = {}
    for el in f.find_all(['input', 'select', 'textarea']):
        n = el.get('name')
        if not n or el.get('type') in ('submit', 'button', 'image', 'reset', 'file', 'checkbox', 'radio'): continue
        if el.name == 'select':
            o = el.find('option', selected=True) or el.find('option'); d[n] = o.get('value', '') if o else ''
        else: d[n] = el.get('value', '')
    return d
def estado(html, grade='MainContent_ASPxPageControl1_ASPxGridView1'):
    m = re.search(r"window\['" + grade + r"'\] = dxo;.*?dxo\.pageIndex=(-?\d+);.*?dxo\.pageCount=(\d+);.*?dxo\.visibleStartIndex=(\d+);.*?dxo\.focusedRowIndex=(-?\d+);", html, re.S)
    s = BeautifulSoup(html, 'html.parser')
    g = s.find('table', id=grade)
    rows = g.find_all('tr', id=re.compile(r'DXDataRow\d+$')) if g else []
    prim = [r.find_all('td', recursive=False)[1].get_text(' ', strip=True)[:30] for r in rows[:2] if len(r.find_all('td', recursive=False)) > 1]
    ids = [r.get('id')[-12:] for r in rows[:2]]
    return (m.groups() if m else None), prim, ids, len(rows)
def postback(pag, html, alvo, arg, extra=None):
    d = campos(html); d['__EVENTTARGET'] = alvo; d['__EVENTARGUMENT'] = arg
    if extra: d.update(extra)
    b, ct, cd = req(pag, d); return b.decode('utf-8', 'replace')
def clique(html, botao, extra=None, imagem=True):
    d = campos(html)
    if imagem: d[botao + '.x'] = '9'; d[botao + '.y'] = '9'
    else: d[botao] = 'x'
    if extra: d.update(extra)
    return d
def grades(html):
    s = BeautifulSoup(html, 'html.parser'); out = []
    for g in s.find_all('table', id=re.compile(r'Grid', re.I)):
        if re.search(r'(DXMainTable|DXHeaderTable|DXStyleTable|_LP|DXPager.*)$', g.get('id', '')): continue
        hdr = [c.get_text(' ', strip=True) for c in g.find_all(['td', 'th'], class_=re.compile('dxgvHeader'))]
        rows = g.find_all('tr', id=re.compile(r'DXDataRow\d+$'))
        pg = g.find(class_=re.compile('dxp-summary'))
        if hdr or rows: out.append({'id': g.get('id')[-30:], 'cab': hdr[:14], 'linhas': len(rows), 'pager': pg.get_text(strip=True) if pg else None,
                                    'amostra': [masc(' | '.join(c.get_text(' ', strip=True)[:40] for c in r.find_all('td', recursive=False))) for r in rows[:2]]})
    return out
def arq(rot, b, ct, cd, n=1200):
    if 'html' in ct: p(f'  [{rot}] HTML', json.dumps(grades(b.decode('utf-8', 'replace')), ensure_ascii=False)[:1800])
    else: p(f'  [{rot}] ARQ {cd} {len(b)}b:', masc(b.decode('utf-8', 'replace')[:n]).replace('\r', '').replace('\n', ' ⏎ '))

req('Inicio.aspx')
G1 = PRE + 'ASPxGridView1'
p('== Paginação da lista de credores (postback)')
html = req('Emp_Empresas.aspx')[0].decode('utf-8', 'replace')
p('  inicial:', estado(html))
for arg in ['PN5', 'PAGERONCLICK|PN5', '12|PAGERONCLICK3|PN5;', 'GB|20;12|PAGERONCLICK3|PN5;', 'c0:GB|20;12|PAGERONCLICK3|PN5;']:
    h = postback('Emp_Empresas.aspx', html, G1, arg)
    p(f'  arg {arg!r}:', estado(h))
p('  tamanho de página 200:')
for arg in ['PSP200', 'PAGERONCLICK|PSP200', '12|PAGERONCLICK6|PSP200;', 'GB|20;12|PAGERONCLICK6|PSP200;', '200']:
    h = postback('Emp_Empresas.aspx', html, G1, arg)
    p(f'  arg {arg!r}:', estado(h))

p('== Grade 3 após escolher a secretaria (credor 4 = A. STREB, 81 lançamentos)')
det = req('Emp_Empresas.aspx', clique(html, G1 + '$cell4_7$TC$ImageButton18', {G1 + '$DXFocusedRowInput': '4'}))[0].decode('utf-8', 'replace')
p('  grade 3:', estado(det, 'MainContent_ASPxPageControl1_ASPxGridView3'))
h3 = req('Emp_Empresas.aspx', clique(det, PRE + 'ASPxGridView2$cell0_6$TC$ImageButton19', {PRE + 'ASPxGridView2$DXFocusedRowInput': '0'}))[0].decode('utf-8', 'replace')
p('  após secretaria:', estado(h3, 'MainContent_ASPxPageControl1_ASPxGridView3'), 'ATI=', campos(h3).get('MainContent_ASPxPageControl1ATI'))
for bt in ['ImageButton16', 'ImageButton14', 'ImageButton21']:
    arq('g3-' + bt, *req('Emp_Empresas.aspx', clique(h3, PRE + bt)), n=1500)
for bt in ['ImageButton16']:
    arq('g3-det-' + bt, *req('Emp_Empresas.aspx', clique(det, PRE + bt, {'MainContent_ASPxPageControl1ATI': '2'})), n=600)
p('  grade 3 página 2 (postback):')
for arg in ['PN1', 'PAGERONCLICK|PN1', '12|PAGERONCLICK3|PN1;']:
    h = postback('Emp_Empresas.aspx', h3, PRE + 'ASPxGridView3', arg)
    p(f'  arg {arg!r}:', estado(h, 'MainContent_ASPxPageControl1_ASPxGridView3'))

p('== Por função: detalhe e export')
hf = req('Emp_DespFuncao.aspx')[0].decode('utf-8', 'replace')
b, ct, cd = req('Emp_DespFuncao.aspx', clique(hf, PRE + 'ASPxGridView1$cell1_6$TC$btnDetalhes', {PRE + 'ASPxGridView1$DXFocusedRowInput': '1'}))
arq('funcao-det', b, ct, cd)
h = b.decode('utf-8', 'replace')
s = BeautifulSoup(h, 'html.parser')
p('  botões:', [((i.get('name') or '')[-45:], i.get('src') or i.get('value')) for i in s.find_all('input') if i.get('type') in ('image', 'submit') and 'MainContent' in (i.get('name') or '') and 'cell' not in (i.get('name') or '')][:20])
p('  botões por linha:', sorted({re.sub(r'cell\d+_', 'cell*_', (i.get('name') or ''))[-55:] for i in s.find_all('input') if 'cell' in (i.get('name') or '')})[:10])
for bt in ['ImageButton24', 'ImageButton28', 'ImageButton20', 'ImageButton16', 'ImageButton12']:
    if s.find('input', attrs={'name': PRE + bt}):
        arq('funcao-exp-' + bt, *req('Emp_DespFuncao.aspx', clique(h, PRE + bt)), n=1500)

p('== Por órgão/depto')
ho = req('Emp_Desp_OrgaoDeptoSubdepto.aspx')[0].decode('utf-8', 'replace')
p('  ', json.dumps(grades(ho), ensure_ascii=False)[:1500])
so = BeautifulSoup(ho, 'html.parser')
p('  botões por linha:', sorted({re.sub(r'cell\d+_', 'cell*_', (i.get('name') or ''))[-55:] for i in so.find_all('input') if 'cell' in (i.get('name') or '')})[:10])

p('== Pessoal: botão Abrir')
h = req('WebPessoal.aspx')[0].decode('utf-8', 'replace')
d = campos(h); d['ctl00$MainContent$Dp_mes'] = '11'; d['ctl00$MainContent$Dp_Ano'] = '2026'; d['ctl00$MainContent$Confirma'] = 'Confirma'
h = req('WebPessoal.aspx', d)[0].decode('utf-8', 'replace')
s = BeautifulSoup(h, 'html.parser')
g = s.find('table', id=re.compile('ASPxGridView1$'))
for r in (g.find_all('tr', id=re.compile(r'DXDataRow\d+$')) if g else [])[:2]:
    p('  linha:', str(r)[:1500].replace('\n', ' '))
for m in re.finditer(r'ASPxButton2.{0,400}', h):
    if 'Click' in m.group(0) or 'onclick' in m.group(0).lower(): p('  js:', m.group(0)[:400].replace('\n', ' ')); break
for k in range(2):
    nome = f'ctl00$MainContent$ASPxGridView1$cell{k}_0$TC$ASPxButton2'
    for val in ['Abrir', '']:
        d = campos(h); d[nome] = val; d['ctl00$MainContent$ASPxGridView1$DXFocusedRowInput'] = str(k)
        b, ct, cd = req('WebPessoal.aspx', d)
        if b[:4] == b'%PDF':
            open(f'/tmp/pessoal{k}.pdf', 'wb').write(b)
            import subprocess
            t = subprocess.run(['pdftotext', '-layout', f'/tmp/pessoal{k}.pdf', '-'], capture_output=True, text=True).stdout
            linhas = t.splitlines()
            p(f'  PDF {k} {len(b)}b, {len(linhas)} linhas. Cabeçalho e 25 linhas (CPF mascarado):')
            for l in linhas[:40]: p('    ', masc(l)[:220])
            break
        else:
            s2 = BeautifulSoup(b.decode('utf-8', 'replace'), 'html.parser')
            p(f'  {k} {val!r}: HTML; links pdf:', [a.get('href') for a in s2.find_all('a') if '.pdf' in (a.get('href') or '').lower()][:3],
              re.findall(r"[\w/\-.]+\.pdf", b.decode('utf-8', 'replace'))[:5])
p('== fim')
