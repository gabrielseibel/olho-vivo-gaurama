// Projeção da receita e da folha com contas simples, e aviso de mês fora do padrão.
//
// Receita (sem verbas de obras, emendas Pix e empréstimos, que chegam em parcelas avulsas):
//   previsto = média dos últimos 12 meses × peso típico daquele mês.
//   O peso é o valor do mês dividido pela média dos 12 meses anteriores a ele, na média dos últimos 3 anos.
//   Escolhido com 2023-2024 entre 14 contas simples e conferido em 2025-2026 (erro de uns 9%).
// Folha (total bruto publicado, sem 13º): repete o último mês. Janeiro fica de fora, porque vem menor e sem regra.
//
// As faixas saem dos erros que a própria conta cometeu no passado: 80% para a projeção, 90% para os avisos.
// Cada mês só é comparado com o que se sabia antes dele.

import { existsSync, readdirSync, readFileSync } from 'node:fs';
import type { AvisoProjecao, Projecao, Receitas } from '../lib/types';
import { DIR_RECEITAS, lerReceitas } from './receitas';

export const DIR_FOLHA = 'ingest/cache/folha';
const HORIZONTE = 6;
const MUDANCA_FOLHA = 0.08;
const AVULSAS = new Set(['obras', 'emprestimos', 'emendas']);

export interface Serie { inicio: number; valores: number[] }   // inicio = ano * 12 + (mês - 1)
const media = (v: number[]) => v.reduce((a, b) => a + b, 0) / v.length;
const r2 = (v: number) => Math.round(v * 100) / 100;
export const rotulo = (i: number) => `${Math.floor(i / 12)}-${String((i % 12) + 1).padStart(2, '0')}`;

export function quantil(v: number[], p: number) {
  const s = [...v].sort((a, b) => a - b);
  const i = p * (s.length - 1);
  const l = Math.floor(i);
  return s[l] + (s[Math.min(l + 1, s.length - 1)] - s[l]) * (i - l);
}

/** média dos últimos 12 meses × peso típico do mês (média dos últimos 3 anos) */
export function preverSazonal(y: number[], h: number): number {
  const alvo = y.length + h;
  const pesos: number[] = [];
  for (let a = 1; a <= 3; a++) {
    const j = alvo - 12 * a;
    if (j >= 12 && j < y.length) pesos.push(y[j] / media(y.slice(j - 12, j)));
  }
  return media(y.slice(-12)) * (pesos.length ? media(pesos) : 1);
}

/** trecho final sem buracos da série */
function serieContinua(m: Map<number, number>): Serie | null {
  if (!m.size) return null;
  const fim = Math.max(...m.keys());
  let ini = fim;
  while (m.has(ini - 1)) ini--;
  return { inicio: ini, valores: Array.from({ length: fim - ini + 1 }, (_, i) => m.get(ini + i)!) };
}

const semAvulsas = (r: Receitas) => r.total - r.grupos.filter((g) => AVULSAS.has(g.id)).reduce((s, g) => s + g.valor, 0);

export function serieReceita(dir = DIR_RECEITAS): Serie | null {
  const m = new Map<number, number>();
  for (const n of existsSync(dir) ? readdirSync(dir) : []) {
    const x = /^(\d{4})-(\d{2})\.json$/.exec(n);
    const r = x && lerReceitas(Number(x[1]), Number(x[2]), dir);
    if (x && r) m.set(Number(x[1]) * 12 + Number(x[2]) - 1, r2(semAvulsas(r)));
  }
  return serieContinua(m);
}

export function serieFolha(dir = DIR_FOLHA): Map<number, number> {
  const m = new Map<number, number>();
  for (const n of existsSync(dir) ? readdirSync(dir).sort() : []) {
    const x = /^(\d{4})-(\d{2})\.json$/.exec(n);
    if (!x) continue;
    const f = JSON.parse(readFileSync(`${dir}/${n}`, 'utf8')) as { referencia: string; pessoas: { bruto: number }[] };
    if (f.referencia === `${x[1]}-${x[2]}` && f.pessoas.length) m.set(Number(x[1]) * 12 + Number(x[2]) - 1, r2(f.pessoas.reduce((s, p) => s + p.bruto, 0)));
  }
  return m;
}

