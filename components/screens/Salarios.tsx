'use client';
// Salários dos servidores: folha do mês mais recente do Portal da Transparência, em linguagem simples.
// Valores brutos (antes dos descontos). Aposentados, pensionistas, estagiários e aprendizes só em totais.

import { useEffect, useMemo, useRef, useState } from 'react';
import { ExternalLink, Search, X } from 'lucide-react';
import type { Pessoal, Servidor, Vinculo } from '@/lib/types';
import { useDados } from '../Dados';
import { brl, brlCurto, dataCurta, idade, int, nomeMes, pct, porExtenso } from '../format';
import { PARTES, VINCULOS } from '../labels';
import type { Params } from '../nav';
import { normalizar } from '../search';
import { Sheet } from '../Sheet';
import { Barra, Cartao, Chip, cx, Selo, Titulo, Vazio } from '../ui';

type Filtro = 'todos' | Vinculo | 'fg';
const ORDEM: Vinculo[] = ['concursado', 'contratado', 'cc', 'politico', 'outro'];

const mesRef = (ref: string) => `${nomeMes(Number(ref.slice(5, 7)))} de ${ref.slice(0, 4)}`;
const setorCurto = (s: string) => s.split(/,| e /)[0].trim();
const temFg = (s: Servidor) => s.vinculos.some((v) => v.fg.length > 0);
const somaFg = (s: Servidor) => s.vinculos.reduce((t, v) => t + (v.partes.gratificacoes ?? 0), 0);

function Selos({ s }: { s: Servidor }) {
  const v = s.vinculos[0];
  const fg = s.vinculos.flatMap((x) => x.fg);
  return (
    <span className="mt-2 flex flex-wrap gap-1.5">
      <Selo tom={v.vinculo === 'cc' || v.vinculo === 'politico' ? 'marca' : 'neutro'}>{v.cc ?? VINCULOS[v.vinculo].curto}</Selo>
      {fg.map((f) => <Selo key={f} tom="atencao">{f}</Selo>)}
      {s.vinculos.length > 1 && <Selo>{s.vinculos.length} vínculos</Selo>}
    </span>
  );
}

