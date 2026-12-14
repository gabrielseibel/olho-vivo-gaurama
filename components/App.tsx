'use client';
import { useDados } from './Dados';
import type { Aba, Params } from './nav';
import { Shell } from './Shell';
import { TelaEmpresas } from './screens/Empresas';
import { TelaGastos } from './screens/Gastos';
import { TelaRadar } from './screens/Radar';
import { TelaResumo } from './screens/Resumo';
import { TelaSalarios } from './screens/Salarios';

export function App({ aba, params }: { aba: Aba; params: Params }) {
  const ds = useDados();
  return (
    <Shell aba={aba} ds={ds}>
      {aba === 'resumo' && <TelaResumo />}
      {aba === 'gastos' && <TelaGastos params={params} />}
      {aba === 'empresas' && <TelaEmpresas params={params} />}
      {aba === 'salarios' && <TelaSalarios params={params} />}
      {aba === 'radar' && <TelaRadar />}
    </Shell>
  );
}