/** a fonte de receita que mais mudou sobre o mesmo mês do ano anterior, no sentido do desvio */
function maiorMudanca(i: number, sinal: 1 | -1, dir: string): AvisoProjecao['principal'] {
  const itens = (k: number) => new Map((lerReceitas(Math.floor(k / 12), (k % 12) + 1, dir)?.grupos ?? [])
    .filter((g) => !AVULSAS.has(g.id)).flatMap((g) => g.itens.map((x) => [x.nome, x.valor] as const)));
  const agora = itens(i);
  const antes = itens(i - 12);
  let melhor: { nome: string; diferenca: number } | null = null;
  for (const nome of new Set([...agora.keys(), ...antes.keys()])) {
    const diferenca = r2((agora.get(nome) ?? 0) - (antes.get(nome) ?? 0));
    if (diferenca * sinal > 0 && (!melhor || Math.abs(diferenca) > Math.abs(melhor.diferenca))) melhor = { nome, diferenca };
  }
  return melhor;
}

export function projetarReceita(s: Serie, desde: number, dir = DIR_RECEITAS): Projecao['receita'] {
  const y = s.valores;
  if (y.length < 48) return null; // 12 meses de base, 12 de peso e 24 de erros
  const erros1: number[] = [];
  const erros: number[] = [];
  const avisos: AvisoProjecao[] = [];
  let somaErro = 0;
  let somaReal = 0;
  for (let t = 24; t < y.length; t++) {
    const previsto = preverSazonal(y.slice(0, t), 0);
    const i = s.inicio + t;
    if (i >= desde && erros1.length >= 12) {
      const [min, max] = [previsto * quantil(erros1, 0.05), previsto * quantil(erros1, 0.95)];
      if (y[t] < min || y[t] > max) avisos.push({ mes: rotulo(i), valor: y[t], min: r2(min), max: r2(max), acima: y[t] > max, principal: maiorMudanca(i, y[t] > max ? 1 : -1, dir) });
    }
    erros1.push(y[t] / previsto);
    for (let h = 0; h < HORIZONTE && t + h < y.length; h++) {
      const p = preverSazonal(y.slice(0, t), h);
      erros.push(y[t + h] / p);
      if (t >= y.length - 24) { somaErro += Math.abs(y[t + h] - p); somaReal += y[t + h]; }
    }
  }
  const [lo, hi] = [quantil(erros, 0.1), quantil(erros, 0.9)];
  return {
    historico: y.slice(-12).map((valor, k) => ({ mes: rotulo(s.inicio + y.length - 12 + k), valor })),
    previsao: Array.from({ length: HORIZONTE }, (_, h) => {
      const v = preverSazonal(y, h);
      return { mes: rotulo(s.inicio + y.length + h), valor: r2(v), min: r2(v * lo), max: r2(v * hi) };
    }),
    erroPct: Math.round((100 * somaErro) / somaReal),
    mesesUsados: y.length,
    avisos: avisos.reverse(),
  };
}

export function projetarFolha(m: Map<number, number>, desde: number): Projecao['folha'] {
  const s = [...m.entries()].filter(([i]) => i % 12 !== 0).sort((a, b) => a[0] - b[0]);
  if (s.length < 18) return null;
  const razoes: number[] = [];
  const avisos: AvisoProjecao[] = [];
  for (let k = 1; k < s.length; k++) {
    const antes = s[k - 1][1];
    const [i, valor] = s[k];
    if (i >= desde && Math.abs(valor / antes - 1) > MUDANCA_FOLHA) {
      avisos.push({ mes: rotulo(i), valor, min: r2(antes * (1 - MUDANCA_FOLHA)), max: r2(antes * (1 + MUDANCA_FOLHA)), acima: valor > antes, principal: null, anterior: { mes: rotulo(s[k - 1][0]), valor: antes } });
    }
    for (let h = 0; h < HORIZONTE && k + h < s.length; h++) razoes.push(s[k + h][1] / antes);
  }
  const [ult, valor] = s[s.length - 1];
  return { ultimo: { mes: rotulo(ult), valor }, ate: rotulo(ult + HORIZONTE), min: r2(valor * quantil(razoes, 0.1)), max: r2(valor * quantil(razoes, 0.9)), mesesUsados: s.length, avisos: avisos.reverse() };
}

/** Projeção para o ano corrente do site: usa tudo o que há em cache; os avisos são só daquele ano. */
export function calcularProjecao(ano: number): Projecao | null {
  const s = serieReceita();
  const receita = s ? projetarReceita(s, ano * 12) : null;
  const folha = projetarFolha(serieFolha(), ano * 12);
  return receita || folha ? { receita, folha } : null;
}
