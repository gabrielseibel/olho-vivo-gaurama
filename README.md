# Olho Vivo Gaurama

Os gastos da Prefeitura de Gaurama/RS (IBGE 4308706) em linguagem simples, no celular.
Funciona como um extrato bancário: quanto foi gasto, com quem, o que foi comprado sem licitação,
e avisos automáticos com números oficiais para conferir.

> Os dados em `ingest/fixtures/data` são **de exemplo**: empresas, CNPJs (com dígito verificador
> propositalmente inválido) e valores são fictícios, mas o **formato** é idêntico ao das fontes reais.

## Rodar agora

```bash
npm install
npm run mock        # fixtures → pipeline completo → public/dataset.json
npm run dev         # http://localhost:3000
npm run build       # site estático em out/ (GitHub Pages, Vercel ou Netlify)
npm run test:sql    # aplica o schema num Postgres embutido e testa carga, busca e permissões
npm run preview     # prévia de arquivo único em preview-dist/ (sem Next)
```

Requer Node 20 ou mais novo.

## O que foi conferido nas fontes (dezembro/2026)

| Fonte | Situação |
|---|---|
| Portal sys523 de Gaurama (`sistema.gaurama.rs.gov.br:8181/sys523`) | Existe e está linkado no site da prefeitura, inclusive a página **Consulta Automatizada Dados Públicos**. A porta 8181 não abriu do ambiente onde o projeto foi montado. |
| API `consultar-empenhos` | Formato real conferido em outra prefeitura com o mesmo sistema (Carlos Gomes/RS). Retorna **só** `entidade, ano, numeroEmpenho, valor, cpfCnpj, fonteRecurso, descricao`. **Não traz** nome do credor, data, liquidação, pagamento, secretaria nem modalidade. |
| API `consultar-licitacoes` | Rica: modalidade, datas, valor homologado, objeto e itens com quantidade, unidade e preço unitário. |
| Limite de chamadas | A documentação oficial diz: **no máximo 1 chamada a cada 60 segundos**. O cliente espera 61 s entre chamadas. |
| TCE-RS (dados.tce.rs.gov.br) | Portal CKAN com "Balancete de despesa" por órgão e ano (empenhos, liquidações e pagamentos). Completa o que a API não traz. **Layout das colunas e código do órgão (48600) a confirmar**: o portal não abriu durante a montagem. |
| Limites de dispensa 2026 | R$ 65.492,11 (compras e serviços) e R$ 130.984,20 (obras e engenharia), Decreto 12.807/2025. |
| População | 5.665 habitantes (IBGE, Censo 2022). |

### Primeiro passo com os dados reais

1. Abra no navegador `https://sistema.gaurama.rs.gov.br:8181/sys523/publico/dadosPublicos.xhtml` e confira os
   **códigos de entidade** (Município, Câmara, fundos). Coloque os que interessam em `SYS523_ENTIDADES`
   (ex.: `1,3,4,5` para excluir a Câmara).
2. Teste uma chamada: `.../webresources/api/consultar-empenhos?ano=2026&numero=10`.
3. Baixe o CSV de despesa de Gaurama no TCE-RS, confira o cabeçalho e, se algum nome de coluna for diferente,
   acrescente em `ALIASES` (`ingest/sources/tce-rs.ts`). Nada mais precisa mudar.

## Estrutura

```
olho-vivo-gaurama/
├── app/                    Next.js (App Router): layout e as 4 rotas /, /gastos, /empresas, /radar
├── components/             Telas e componentes (independentes do Next; a prévia usa os mesmos)
│   ├── screens/            Resumo, Gastos, Empresas, Radar
│   ├── Gasto.tsx           Linha do extrato, detalhe, WhatsApp e documento oficial
│   ├── Detalhes.tsx        Gaveta com pilha (empresa → gasto → empresa…)
│   ├── Sheet.tsx           Bottom sheet acessível (Esc, arrastar, foco)
│   └── labels.ts           Tradução cidadã dos termos contábeis
├── lib/types.ts            Formato do dataset que o frontend lê
├── ingest/                 Sincronização (Node/TypeScript)
│   ├── sources/            sys523 (API), TCE-RS (CSV), BrasilAPI (CNPJ), portal (diárias, contratos)
│   ├── normalize.ts        Limpeza de texto: caixa alta, prefixos, acentos, CPF mascarado
│   ├── categorize.ts       Obras, Saúde, Educação, Eventos, Combustível, Diárias, Salários, Outros
│   ├── rules.ts            Regras de alerta (linguagem neutra)
│   ├── merge.ts            Junta as fontes
│   ├── load.ts             Upsert idempotente no Supabase
│   ├── export.ts           Gera public/dataset.json
│   ├── run.ts              Sincronização real
│   ├── build-mock.ts       Mesmo pipeline sobre os fixtures
│   └── fixtures/           Gerador e dados de exemplo no formato das fontes
├── supabase/migrations/    Schema completo
├── scripts/                Teste do SQL e build da prévia
└── .github/workflows/      Publicação no GitHub Pages + sincronização diária
```

## Arquitetura

```
 API sys523 (1 chamada/min) ─┐
 TCE-RS (CSV diário)        ─┼─► ingest/run.ts ─► Supabase (histórico, busca, API)
 BrasilAPI (CNPJ, cache)    ─┤        │
 Diárias/contratos (export) ─┘        └─► public/dataset.json ─► site estático no celular
```

