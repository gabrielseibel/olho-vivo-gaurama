#!/usr/bin/env python3
"""Sondagem 7 de Nonoai: export do movimento completo (Despesa por órgão/depto), troca de ano
no cabeçalho do portal e PDFs de pessoal."""
import http.cookiejar, json, re, ssl, subprocess, urllib.parse, urllib.request
from bs4 import BeautifulSoup
BASE = 'https://sistema.sinsoft.com.br/portal.nonoai-rs/'
OUT = 'coleta/nonoai'
UA = 'Mozilla/5.0 (X11; Linux x86_64) OlhoVivo/1.0'
CPF = re.compile(r'\b(\d{3})[.\s]?(\d{3})[.\s]?(\d{3})-?(\d{2})\b')
masc = lambda t: CPF.sub(lambda m: f'***.{m.group(2)}.{m.group(3)}-**', t)
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
LOG = open(f'{OUT}/log7.txt', 'w', encoding='utf-8')
PRE = 'ctl00$MainContent$ASPxPageControl1$'
PAG = 'Emp_Desp_OrgaoDeptoSubdepto.aspx'
def p(*a):
    m = ' '.join(str(x) for x in a); print(m, flush=True); LOG.write(m + '\n')
def req(url, dados=None, timeout=240):
    url = url if url.startswith('http') else BASE + url
    corpo = urllib.parse.urlencode(dados).encode() if dados is not None else None
    h = {'User-Agent': UA, 'Referer': url}
    if corpo: h['Content-Type'] = 'application/x-www-form-urlencoded'
    try:
        with op.open(urllib.request.Request(url, corpo, h), timeout=timeout) as r:
            b = r.read(); ct = r.headers.get('Content-Type', ''); cd = r.headers.get('Content-Disposition', '')
    except Exception as e:
        p('  ERRO', url[len(BASE):][:80], repr(e)[:200]); return b'', '', ''
    try: cd = cd.encode('latin-1').decode('utf-8')
    except Exception: pass
    p(f'  {len(b):>9}b {ct[:24]} {cd} {"POST" if corpo else "GET"} {url[len(BASE):][:70]}')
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
def clique(html, botao, extra=None):
    d = campos(html); d[botao + '.x'] = '9'; d[botao + '.y'] = '9'
    if extra: d.update(extra)
    return d
def resumo_csv(rot, b, ct, cd, n=8):
    if 'html' in ct or not b:
        s = BeautifulSoup(b.decode('utf-8', 'replace'), 'html.parser')
        pg = [x.get_text(strip=True) for x in s.find_all(class_=re.compile('dxp-summary'))]
        p(f'  [{rot}] HTML, pagers: {pg}'); return
    t = b.decode('latin-1')
    try: t2 = b.decode('utf-8'); t = t2
    except Exception: pass
    linhas = t.replace('\r\n', '\n').split('\n')
    p(f'  [{rot}] {cd} {len(b)}b {len(linhas)} linhas')
    for l in linhas[:n]: p('     ', masc(l)[:260])
    p('      ...'); 
    for l in linhas[-4:]: p('     ', masc(l)[:260])
def pager(html, grade):
    s = BeautifulSoup(html, 'html.parser'); g = s.find('table', id=re.compile(grade + '$'))
    x = g.find(class_=re.compile('dxp-summary')) if g else None
    return x.get_text(strip=True) if x else None

req('Inicio.aspx')
p('== Movimento completo (órgão/depto)')
h = req(PAG)[0].decode('utf-8', 'replace')
s = BeautifulSoup(h, 'html.parser')
bts = [((i.get('name') or ''), i.get('src') or i.get('value')) for i in s.find_all('input') if i.get('type') in ('image', 'submit') and 'MainContent' in (i.get('name') or '') and 'cell' not in (i.get('name') or '')]
p('  botões:', [(n[-40:], v) for n, v in bts])
p('  textos perto dos exports:', ' '.join(s.find(id=re.compile('MainContent')).get_text(' ', strip=True).split())[:400] if s.find(id=re.compile('MainContent')) else '')
for n, v in bts:
    if 'txt' in (v or ''):
        resumo_csv('export ' + n[-14:], *req(PAG, clique(h, n), timeout=600))
