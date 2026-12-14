#!/usr/bin/env python3
"""Sondagem 4 de Nonoai: contratos, detalhe completo de credor (export da grade 3),
planilha de pessoal, Câmara e TCE-RS. Guarda só amostras curtas (CPF mascarado)."""
import http.cookiejar, json, os, re, ssl, urllib.parse, urllib.request
from bs4 import BeautifulSoup
BASE = 'https://sistema.sinsoft.com.br/portal.nonoai-rs/'
OUT = 'coleta/nonoai'
UA = 'Mozilla/5.0 (X11; Linux x86_64) OlhoVivo/1.0'
CPF = re.compile(r'\b(\d{3})[.\s]?(\d{3})[.\s]?(\d{3})-?(\d{2})\b')
masc = lambda t: CPF.sub(lambda m: f'***.{m.group(2)}.{m.group(3)}-**', t)
os.makedirs(OUT, exist_ok=True)
jar = http.cookiejar.CookieJar()
class SemRedir(urllib.request.HTTPRedirectHandler):
    pass
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
LOG = open(f'{OUT}/log4.txt', 'w', encoding='utf-8')
def p(*a):
    m = ' '.join(str(x) for x in a); print(m, flush=True); LOG.write(m + '\n')
def req(url, dados=None, ref=None):
    url = url if url.startswith('http') else BASE + url
    corpo = urllib.parse.urlencode(dados).encode() if dados is not None else None
    h = {'User-Agent': UA, 'Referer': ref or url}
    if corpo: h['Content-Type'] = 'application/x-www-form-urlencoded'
    try:
        with op.open(urllib.request.Request(url, corpo, h), timeout=240) as r:
            b = r.read(); ct = r.headers.get('Content-Type', ''); cd = r.headers.get('Content-Disposition', ''); fim = r.geturl()
    except Exception as e:
        p('  ERRO', url[:120], repr(e)[:200]); return b'', '', '', url
    p(f'  {len(b):>9}b {ct} {cd} {"POST" if corpo else "GET"} {url[:110]} -> {fim[:110]}')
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
        rows = g.find_all('tr', class_=re.compile('dxgvDataRow'))
        pager = g.find(class_=re.compile('dxp-summary|dxpSummary'))
        out.append({'id': g.get('id')[-22:], 'cab': hdr, 'linhas': len(rows), 'pager': pager.get_text(' ', strip=True) if pager else None,
                    'amostra': [[masc(c.get_text(' ', strip=True))[:90] for c in r.find_all('td', recursive=False)] for r in rows[:n]]})
    return out
def botoes(html):
    s = BeautifulSoup(html, 'html.parser')
    return [((i.get('name') or '')[-60:], i.get('src') or i.get('value')) for i in s.find_all('input') if i.get('type') in ('image', 'submit') and 'MainContent' in (i.get('name') or '')]
def clicar(pag, html, nome, extra=None):
    d = campos(html)
    if nome.endswith('Button2') or nome.endswith('Confirma') or 'ASPxButton' in nome: d[nome] = 'x'
    else: d[nome + '.x'] = '8'; d[nome + '.y'] = '8'
    if extra: d.update(extra)
    return req(pag, d)
def arquivo(rot, b, ct, cd, n=1500):
    if 'html' in ct:
        p(f'  [{rot}] HTML', json.dumps(grades(b.decode('utf-8', 'replace')), ensure_ascii=False)[:2500])
    elif b[:4] == b'%PDF':
        open(f'/tmp/{rot}.pdf', 'wb').write(b)
        try:
            import subprocess
            t = subprocess.run(['pdftotext', '-layout', f'/tmp/{rot}.pdf', '-'], capture_output=True, text=True).stdout
            p(f'  [{rot}] PDF {len(b)}b texto:', masc(t[:3000]))
        except Exception as e: p('  pdftotext falhou', e)
    else:
        t = b.decode('latin1')
        p(f'  [{rot}] ARQ {ct} {cd} {len(b)}b:', masc(t[:n]).replace('\r', '').replace('\n', ' ⏎ '))
    return b

req('Inicio.aspx')
p('== Contratos_Aditivos')
b, ct, cd, _ = req('Contratos_Aditivos.aspx'); h = b.decode('utf-8', 'replace')
arquivo('contratos', b, ct, cd)
bt = botoes(h); p('  botões:', [x for x in bt if 'cell' not in x[0]][:20], '| por linha:', sorted({re.sub(r'cell\d+_', 'cell*_', x[0]) for x in bt if 'cell' in x[0]})[:8])
s = BeautifulSoup(h, 'html.parser')
p('  selects:', [(x.get('name')[-40:], [o.get_text(strip=True) for o in x.find_all('option')][:6]) for x in s.find_all('select')])
for n, src in bt:
    if 'cell' not in n and ('txt' in (src or '') or 'excell' in (src or '')):
        nome = next(i.get('name') for i in s.find_all('input') if (i.get('name') or '').endswith(n))
        arquivo('contratos-export-' + n[-14:], *clicar('Contratos_Aditivos.aspx', h, nome)[:3], n=2500)
        break
