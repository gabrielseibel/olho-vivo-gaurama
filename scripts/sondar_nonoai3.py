#!/usr/bin/env python3
"""Sondagem 3 de Nonoai: testa postbacks (detalhe, exportar TXT/XLS) nas grades DevExpress.
Guarda só amostras curtas (CPF mascarado)."""
import http.cookiejar, io, json, os, re, ssl, time, urllib.parse, urllib.request
from bs4 import BeautifulSoup
BASE = 'https://sistema.sinsoft.com.br/portal.nonoai-rs/'
OUT = 'coleta/nonoai'
UA = 'Mozilla/5.0 (X11; Linux x86_64) OlhoVivo/1.0'
CPF = re.compile(r'\b(\d{3})[.\s]?(\d{3})[.\s]?(\d{3})-?(\d{2})\b')
masc = lambda t: CPF.sub(lambda m: f'***.{m.group(2)}.{m.group(3)}-**', t)
os.makedirs(OUT, exist_ok=True)
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
LOG = open(f'{OUT}/log3.txt', 'w', encoding='utf-8')
def p(*a):
    m = ' '.join(str(x) for x in a); print(m, flush=True); LOG.write(m + '\n')
def req(pag, dados=None):
    corpo = urllib.parse.urlencode(dados).encode() if dados is not None else None
    h = {'User-Agent': UA, 'Referer': BASE + pag}
    if corpo: h['Content-Type'] = 'application/x-www-form-urlencoded'
    try:
        with op.open(urllib.request.Request(BASE + pag, corpo, h), timeout=240) as r:
            b = r.read(); ct = r.headers.get('Content-Type', ''); cd = r.headers.get('Content-Disposition', '')
    except Exception as e:
        p('  ERRO', pag, repr(e)); return b'', '', ''
    p(f'  {len(b):>9}b {ct} {cd} {"POST" if corpo else "GET"} {pag}')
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
def grades(html):
    s = BeautifulSoup(html, 'html.parser'); out = []
    for g in s.find_all('table', id=re.compile(r'GridView\d*$')):
        rows = g.find_all('tr', class_=re.compile('dxgvDataRow'))
        pager = g.find(class_=re.compile('dxp-summary|dxpSummary'))
        out.append({'id': g.get('id')[-25:], 'linhas': len(rows), 'pager': pager.get_text(' ', strip=True) if pager else None,
                    'amostra': [[masc(c.get_text(' ', strip=True))[:70] for c in r.find_all('td', recursive=False)] for r in rows[:2]]})
    return out
def clicar(pag, html, nome, extra=None):
    d = campos(html); d[nome + '.x'] = '8'; d[nome + '.y'] = '8'
    if extra: d.update(extra)
    return req(pag, d)
def mostrar(rotulo, b, ct, cd):
    if 'html' in ct:
        p(f'  [{rotulo}] HTML grades:', json.dumps(grades(b.decode('utf-8', 'replace')), ensure_ascii=False)[:1500])
    else:
        t = b.decode('utf-8', 'replace') if not b[:4] in (b'%PDF', b'PK\x03\x04', b'\xd0\xcf\x11\xe0') else repr(b[:16])
        p(f'  [{rotulo}] ARQUIVO {ct} {cd} {len(b)}b inicio:', masc(t[:1200]).replace('\n', ' ⏎ '))
    return b

req('Inicio.aspx')
p('== Emp_Empresas: exportar TXT (grade 1, todos os credores?)')
h, _, _ = req('Emp_Empresas.aspx'); h = h.decode('utf-8', 'replace')
mostrar('txt-inicial', *clicar('Emp_Empresas.aspx', h, 'ctl00$MainContent$ASPxPageControl1$ImageButton6'))
p('== Emp_Empresas: detalhe do 1º credor')
h, _, _ = req('Emp_Empresas.aspx'); h = h.decode('utf-8', 'replace')
b, ct, cd = clicar('Emp_Empresas.aspx', h, 'ctl00$MainContent$ASPxPageControl1$ASPxGridView1$cell0_7$TC$ImageButton18')
mostrar('detalhe', b, ct, cd)
h2 = b.decode('utf-8', 'replace')
s2 = BeautifulSoup(h2, 'html.parser')
p('  botões após detalhe:', [(i.get('name')[-50:], i.get('src') or i.get('value')) for i in s2.find_all('input') if i.get('type') in ('image', 'submit') and 'PageControl1$' in (i.get('name') or '') and 'cell' not in (i.get('name') or '')][:20])
p('  aba ativa:', (s2.find('input', attrs={'name': 'MainContent_ASPxPageControl1ATI'}) or {}).get('value'))
for nome in ['ctl00$MainContent$ASPxPageControl1$ImageButton6', 'ctl00$MainContent$ASPxPageControl1$ImageButton4']:
    mostrar('export-apos-detalhe ' + nome[-12:], *clicar('Emp_Empresas.aspx', h2, nome))
