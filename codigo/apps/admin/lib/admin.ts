/**
 * Leituras REAIS do admin (migration 0043). Todas são funções SECURITY DEFINER
 * que recusam quem não está em admin_roles — o cliente usa só a chave anon +
 * sessão do operador; nenhuma chave secreta no navegador.
 */
import { supabase } from './supabase';

export interface Painel {
  contas: number; contas_confirmadas: number; novas_7d: number; novas_30d: number;
  acessaram_7d: number; acessaram_30d: number; seguir_total: number; contas_que_seguem: number;
  admins: number; quarentena_aberta: number; quarentena_total: number;
}

export async function painel(): Promise<Painel> {
  const { data, error } = await supabase.rpc('admin_painel');
  if (error) throw error;
  return data as Painel;
}

export interface Saude { area: string; tabela: string; registros: number; ultimo_sync: string | null; medido_em: string }

export async function saudePipelines(): Promise<Saude[]> {
  const { data, error } = await supabase.rpc('admin_saude_pipelines');
  if (error) throw error;
  return ((data ?? []) as Saude[]).map((s) => ({ ...s, registros: Number(s.registros) }));
}

export async function contasPorDia(dias = 30): Promise<{ dia: string; novas: number; acessos: number }[]> {
  const { data, error } = await supabase.rpc('admin_contas_por_dia', { p_dias: dias });
  if (error) throw error;
  return ((data ?? []) as any[]).map((r) => ({ dia: r.dia, novas: Number(r.novas), acessos: Number(r.acessos) }));
}

export async function maisSeguidos(limite = 10): Promise<{ tipo: string; ref_id: string; rotulo: string | null; seguidores: number }[]> {
  const { data, error } = await supabase.rpc('admin_mais_seguidos', { p_limite: limite });
  if (error) throw error;
  return ((data ?? []) as any[]).map((r) => ({ ...r, seguidores: Number(r.seguidores) }));
}

export interface MembroEquipe { user_id: string; email: string | null; papel: string; criado_em: string; ultimo_acesso: string | null }

export async function equipe(): Promise<MembroEquipe[]> {
  const { data, error } = await supabase.rpc('admin_equipe');
  if (error) throw error;
  return (data ?? []) as MembroEquipe[];
}

export interface ItemQuarentena {
  id: string; fonte_chave: string; camada: string; dimensao: string; motivo: string;
  payload: Record<string, unknown> | null; resolvido: boolean; criado_em: string;
}

export async function quarentena(limite = 100): Promise<ItemQuarentena[]> {
  const { data, error } = await supabase.rpc('admin_quarentena', { p_limite: limite });
  if (error) throw error;
  return (data ?? []) as ItemQuarentena[];
}

export function haQuanto(iso: string | null): string {
  if (!iso) return '—';
  const min = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (min < 1) return 'agora';
  if (min < 60) return `há ${min} min`;
  const h = Math.round(min / 60);
  if (h < 48) return `há ${h} h`;
  return `há ${Math.round(h / 24)} dias`;
}

// Feed, fase A (migration 0064): fila editorial de posts e a decisão do revisor.
export interface PostNaFila {
  id: string; tipo: string; titulo: string; corpo: string; status: string;
  confianca_ia: number | null; gerador: string; source_url: string;
  data_fato: string; gerado_em: string; n_perfis: number;
}

export async function filaEditorial(limite = 100): Promise<PostNaFila[]> {
  const { data, error } = await supabase.rpc('admin_fila_editorial', { p_limite: limite });
  if (error) throw error;
  return ((data ?? []) as any[]).map((p) => ({
    ...p, n_perfis: Number(p.n_perfis), confianca_ia: p.confianca_ia == null ? null : Number(p.confianca_ia),
  }));
}

/** Aprovar publica; recusar e retratar exigem motivo (o banco recusa sem). */
export async function revisarPost(postId: string, decisao: 'aprovado' | 'recusado' | 'retratado', motivo?: string): Promise<string> {
  const { data, error } = await supabase.rpc('revisar_post', { p_post_id: postId, p_decisao: decisao, p_motivo: motivo ?? null });
  if (error) throw error;
  return data as string;
}
