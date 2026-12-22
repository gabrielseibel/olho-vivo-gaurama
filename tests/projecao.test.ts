import { test } from 'node:test';
import assert from 'node:assert/strict';
import { preverSazonal, projetarFolha, projetarReceita, quantil } from '../ingest/projecao';

const inicio = 2021 * 12;
// maio dobra; crescimento zero
const base = Array.from({ length: 60 }, (_, i) => (i % 12 === 4 ? 200 : 100));

test('a conta aprende o mês que sempre rende mais', () => {
  assert.ok(Math.abs(preverSazonal(base, 4) - 200) < 1e-6);
  assert.ok(Math.abs(preverSazonal(base, 0) - 100) < 1e-6);
});

test('só avisa o mês que sai da faixa, e a previsão do mês não usa o próprio mês', () => {
  const y = base.map((v, i) => v * (1 + 0.02 * Math.sin(i * 1.7)));
  const normal = projetarReceita({ inicio, valores: y }, 2025 * 12, '/nao-existe')!;
  y[58] = 180;
  const p = projetarReceita({ inicio, valores: y }, 2025 * 12, '/nao-existe')!;
  const a = p.avisos.find((x) => x.mes === '2025-11')!;
  assert.ok(a.acima && a.max < 115);
  assert.ok(!normal.avisos.some((x) => x.mes === '2025-11'));
  assert.equal(p.previsao[0].mes, '2026-01');
  assert.ok(p.previsao.every((x) => x.min < x.valor && x.max > x.valor));
});

test('com pouco histórico não projeta', () => {
  assert.equal(projetarReceita({ inicio, valores: base.slice(0, 40) }, inicio), null);
  assert.equal(projetarFolha(new Map([[inicio + 1, 10]]), inicio), null);
});

test('folha: ignora janeiro e avisa mudança acima de 8%', () => {
  const m = new Map(Array.from({ length: 36 }, (_, i) => [inicio + i, i % 12 === 0 ? 50 : i >= 25 ? 112 : 100] as [number, number]));
  const f = projetarFolha(m, 2023 * 12)!;
  assert.deepEqual(f.avisos.map((a) => a.mes), ['2023-02']);
  assert.equal(f.ultimo.valor, 112);
});

test('quantil', () => assert.equal(quantil([1, 2, 3, 4, 5], 0.5), 3));
