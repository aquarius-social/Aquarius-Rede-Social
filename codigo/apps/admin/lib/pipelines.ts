import type { Saude } from './admin';

// Catálogo dos pipelines: o que é FIXO (nome, fonte, cadência esperada). Estado e
// registros vêm do banco (admin_saude_pipelines, migration 0043): o estado é
// derivado do FRESCOR real — última sincronização vs. cadência esperada.
export type EstadoPipe = 'ok' | 'parcial' | 'fora';
export interface Pipe {
  id: string; nome: string; fonte: string; freq: string;
  /** Áreas de admin_saude_pipelines somadas neste pipeline. Vazio = sem coletor/dado. */
  areas: string[];
  /** Horas até ficar "atrasado" (2× = "parado"). */
  limiteHoras: number;
  obs?: string;
}

const DIARIO = 36;   // 2 rodadas/dia; 36 h tolera o atraso do cron + uma falha
const SEMANAL = 8 * 24;

export const PIPES: Pipe[] = [
  { id: 'perfis', nome: 'Parlamentares & partidos', fonte: 'API Câmara · Senado', freq: '2×/dia', areas: ['perfis'], limiteHoras: DIARIO },
  { id: 'proposicoes', nome: 'Proposições', fonte: 'API Câmara · Senado', freq: '2×/dia', areas: ['proposicoes'], limiteHoras: DIARIO },
  { id: 'autorias', nome: 'Autoria de proposições', fonte: 'CSV Câmara · API Senado', freq: '2×/dia', areas: ['autorias'], limiteHoras: DIARIO },
  { id: 'tramitacoes', nome: 'Tramitações', fonte: 'API Câmara · Senado', freq: '2×/dia', areas: ['tramitacoes'], limiteHoras: DIARIO },
  { id: 'votacoes', nome: 'Votações nominais', fonte: 'API Câmara · Senado', freq: '2×/dia', areas: ['votacoes', 'votos'], limiteHoras: DIARIO },
  { id: 'presenca', nome: 'Presença', fonte: 'API Câmara · Senado', freq: '2×/dia', areas: ['presenca'], limiteHoras: DIARIO },
  { id: 'discursos', nome: 'Discursos', fonte: 'API Câmara · Senado', freq: '2×/dia', areas: ['discursos'], limiteHoras: DIARIO },
  { id: 'agenda', nome: 'Agenda / eventos', fonte: 'API Câmara · Senado', freq: '2×/dia', areas: ['eventos'], limiteHoras: DIARIO },
  { id: 'orgaos', nome: 'Comissões & lideranças', fonte: 'CSV Câmara · API Senado', freq: 'Semanal', areas: ['orgaos', 'liderancas'], limiteHoras: SEMANAL },
  { id: 'despesas', nome: 'Despesas (cota)', fonte: 'Câmara · Senado · CSV', freq: 'Semanal', areas: ['despesas'], limiteHoras: SEMANAL },
  { id: 'emendas', nome: 'Emendas', fonte: 'Portal da Transparência · CSV', freq: 'Semanal', areas: ['emendas'], limiteHoras: SEMANAL },
  { id: 'posts', nome: 'Geração de posts · feed', fonte: 'IA · Prometeus', freq: '—', areas: [], limiteHoras: 0, obs: 'Não existe ainda: depende do Prometeus publicado e da tabela de posts.' },
  { id: 'stories', nome: 'Stories diárias · IA', fonte: 'IA · Prometeus', freq: '—', areas: [], limiteHoras: 0, obs: 'Não existe ainda: depende do Prometeus.' },
];

export interface PipeMedido extends Pipe { estado: EstadoPipe; registros: number | null; ultimo: string | null; horas: number | null }

export function medir(saude: Saude[] | null): PipeMedido[] {
  const por = new Map((saude ?? []).map((s) => [s.area, s]));
  return PIPES.map((p) => {
    if (!p.areas.length || !saude) return { ...p, estado: 'fora' as const, registros: null, ultimo: null, horas: null };
    const linhas = p.areas.map((a) => por.get(a)).filter(Boolean) as Saude[];
    const registros = linhas.reduce((s, l) => s + l.registros, 0);
    // o pipeline é tão fresco quanto a área MAIS atrasada dele
    const ultimos = linhas.map((l) => l.ultimo_sync).filter(Boolean) as string[];
    const ultimo = ultimos.length === linhas.length && ultimos.length ? ultimos.sort()[0] : null;
    const horas = ultimo ? (Date.now() - new Date(ultimo).getTime()) / 3.6e6 : null;
    const estado: EstadoPipe = horas == null || registros === 0 ? 'fora'
      : horas <= p.limiteHoras ? 'ok' : horas <= 2 * p.limiteHoras ? 'parcial' : 'fora';
    return { ...p, estado, registros, ultimo, horas };
  });
}

export function resumo(ps: PipeMedido[]) {
  return {
    ok: ps.filter((p) => p.estado === 'ok').length,
    parcial: ps.filter((p) => p.estado === 'parcial').length,
    fora: ps.filter((p) => p.estado === 'fora').length,
    total: ps.length,
  };
}
