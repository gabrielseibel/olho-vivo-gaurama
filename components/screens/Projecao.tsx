'use client';
// O que esperar dos próximos meses: projeção da receita e da folha, e meses fora do padrão (ingest/projecao.ts).
import type { AvisoProjecao, Projecao } from '../../lib/types';
import { useDados } from '../Dados';
import { brlCurto, maiuscula, MESES_CURTOS, mesAno, nomeMes } from '../format';
import { Cartao, Titulo } from '../ui';

const mesDe = (m: string) => Number(m.slice(5, 7));
const extenso = (m: string) => mesAno(`${m}-01`);

function Grafico({ r }: { r: NonNullable<Projecao['receita']> }) {
  const max = Math.max(...r.historico.map((h) => h.valor), ...r.previsao.map((p) => p.max));
  const alt = (v: number) => `${(100 * v) / max}%`;
  return (
    <>
      <div className="mt-4 flex h-32 items-end gap-[3px]" role="img" aria-label={`Receita dos últimos 12 meses e projeção: ${r.previsao.map((p) => `${extenso(p.mes)}, entre ${brlCurto(p.min)} e ${brlCurto(p.max)}`).join('; ')}`}>
        {r.historico.map((h) => <div key={h.mes} className="flex-1 rounded-t-[4px] bg-marca" style={{ height: alt(h.valor) }} />)}
        {r.previsao.map((p) => (
          <div key={p.mes} className="relative h-full flex-1">
            <div className="absolute inset-x-0 rounded-[4px] bg-[#A9CDE3]" style={{ bottom: alt(p.min), height: alt(p.max - p.min) }} />
            <div className="absolute inset-x-0 h-[3px] bg-[#1F6FB2]" style={{ bottom: alt(p.valor) }} />
          </div>
        ))}
      </div>
      <div className="mt-1.5 flex gap-[3px]" aria-hidden>
        {[...r.historico, ...r.previsao].map((h) => <span key={h.mes} className="flex-1 text-center text-[11px] text-suave">{MESES_CURTOS[mesDe(h.mes) - 1].slice(0, 1).toUpperCase()}</span>)}
      </div>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-suave">
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-marca" />Recebido</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-[3px] w-3 bg-[#1F6FB2]" />Previsto</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-[#A9CDE3]" />Faixa provável</span>
      </div>
    </>
  );
}

function Aviso({ a, tipo }: { a: AvisoProjecao; tipo: 'receita' | 'folha' }) {
  return (
    <li className="px-4 py-3">
      <p className="flex items-baseline justify-between gap-3 text-[15px] font-semibold">
        <span>{maiuscula(extenso(a.mes))}: {tipo === 'receita' ? 'receita' : 'folha'} {a.acima ? 'acima' : 'abaixo'} do esperado</span>
        <span className="num shrink-0">{brlCurto(a.valor)}</span>
      </p>
      <p className="mt-0.5 text-[13.5px] leading-snug text-suave">
        {a.anterior ? `Em ${extenso(a.anterior.mes)} foi ${brlCurto(a.anterior.valor)}. O aviso aparece quando a folha muda mais de 8%; janeiro não entra na conta.`
          : <>O esperado era entre {brlCurto(a.min)} e {brlCurto(a.max)}.{a.principal ? ` O que mais ${a.principal.diferenca > 0 ? 'cresceu' : 'caiu'} sobre ${nomeMes(mesDe(a.mes))} do ano anterior: ${a.principal.nome} (${a.principal.diferenca > 0 ? '+' : '−'}${brlCurto(Math.abs(a.principal.diferenca))}).` : ''}</>}
      </p>
    </li>
  );
}

export function SecaoProjecao() {
  const { projecao: p, resumo } = useDados();
  if (!p || resumo.periodo) return null;
  const { receita: r, folha: f } = p;
  const prox = r?.previsao[0];
  const avisos = [...(r?.avisos ?? []).map((a) => ({ a, tipo: 'receita' as const })), ...(f?.avisos ?? []).map((a) => ({ a, tipo: 'folha' as const }))].sort((x, y) => y.a.mes.localeCompare(x.a.mes));
  return (
    <section aria-labelledby="projecao">
      <Titulo id="projecao">O que esperar dos próximos meses</Titulo>
      <Cartao as="div">
        {r && prox && (
          <div className="p-4">
            <p className="text-[14px] font-semibold text-suave">Receita prevista para {extenso(prox.mes)}</p>
            <p className="num mt-0.5 text-[26px] font-extrabold tracking-[-0.02em]">{brlCurto(prox.valor)}</p>
            <p className="num text-[14px] text-suave">Provável entre {brlCurto(prox.min)} e {brlCurto(prox.max)}, sem verbas de obras e emendas</p>
            <Grafico r={r} />
          </div>
        )}
        {f && (
          <div className="border-t border-linha p-4">
            <p className="text-[14px] font-semibold text-suave">Folha de pagamento até {extenso(f.ate)}</p>
            <p className="num mt-0.5 text-[20px] font-extrabold tracking-[-0.01em]">{brlCurto(f.min)} a {brlCurto(f.max)} por mês</p>
            <p className="mt-0.5 text-[13.5px] leading-snug text-suave">Em {extenso(f.ultimo.mes)} foi {brlCurto(f.ultimo.valor)}. Salários brutos dos servidores da prefeitura, sem 13º e encargos. Janeiro costuma vir menor e fica fora da conta.</p>
          </div>
        )}
        <div className="border-t border-linha">
          <p className="px-4 pt-3 text-[14px] font-semibold text-suave">Meses fora do padrão em {resumo.ano}</p>
          {avisos.length ? <ul className="divide-y divide-linha">{avisos.map((x) => <Aviso key={x.tipo + x.a.mes} {...x} />)}</ul>
            : <p className="px-4 pb-3 pt-1 text-[14px] text-suave">Nenhum até agora.</p>}
        </div>
        <p className="border-t border-linha px-4 py-3 text-[12.5px] leading-snug text-suave">
          Estimativa do Olho Vivo, não é dado oficial. {r ? `Receita: média dos últimos 12 meses ajustada pelo peso típico de cada mês, sem verbas de obras, emendas Pix e empréstimos. Nos últimos dois anos, essa conta errou ${r.erroPct}% em média. ` : ''}Fora do padrão não quer dizer irregular: repasses extras, reajustes e contratações também mudam os valores.
        </p>
      </Cartao>
    </section>
  );
}
