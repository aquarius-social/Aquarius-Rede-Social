/**
 * Atividade parlamentar — leituras REAIS da camada ouro para o perfil e o partido
 * (substituem os placeholders de `lib/mock.ts`). Tudo vem de views/funções
 * públicas; nada é estimado no cliente além de contagens sobre o que veio.
 *
 *  - Votações: `voto_nominal_publico` (voto da pessoa) + `votacao_publica` (título,
 *    resultado, proposição). Contagem por opção com `count: 'exact'`.
 *  - Alinhamento / coesão: views da migration 0037 (maioria do partido NA ÉPOCA).
 *  - Presença: `presenca_publica` (geral) + `presenca_mensal_publica()` (por mês).
 *  - Discursos: `discurso_publico` (sumário + palavras-chave da fonte).
 */
import { supabase } from './supabase';

export type Voto = 'sim' | 'nao' | 'abstencao' | 'obstrucao' | 'ausente';

export interface VotoLinha {
  votacaoId: string;
  data: string | null;
  voto: Voto;
  partidoNaEpoca: string | null;
  titulo: string | null;
  resultado: string | null;
  proposicao: string | null;
  casa: string | null;
  sourceUrl: string | null;
}

export interface ResumoVotacoes {
  linhas: VotoLinha[];
  contagem: Record<Voto, number>;
  total: number;
}

export interface Indicadores {
  presencaPct: number | null;
  presencas: number;
  convocadas: number;
  alinhamentoPct: number | null;
  votacoesAlinhamento: number;
  alinhamentoDesde: string | null;
}

export interface PresencaMes { mes: string; casa: string; presencas: number; convocadas: number; percentual: number | null }

export interface Discurso {
  id: string;
  data: string | null;
  tipo: string | null;
  sumario: string | null;
  temas: string[];
  urlTexto: string | null;
  urlVideo: string | null;
  casa: string | null;
}

export interface ResumoDiscursos { linhas: Discurso[]; total: number; temas: { tema: string; n: number }[]; frescor: string | null }

const VOTOS: Voto[] = ['sim', 'nao', 'abstencao', 'obstrucao', 'ausente'];

export async function indicadoresParlamentar(id: string): Promise<Indicadores> {
  const [pres, alin] = await Promise.all([
    supabase.from('presenca_publica').select('presencas, convocadas').eq('parlamentar_id', id),
    supabase.from('alinhamento_partidario_publico').select('votacoes, alinhados, desde').eq('parlamentar_id', id),
  ]);
  if (pres.error) throw pres.error;
  if (alin.error) throw alin.error;
  let presencas = 0, convocadas = 0, votos = 0, alinhados = 0;
  let desde: string | null = null;
  for (const r of (pres.data ?? []) as any[]) { presencas += Number(r.presencas) || 0; convocadas += Number(r.convocadas) || 0; }
  for (const r of (alin.data ?? []) as any[]) {
    votos += Number(r.votacoes) || 0; alinhados += Number(r.alinhados) || 0;
    if (r.desde && (!desde || r.desde < desde)) desde = r.desde;
  }
  return {
    presencaPct: convocadas > 0 ? Math.round((1000 * presencas) / convocadas) / 10 : null,
    presencas, convocadas,
    alinhamentoPct: votos > 0 ? Math.round((1000 * alinhados) / votos) / 10 : null,
    votacoesAlinhamento: votos,
    alinhamentoDesde: desde,
  };
}