linha = next((i.get('name') for i in s.find_all('input') if re.search(r'cell0_\d+\$TC\$', i.get('name') or '')), None)
if linha:
    arquivo('contratos-detalhe', *clicar('Contratos_Aditivos.aspx', h, linha)[:3])

p('== Credor grande: detalhe completo (export da grade 3)')
b, ct, cd, _ = req('Emp_Empresas.aspx'); h = b.decode('utf-8', 'replace')
s = BeautifulSoup(h, 'html.parser')
# procurar "A. STREB" (958 mil) na 1ª página não dá; usar a busca da grade? testa filtro por texto
inputs_txt = [(i.get('name'), i.get('id')) for i in s.find_all('input', type='text') if 'MainContent' in (i.get('name') or '')]
p('  campos de texto:', inputs_txt[:8])
b, ct, cd, _ = clicar('Emp_Empresas.aspx', h, 'ctl00$MainContent$ASPxPageControl1$ASPxGridView1$cell4_7$TC$ImageButton18')
h2 = b.decode('utf-8', 'replace')
arquivo('detalhe-linha4', b, ct, cd)
for nome in ['ctl00$MainContent$ASPxPageControl1$ImageButton16', 'ctl00$MainContent$ASPxPageControl1$ImageButton10']:
    arquivo('detalhe-export-' + nome[-13:], *clicar('Emp_Empresas.aspx', h2, nome)[:3], n=4000)

p('== Licitação: itens e contratos da 1ª linha')
b, ct, cd, _ = req('Licitacoes.aspx'); h = b.decode('utf-8', 'replace')
s = BeautifulSoup(h, 'html.parser')
p('  botões por linha:', sorted({re.sub(r'cell\d+_', 'cell*_', x[0]) for x in botoes(h) if 'cell' in x[0]}))
for pad in [r'cell3_6\$TC\$', r'cell3_8\$TC\$', r'cell3_9\$TC\$']:
    nome = next((i.get('name') for i in s.find_all('input') if re.search(pad, i.get('name') or '')), None)
    if nome: arquivo('lic-' + pad[:7], *clicar('Licitacoes.aspx', h, nome)[:3])
a = [(x.get('href') or '')[:120] for x in s.find_all('a') if 'Itens' in x.get_text() or 'item' in (x.get('href') or '').lower()][:5]
p('  links de itens:', a)

p('== Planilha de pessoal (nov/2026)')
b, ct, cd, _ = req('WebPessoal.aspx'); h = b.decode('utf-8', 'replace')
d = campos(h); d['ctl00$MainContent$Dp_mes'] = '11'; d['ctl00$MainContent$Dp_Ano'] = '2026'; d['ctl00$MainContent$Confirma'] = 'Confirma'
b, ct, cd, _ = req('WebPessoal.aspx', d); h = b.decode('utf-8', 'replace')
arquivo('planilha', *clicar('WebPessoal.aspx', h, 'ctl00$MainContent$ASPxGridView1$cell0_0$TC$ASPxButton2')[:3])
p('== Estagiários')
b, ct, cd, _ = req('WebEstagiario.aspx'); arquivo('estagiarios', b, ct, cd)
p('== Câmara')
b, ct, cd, _ = req('Inicio.aspx'); h = b.decode('utf-8', 'replace')
b, ct, cd, fim = clicar('Inicio.aspx', h, 'ctl00$ASPxFormLayout1$ASPxButton6')
p('  câmara ->', fim)
s = BeautifulSoup(b.decode('utf-8', 'replace'), 'html.parser')
p('  links:', [(x.get_text(strip=True)[:30], (x.get('href') or '')[:100]) for x in s.find_all('a') if re.search('transpar|portal|sinsoft|camara', (x.get('href') or '') + x.get_text(), re.I)][:15])
p('== Portal do Servidor')
b, ct, cd, fim = req('http://solucoes.sinsoft.com.br/portal-do-servidor/')
p('  texto:', ' '.join(BeautifulSoup(b.decode('utf-8', 'replace'), 'html.parser').get_text(' ', strip=True).split())[:600])
p('== TCE-RS dados abertos')
for u in ['https://dados.tce.rs.gov.br/', 'https://dados.tce.rs.gov.br/api/3/action/package_search?q=empenhos&rows=5', 'https://dados.tce.rs.gov.br/dados/municipal/empenhos/2026/52700.csv.zip', 'https://dados.tce.rs.gov.br/dados/municipal/empenhos/2025/52700.csv.zip']:
    b, ct, cd, fim = req(u)
    if b and 'json' in ct: p('   ', b[:1500].decode('utf-8', 'replace'))
    elif b and 'html' in ct: p('   ', ' '.join(BeautifulSoup(b.decode('utf-8', 'replace'), 'html.parser').get_text(' ', strip=True).split())[:500])
p('== fim')