# botões de detalhe na grade 2 (órgão) ou 3 (empenhos)?
for nome in [i.get('name') for i in s2.find_all('input', type='image') if 'ASPxGridView2' in (i.get('name') or '') or 'ASPxGridView3' in (i.get('name') or '')][:2]:
    mostrar('detalhe-g2/3 ' + nome[-40:], *clicar('Emp_Empresas.aspx', h2, nome))

p('== Emp_Desp_Orgao')
b, ct, cd = req('Emp_Desp_Orgao.aspx'); h = b.decode('utf-8', 'replace')
mostrar('orgao-inicial', b, ct, cd)
so = BeautifulSoup(h, 'html.parser')
bts = [(i.get('name'), i.get('src') or i.get('value')) for i in so.find_all('input') if i.get('type') in ('image', 'submit') and 'MainContent' in (i.get('name') or '')]
p('  botões:', [(n[-50:], s) for n, s in bts][:16])
det = next((n for n, s in bts if 'cell0_' in n), None)
if det:
    b, ct, cd = clicar('Emp_Desp_Orgao.aspx', h, det); mostrar('orgao-detalhe', b, ct, cd)

p('== Licitações: itens da 1ª')
b, ct, cd = req('Licitacoes.aspx'); h = b.decode('utf-8', 'replace')
mostrar('lic-itens', *clicar('Licitacoes.aspx', h, 'ctl00$MainContent$ASPxPageControl1$ASPxGridView1$cell0_8$TC$btnLicita'))
mostrar('lic-txt', *clicar('Licitacoes.aspx', h, 'ctl00$MainContent$ASPxPageControl1$ImageButton16'))

p('== Diárias: TXT')
b, ct, cd = req('Diarias.aspx'); h = b.decode('utf-8', 'replace')
mostrar('diarias-txt', *clicar('Diarias.aspx', h, 'ctl00$MainContent$ImageButton16'))

p('== Servidores: arquivos de novembro/2026')
b, ct, cd = req('WebPessoal.aspx'); h = b.decode('utf-8', 'replace')
sp = BeautifulSoup(h, 'html.parser')
sels = [(x.get('name'), [(o.get('value'), o.get_text(strip=True)) for o in x.find_all('option')][:15]) for x in sp.find_all('select') if 'MainContent' in (x.get('name') or '')]
p('  selects:', sels)
d = campos(h)
for n, ops in sels:
    if any('NOVEMBRO' in t for _, t in ops): d[n] = next(v for v, t in ops if 'NOVEMBRO' in t)
    elif any(t == '2026' for _, t in ops): d[n] = '2026'
d['ctl00$MainContent$Confirma'] = 'Confirma'
b, ct, cd = req('WebPessoal.aspx', d); h = b.decode('utf-8', 'replace')
sp = BeautifulSoup(h, 'html.parser')
g = sp.find('table', id=re.compile('GridView1$'))
linhas = [[c.get_text(' ', strip=True)[:60] for c in r.find_all('td', recursive=False)] for r in (g.find_all('tr', class_=re.compile('dxgvDataRow')) if g else [])]
p('  arquivos:', linhas[:12])
links = [(a.get('href') or '')[:200] for a in (g.find_all('a') if g else [])][:6]
acoes = [(i.get('name') or '')[-60:] for i in (g.find_all('input') if g else [])][:6]
p('  links/ações nas linhas:', links, acoes)
p('== fim')
