// Junta as fontes num modelo único:
//   sys523 (valor, credor, descrição) + TCE-RS (data, secretaria, liquidação, pagamento)
//   + BrasilAPI (nome e data de abertura do CNPJ).

import type {
  Bundle, CnpjInfo, Contrato, ContratoRaw, Diaria, DiariaRaw, Empenho, Fornecedor, Item, Licitacao,
  Sys523Empenho, Sys523Licitacao, TceEmpenho,
} from './types';
import type { TipoCredor } from '../lib/types';
import { categorizar, itemComparavel } from './categorize';
import { centavos, hashCurto, limparDescricao, nomeEmpresa, onlyDigits, parseData, parseNumero, semAcento } from './normalize';
import { detectarAlertas } from './rules';

const ORGAO_PUBLICO = /\b(munic[ií]pio|prefeitura|c[aâ]mara (municipal|de vereadores)|fundo municipal|estado do|cons[oó]rcio (p[uú]blico|intermunicipal)|instituto de previd|inss|receita federal|secretaria da fazenda)\b/i;
const FOLHA = /folha de pagamento|encargos patronais|obriga[cç][oõ]es patronais|13[ºo°]? sal[aá]rio|vencimentos e vantagens/i;
const SEM_LICITACAO = /dispensa|inexig|chamada p[uú]blica/i;

export interface Fontes {
  ano: number;
  sysEmpenhos: Sys523Empenho[];
  sysLicitacoes: Sys523Licitacao[];
  tce: TceEmpenho[];
  cnpjs: Map<string, CnpjInfo | null>;
  contratos: ContratoRaw[];
  diarias: DiariaRaw[];
  historicoAnterior: { mes: number; valor: number }[];
  entidades?: number[];            // filtra entidades (ex.: excluir Câmara)
  municipioCnpj?: string;          // CNPJ da própria prefeitura (credor de folha em alguns sistemas)
}

export function normalizarLicitacao(r: Sys523Licitacao): Licitacao {
  const itens: Item[] = (r.listaItensxLicitacoes ?? []).map((i) => ({
    codigo: i.codigo,
    descricao: limparDescricao(i.descricao),
    descricaoCompleta: i.descricaoCompleta ? limparDescricao(i.descricaoCompleta) : null,
    itemNormalizado: itemComparavel(`${i.descricao} ${i.descricaoCompleta ?? ''}`, i.unidade),
    quantidade: i.quantidade ?? null,
    unidade: i.unidade ?? null,
    // A API traz o valor estimado por item; se a versão de Gaurama trouxer o homologado, ele tem preferência.
    valorUnitario: parseNumero((i as Record<string, unknown>).valorUnitarioHomologado ?? i.valorUnitarioEstimado) || null,
    valorTotal: parseNumero((i as Record<string, unknown>).valorTotalHomologado ?? i.valorTotalEstimado) || null,
  }));
  return {
    key: `${r.entidade}-${r.ano}-${r.numeroLicitacao}`,
    entidade: r.entidade,
    ano: r.ano,
    numero: r.numeroLicitacao,
    modalidade: (r.modalidade ?? 'Não informada').trim(),
    numeroModalidade: r.numeroModalidade ?? null,
    situacao: r.situacao ?? null,
    abertura: parseData(r.abertura),
    homologacao: parseData(r.homologacao),
    prazoInicial: parseData(r.prazoInicial),
    prazoFinal: parseData(r.prazoFinal),
    valorEstimado: r.valorEstimado ?? null,
    valorHomologado: r.valorHomologado ?? null,
    objetivo: r.objetivo ?? null,
    objetivoLimpo: r.objetivo ? limparDescricao(r.objetivo) : null,
    semLicitacao: SEM_LICITACAO.test(r.modalidade ?? ''),
    itens,
    raw: r,
  };
}

function tipoDoCredor(doc: string, nome: string, descricao: string, municipioCnpj?: string): TipoCredor {
  if (!doc || doc === municipioCnpj || FOLHA.test(descricao)) return 'FOLHA';
  if (doc.length === 11) return 'PF';
  if (ORGAO_PUBLICO.test(nome)) return 'ORGAO';
  return 'PJ';
}