function DetalheServidor({ s, p, aoFechar }: { s: Servidor | null; p: Pessoal; aoFechar: () => void }) {
  const ds = useDados();
  const ref = `${p.referencia}-28`;
  return (
    <Sheet aberto={!!s} aoFechar={aoFechar} titulo="Servidor"
      rodape={
        <a href={ds.links.servidores ?? p.fonte} target="_blank" rel="noopener noreferrer"
          className="flex h-12 w-full items-center justify-center gap-2 rounded-xl border border-linha text-[15px] font-bold text-marca active:bg-slate-50">
          <ExternalLink size={18} aria-hidden /> Ver no portal oficial
        </a>
      }>
      {s && (
        <div>
          <p className="pt-1 text-[22px] font-extrabold leading-tight tracking-[-0.02em]">{s.nome}</p>
          <p className="mt-1 text-[15px] text-suave">{s.vinculos[0].funcao}, {s.vinculos[0].setor}</p>
          <div className="mt-4 rounded-2xl bg-fundo p-4">
            <p className="text-[13px] font-semibold text-suave">Salário bruto em {mesRef(p.referencia)}</p>
            <p className="num mt-1 text-[28px] font-extrabold tracking-[-0.02em]">{brl(s.total)}</p>
            <p className="num mt-0.5 text-[13.5px] text-suave">{s.posicao}º maior de {int(p.servidores.length)} na folha</p>
          </div>

          {s.vinculos.map((v, i) => {
            const partes = (Object.keys(PARTES) as (keyof typeof PARTES)[]).filter((k) => v.partes[k]);
            return (
              <section key={i} className="mt-5">
                {s.vinculos.length > 1 && <h3 className="mb-2 text-[15px] font-bold">Vínculo {i + 1} de {s.vinculos.length}: {brl(v.bruto)}</h3>}
                <dl className="divide-y divide-linha rounded-2xl border border-linha text-[14px]">
                  {([
                    ['Função', v.funcao],
                    ['Setor', v.setor],
                    v.lotacao ? ['Lotação no sistema', v.lotacao] : null,
                    ['Vínculo', v.cc ? `Cargo em comissão, nível ${v.cc}` : v.vinculo === 'outro' ? v.regime : VINCULOS[v.vinculo].curto],
                    v.admissao ? ['Na prefeitura desde', `${dataCurta(v.admissao)} (${idade(v.admissao, ref)})`] : null,
                    v.rescisao ? ['Desligamento', dataCurta(v.rescisao)] : null,
                  ].filter(Boolean) as [string, string][]).map(([k, x]) => (
                    <div key={k} className="flex items-start justify-between gap-4 px-4 py-3">
                      <dt className="shrink-0 text-suave">{k}</dt>
                      <dd className="text-right font-medium">{x}</dd>
                    </div>
                  ))}
                </dl>
                <p className="mt-2 px-1 text-[13px] leading-relaxed text-suave">{VINCULOS[v.vinculo].explicacao}</p>

                {partes.length > 0 && (
                  <>
                    <h4 className="mt-4 text-[13px] font-semibold text-suave">De onde vem o valor</h4>
                    <ul className="mt-2 space-y-3">
                      {partes.map((k) => (
                        <li key={k}>
                          <span className="flex items-baseline justify-between gap-3 text-[14px]">
                            <span>{PARTES[k]}</span>
                            <span className="num shrink-0 font-bold">{brl(v.partes[k]!)}</span>
                          </span>
                          <span className="mt-1.5 block"><Barra valor={v.partes[k]! / v.bruto} altura={6} cor={k === 'gratificacoes' ? '#B45309' : '#0E3B57'} /></span>
                        </li>
                      ))}
                    </ul>
                  </>
                )}
                {v.fg.length > 0 && (
                  <div className="mt-4 rounded-2xl bg-atencao-fundo/60 p-4">
                    <p className="text-[15px] font-bold">Recebe FG ou gratificação</p>
                    <ul className="mt-1 text-[14px] leading-relaxed">{v.fg.map((f) => <li key={f}>{f}</li>)}</ul>
                    <p className="mt-2 text-[13px] leading-relaxed text-[#7A3E06]">Valor a mais pago por assumir uma função de chefia, direção, coordenação ou outra tarefa extra, além do próprio cargo. O nome é o da rubrica na folha.</p>
                  </div>
                )}
              </section>
            );
          })}
          <p className="mt-5 text-[13px] leading-relaxed text-suave">
            Valor bruto, antes de INSS, imposto de renda e outros descontos. O valor líquido não aparece aqui porque depende de descontos pessoais.
            Pode variar de um mês para outro por horas extras, férias e convocações.
          </p>
        </div>
      )}
    </Sheet>
  );
}