p('== Movimento do depto 0 (ImageButton20)')
G1 = PRE + 'ASPxGridView1'
h0 = req(PAG, clique(h, G1 + '$cell0_5$TC$ImageButton20', {G1 + '$DXFocusedRowInput': '0'}))[0].decode('utf-8', 'replace')
p('  pager movimento:', pager(h0, 'ASPxGridViewMovimento'))
for n, v in bts:
    if 'txt' in (v or ''):
        resumo_csv('export-depto0 ' + n[-14:], *req(PAG, clique(h0, n), timeout=600), n=5)
h1 = req(PAG, clique(h, G1 + '$cell1_5$TC$ImageButton20', {G1 + '$DXFocusedRowInput': '1'}))[0].decode('utf-8', 'replace')
p('  pager movimento depto 1:', pager(h1, 'ASPxGridViewMovimento'))

p('== Troca de ano no cabeçalho')
d = campos(h)
sel = [k for k in d if k.endswith('Dp_Ano') and 'ASPxFormLayout1' in k]
mes = [k for k in d if k.endswith('Dp_mes') and 'ASPxFormLayout1' in k]
p('  selects:', sel, mes, 'valores atuais:', [d[k] for k in sel + mes])
for alvo in sel + mes:
    for k in sel: d[k] = '2025'
    for k in mes: d[k] = '12'
    d['__EVENTTARGET'] = alvo
    h25 = req(PAG, d)[0].decode('utf-8', 'replace')
    p(f'  alvo {alvo[-30:]}: pager deptos', pager(h25, 'ASPxGridView1'), 'movimento', pager(h25, 'ASPxGridViewMovimento'))
    s25 = BeautifulSoup(h25, 'html.parser')
    p('   primeira linha movimento:', [c.get_text(' ', strip=True)[:30] for c in (s25.find('tr', id=re.compile('Movimento_DXDataRow0')) or BeautifulSoup('', 'html.parser')).find_all('td')][:8])
h2 = req(PAG)[0].decode('utf-8', 'replace')
s2 = BeautifulSoup(h2, 'html.parser')
p('  depois, GET de novo: movimento', pager(h2, 'ASPxGridViewMovimento'), [c.get_text(' ', strip=True)[:30] for c in (s2.find('tr', id=re.compile('Movimento_DXDataRow0')) or BeautifulSoup('', 'html.parser')).find_all('td')][:8])
b, ct, cd = req('Emp_Empresas.aspx')
p('  fornecedores após troca:', pager(b.decode('utf-8', 'replace'), 'ASPxGridView1'))

p('== PDFs de pessoal')
for arq in ['PESSOAL/2026/NOVEMBRO/FOLHA_EXECUTIVO_11_2026.pdf', 'PESSOAL/2026/NOVEMBRO/PLANILHA_11_2026.pdf']:
    b, ct, cd = req(arq)
    if b[:4] == b'%PDF':
        open('/tmp/x.pdf', 'wb').write(b)
        t = subprocess.run(['pdftotext', '-layout', '/tmp/x.pdf', '-'], capture_output=True, text=True).stdout
        ls = t.splitlines()
        info = subprocess.run(['pdfinfo', '/tmp/x.pdf'], capture_output=True, text=True).stdout
        p(f'  {arq}: {len(b)}b, {len(ls)} linhas; páginas:', re.findall(r'Pages:\s+(\d+)', info))
        for l in ls[:45]: p('    |', masc(l)[:230])
        p('    ...')
        for l in ls[200:215]: p('    |', masc(l)[:230])
p('== fim')
