#!/usr/bin/env python3
"""Sondagem 5 de Nonoai: página Despesas, ordem cronológica, export de contratos,
detalhe de credor com linha focada e filtro por nome. Só amostras (CPF mascarado)."""
import http.cookiejar, json, os, re, ssl, urllib.parse, urllib.request
from bs4 import BeautifulSoup
BASE = 'https://sistema.sinsoft.com.br/portal.nonoai-rs/'
OUT = 'coleta/nonoai'
UA = 'Mozilla/5.0 (X11; Linux x86_64) OlhoVivo/1.0'
CPF = re.compile(r'\b(\d{3})[.\s]?(\d{3})[.\s]?(\d{3})-?(\d{2})\b')
masc = lambda t: CPF.sub(lambda m: f'***.{m.group(2)}.{m.group(3)}-**', t)
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
LOG = open(f'{OUT}/log5.txt', 'w', encoding='utf-8')
def p(*a):
    m = ' '.join(str(x) for x in a); print(m, flush=True); LOG.write(m + '\n')
def req(url, dados=None):
    url = url if url.startswith('http') else BASE + url
    corpo = urllib.parse.urlencode(dados).encode() if dados is not None else None
    h = {'User-Agent': UA, 'Referer': url}
    if corpo: h['Content-Type'] = 'application/x-www-form-urlencoded'
    try:
        with op.open(urllib.request.Request(url, corpo, h), timeout=90) as r:
            b = r.read(); ct = r.headers.get('Content-Type', ''); cd = r.headers.get('Content-Disposition', ''); fim = r.geturl()
    except Exception as e:
        p('  ERRO', url[:120], repr(e)[:200]); return b'', '', '', url
    p(f'  {len(b):>9}b {ct[:24]} {cd} {"POST" if corpo else "GET"} {url[len(BASE):][:60]} -> {fim[len(BASE):][:60]}')
    return b, ct, cd, fim
def campos(html):
    s = BeautifulSoup(html, 'html.parser'); f = s.find('form'); d = {}
    for el in f.find_all(['input', 'select', 'textarea']):
        n = el.get('name')
        if not n or el.get('type') in ('submit', 'button', 'image', 'reset', 'file', 'checkbox', 'radio'): continue
        if el.name == 'select':
            o = el.find('option', selected=True) or el.find('option'); d[n] = o.get('value', '') if o else ''
        else: d[n] = el.get('value', '')
    return d
def grades(html, n=3):
    s = BeautifulSoup(html, 'html.parser'); out = []
    for g in s.find_all('table', id=re.compile(r'GridView\d*$')):
        hdr = [c.get_text(' ', strip=True) for c in g.find_all(['td', 'th'], class_=re.compile('dxgvHeader'))]
        rows = g.find_all('tr', class_=re.compile(r'dxgvDataRow'))
        pager = g.find(class_=re.compile('dxp-summary|dxpSummary'))
        out.append({'id': g.get('id')[-22:], 'cab': hdr, 'linhas': len(rows), 'pager': pager.get_text(' ', strip=True) if pager else None,
                    'amostra': [masc(' | '.join(c.get_text(' ', strip=True)[:60] for c in r.find_all('td', recursive=False))) for r in rows[:n]]})
    return out
def nome_de(html, fim):
    s = BeautifulSoup(html, 'html.parser')
    return next((i.get('name') for i in s.find_all('input') if (i.get('name') or '').endswith(fim)), None)
def clicar(pag, html, nome, extra=None, valor=None):
    d = campos(html)
    if valor is not None: d[nome] = valor
    else: d[nome + '.x'] = '8'; d[nome + '.y'] = '8'
    if extra: d.update(extra)
    return req(pag, d)
def mostra(rot, b, ct, cd, n=1800):
    if 'html' in ct: p(f'  [{rot}]', json.dumps(grades(b.decode('utf-8', 'replace')), ensure_ascii=False)[:2200])
    else: p(f'  [{rot}] ARQ {cd} {len(b)}b:', masc(b.decode('latin1')[:n]).replace('\r', '').replace('\n', ' ⏎ '))

req('Inicio.aspx')
p('== Despesas.aspx (página inteira)')
b, ct, cd, fim = req('Despesas.aspx'); h = b.decode('utf-8', 'replace')
for m in re.findall(r"(?:location(?:\.href)?\s*=|window\.open\(|href=)[\s'\"]*([^'\"\s>]+\.aspx[^'\"\s>]*)", h): p('  destino JS:', m[:120])
s = BeautifulSoup(h, 'html.parser')
main = s.find(id=re.compile('MainContent'))
p('  texto MainContent:', ' '.join((main.get_text(' ', strip=True) if main else '')[:600].split()))
p('  scripts c/ aspx:', [x[:200] for x in re.findall(r'<script[^>]*>([^<]{0,400}aspx[^<]{0,200})</script>', h)][:4])