export function montarBundle(f: Fontes): Bundle {
  const licitacoes = f.sysLicitacoes.map(normalizarLicitacao);
  const licPorNumero = new Map<string, Licitacao>();
  for (const l of licitacoes) licPorNumero.set(`${l.ano}-${l.numero}`, l);

  const tcePorChave = new Map<string, TceEmpenho>();
  for (const t of f.tce) tcePorChave.set(`${t.ano}-${t.numero}`, t);

  const fornecedores = new Map<string, Fornecedor>();
  const empenhos: Empenho[] = [];
  let semTce = 0;

  for (const s of f.sysEmpenhos) {
    if (f.entidades?.length && !f.entidades.includes(s.entidade)) continue;
    const key = `${s.ano}-${s.numeroEmpenho}`;
    let t = tcePorChave.get(key);
    const docApi = onlyDigits(s.cpfCnpj);
    // Proteção contra numeração diferente entre sistemas: só aceita o par se o credor bate.
    if (t && docApi && t.cpfCnpj && onlyDigits(t.cpfCnpj) !== docApi) t = undefined;
    if (!t) semTce++;

    const descricao = limparDescricao(s.descricao);
    const nomeBruto = (docApi && f.cnpjs.get(docApi)?.razao_social) || t?.credorNome || '';
    const tipo = tipoDoCredor(docApi, nomeBruto, s.descricao, f.municipioCnpj);
    const doc = tipo === 'FOLHA' ? 'FOLHA' : docApi;
    const credorNome = tipo === 'FOLHA' ? 'Servidores municipais (folha e encargos)' : nomeEmpresa(nomeBruto || 'Não informado');

    if (!fornecedores.has(doc)) {
      const c = docApi ? f.cnpjs.get(docApi) : null;
      fornecedores.set(doc, {
        cpfCnpj: doc,
        tipo,
        nome: credorNome,
        nomeFantasia: c?.nome_fantasia ? nomeEmpresa(c.nome_fantasia) : null,
        dataAbertura: parseData(c?.data_inicio_atividade),
        cnae: c?.cnae_fiscal_descricao ?? null,
        municipio: c?.municipio ? nomeEmpresa(c.municipio) : null,
        uf: c?.uf ?? null,
        situacao: c?.descricao_situacao_cadastral ?? null,
      });
    }

    const lic = t?.numeroLicitacao ? licPorNumero.get(`${s.ano}-${t.numeroLicitacao}`) : undefined;
    const modalidade = lic?.modalidade ?? t?.modalidade ?? null;
    const aplicaLicitacao = tipo === 'PJ' || tipo === 'PF';
    const categoria = categorizar(`${s.descricao} ${lic?.objetivo ?? ''}`, t?.elemento, t?.secretaria);

    empenhos.push({
      key,
      entidade: s.entidade,
      ano: s.ano,
      numero: s.numeroEmpenho,
      dataEmpenho: t?.dataEmpenho ?? null,
      cpfCnpj: doc,
      tipoCredor: tipo,
      credorNome,
      descricaoOriginal: s.descricao,
      descricao,
      fonteRecurso: s.fonteRecurso ?? null,
      secretaria: t?.secretaria ? nomeEmpresa(t.secretaria) : null,
      elemento: t?.elemento ?? null,
      categoria,
      modalidade,
      numeroLicitacao: t?.numeroLicitacao ?? null,
      licitacaoKey: lic?.key ?? null,
      semLicitacao: aplicaLicitacao && categoria !== 'diarias' && (lic?.semLicitacao ?? SEM_LICITACAO.test(modalidade ?? '')),
      valorEmpenhado: centavos(parseNumero(s.valor)),
      valorLiquidado: centavos(t?.valorLiquidado ?? 0),
      valorPago: centavos(t?.valorPago ?? 0),
      dataUltimoPagamento: t?.dataUltimoPagamento ?? null,
      origem: t ? ['sys523', 'tce'] : ['sys523'],
      raw: { sys523: s, tce: t },
    });
  }
  if (semTce) console.warn(`  ⚠ ${semTce} empenhos sem correspondência no TCE-RS (ficam sem data/secretaria até a próxima remessa).`);

  const contratos: Contrato[] = f.contratos.map((c) => ({
    key: `${c.ano}-${c.numero}`,
    ano: c.ano,
    numero: c.numero,
    cpfCnpj: onlyDigits(c.cnpj),
    objeto: limparDescricao(c.objeto),
    valorInicial: c.valorInicial,
    dataAssinatura: parseData(c.dataAssinatura),
    licitacaoKey: c.numeroLicitacao ? licPorNumero.get(`${c.ano}-${c.numeroLicitacao}`)?.key ?? null : null,
    aditivos: c.aditivos,
  }));
  for (const c of contratos) {
    if (!fornecedores.has(c.cpfCnpj)) {
      const info = f.cnpjs.get(c.cpfCnpj);
      fornecedores.set(c.cpfCnpj, {
        cpfCnpj: c.cpfCnpj, tipo: 'PJ', nome: nomeEmpresa(info?.razao_social ?? 'Não informado'),
        nomeFantasia: null, dataAbertura: parseData(info?.data_inicio_atividade), cnae: info?.cnae_fiscal_descricao ?? null,
        municipio: info?.municipio ?? null, uf: info?.uf ?? null, situacao: info?.descricao_situacao_cadastral ?? null,
      });
    }
  }

  const diarias: Diaria[] = f.diarias.map((d) => ({
    ...d,
    destino: nomeEmpresa(d.destino),
    secretaria: nomeEmpresa(d.secretaria),
    cargo: nomeEmpresa(d.cargo),
    ano: Number((parseData(d.dataSaida) ?? `${f.ano}`).slice(0, 4)),
    dataSaida: parseData(d.dataSaida)!,
    dataRetorno: parseData(d.dataRetorno),
    chave: hashCurto(semAcento(`${d.dataSaida}|${d.servidor}|${d.destino}|${d.valorTotal}|${d.numeroEmpenho ?? ''}`)),
  }));

  const listaFornecedores = [...fornecedores.values()];
  const alertas = detectarAlertas({ ano: f.ano, empenhos, fornecedores: listaFornecedores, licitacoes, contratos });

  return {
    ano: f.ano,
    empenhos,
    fornecedores: listaFornecedores,
    licitacoes,
    contratos,
    diarias,
    alertas,
    historicoAnterior: f.historicoAnterior,
  };
}