export function TelaSalarios({ params }: { params: Params }) {
  const ds = useDados();
  const p = ds.pessoal;
  const [q, setQ] = useState('');
  const [filtro, setFiltro] = useState<Filtro>('todos');
  const [setor, setSetor] = useState<string | null>(null);
  const [aberto, setAberto] = useState<number | null>(params.servidor ?? null);
  const ranking = useRef<HTMLDivElement>(null);
  useEffect(() => { if (params.servidor) setAberto(params.servidor); }, [params.servidor]);

  const lista = p?.servidores ?? [];
  const total = lista.reduce((t, s) => t + s.total, 0);
  const porVinculo = useMemo(() => ORDEM.map((v) => {
    const vs = lista.filter((s) => s.vinculos[0].vinculo === v);
    return { v, n: vs.length, total: vs.reduce((t, s) => t + s.total, 0) };
  }).filter((x) => x.n > 0), [lista]);
  const fg = lista.filter(temFg);
  const totalFg = fg.reduce((t, s) => t + somaFg(s), 0);
  const porSetor = useMemo(() => {
    const m = new Map<string, { n: number; total: number }>();
    for (const s of lista) {
      const k = s.vinculos[0].setor;
      const x = m.get(k) ?? { n: 0, total: 0 };
      m.set(k, { n: x.n + 1, total: x.total + s.total });
    }
    return [...m.entries()].sort((a, b) => b[1].total - a[1].total);
  }, [lista]);

  const filtrada = useMemo(() => {
    const t = normalizar(q.trim());
    return lista.filter((s) =>
      (filtro === 'todos' || (filtro === 'fg' ? temFg(s) : s.vinculos[0].vinculo === filtro)) &&
      (!setor || s.vinculos.some((v) => v.setor === setor)) &&
      (!t || normalizar(`${s.nome} ${s.vinculos.map((v) => `${v.funcao} ${v.setor} ${v.cc ?? ''} ${v.fg.join(' ')}`).join(' ')}`).includes(t)));
  }, [lista, q, filtro, setor]);

  if (!p || !lista.length) {
    return <div className="px-4 pt-5"><Vazio titulo="Salários ainda não carregados" texto="A folha de pagamento entra na próxima atualização automática dos dados." /></div>;
  }

  const max = lista[0].total;
  const irPara = (f: Filtro, s: string | null = null) => {
    setFiltro(f); setSetor(s); setQ('');
    ranking.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };
  const servidor = aberto ? lista.find((s) => s.id === aberto) ?? null : null;
  const { aposentadosPensionistas: ap, estagiariosAprendizes: ea } = p.fora;

  return (
    <div className="space-y-6 px-4 pt-5">
      <div>
        <h1 className="text-[24px] font-extrabold leading-tight tracking-[-0.02em]">Salários dos servidores</h1>
        <p className="mt-1.5 text-[15px] leading-relaxed text-suave">
          Na folha de {mesRef(p.referencia)}, <b className="text-tinta">{int(lista.length)} pessoas</b> receberam <b className="num text-tinta">{porExtenso(total)}</b> brutos, antes dos descontos.
        </p>
      </div>

      <section aria-labelledby="vinculos">
        <Titulo id="vinculos">Por tipo de vínculo</Titulo>
        <Cartao as="div">
          <ul className="divide-y divide-linha">
            {porVinculo.map(({ v, n, total: t }) => (
              <li key={v}>
                <button type="button" onClick={() => irPara(v)} className="w-full px-4 py-3.5 text-left active:bg-slate-50">
                  <span className="flex items-baseline justify-between gap-3">
                    <span className="text-[15px] font-semibold">{VINCULOS[v].nome}</span>
                    <span className="num shrink-0 text-[15px] font-bold">{brlCurto(t)}</span>
                  </span>
                  <span className="num mt-0.5 flex justify-between gap-3 text-[13px] text-suave">
                    <span>{n} {n === 1 ? 'pessoa' : 'pessoas'}, média de {brl(t / n).replace(/,\d\d$/, '')}</span>
                    <span>{pct((100 * t) / total)}</span>
                  </span>
                  <span className="mt-2 block"><Barra valor={t / total} altura={6} /></span>
                </button>
              </li>
            ))}
            {fg.length > 0 && (
              <li>
                <button type="button" onClick={() => irPara('fg')} className="w-full px-4 py-3.5 text-left active:bg-slate-50">
                  <span className="flex items-baseline justify-between gap-3">
                    <span className="text-[15px] font-semibold">Com FG ou gratificação</span>
                    <span className="num shrink-0 text-[15px] font-bold">{brlCurto(totalFg)}</span>
                  </span>
                  <span className="mt-0.5 block text-[13px] leading-snug text-suave">
                    {fg.length} servidores recebem função gratificada (FG) ou gratificação por chefia, direção ou coordenação. O valor ao lado é só a parte paga por isso.
                  </span>
                </button>
              </li>
            )}
          </ul>
        </Cartao>
      </section>

      <section aria-labelledby="setores">
        <Titulo id="setores">Por setor</Titulo>
        <Cartao as="div">
          <ul className="divide-y divide-linha">
            {porSetor.map(([nome, x]) => (
              <li key={nome}>
                <button type="button" onClick={() => irPara('todos', nome)} className="w-full px-4 py-3 text-left active:bg-slate-50">
                  <span className="flex items-baseline justify-between gap-3">
                    <span className="min-w-0 truncate text-[15px] font-semibold">{nome}</span>
                    <span className="num shrink-0 text-[15px] font-bold">{brlCurto(x.total)}</span>
                  </span>
                  <span className="num mt-0.5 block text-[13px] text-suave">{x.n} {x.n === 1 ? 'pessoa' : 'pessoas'}</span>
                  <span className="mt-2 block"><Barra valor={x.total / porSetor[0][1].total} altura={5} cor="#64748B" /></span>
                </button>
              </li>
            ))}
          </ul>
        </Cartao>
      </section>

      <section aria-labelledby="ranking" ref={ranking} className="scroll-mt-20">
        <Titulo id="ranking">Quem recebe quanto</Titulo>
        <label className="relative block">
          <span className="sr-only">Buscar por nome, função ou setor</span>
          <Search size={20} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-suave" aria-hidden />
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Nome, função ou setor"
            className="h-12 w-full rounded-2xl border border-linha bg-white pl-11 pr-4 text-[16px] placeholder:text-slate-400 focus:border-marca focus:outline-none focus:ring-2 focus:ring-marca/20" />
        </label>
        <div className="sem-barra -mx-4 mt-3 flex gap-2 overflow-x-auto px-4 pb-1" role="group" aria-label="Filtrar por vínculo">
          <Chip ativo={filtro === 'todos'} onClick={() => setFiltro('todos')}>Todos</Chip>
          <Chip ativo={filtro === 'concursado'} onClick={() => setFiltro('concursado')}>Concursados</Chip>
          <Chip ativo={filtro === 'contratado'} onClick={() => setFiltro('contratado')}>Contratados</Chip>
          <Chip ativo={filtro === 'cc'} onClick={() => setFiltro('cc')}>CC</Chip>
          <Chip ativo={filtro === 'fg'} onClick={() => setFiltro('fg')}>FG</Chip>
          <Chip ativo={filtro === 'politico'} onClick={() => setFiltro('politico')}>Prefeito e secretários</Chip>
          {porVinculo.some((x) => x.v === 'outro') && <Chip ativo={filtro === 'outro'} onClick={() => setFiltro('outro')}>Outros</Chip>}
        </div>
        {setor && (
          <button type="button" onClick={() => setSetor(null)} className="mt-2 inline-flex h-9 items-center gap-1.5 rounded-full bg-marca-claro px-3.5 text-[14px] font-semibold text-marca">
            Setor: {setorCurto(setor)} <X size={16} aria-label="Tirar filtro de setor" />
          </button>
        )}
        <p className="num mt-3 px-1 text-[13px] text-suave">
          {filtrada.length === lista.length ? `${int(lista.length)} pessoas, do maior para o menor salário bruto` : `${int(filtrada.length)} de ${int(lista.length)} pessoas, somando ${brl(filtrada.reduce((t, s) => t + s.total, 0))}`}
        </p>
        <Cartao as="div" className="mt-2">
          {filtrada.length === 0 ? (
            <Vazio titulo="Ninguém encontrado" texto="Confira a grafia ou tire algum filtro." />
          ) : (
            <ol className="divide-y divide-linha">
              {filtrada.map((s) => (
                <li key={s.id}>
                  <button type="button" onClick={() => setAberto(s.id)} className="w-full px-4 py-3.5 text-left active:bg-slate-50">
                    <span className="flex items-start gap-3">
                      <span className="num mt-0.5 w-8 shrink-0 text-[14px] font-bold text-suave">{s.posicao}º</span>
                      <span className="min-w-0 flex-1">
                        <span className="flex items-baseline justify-between gap-3">
                          <span className="truncate text-[15px] font-semibold">{s.nome}</span>
                          <span className="num shrink-0 text-[15px] font-bold">{brl(s.total)}</span>
                        </span>
                        <span className="mt-0.5 block truncate text-[13px] text-suave">{s.vinculos[0].funcao}, {setorCurto(s.vinculos[0].setor)}</span>
                        <span className="mt-2 block"><Barra valor={s.total / max} altura={5} /></span>
                        <Selos s={s} />
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ol>
          )}
        </Cartao>
      </section>

      <footer className={cx('space-y-2 px-1 pb-4 text-[13px] leading-relaxed text-suave')}>
        <p>
          Salário bruto do mês, como publicado no Portal da Transparência da prefeitura (Relação de Servidores/Remunerações), sem os descontos.
          Pode variar de um mês para outro por horas extras, férias e convocações.
        </p>
        {(ap.n > 0 || ea.n > 0) && (
          <p>
            Não aparecem por nome:{ap.n > 0 ? ` ${ap.n} aposentados e pensionistas (${porExtenso(ap.total)} no mês)` : ''}{ap.n > 0 && ea.n > 0 ? ' e' : ''}
            {ea.n > 0 ? ` ${ea.n} estagiários e aprendizes (${porExtenso(ea.total)})` : ''}.
          </p>
        )}
        <p>
          <a className="font-semibold text-marca underline underline-offset-2" href={ds.links.servidores ?? p.fonte} target="_blank" rel="noopener noreferrer">Relação de servidores no portal oficial</a>.
        </p>
      </footer>

      <DetalheServidor s={servidor} p={p} aoFechar={() => setAberto(null)} />
    </div>
  );
}
