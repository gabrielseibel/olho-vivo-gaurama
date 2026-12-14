'use client';
// Cola entre as telas e o Next.js: rotas reais (/gastos/?c=obras) e next/link.

import { useMemo } from 'react';
import NextLink from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { App } from '@/components/App';
import { DadosProvider } from '@/components/Dados';
import { NavProvider, paramsParaQuery, queryParaParams, type Aba, type LinkProps, type Nav, type Params } from '@/components/nav';

const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? '';
const rota = (aba: Aba, p?: Params) => `${aba === 'resumo' ? '/' : `/${aba}/`}${paramsParaQuery(p)}`;

function Link({ aba, params, children, ...rest }: LinkProps) {
  return <NextLink href={rota(aba, params)} {...rest}>{children}</NextLink>;
}

export function AppNext({ aba }: { aba: Aba }) {
  const router = useRouter();
  const sp = useSearchParams();
  const params = useMemo(() => queryParaParams(new URLSearchParams(sp.toString())), [sp]);
  const nav: Nav = useMemo(() => ({
    Link,
    ir: (a, p) => router.push(rota(a, p)),
    linkDoGasto: (id) => {
      const site = process.env.NEXT_PUBLIC_SITE_URL || (typeof window !== 'undefined' ? window.location.origin + BASE : '');
      return site ? `${site}/gastos/?e=${encodeURIComponent(id)}` : null;
    },
  }), [router]);

  return (
    <NavProvider value={nav}>
      <DadosProvider url={`${BASE}/dataset.json`}>
        <App aba={aba} params={params} />
      </DadosProvider>
    </NavProvider>
  );
}