export async function votacoesParlamentar(id: string, limite = 40): Promise<ResumoVotacoes> {
  const contagens = await Promise.all(VOTOS.map((v) =>
    supabase.from('voto_nominal_publico').select('votacao_id', { count: 'exact', head: true })
      .eq('parlamentar_id', id).eq('voto', v)));
  const contagem = {} as Record<Voto, number>;
  VOTOS.forEach((v, i) => {
    if (contagens[i].error) throw contagens[i].error;
    contagem[v] = contagens[i].count ?? 0;
  });
  const { data, error } = await supabase.from('voto_nominal_publico')
    .select('votacao_id, votacao_data_hora, voto, partido_sigla_na_epoca')
    .eq('parlamentar_id', id).order('votacao_data_hora', { ascending: false }).limit(limite);
  if (error) throw error;
  const votos = (data ?? []) as any[];
  const ids = votos.map((v) => v.votacao_id);
  const detalhe = new Map<string, any>();
  if (ids.length) {
    const r = await supabase.from('votacao_publica')
      .select('id, titulo, resultado, proposicao_identificador, casa, source_url').in('id', ids);
    if (r.error) throw r.error;
    for (const v of (r.data ?? []) as any[]) detalhe.set(v.id, v);
  }
  const linhas: VotoLinha[] = votos.map((v) => {
    const d = detalhe.get(v.votacao_id) ?? {};
    return {
      votacaoId: v.votacao_id, data: v.votacao_data_hora ?? null, voto: v.voto,
      partidoNaEpoca: v.partido_sigla_na_epoca ?? null, titulo: d.titulo ?? null,
      resultado: d.resultado ?? null, proposicao: d.proposicao_identificador ?? null,
      casa: d.casa ?? null, sourceUrl: d.source_url ?? null,
    };
  });
  const total = VOTOS.reduce((s, v) => s + contagem[v], 0);
  return { linhas, contagem, total };
}

export async function presencaMensal(id: string, meses = 12): Promise<PresencaMes[]> {
  const { data, error } = await supabase.rpc('presenca_mensal_publica', { p_parlamentar: id, p_meses: meses });
  if (error) throw error;
  return ((data ?? []) as any[]).map((r) => ({
    mes: r.mes, casa: r.casa, presencas: Number(r.presencas) || 0,
    convocadas: Number(r.convocadas) || 0, percentual: r.percentual == null ? null : Number(r.percentual),
  }));
}

/** Palavras-chave genéricas de rito (não são tema). */
const NAO_TEMA = new Set(['discussão', 'encaminhamento de votação', 'orientação de bancada', 'pela ordem',
  'questão de ordem', 'votação', 'aprovação', 'rejeição', 'homenagem', 'breves comunicações',
  // tipos de proposição / atos do rito — não são o assunto do discurso
  'projeto de lei', 'projeto de lei ordinária', 'projeto de lei complementar', 'projeto de decreto legislativo',
  'proposta de emenda à constituição', 'medida provisória', 'substitutivo', 'emenda', 'destaque',
  'requerimento', 'requerimento de urgência', 'mandato parlamentar', 'parecer', 'relatório', 'redação final']);

function temasDe(keywords: string | null): string[] {
  if (!keywords) return [];
  return keywords.split(/[,;]/).map((k) => k.trim()).filter((k) => k && !NAO_TEMA.has(k.toLowerCase()));
}

export async function discursosParlamentar(id: string, limite = 300): Promise<ResumoDiscursos> {
  const { data, error, count } = await supabase.from('discurso_publico')
    .select('id, data, tipo, sumario, keywords, url_texto, url_video, casa, synced_at', { count: 'exact' })
    .eq('parlamentar_id', id).order('data', { ascending: false }).limit(limite);
  if (error) throw error;
  const contagem = new Map<string, number>();
  let frescor: string | null = null;
  const linhas: Discurso[] = ((data ?? []) as any[]).map((d) => {
    const temas = temasDe(d.keywords);
    for (const t of temas) contagem.set(t, (contagem.get(t) ?? 0) + 1);
    if (d.synced_at && (!frescor || d.synced_at > frescor)) frescor = d.synced_at;
    return { id: d.id, data: d.data, tipo: d.tipo, sumario: d.sumario, temas, urlTexto: d.url_texto, urlVideo: d.url_video, casa: d.casa };
  });
  const temas = [...contagem.entries()].map(([tema, n]) => ({ tema, n })).sort((a, b) => b.n - a.n).slice(0, 8);
  return { linhas, total: count ?? linhas.length, temas, frescor };
}

/** Coesão de um partido (sigla na época) num ano e casa — migration 0037. */
export async function coesaoPartido(sigla: string): Promise<{ ano: number; casa: string; percentual: number | null; parlamentares: number; votos: number }[]> {
  const { data, error } = await supabase.from('coesao_partidaria_publica')
    .select('ano, casa, percentual, parlamentares, votos').eq('partido', sigla).order('ano', { ascending: true });
  if (error) throw error;
  return ((data ?? []) as any[]).map((r) => ({ ano: r.ano, casa: r.casa, percentual: r.percentual == null ? null : Number(r.percentual), parlamentares: r.parlamentares, votos: r.votos }));
}