p('== Ordem cronológica (nov/2026)')
b, ct, cd, _ = req('pgto_ordem.aspx'); h = b.decode('utf-8', 'replace')
s = BeautifulSoup(h, 'html.parser')
p('  selects:', [(x.get('name')[-45:], [o.get('value') for o in x.find_all('option')][:14]) for x in s.find_all('select')])
p('  botões:', [((i.get('name') or '')[-45:], i.get('value') or i.get('src')) for i in s.find_all('input') if i.get('type') in ('submit', 'image') and 'ASPxFormLayout1' not in (i.get('name') or '')][:12])
d = campos(h)
for x in s.find_all('select'):
    n = x.get('name')
    if n.endswith('Dp_mes') and 'MainContent' in n: d[n] = '11'
    if n.endswith('Dp_Ano') and 'MainContent' in n: d[n] = '2026'
bt = [i.get('name') for i in s.find_all('input') if i.get('type') == 'submit' and 'MainContent' in (i.get('name') or '')]
if bt: d[bt[0]] = 'x'
b, ct, cd, _ = req('pgto_ordem.aspx', d); mostra('ordem', b, ct, cd)
h = b.decode('utf-8', 'replace')
for imgs in [x for x in BeautifulSoup(h, 'html.parser').find_all('input', type='image') if 'txt' in (x.get('src') or '') and 'MainContent' in (x.get('name') or '')][:1]:
    mostra('ordem-txt', *clicar('pgto_ordem.aspx', h, imgs.get('name'))[:3], n=2500)

p('== Contratos (Contratosweb.aspx) export TXT')
b, ct, cd, _ = req('Contratosweb.aspx'); h = b.decode('utf-8', 'replace')
mostra('contratos-txt', *clicar('Contratosweb.aspx', h, 'ctl00$MainContent$ImageButton16')[:3], n=2500)

p('== Credor: filtro por nome + linha focada')
b, ct, cd, _ = req('Emp_Empresas.aspx'); h = b.decode('utf-8', 'replace')
pre = 'ctl00$MainContent$ASPxPageControl1$'
b, ct, cd, _ = clicar('Emp_Empresas.aspx', h, pre + 'ASPxButton2', extra={pre + 'TextBox1': 'STREB'}, valor='x'); h1 = b.decode('utf-8', 'replace')
mostra('busca-STREB', b, ct, cd)
b, ct, cd, _ = clicar('Emp_Empresas.aspx', h1, pre + 'ASPxGridView1$cell0_7$TC$ImageButton18'); h2 = b.decode('utf-8', 'replace')
mostra('detalhe-STREB', b, ct, cd)
mostra('det-g2-txt', *clicar('Emp_Empresas.aspx', h2, pre + 'ImageButton10')[:3])
mostra('det-g3-txt', *clicar('Emp_Empresas.aspx', h2, pre + 'ImageButton16')[:3], n=3000)
g2 = nome_de(h2, 'ASPxGridView2$cell0_6$TC$ImageButton19')
if g2:
    b, ct, cd, _ = clicar('Emp_Empresas.aspx', h2, g2); h3 = b.decode('utf-8', 'replace'); mostra('det-orgao0', b, ct, cd)
    mostra('det-orgao0-g3-txt', *clicar('Emp_Empresas.aspx', h3, pre + 'ImageButton16')[:3], n=3000)
p('  linha focada = 3 na lista original:')
b, ct, cd, _ = req('Emp_Empresas.aspx'); h = b.decode('utf-8', 'replace')
b, ct, cd, _ = clicar('Emp_Empresas.aspx', h, pre + 'ASPxGridView1$cell3_7$TC$ImageButton18', extra={pre + 'ASPxGridView1$DXFocusedRowInput': '3'})
s = BeautifulSoup(b.decode('utf-8', 'replace'), 'html.parser')
g3 = s.find('table', id=re.compile('GridView3$'))
p('  g3 após foco 3:', [masc(' | '.join(c.get_text(' ', strip=True)[:40] for c in r.find_all('td', recursive=False))) for r in (g3.find_all('tr', class_=re.compile('dxgvDataRow')) if g3 else [])][:3])
p('== Câmara: botão')
b, ct, cd, _ = req('Inicio.aspx'); h = b.decode('utf-8', 'replace')
for m in re.finditer(r'ASPxButton6.{0,600}', h): p('  ', m.group(0)[:600].replace('\n', ' ')); break
for m in set(re.findall(r"https?://[^'\"\s<>]*c[aâ]mara[^'\"\s<>]*", h, re.I)): p('  url câmara:', m)
p('== fim')
