// Sincronização diária com as fontes oficiais.
//
//   npm run ingest -- --ano 2026                 # busca tudo, grava no Supabase e exporta public/dataset.json
//   npm run ingest -- --ano 2026 --sem-banco     # só exporta o JSON (site estático sem banco)
//   npm run ingest -- --ano 2026 --usar-cache    # reaproveita as respostas já baixadas da API (testes)
//
// Variáveis: veja .env.example

import { mkdirSync, writeFileSync } from 'node:fs';
import pg from 'pg';
import { DB, TCE } from './config';
import { consultarEmpenhos, consultarLicitacoes } from './sources/sys523';
import { baixarEmpenhosTce } from './sources/tce-rs';
import { enriquecerCnpjs } from './sources/cnpj';
import { lerArquivoOpcional, lerContratosJson, lerDiariasCsv } from './sources/portal';
import { montarBundle } from './merge';
import { paraDataset } from './export';
import { gravarBundle } from './load';
import { onlyDigits } from './normalize';

const args = process.argv.slice(2);
const flag = (n: string) => args.includes(`--${n}`);
const valor = (n: string) => args[args.indexOf(`--${n}`) + 1];
const ano = Number(flag('ano') ? valor('ano') : new Date().getFullYear());
const usarCache = flag('usar-cache');
const semBanco = flag('sem-banco') || !DB.url;

async function main() {
  const t0 = Date.now();
  console.log(`▶ Olho Vivo Gaurama — sincronização ${ano}`);

  console.log('1/6 Empenhos (API da prefeitura)…');
  const sysEmpenhos = await consultarEmpenhos(ano, usarCache);
  console.log(`    ${sysEmpenhos.length} empenhos`);

  console.log('2/6 Licitações do ano e do anterior (para histórico de preços)…');
  const sysLicitacoes = [...(await consultarLicitacoes(ano, usarCache)), ...(await consultarLicitacoes(ano - 1, true))];
  console.log(`    ${sysLicitacoes.length} licitações`);

  console.log('3/6 TCE-RS (datas, secretarias, pagamentos)…');
  const tce = await baixarEmpenhosTce(ano);
  const tceAnterior = TCE.empenhosCsvUrl ? await baixarEmpenhosTce(ano - 1).catch(() => []) : [];
  console.log(`    ${tce.length} registros do ano, ${tceAnterior.length} do ano anterior`);

  console.log('4/6 CNPJs (BrasilAPI, com cache)…');
  const cnpjs = await enriquecerCnpjs(sysEmpenhos.map((e) => onlyDigits(e.cpfCnpj)));

  const historicoAnterior = Array.from({ length: 12 }, (_, i) => ({
    mes: i + 1,
    valor: tceAnterior.filter((t) => Number(t.dataEmpenho?.slice(5, 7)) === i + 1).reduce((s, t) => s + t.valorEmpenhado, 0),
  }));

  console.log('5/6 Normalizando e rodando regras de alerta…');
  const bundle = montarBundle({
    ano,
    sysEmpenhos,
    sysLicitacoes,
    tce,
    cnpjs,
    contratos: lerArquivoOpcional(process.env.CONTRATOS_JSON, lerContratosJson, []),
    diarias: lerArquivoOpcional(process.env.DIARIAS_CSV, lerDiariasCsv, []),
    historicoAnterior,
    entidades: process.env.SYS523_ENTIDADES ? process.env.SYS523_ENTIDADES.split(',').map(Number) : undefined,
    municipioCnpj: onlyDigits(process.env.MUNICIPIO_CNPJ) || undefined,
  });
  console.log(`    ${bundle.empenhos.length} gastos · ${bundle.fornecedores.length} credores · ${bundle.alertas.length} alertas`);

  console.log('6/6 Gravando…');
  let idsFornecedor: Map<string, number> | undefined;
  if (!semBanco) {
    const client = new pg.Client({ connectionString: DB.url, ssl: { rejectUnauthorized: true } });
    await client.connect();
    const run = await client.query(`insert into public.sync_runs (fonte, ano) values ('diaria', $1) returning id`, [ano]);
    try {
      const r = await gravarBundle(client, bundle);
      await client.query(`update public.sync_runs set status = 'ok', finalizado_em = now(), registros = $2 where id = $1`, [run.rows[0].id, r.empenhos]);
      idsFornecedor = new Map((await client.query('select id, cpf_cnpj from public.fornecedores')).rows.map((x) => [x.cpf_cnpj, Number(x.id)]));
      console.log(`    Supabase: ${r.empenhos} empenhos, ${r.alertas} alertas, painéis atualizados`);
    } catch (e) {
      await client.query(`update public.sync_runs set status = 'erro', finalizado_em = now(), erro = $2 where id = $1`, [run.rows[0].id, String(e)]);
      throw e;
    } finally {
      await client.end();
    }
  } else {
    console.log('    (sem DATABASE_URL: pulando o banco)');
  }

  const ds = paraDataset(bundle, { origem: 'oficial', hoje: new Date().toLocaleDateString('sv-SE', { timeZone: 'America/Sao_Paulo' }), idsFornecedor });
  // Proteção: sem as datas do TCE-RS os gastos não entram no extrato. Nunca substitui
  // um snapshot bom por um vazio — o site continua mostrando a última versão válida.
  if (!ds.gastos.length) {
    console.error('✖ Nenhum gasto com data (confira TCE_EMPENHOS_CSV_URL). public/dataset.json mantido como estava.');
    process.exit(2);
  }
  mkdirSync('public', { recursive: true });
  writeFileSync('public/dataset.json', JSON.stringify(ds));
  console.log(`✔ public/dataset.json atualizado em ${((Date.now() - t0) / 1000).toFixed(0)} s`);
}

main().catch((e) => {
  console.error('✖', e.message);
  process.exit(1);
});