/** Presença agregada de um grupo (ex.: bancada do partido): Σ presenças ÷ Σ convocadas. */
export async function presencaGrupo(ids: string[]): Promise<{ pct: number | null; presencas: number; convocadas: number }> {
  if (!ids.length) return { pct: null, presencas: 0, convocadas: 0 };
  let presencas = 0, convocadas = 0;
  for (let i = 0; i < ids.length; i += 150) {
    const { data, error } = await supabase.from('presenca_publica').select('presencas, convocadas').in('parlamentar_id', ids.slice(i, i + 150));
    if (error) throw error;
    for (const r of (data ?? []) as any[]) { presencas += Number(r.presencas) || 0; convocadas += Number(r.convocadas) || 0; }
  }
  return { pct: convocadas ? Math.round((1000 * presencas) / convocadas) / 10 : null, presencas, convocadas };
}

export interface ProposicaoAutoria {
  proposicaoId: string;
  identificador: string | null;
  tipo: string | null;
  ementa: string | null;
  situacao: string | null;
  dataApresentacao: string | null;
  proponente: boolean;
  casa: string | null;
  inteiroTeorUrl: string | null;
}

export interface ResumoProposicoes { linhas: ProposicaoAutoria[]; total: number; comoProponente: number; frescor: string | null }

function mapProp(r: any): ProposicaoAutoria {
  return {
    proposicaoId: r.proposicao_id, identificador: r.identificador, tipo: r.tipo, ementa: r.ementa,
    situacao: r.situacao, dataApresentacao: r.data_apresentacao, proponente: !!r.proponente,
    casa: r.casa_origem, inteiroTeorUrl: r.inteiro_teor_url,
  };
}

const COLS_PROP = 'proposicao_id, identificador, tipo, ementa, situacao, data_apresentacao, proponente, casa_origem, inteiro_teor_url, synced_at';

/** Proposições de que o parlamentar é autor ou coautor (migration 0041). */
export async function proposicoesParlamentar(id: string, limite = 60): Promise<ResumoProposicoes> {
  const [lista, prop] = await Promise.all([
    supabase.from('proposicao_autoria_publica').select(COLS_PROP, { count: 'exact' })
      .eq('parlamentar_id', id).order('data_apresentacao', { ascending: false }).limit(limite),
    supabase.from('proposicao_autoria_publica').select('proposicao_id', { count: 'exact', head: true })
      .eq('parlamentar_id', id).eq('proponente', true),
  ]);
  if (lista.error) throw lista.error;
  if (prop.error) throw prop.error;
  const rows = (lista.data ?? []) as any[];
  const frescor = rows.reduce<string | null>((f, r) => (r.synced_at && (!f || r.synced_at > f) ? r.synced_at : f), null);
  return { linhas: rows.map(mapProp), total: lista.count ?? rows.length, comoProponente: prop.count ?? 0, frescor };
}

/** Proposições apresentadas (proponente) por membros do partido, pela sigla NA ÉPOCA. */
export async function proposicoesPartido(sigla: string, limite = 40): Promise<ResumoProposicoes> {
  const { data, error, count } = await supabase.from('proposicao_autoria_publica').select(COLS_PROP, { count: 'exact' })
    .eq('partido_sigla_na_epoca', sigla).eq('proponente', true)
    .order('data_apresentacao', { ascending: false }).limit(limite);
  if (error) throw error;
  const rows = (data ?? []) as any[];
  const frescor = rows.reduce<string | null>((f, r) => (r.synced_at && (!f || r.synced_at > f) ? r.synced_at : f), null);
  return { linhas: rows.map(mapProp), total: count ?? rows.length, comoProponente: count ?? rows.length, frescor };
}

export interface OrgaoMembro {
  casa: string; orgaoIdFonte: string; sigla: string | null; nome: string; cargo: string;
  dataInicio: string; dataFim: string | null; vigente: boolean; sourceUrl: string | null;
}

