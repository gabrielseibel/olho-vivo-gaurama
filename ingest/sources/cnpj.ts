// Enriquecimento de CNPJ (razão social, data de abertura, atividade) via BrasilAPI,
// com cache em disco para não repetir consultas a cada execução diária.

import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';
import { CNPJ_API } from '../config';
import type { CnpjInfo } from '../types';

const ARQ = CNPJ_API.cacheArquivo;
const dormir = (ms: number) => new Promise((r) => setTimeout(r, ms));

export async function enriquecerCnpjs(cnpjs: string[], maxIdadeDias = 90): Promise<Map<string, CnpjInfo | null>> {
  const cache: Record<string, { em: string; dado: CnpjInfo | null }> = existsSync(ARQ) ? JSON.parse(readFileSync(ARQ, 'utf8')) : {};
  const limite = Date.now() - maxIdadeDias * 86400000;
  const faltam = process.env.CNPJ_OFFLINE ? [] // testes sem rede: só o que já está em cache
    : [...new Set(cnpjs.filter((c) => c.length === 14))].filter((c) => !cache[c] || Date.parse(cache[c].em) < limite);

  for (const [i, cnpj] of faltam.entries()) {
    for (let tentativa = 1; tentativa <= 3; tentativa++) {
      try {
        const res = await fetch(`${CNPJ_API.base}/${cnpj}`, { signal: AbortSignal.timeout(20000) });
        if (res.status === 429) { await dormir(5000 * tentativa); continue; }
        if (res.status === 404) cache[cnpj] = { em: new Date().toISOString(), dado: null };
        else if (res.ok) cache[cnpj] = { em: new Date().toISOString(), dado: (await res.json()) as CnpjInfo };
        break;
      } catch (e) {
        console.warn(`  ⚠ CNPJ ${cnpj}: ${(e as Error).message}`);
      }
    }
    if (i % 50 === 49) {
      console.log(`  … ${i + 1}/${faltam.length} CNPJs consultados`);
      mkdirSync(dirname(ARQ), { recursive: true });
      writeFileSync(ARQ, JSON.stringify(cache));
    }
    await dormir(CNPJ_API.intervaloMs);
  }
  mkdirSync(dirname(ARQ), { recursive: true });
  writeFileSync(ARQ, JSON.stringify(cache, null, 0));
  return new Map(Object.entries(cache).map(([k, v]) => [k, v.dado]));
}