O site lê um **snapshot diário** (`dataset.json`, ~60 KB compactado) em vez de consultar o banco a cada visita.
Abre rápido no 4G, custa zero para hospedar e continua no ar mesmo se o servidor da prefeitura cair.
O Supabase guarda o histórico, serve a busca em todos os anos (`buscar_gastos`) e pode alimentar outros usos.

### Banco (Supabase)

- Tabelas: `empenhos`, `licitacoes` + `licitacao_itens`, `fornecedores`, `contratos` + `aditivos`, `diarias`,
  `alertas_auditoria`, `parametros`, `sync_runs`.
- Busca em português sem acento (`pt_unaccent` + `pg_trgm`): "combustivel" acha "combustíveis", "asfal" acha "asfalto".
- Views materializadas para os cards: `mv_resumo_anual`, `mv_gasto_mensal`, `mv_gasto_categoria`,
  `mv_ranking_fornecedores`, `mv_precos_unitarios`, atualizadas por `atualizar_paineis()` ao fim da ingestão.
- RLS ligado em tudo. O público lê; só a ingestão escreve. **CPF completo e JSON bruto nunca são públicos**:
  o papel `anon` não tem acesso às colunas `cpf_cnpj` e `raw` (testado em `npm run test:sql`).

Para aplicar: cole `supabase/migrations/0001_schema.sql` no SQL Editor do projeto, ou use `supabase db push`.

## Publicar no GitHub Pages

O workflow `.github/workflows/pages.yml` faz tudo: instala, gera o site com o endereço certo
(`https://SEU-USUARIO.github.io/NOME-DO-REPO/`) e publica. Roda a cada push na `main`, todo dia às 6h17 e quando você mandar.

1. Crie um repositório (ex.: `olho-vivo-gaurama`) e envie o conteúdo desta pasta para a branch `main`.
2. No repositório: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. Abra a aba **Actions** e espere o "Publicar no GitHub Pages" ficar verde. O link aparece no próprio job.

Pronto: o site já funciona com os dados de exemplo (com o aviso amarelo no topo).

### Ligar os dados oficiais (quando confirmar as fontes)

Em **Settings → Secrets and variables → Actions**:

| Tipo | Nome | Valor |
|---|---|---|
| Variable | `SINCRONIZAR` | `true` |
| Variable | `TCE_EMPENHOS_CSV_URL` | URL do CSV de despesa do TCE-RS (aceita `{ano}`) |
| Variable | `SYS523_ENTIDADES` | ex.: `1,3,4,5` |
| Variable | `TCE_CODIGO_ORGAO` | `48600` (confirmar) |
| Secret | `DATABASE_URL` | conexão do Supabase (opcional: sem ela, só atualiza o site) |

A sincronização roda só na agenda diária e no disparo manual. Se ela falhar (servidor da prefeitura fora do ar,
TCE sem arquivo do dia), o site é publicado com o último snapshot bom: ele nunca fica vazio.
O snapshot novo é salvo de volta em `public/dataset.json`, então o histórico fica no próprio repositório.

Domínio próprio: configure em Settings → Pages → Custom domain; o workflow ajusta o endereço sozinho.

## Conectar os dados reais

```bash
cp .env.example .env      # preencha DATABASE_URL, TCE_EMPENHOS_CSV_URL, SYS523_ENTIDADES
npm run ingest -- --ano 2026
npm run build
```

A sincronização leva uns 3 minutos por causa do limite de 1 chamada por minuto da API.
No GitHub Pages isso já está automatizado (seção acima). Se o servidor da prefeitura recusar conexões vindas
dos servidores do GitHub, rode o mesmo comando numa máquina ou VPS no Brasil (ou num fluxo do n8n) e faça push
do `public/dataset.json`: o push republica o site.

## Avisos automáticos (Radar)

| Regra | Quando aparece | Nível |
|---|---|---|
| Várias compras seguidas | 3+ dispensas da mesma empresa e área em 30 dias, cada uma abaixo do limite, somando acima dele | Vale conferir |
| Aditivo de valor | Acréscimos acima de 25% do contrato (50% em reforma), ou 2+ aditivos de valor | Vale conferir / Para saber |
| Empresa aberta há pouco tempo | CNPJ aberto até 180 dias antes da primeira venda | Para saber |
| Preço por unidade acima do usual | Item comparável 20% acima da mediana das compras do município | Para saber |
| Compra sem licitação de valor alto | Dispensa/inexigibilidade que soma mais que o limite de dispensa | Para saber |
| Um fornecedor concentra os gastos | Uma empresa com 60%+ de uma área (área com R$ 100 mil+) | Para saber |

Os limiares ficam em `ingest/config.ts` (`REGRAS`). Todo aviso descreve um fato com números e o empenho de
origem, explica por que pode ter justificativa legal e **nunca** usa palavras como fraude, desvio ou
superfaturamento.

## Privacidade (LGPD)

- CPF de pessoa física aparece sempre mascarado (`***.456.789-**`), no site e na view pública.
- Nomes de servidores em diárias são informação pública (Lei de Acesso à Informação), mas os dados de exemplo
  usam só cargo e um número.

## Próximos passos sugeridos

1. Confirmar entidades e parâmetros na página de dados públicos de Gaurama.
2. Confirmar o layout do CSV do TCE-RS e ajustar `ALIASES`.
3. Exportar diárias e contratos/aditivos (portal ou LicitaCon) e apontar `DIARIAS_CSV` e `CONTRATOS_JSON`.
4. Publicar o site e definir `NEXT_PUBLIC_SITE_URL` para o link de compartilhamento no WhatsApp.