/** Comissões de que o parlamentar é/foi membro (migration 0042). */
export async function orgaosParlamentar(id: string): Promise<{ linhas: OrgaoMembro[]; frescor: string | null }> {
  const { data, error } = await supabase.from('orgao_membro_publico')
    .select('casa, orgao_id_fonte, orgao_sigla, orgao_nome, cargo, data_inicio, data_fim, vigente, source_url, synced_at')
    .eq('parlamentar_id', id).order('data_inicio', { ascending: false }).limit(300);
  if (error) throw error;
  const rows = (data ?? []) as any[];
  const frescor = rows.reduce<string | null>((f, r) => (r.synced_at && (!f || r.synced_at > f) ? r.synced_at : f), null);
  return {
    linhas: rows.map((r) => ({
      casa: r.casa, orgaoIdFonte: r.orgao_id_fonte, sigla: r.orgao_sigla, nome: r.orgao_nome, cargo: r.cargo,
      dataInicio: r.data_inicio, dataFim: r.data_fim, vigente: !!r.vigente, sourceUrl: r.source_url,
    })),
    frescor,
  };
}

export interface EventoAgenda {
  id: string; titulo: string | null; tipo: string | null; inicio: string | null; situacao: string | null;
  orgao: string | null; local: string | null; url: string | null; cargo: string | null;
}

/** Agenda = eventos dos órgãos de que era membro NA DATA do evento (0042). */
export async function agendaParlamentar(id: string, limite = 40): Promise<{ proximos: EventoAgenda[]; recentes: EventoAgenda[] }> {
  const agora = new Date().toISOString();
  const cols = 'evento_id, titulo, tipo, data_hora_inicio, situacao, orgao_sigla, local, url, cargo_no_orgao';
  const [prox, rec] = await Promise.all([
    supabase.from('agenda_parlamentar_publica').select(cols).eq('parlamentar_id', id)
      .gte('data_hora_inicio', agora).order('data_hora_inicio', { ascending: true }).limit(limite),
    supabase.from('agenda_parlamentar_publica').select(cols).eq('parlamentar_id', id)
      .lt('data_hora_inicio', agora).order('data_hora_inicio', { ascending: false }).limit(limite),
  ]);
  if (prox.error) throw prox.error;
  if (rec.error) throw rec.error;
  const map = (r: any): EventoAgenda => ({
    id: r.evento_id, titulo: r.titulo, tipo: r.tipo, inicio: r.data_hora_inicio, situacao: r.situacao,
    orgao: r.orgao_sigla, local: r.local, url: r.url, cargo: r.cargo_no_orgao,
  });
  return { proximos: (prox.data ?? []).map(map), recentes: (rec.data ?? []).map(map) };
}

export interface Lideranca {
  parlamentarId: string | null; nome: string; foto: string | null; tipo: string; unidade: string | null; casa: string;
  ordemVice: number | null; dataDesignacao: string | null;
}

/** Lideranças ATUAIS cuja unidade é o partido (fotografia de /composicao/lideranca). */
export async function liderancasPartido(sigla: string): Promise<{ linhas: Lideranca[]; frescor: string | null }> {
  const { data, error } = await supabase.from('lideranca_publica')
    .select('parlamentar_id, nome_parlamentar, tipo, unidade, casa, ordem_vice, data_designacao, synced_at')
    .eq('sigla_unidade', sigla);
  if (error) throw error;
  const rows = (data ?? []) as any[];
  const frescor = rows.reduce<string | null>((f, r) => (r.synced_at && (!f || r.synced_at > f) ? r.synced_at : f), null);
  const ids = [...new Set(rows.map((r) => r.parlamentar_id).filter(Boolean))] as string[];
  const fotos = new Map<string, string | null>();
  if (ids.length) {
    const { data: ps } = await supabase.from('parlamentar_publico').select('id, foto_url').in('id', ids);
    for (const p of (ps ?? []) as any[]) fotos.set(p.id, p.foto_url ?? null);
  }
  const linhas = rows.map((r) => ({
    parlamentarId: r.parlamentar_id, nome: r.nome_parlamentar, foto: fotos.get(r.parlamentar_id) ?? null,
    tipo: r.tipo, unidade: r.unidade, casa: r.casa,
    ordemVice: r.ordem_vice, dataDesignacao: r.data_designacao,
  }));
  // Casa (CD, SF, CN), depois líder antes de vice, depois ordem do vice.
  linhas.sort((a, b) => a.casa.localeCompare(b.casa) || (a.ordemVice ?? 0) - (b.ordemVice ?? 0) || a.tipo.localeCompare(b.tipo));
  return { linhas, frescor };
}
