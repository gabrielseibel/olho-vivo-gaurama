#!/usr/bin/env python3
"""Busca no Wikimedia Commons fotos candidatas (licença livre) para cada tipo de produto.

Entrada: coleta/fotos-busca.json [{id, busca}]. Saída: coleta/fotos/<id>__<n>.jpg (largura 330)
e coleta/fotos/candidatos.json com título, autor, licença e links para dar o crédito.
A escolha final de cada foto é feita por uma pessoa olhando a folha de contato.
"""
import html, json, os, re, time, urllib.parse, urllib.request

OUT = 'coleta/fotos'
UA = 'OlhoVivoGaurama/1.0 (https://github.com/gabrielseibel/olho-vivo-gaurama; transparencia municipal)'
API = 'https://commons.wikimedia.org/w/api.php'
LIVRES = re.compile(r'^(cc0|public domain|pd|cc by(-sa)? \d|cc by(-sa)?$)', re.I)
os.makedirs(OUT, exist_ok=True)


def get(url):
    for t in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                return r.read()
        except Exception as e:
            print('  erro', url[:120], repr(e), flush=True)
            time.sleep(3 * (t + 1))
    return None


def limpo(t):
    return html.unescape(re.sub(r'<[^>]+>', '', t or '')).strip()[:120]


arq = f'{OUT}/candidatos.json'
cand = json.load(open(arq)) if os.path.exists(arq) else {}
for c in json.load(open('coleta/fotos-busca.json')):
    if c['id'] in cand and cand[c['id']].get('busca') == c['busca'] and cand[c['id']].get('opcoes'):
        continue
    q = {'action': 'query', 'format': 'json', 'generator': 'search', 'gsrsearch': c['busca'] + ' filetype:bitmap', 'gsrnamespace': '6',
         'gsrlimit': '20', 'prop': 'imageinfo', 'iiprop': 'url|size|mime|extmetadata', 'iiurlwidth': '330',
         'iiextmetadatafilter': 'LicenseShortName|Artist|LicenseUrl'}
    if c.get('categorias'):  # lista de categorias do Commons: não usa o buscador (que às vezes recusa por excesso de acesso)
        paginas = []
        for cat in c['categorias']:
            qc = {k: v for k, v in q.items() if not k.startswith('gsr')}
            qc.update({'generator': 'categorymembers', 'gcmtitle': cat, 'gcmtype': 'file', 'gcmlimit': '40'})
            bc = get(API + '?' + urllib.parse.urlencode(qc))
            ps = list((json.loads(bc) if bc else {}).get('query', {}).get('pages', {}).values())
            print(f'  {c["id"]}: {cat} -> {len(ps)} arquivos', flush=True)
            paginas += ps
            time.sleep(2)
        c = dict(c, busca=c['busca'] + ' | ' + ' '.join(c['categorias']))
    for tentativa in range(0 if c.get('categorias') else 6):
        b = get(API + '?' + urllib.parse.urlencode(q))
        if not (b and b'too-busy' in b[:300]):
            break
        print('  busca ocupada; esperando', 20 * (tentativa + 1), 's', flush=True)
        time.sleep(20 * (tentativa + 1))
    if not c.get('categorias'):
        print(f'  {c["id"]}: {len((json.loads(b) if b else {}).get("query", {}).get("pages", {}))} resultados brutos', flush=True)
        paginas = sorted((json.loads(b) if b else {}).get('query', {}).get('pages', {}).values(), key=lambda p: p.get('index', 99))
    lista = []
    for p in paginas:
        ii = (p.get('imageinfo') or [{}])[0]
        meta = ii.get('extmetadata', {})
        lic = meta.get('LicenseShortName', {}).get('value', '')
        w, h = ii.get('width', 0), ii.get('height', 0)
        if ii.get('mime') not in ('image/jpeg', 'image/png') or w < 500 or not h or not (0.6 <= w / h <= 1.9) or not LIVRES.search(lic.strip()):
            continue
        n = len(lista)
        img = get(ii['thumburl'])
        if not img:
            continue
        open(f'{OUT}/{c["id"]}__{n}.jpg', 'wb').write(img)
        lista.append({'n': n, 'titulo': p['title'], 'autor': limpo(meta.get('Artist', {}).get('value')), 'licenca': lic,
                      'licencaUrl': meta.get('LicenseUrl', {}).get('value', ''), 'pagina': ii.get('descriptionurl'), 'thumb': ii['thumburl']})
        time.sleep(8)
        if len(lista) == (12 if 'categorias' in c else 6):
            break
    for v in os.listdir(OUT):  # tira fotos antigas desta categoria que sobraram
        m = re.match(re.escape(c['id']) + r'__(\d+)\.jpg$', v)
        if m and int(m.group(1)) >= len(lista):
            os.remove(f'{OUT}/{v}')
    cand[c['id']] = {'busca': c['busca'], 'opcoes': lista}
    print(f'{c["id"]:16} {len(lista)} candidatas', flush=True)
    json.dump(cand, open(arq, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    time.sleep(8)
