import {
  Fuel, GraduationCap, HardHat, HeartPulse, Music4, Package, Route, Users,
  type LucideIcon,
} from 'lucide-react';
import type { Categoria, StatusGasto, Regra } from '@/lib/types';

export const CATEGORIAS: Record<Categoria, { nome: string; curto: string; Icone: LucideIcon; cor: string; fundo: string }> = {
  obras: { nome: 'Obras e estradas', curto: 'Obras', Icone: HardHat, cor: '#7C5A2E', fundo: '#F3EBDD' },
  saude: { nome: 'Saúde', curto: 'Saúde', Icone: HeartPulse, cor: '#0E7490', fundo: '#DDF1F6' },
  educacao: { nome: 'Educação', curto: 'Educação', Icone: GraduationCap, cor: '#4338CA', fundo: '#E8E7FB' },
  eventos: { nome: 'Eventos e shows', curto: 'Eventos', Icone: Music4, cor: '#A21CAF', fundo: '#F7E6F8' },
  combustivel: { nome: 'Combustível', curto: 'Combustível', Icone: Fuel, cor: '#334155', fundo: '#E6EAF0' },
  diarias: { nome: 'Diárias de viagem', curto: 'Diárias', Icone: Route, cor: '#0369A1', fundo: '#DFEEF8' },
  folha: { nome: 'Salários e encargos', curto: 'Salários', Icone: Users, cor: '#475569', fundo: '#ECEFF3' },
  outros: { nome: 'Outros gastos', curto: 'Outros', Icone: Package, cor: '#64748B', fundo: '#F1F5F9' },
};

// "Zero jargão": como cada etapa da despesa aparece para o cidadão.
export const STATUS: Record<StatusGasto, { curto: string; longo: string; classe: string }> = {
  reservado: { curto: 'Reservado', longo: 'Reservado para pagar', classe: 'bg-slate-100 text-slate-700' },
  entregue: { curto: 'Entregue', longo: 'Serviço ou produto entregue', classe: 'bg-marca-claro text-marca' },
  pago: { curto: 'Transferido', longo: 'Dinheiro já transferido', classe: 'bg-ok-fundo text-ok' },
};

export const GLOSSARIO: { termo: string; tecnico: string; explicacao: string }[] = [
  { termo: 'Reservado para pagar', tecnico: 'Empenhado', explicacao: 'A prefeitura separou o dinheiro no orçamento para essa compra. É o primeiro passo de todo gasto.' },
  { termo: 'Serviço ou produto entregue', tecnico: 'Liquidado', explicacao: 'Um servidor conferiu que a empresa entregou o que foi comprado. Só depois disso a prefeitura pode pagar.' },
  { termo: 'Dinheiro já transferido', tecnico: 'Pago', explicacao: 'O dinheiro saiu da conta da prefeitura para quem recebeu.' },
  { termo: 'Compra sem licitação', tecnico: 'Dispensa ou inexigibilidade', explicacao: 'Compra feita sem disputa entre empresas. A lei permite em casos específicos: valores pequenos, emergência, fornecedor único, artista consagrado.' },
  { termo: 'Quem recebeu', tecnico: 'Credor ou favorecido', explicacao: 'A empresa, entidade ou pessoa que recebe o pagamento.' },
  { termo: 'Aditivo', tecnico: 'Termo aditivo', explicacao: 'Mudança num contrato já assinado: mais valor, mais prazo ou ambos. A lei limita os acréscimos de valor a 25% (50% em reformas).' },
  { termo: 'Diária', tecnico: 'Diária de viagem', explicacao: 'Valor pago ao servidor para cobrir alimentação e hospedagem quando ele viaja a trabalho.' },
];

export const NOME_REGRA: Record<Regra, string> = {
  compras_seguidas: 'Várias compras seguidas',
  aditivos_valor: 'Aditivo de valor',
  empresa_recente: 'Empresa aberta há pouco tempo',
  preco_unitario: 'Preço por unidade acima do usual',
  sem_licitacao_alto_valor: 'Compra sem licitação de valor alto',
  concentracao: 'Um fornecedor concentra os gastos',
};
