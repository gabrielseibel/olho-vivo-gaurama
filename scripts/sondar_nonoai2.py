#!/usr/bin/env python3
"""Sondagem 2 de Nonoai: HTML completo (CPF mascarado) das páginas de despesas por favorecido e licitações,
e resumo das grades DevExpress (cabeçalhos, nº de linhas, paginação, botões de exportar)."""
import http.cookiejar, json, os, re, ssl, time, urllib.parse, urllib.request
from bs4 import BeautifulSoup
BASE = 'https://sistema.sinsoft.com.br/portal.nonoai-rs/'
OUT = 'coleta/nonoai'
UA = 'Mozilla/5.0 (X11; Linux x86_64) OlhoVivo/1.0'
CPF = re.compile(r'\b(\d{3})[.\s]?(\d{3})[.\s]?(\d{3})-?(\d{2})\b')
masc = lambda t: CPF.sub(lambda m: f'***.{m.group(2)}.{m.group(3)}-**', t)
os.makedirs(OUT, exist_ok=True)
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
log = open(f'{OUT}/log2.txt', 'w', encoding='utf-8')
def p(*a):
    m = ' '.join(str(x) for x in a); print(m, flush=True); log.write(m + '\n')
def req(pag, dados=None):
    corpo = urllib.parse.urlencode(dados).encode() if dados is not None else None
    h = {'User-Agent': UA, 'Referer': BASE + 'Inicio.aspx'}
    if corpo: h['Content-Type'] = 'application/x-www-form-urlencoded'
    with op.open(urllib.request.Request(BASE + pag, corpo, h), timeout=180) as r:
        b = r.read(); p(f'  {r.status} {len(b)}b {r.headers.get("Content-Type")} {r.headers.get("Content-Disposition","")} {pag}')
        return b
def grades(html):
    s = BeautifulSoup(html, 'html.parser')
    out = []
    for g in s.find_all('table', id=re.compile(r'GridView\d*$')):
        rows = g.find_all('tr', class_=re.compile('dxgvDataRow'))
        cab = [c.get_text(' ', strip=True)[:40] for c in g.find_all(['td', 'th'], class_=re.compile('dxgvHeader'))]
        pager = g.find(class_=re.compile('dxp-summary|dxpSummary|dxp-lead'))
        out.append({'id': g.get('id'), 'linhas': len(rows), 'cabecalho': cab[:20], 'pager': pager.get_text(' ', strip=True) if pager else None,
                    'amostra': [[masc(c.get_text(' ', strip=True))[:60] for c in r.find_all('td', recursive=False)] for r in rows[:3]]})
    botoes = [(i.get('name'), i.get('src') or i.get('value'), i.get('title')) for i in s.find_all('input') if i.get('type') in ('image', 'submit') and 'MainContent' in (i.get('name') or '')][:30]
    links = sorted({(a.get('href') or '') + ' | ' + a.get_text(' ', strip=True)[:40] for a in s.find_all('a') if (a.get('href') or '').lower().endswith('.aspx') and 'Emp_' in (a.get('href') or '') or 'javascript' in (a.get('href') or '')})[:40]
    return {'grades': out, 'botoes': botoes, 'links': links}
req('Inicio.aspx')
res = {}
for pag in ['Emp_Empresas.aspx', 'Emp_DespFuncao.aspx', 'Licitacoes.aspx']:
    b = req(pag); h = b.decode('utf-8', 'replace')
    open(f'{OUT}/{pag}.html', 'w', encoding='utf-8').write(masc(h))
    res[pag] = grades(h)
    time.sleep(1)
for pag in ['WebPessoal.aspx', 'Diarias.aspx']:
    b = req(pag); res[pag] = grades(b.decode('utf-8', 'replace'))
json.dump(res, open(f'{OUT}/grades.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
p('== fim')
