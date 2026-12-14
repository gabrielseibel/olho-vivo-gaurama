'use client';
// Carrega o snapshot diário (dataset.json) uma única vez e compartilha entre as telas.
// O arquivo é estático: o navegador guarda em cache e a troca de aba é instantânea.

import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import type { Dataset } from '@/lib/types';
import { descompactar, type GastosCompactos } from '@/lib/compacto';

const promessas = new Map<string, Promise<Dataset>>();
function carregar(url: string) {
  if (!promessas.has(url)) {
    promessas.set(url, fetch(url).then((r) => {
      if (!r.ok) throw new Error(`Não foi possível carregar os dados (${r.status}).`);
      return r.json().then((bruto: Dataset & { gastosC?: GastosCompactos }) => {
        const { gastosC, ...ds } = bruto;
        return {
          ...ds,
          gastos: gastosC ? descompactar(gastosC) : ds.gastos,
          base: url.replace(/dataset\.json(\?.*)?$/, ''),
          qualidade: ds.qualidade ?? { datas: 'exatas', erroMedianoDias: 0, pagamentos: true, secretarias: true, modalidades: 'completas', fontes: [] },
        } as Dataset;
      });
    }));
  }
  return promessas.get(url)!;
}

const Ctx = createContext<Dataset | null>(null);
export const useDados = () => {
  const d = useContext(Ctx);
  if (!d) throw new Error('DadosProvider ausente');
  return d;
};

export function DadosProvider({ url, children }: { url: string; children: ReactNode }) {
  const [ds, setDs] = useState<Dataset | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [tentativa, setTentativa] = useState(0);
  useEffect(() => {
    let vivo = true;
    carregar(url).then((d) => vivo && setDs(d)).catch((e) => {
      promessas.delete(url);
      if (vivo) setErro(e.message);
    });
    return () => { vivo = false; };
  }, [url, tentativa]);

  if (erro) {
    return (
      <div className="mx-auto max-w-[520px] px-6 py-20 text-center">
        <p className="text-[18px] font-bold">Os dados não carregaram</p>
        <p className="mt-2 text-[15px] text-suave">{erro} Confira sua conexão e tente de novo.</p>
        <button type="button" onClick={() => { setErro(null); setTentativa((t) => t + 1); }} className="mt-5 h-11 rounded-xl bg-marca px-5 text-[15px] font-bold text-white">
          Tentar de novo
        </button>
      </div>
    );
  }
  if (!ds) return <Esqueleto />;
  return <Ctx.Provider value={ds}>{children}</Ctx.Provider>;
}

function Esqueleto() {
  return (
    <div className="mx-auto max-w-[520px] animate-pulse px-4 pt-6" aria-busy="true" aria-label="Carregando os gastos">
      <div className="h-11 w-2/3 rounded-xl bg-slate-200" />
      <div className="mt-6 h-52 rounded-[24px] bg-slate-200" />
      <div className="mt-4 h-28 rounded-2xl bg-slate-200" />
      <div className="mt-4 h-40 rounded-2xl bg-slate-200" />
    </div>
  );
}
