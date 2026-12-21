import { useEffect, useState } from 'react';
import { View, Text, ScrollView, ActivityIndicator, Pressable, Linking, StyleSheet } from 'react-native';
import { useLocalSearchParams, Link } from 'expo-router';
import {
  obterParlamentar, resumoDespesas, resumoEmendas,
  type Parlamentar, type ResumoDespesas, type ResumoEmendas,
} from '../../lib/dados';
import { reais, kbr, dataBR, URL_EMENDAS_CONSULTA, frescor } from '../../lib/formato';
import { raio, fonte, type Tema } from '../../lib/tema';
import { useTemaEstilos } from '../../lib/theme';
import {
  Avatar, Cover, PartyChip, Tag, SituacaoBadge, Stat, Card, SectionHeader, Divider, AlignmentBar,
  AIBanner, FollowButton, BottomNav, Icon, Donut, LineChart, BarChart,
} from '../../components/base';
import {
  indicadoresParlamentar, votacoesParlamentar, presencaMensal, discursosParlamentar, proposicoesParlamentar,
  orgaosParlamentar, agendaParlamentar, type OrgaoMembro, type EventoAgenda,
  type Indicadores, type ResumoVotacoes, type PresencaMes, type ResumoDiscursos, type Voto, type ResumoProposicoes,
} from '../../lib/atividade';

const TABS = [
  { id: 'feed', label: 'Feed' }, { id: 'proposicoes', label: 'Proposições' },
  { id: 'votacoes', label: 'Votações' }, { id: 'presenca', label: 'Presença' },
  { id: 'despesas', label: 'Despesas' }, { id: 'emendas', label: 'Emendas' },
  { id: 'discursos', label: 'Discursos' }, { id: 'agenda', label: 'Agenda' },
  { id: 'orgaos', label: 'Órgãos' },
] as const;
type TabId = (typeof TABS)[number]['id'];

const PALETA = ['#0D2B5E', '#1A4FA0', '#2E7DD1', '#5FA0E0', '#7AB1E6', '#A0C9EF', '#C7DDF4'];

function primeiroNome(n: string) { return n.trim().split(/\s+/)[0] ?? n; }
function rotuloCargo(oc: string | null) {
  if (!oc) return 'PARLAMENTAR';
  const m: Record<string, string> = { titular: 'Deputado(a) Federal', suplente_em_exercicio: 'Suplente em exercício' };
  return m[oc] ?? oc;
}

export default function PerfilParlamentar() {
  const { cor, st } = useTemaEstilos(criarSt);
  const { id } = useLocalSearchParams<{ id: string }>();
  const [p, setP] = useState<Parlamentar | null>(null);
  const [desp, setDesp] = useState<ResumoDespesas | null>(null);
  const [emd, setEmd] = useState<ResumoEmendas | null>(null);
  const [ind, setInd] = useState<Indicadores | null>(null);
  const [tab, setTab] = useState<TabId>('despesas');
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let vivo = true;
    (async () => {
      try {
        const [pp, dd, ee] = await Promise.all([obterParlamentar(id), resumoDespesas(id), resumoEmendas(id)]);
        if (!vivo) return;
        setP(pp); setDesp(dd); setEmd(ee);
        // Indicadores não bloqueiam a tela: se falharem, o cabeçalho mostra "—".
        indicadoresParlamentar(id).then((i) => { if (vivo) setInd(i); }).catch(() => {});
      } catch (e: any) { if (vivo) setErro(e?.message ?? 'Falha ao carregar'); }
      finally { if (vivo) setCarregando(false); }
    })();
    return () => { vivo = false; };
  }, [id]);

  if (carregando) return <View style={st.centro}><ActivityIndicator color={cor.blue} /></View>;
  if (erro || !p) return <View style={st.centro}><Text style={st.erro}>{erro ?? 'Parlamentar não encontrado.'}</Text></View>;

  return (
    <View style={{ flex: 1, backgroundColor: cor.surface }}>
      <ScrollView contentContainerStyle={{ paddingBottom: 96 }}>
        {/* ── Header cover ── */}
        <View style={{ backgroundColor: cor.cartao }}>
          <Cover height={88} />
          <View style={{ paddingHorizontal: 16, paddingBottom: 16, marginTop: -30 }}>
            <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 14 }}>
              <View style={st.avatarRing}><Avatar nome={p.nome} foto={p.foto_url} size={72} /></View>
              <View style={{ flex: 1, paddingBottom: 6 }}>
                <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
                  {p.partido_sigla_atual ? (
                    <Link href={{ pathname: '/partido/[sigla]', params: { sigla: p.partido_sigla_atual } }} asChild>
                      <Pressable><PartyChip sigla={p.partido_sigla_atual} uf={p.uf_atual} /></Pressable>
                    </Link>
                  ) : null}
                  <Tag tone="muted">{rotuloCargo(p.ocupacao_atual)}</Tag>
                  <SituacaoBadge situacao={p.situacao} />
                </View>
              </View>
            </View>
            <Text style={st.nome}>{p.nome}</Text>
            <Text style={st.sub}>{p.legislatura ? `${p.legislatura}ª legislatura` : 'Legislatura atual'}</Text>

            {/* §6.4 — transição suplente↔titular */}
            {p.situacao === 'suplente_em_exercicio' && p.titular_profile_id ? (
              <Link href={{ pathname: '/parlamentar/[id]', params: { id: p.titular_profile_id } }} asChild>
                <Pressable style={st.transCard}>
                  <Icon name="info" size={14} color={cor.sky} />
                  <Text style={st.transTxt}>
                    Assumiu em {dataBR(p.assumiu_em)} no lugar de{' '}
                    <Text style={{ fontFamily: fonte.b, color: cor.texto }}>{p.titular_nome}</Text>
                    {p.causa ? ` · ${p.causa}` : ''}
                  </Text>
                  <Icon name="chevR" size={14} color={cor.mutedSoft} />
                </Pressable>
              </Link>
            ) : null}
            {p.situacao === 'licenciado' && p.suplente_profile_id ? (
              <Link href={{ pathname: '/parlamentar/[id]', params: { id: p.suplente_profile_id } }} asChild>
                <Pressable style={st.transCard}>
                  <Icon name="info" size={14} color={cor.warn} />
                  <Text style={st.transTxt}>
                    Licenciado — <Text style={{ fontFamily: fonte.b, color: cor.texto }}>{p.suplente_nome}</Text> assumiu em {dataBR(p.suplente_desde)}
                  </Text>
                  <Icon name="chevR" size={14} color={cor.mutedSoft} />
                </Pressable>
              </Link>
            ) : null}

            {/* Stats — calculados do dado oficial (migrations 0037–0039) */}
            <View style={st.stats}>
              <Stat value={ind?.presencaPct != null ? `${pct(ind.presencaPct)}%` : '—'} label="Presença"
                sub={ind && ind.convocadas > 0 ? `${ind.presencas} de ${ind.convocadas} sessões` : 'sem sessões'} />
              <View style={st.statDiv} />
              <Stat value={ind?.alinhamentoPct != null ? `${pct(ind.alinhamentoPct)}%` : '—'} label="Com o partido"
                sub={ind && ind.votacoesAlinhamento > 0 ? `${ind.votacoesAlinhamento} votações` : 'sem votações'} />
              <View style={st.statDiv} />
              <Stat value={ind ? String(ind.votacoesAlinhamento) : '—'} label="Votos nominais" sub="2018–2026" />
            </View>

            <View style={{ flexDirection: 'row', gap: 8, marginTop: 12 }}>
              <FollowButton tipo="parlamentar" refId={p.id} rotulo={p.nome}
                meta={{ sigla: p.partido_sigla_atual, uf: p.uf_atual }} />
              <Pressable style={st.ctaGhost}>
                <Icon name="spark" size={15} color={cor.texto} />
                <Text style={st.ctaGhostTxt}>Perguntar à IA</Text>
              </Pressable>
            </View>
          </View>
        </View>

        {/* ── Abas ── */}
        <View style={st.tabsWrap}>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ paddingHorizontal: 8, paddingVertical: 6 }}>
            {TABS.map((t) => {
              const sel = t.id === tab;
              return (
                <Pressable key={t.id} onPress={() => setTab(t.id)} style={st.tab}>
                  <Text style={[st.tabTxt, { color: sel ? cor.texto : cor.muted, fontFamily: sel ? fonte.b : fonte.sb }]}>{t.label}</Text>
                  {sel ? <View style={st.tabUnderline} /> : null}
                </Pressable>
              );
            })}
          </ScrollView>
        </View>

        {/* ── Conteúdo ── */}
        {tab === 'feed' && <TabFeed nome={p.nome} />}
        {tab === 'proposicoes' && <TabProposicoes id={p.id} />}
        {tab === 'votacoes' && <TabVotacoes id={p.id} partido={p.partido_sigla_atual} ind={ind} />}
        {tab === 'presenca' && <TabPresenca id={p.id} ind={ind} />}
        {tab === 'despesas' && <TabDespesas desp={desp} />}
        {tab === 'emendas' && <TabEmendas emd={emd} />}
        {tab === 'discursos' && <TabDiscursos id={p.id} />}
        {tab === 'agenda' && <TabAgenda id={p.id} />}
        {tab === 'orgaos' && <TabOrgaos id={p.id} />}
      </ScrollView>
      <BottomNav active="explorar" />
    </View>
  );
}

function Fonte({ texto }: { texto: string }) {
  const { st } = useTemaEstilos(criarSt);
  return <Text style={st.fonte}>{texto}</Text>;
}

function pct(v: number) { return v.toFixed(1).replace('.', ','); }
const MESES = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez'];
const ROTULO_VOTO: Record<Voto, string> = { sim: 'SIM', nao: 'NÃO', abstencao: 'ABST', obstrucao: 'OBSTR', ausente: 'AUS' };

function useCarga<T>(fn: () => Promise<T>, deps: unknown[]) {
  const [dado, setDado] = useState<T | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  useEffect(() => {
    let vivo = true;
    setDado(null); setErro(null);
    fn().then((d) => { if (vivo) setDado(d); }).catch((e) => { if (vivo) setErro(e?.message ?? 'Falha ao carregar'); });
    return () => { vivo = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return { dado, erro };
}

function Carregando({ erro }: { erro: string | null }) {
  const { cor, st } = useTemaEstilos(criarSt);
  return <View style={{ padding: 14 }}>{erro ? <Text style={st.erro}>{erro}</Text> : <ActivityIndicator color={cor.blue} />}</View>;
}

/** Aba cujo dado ainda não foi coletado: diz isso, em vez de mostrar exemplo. */
function NaoColetado({ titulo, texto }: { titulo: string; texto: string }) {
  const { cor, st } = useTemaEstilos(criarSt);
  return (
    <View style={{ padding: 14 }}>
      <Card padding={16}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 6 }}>
          <Icon name="info" size={15} color={cor.muted} />
          <Text style={{ fontFamily: fonte.b, fontSize: 13.5, color: cor.texto }}>{titulo}</Text>
        </View>
        <Text style={st.vazio}>{texto}</Text>
      </Card>
    </View>
  );
}

/* ── FEED ── */
function TabFeed({ nome }: { nome: string }) {
  const { cor, st } = useTemaEstilos(criarSt);
  return (
    <View style={{ padding: 14 }}>
      <View style={st.infoNote}>
        <Icon name="info" size={14} color={cor.muted} />
        <Text style={st.infoNoteTxt}>Registros da plataforma sobre a atividade de {primeiroNome(nome)}, em 3ª pessoa. O perfil não publica diretamente.</Text>
      </View>
      <Text style={st.vazioCentro}>Sem registros recentes.</Text>
    </View>
  );
}

/* ── PROPOSIÇÕES (REAL) ── */
function tomSituacao(sit: string | null): 'pos' | 'neg' | 'warn' | 'muted' {
  const t = (sit ?? '').toLowerCase();
  if (t.includes('transformad') || t.includes('aprovad') || t.includes('norma jur')) return 'pos';
  if (t.includes('arquivad') || t.includes('rejeitad') || t.includes('prejudicad') || t.includes('retirad')) return 'neg';
  if (t.includes('aguardando')) return 'warn';
  return 'muted';
}

function TabProposicoes({ id }: { id: string }) {
  const { cor, st } = useTemaEstilos(criarSt);
  const { dado: d, erro } = useCarga<ResumoProposicoes>(() => proposicoesParlamentar(id), [id]);
  const [filtro, setFiltro] = useState<string | null>(null);
  if (!d) return <Carregando erro={erro} />;
  if (d.total === 0) return <NaoColetado titulo="Nenhuma proposição de autoria" texto="Não há PL, PLP, PEC, PDL ou MP de autoria ou coautoria deste parlamentar na base (2018–2026)." />;
  const tipos = [...new Set(d.linhas.map((l) => l.tipo).filter(Boolean))] as string[];
  const lista = filtro ? d.linhas.filter((l) => l.tipo === filtro) : d.linhas;
  return (
    <View style={{ padding: 14 }}>
      <Text style={st.secHeadTitle}>{d.total} proposições · {d.comoProponente} como autor principal</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginVertical: 12 }}>
        {[null, ...tipos].map((t) => {
          const sel = t === filtro;
          return (
            <Pressable key={t ?? 'todos'} onPress={() => setFiltro(t)}
              style={[st.filtro, { backgroundColor: sel ? cor.navy : cor.cartao, borderColor: sel ? cor.navy : cor.border }]}>
              <Text style={{ color: sel ? cor.white : cor.texto, fontFamily: fonte.sb, fontSize: 11.5 }}>{t ?? 'Todos'}</Text>
            </Pressable>
          );
        })}
      </ScrollView>
      <Card padding={0}>
        {lista.map((pl, i) => (
          <View key={pl.proposicaoId}>
            <Pressable disabled={!pl.inteiroTeorUrl} onPress={() => pl.inteiroTeorUrl && Linking.openURL(pl.inteiroTeorUrl)}
              style={{ flexDirection: 'row', gap: 12, padding: 14 }}>
              <View style={{ flex: 1 }}>
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 4 }}>
                  <Text style={st.plNum}>{pl.identificador ?? pl.tipo}</Text>
                  <Tag tone={pl.proponente ? 'navy' : 'muted'}>{pl.proponente ? 'autor' : 'coautor'}</Tag>
                </View>
                <Text style={st.plEmenta} numberOfLines={3}>{pl.ementa ?? 'Ementa não publicada pela fonte.'}</Text>
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}>
                  <Text style={st.plMeta}>{dataBR(pl.dataApresentacao)}</Text>
                  {pl.inteiroTeorUrl ? (<><View style={st.dot} /><Text style={st.link}>inteiro teor ↗</Text></>) : null}
                </View>
              </View>
              {pl.situacao ? <Tag tone={tomSituacao(pl.situacao)}>{pl.situacao.length > 22 ? pl.situacao.slice(0, 21) + '…' : pl.situacao}</Tag> : null}
            </Pressable>
            {i < lista.length - 1 ? <Divider inset={14} /> : null}
          </View>
        ))}
      </Card>
      {d.total > d.linhas.length ? <Text style={st.maisItens}>Mostrando as {d.linhas.length} mais recentes de {d.total}.</Text> : null}
      <Fonte texto={`Câmara: proposicoesAutores (arquivo oficial) · Senado: autoria do processo · ${frescor(d.frescor)}`} />
    </View>
  );
}

/* ── VOTAÇÕES (REAL) ── */
function TabVotacoes({ id, partido, ind }: { id: string; partido: string | null; ind: Indicadores | null }) {
  const { cor, st } = useTemaEstilos(criarSt);
  const { dado: v, erro } = useCarga<ResumoVotacoes>(() => votacoesParlamentar(id), [id]);
  if (!v) return <Carregando erro={erro} />;
  if (v.total === 0) return <NaoColetado titulo="Sem votos nominais" texto="Não há voto nominal registrado para este parlamentar em 2018–2026 (votações secretas não identificam o voto)." />;
  const segs: { k: Voto; c: string }[] = [
    { k: 'sim', c: cor.pos }, { k: 'nao', c: cor.neg }, { k: 'abstencao', c: cor.abst },
    { k: 'obstrucao', c: cor.warn }, { k: 'ausente', c: cor.mutedSoft },
  ];
  const vis = segs.filter((g) => v.contagem[g.k] > 0);
  return (
    <View style={{ padding: 14 }}>
      {ind?.alinhamentoPct != null ? (
        <Card padding={14}>
          <Text style={st.secHeadTitle}>Votou com a maioria do partido · {ind.votacoesAlinhamento} votações</Text>
          <View style={{ marginTop: 12 }}>
            <View style={st.rowBetween}>
              <Text style={st.barLabel}>{partido ?? 'Partido'} (na época de cada voto)</Text>
              <Text style={st.barVal}>{pct(ind.alinhamentoPct)}%</Text>
            </View>
            <AlignmentBar pct={ind.alinhamentoPct} color={cor.navy} />
          </View>
          <Text style={[st.plMeta, { marginTop: 10, lineHeight: 15 }]}>
            Posição do partido = opção mais votada pelos seus membros naquela votação. Fora do cálculo: votação secreta, ausência, empate e bancada com menos de 3 votantes.
          </Text>
        </Card>
      ) : null}
      <View style={{ flexDirection: 'row', gap: 4, marginTop: 14 }}>
        {vis.map((g, i) => (
          <View key={g.k} style={[st.distSeg, { flex: v.contagem[g.k], minWidth: 44, backgroundColor: g.c },
            i === 0 ? { borderTopLeftRadius: 9999, borderBottomLeftRadius: 9999 } : null,
            i === vis.length - 1 ? { borderTopRightRadius: 9999, borderBottomRightRadius: 9999 } : null]}>
            <Text style={st.distTxt} numberOfLines={1}>{v.contagem[g.k]} {ROTULO_VOTO[g.k]}</Text>
          </View>
        ))}
      </View>
      <SectionHeader title="Votações mais recentes" sub={`${v.total} votos nominais registrados`} />
      <View style={{ gap: 8 }}>
        {v.linhas.map((l) => {
          const tone = l.voto === 'sim' ? 'pos' : l.voto === 'nao' ? 'neg' : 'abst';
          const c = tone === 'pos' ? cor.pos : tone === 'neg' ? cor.neg : cor.abst;
          return (
            <Card key={l.votacaoId} padding={12} style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
              <View style={[st.votoBox, { backgroundColor: tone === 'pos' ? 'rgba(30,142,92,0.12)' : tone === 'neg' ? 'rgba(198,58,58,0.12)' : 'rgba(107,114,128,0.12)' }]}>
                <Text style={{ color: c, fontFamily: fonte.xb, fontSize: 10.5, letterSpacing: 0.4 }}>{ROTULO_VOTO[l.voto]}</Text>
              </View>
              <View style={{ flex: 1 }}>
                {l.proposicao ? <Text style={st.plNum}>{l.proposicao}</Text> : null}
                <Text style={st.votoTitulo} numberOfLines={3}>{l.titulo ?? 'Votação sem título na fonte'}</Text>
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 5, flexWrap: 'wrap' }}>
                  <Text style={st.plMeta}>{dataBR(l.data)}</Text>
                  {l.partidoNaEpoca ? (<><View style={st.dot} /><Text style={st.plMeta}>{l.partidoNaEpoca} na época</Text></>) : null}
                  {l.resultado ? (<><View style={st.dot} /><Tag tone={l.resultado.startsWith('Aprovad') ? 'pos' : l.resultado.startsWith('Rejeitad') ? 'neg' : 'muted'}>{l.resultado}</Tag></>) : null}
                </View>
              </View>
            </Card>
          );
        })}
      </View>
      <Fonte texto="Câmara dos Deputados / Senado Federal · votos nominais · dado real" />
    </View>
  );
}

/* ── PRESENÇA (REAL) ── */
function TabPresenca({ id, ind }: { id: string; ind: Indicadores | null }) {
  const { cor, st } = useTemaEstilos(criarSt);
  const { dado: meses, erro } = useCarga<PresencaMes[]>(() => presencaMensal(id, 12), [id]);
  if (!meses) return <Carregando erro={erro} />;
  // Uma linha por mês (soma as casas, se houver as duas no mesmo mês).
  const porMes = new Map<string, { p: number; c: number }>();
  for (const m of meses) {
    const x = porMes.get(m.mes) ?? { p: 0, c: 0 };
    x.p += m.presencas; x.c += m.convocadas; porMes.set(m.mes, x);
  }
  const serie = [...porMes.entries()].sort(([a], [b]) => a.localeCompare(b))
    .map(([mes, x]) => ({ mes, pct: x.c ? (100 * x.p) / x.c : 0, p: x.p, c: x.c }));
  const p12 = serie.reduce((s2, m) => s2 + m.p, 0);
  const c12 = serie.reduce((s2, m) => s2 + m.c, 0);
  return (
    <View style={{ padding: 14 }}>
      <Card padding={14}>
        <View style={[st.rowBetween, { alignItems: 'baseline', marginBottom: 10 }]}>
          <View>
            <Text style={st.bigPct}>{c12 ? pct((100 * p12) / c12) : '—'}<Text style={{ fontSize: 16 }}>{c12 ? '%' : ''}</Text></Text>
            <Text style={st.secHeadTitle}>Presença · últimos 12 meses</Text>
          </View>
          <Tag tone="muted">{`${p12} de ${c12} sessões`}</Tag>
        </View>
        {serie.length >= 2 ? (
          <LineChart data={serie.map((m) => Math.round(m.pct))} labels={serie.map((m) => MESES[Number(m.mes.slice(5, 7)) - 1])}
            w={310} h={120} accent={cor.sky} min={0} max={100} />
        ) : <Text style={st.vazio}>Poucos meses com sessões para desenhar a série.</Text>}
      </Card>
      <View style={{ height: 12 }} />
      <Card padding={0}>
        {serie.slice().reverse().map((m, i, arr) => (
          <View key={m.mes}>
            <View style={{ flexDirection: 'row', alignItems: 'center', padding: 12, gap: 10 }}>
              <Text style={{ width: 64, fontFamily: fonte.sb, fontSize: 12.5, color: cor.texto }}>{MESES[Number(m.mes.slice(5, 7)) - 1]}/{m.mes.slice(2, 4)}</Text>
              <View style={{ flex: 1 }}><AlignmentBar pct={m.pct} color={cor.navy} /></View>
              <Text style={{ width: 92, textAlign: 'right', fontSize: 11.5, color: cor.muted }}>{pct(m.pct)}% · {m.c} {m.c === 1 ? 'sessão' : 'sessões'}</Text>
            </View>
            {i < arr.length - 1 ? <Divider inset={12} /> : null}
          </View>
        ))}
      </Card>
      {ind?.presencaPct != null ? (
        <Text style={[st.plMeta, { marginTop: 10 }]}>Desde 2018: {pct(ind.presencaPct)}% ({ind.presencas} de {ind.convocadas} sessões).</Text>
      ) : null}
      <Fonte texto="Câmara: lista de presença do Plenário · Senado: comparecimento em votações · só sessões com lista coletada; períodos de licença não contam" />
    </View>
  );
}

/* ── DESPESAS (REAL) ── */
function TabDespesas({ desp }: { desp: ResumoDespesas | null }) {
  const { cor, st } = useTemaEstilos(criarSt);
  const [catAberta, setCatAberta] = useState<string | null>(null);
  if (!desp) return <View style={{ padding: 14 }}><ActivityIndicator color={cor.blue} /></View>;
  const donutData = desp.categorias.slice(0, 7).map((c, i) => ({ valor: c.total, cor: PALETA[i % PALETA.length] }));
  const anos = desp.anual.length ? `${desp.anual[0].ano}–${desp.anual[desp.anual.length - 1].ano}` : 'mandato';
  return (
    <View style={{ padding: 14 }}>
      {desp.lancamentos === 0 ? (
        <Card padding={16}><Text style={st.vazio}>Não registrou despesas de cota parlamentar neste mandato — pode estar licenciado (quem usa a cota é o suplente que assumiu).</Text></Card>
      ) : (
        <>
          <Card padding={14}>
            <View style={{ flexDirection: 'row', gap: 14, alignItems: 'center' }}>
              <Donut data={donutData} w={130} valueLabel={kbr(desp.totalLiquido)} sub="MANDATO" />
              <View style={{ flex: 1 }}>
                <Text style={st.secHeadTitle}>Cota Parlamentar</Text>
                <Text style={{ marginTop: 6, fontSize: 12.5, color: cor.muted, lineHeight: 19 }}>
                  {desp.lancamentos} lançamentos líquidos no mandato ({anos}), verificados pela identidade documento − glosa = líquido.
                </Text>
              </View>
            </View>
          </Card>
          <View style={{ height: 12 }} />
          <AIBanner hint="Comparar com a média do partido e da bancada" cta="Analisar" />
          <View style={{ height: 14 }} />
          <SectionHeader title="Por categoria" sub="toque para ver os lançamentos" />
          <Card padding={0}>
            {desp.categorias.map((c, i) => {
              const aberta = catAberta === c.tipo;
              return (
                <View key={c.tipo}>
                  <Pressable onPress={() => setCatAberta(aberta ? null : c.tipo)} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, padding: 14 }}>
                    <View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: PALETA[i % PALETA.length] }} />
                    <View style={{ flex: 1 }}>
                      <Text style={{ fontSize: 13, fontFamily: fonte.sb, color: cor.texto }} numberOfLines={1}>{c.tipo}</Text>
                      <Text style={{ fontSize: 10.5, color: cor.mutedSoft, marginTop: 2 }}>{c.itens.length} lançamento{c.itens.length !== 1 ? 's' : ''}</Text>
                    </View>
                    <View style={{ alignItems: 'flex-end' }}>
                      <Text style={{ fontSize: 13, fontFamily: fonte.b, color: cor.texto }}>{kbr(c.total)}</Text>
                      <Text style={{ fontSize: 10.5, color: cor.muted, marginTop: 2 }}>{((c.total / desp.totalLiquido) * 100).toFixed(1).replace('.', ',')}%</Text>
                    </View>
                    <View style={{ transform: [{ rotate: aberta ? '90deg' : '0deg' }] }}>
                      <Icon name="chevR" size={16} color={cor.mutedSoft} />
                    </View>
                  </Pressable>
                  {aberta ? (
                    <View style={{ backgroundColor: cor.surface, paddingHorizontal: 14, paddingBottom: 6, paddingTop: 2 }}>
                      {c.itens.slice(0, 15).map((it, j) => (
                        <View key={j} style={st.lancamento}>
                          <View style={{ flex: 1 }}>
                            <Text style={{ fontSize: 12.5, color: cor.ink, fontFamily: fonte.sb }} numberOfLines={1}>{it.fornecedor ?? 'Fornecedor não informado'}</Text>
                            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 2 }}>
                              <Text style={st.plMeta}>{dataBR(it.data)}</Text>
                              {it.urlDocumento ? (
                                <Pressable onPress={() => Linking.openURL(it.urlDocumento!)}>
                                  <Text style={st.link}>ver nota fiscal ↗</Text>
                                </Pressable>
                              ) : null}
                            </View>
                          </View>
                          <Text style={{ fontSize: 12.5, fontFamily: fonte.b, color: cor.texto }}>{reais(it.valorLiquido)}</Text>
                        </View>
                      ))}
                      {c.itens.length > 15 ? <Text style={st.maisItens}>+ {c.itens.length - 15} outros lançamentos</Text> : null}
                    </View>
                  ) : null}
                  {i < desp.categorias.length - 1 ? <Divider inset={34} /> : null}
                </View>
              );
            })}
          </Card>
          {desp.anual.length > 0 ? (
            <>
              <View style={{ height: 14 }} />
              <SectionHeader title="Por ano" sub="cota parlamentar por exercício" />
              <Card padding={14}>
                <BarChart data={desp.anual.map((a) => a.total)} labels={desp.anual.map((a) => String(a.ano))} w={310} h={120} accent={cor.navy} />
                <View style={[st.rowBetween, { marginTop: 10 }]}>
                  {desp.anual.map((a) => (
                    <View key={a.ano} style={{ alignItems: 'center', flex: 1 }}>
                      <Text style={st.plMeta}>{a.ano}</Text>
                      <Text style={{ fontSize: 11, fontFamily: fonte.b, color: cor.texto }}>{kbr(a.total)}</Text>
                    </View>
                  ))}
                </View>
              </Card>
            </>
          ) : null}
        </>
      )}
      <Fonte texto={`Cota parlamentar (CEAP) · dado real · ${frescor(desp.frescor)}`} />
    </View>
  );
}

/* ── EMENDAS (REAL) ── */
function EstagioLinha({ rotulo, valor, forte }: { rotulo: string; valor: number | null; forte?: boolean }) {
  const { cor, st } = useTemaEstilos(criarSt);
  if (valor === null || valor === 0) return null;
  return (
    <View style={st.estagioLinha}>
      <Text style={[st.estagioRot, forte ? { color: cor.texto, fontFamily: fonte.b } : null]}>{rotulo}</Text>
      <Text style={[st.estagioVal, forte ? { color: cor.pos } : null]}>{reais(valor)}</Text>
    </View>
  );
}

function TabEmendas({ emd }: { emd: ResumoEmendas | null }) {
  const { cor, st } = useTemaEstilos(criarSt);
  const [aberta, setAberta] = useState<string | null>(null);
  if (!emd) return <View style={{ padding: 14 }}><ActivityIndicator color={cor.blue} /></View>;

  const abrirGov = () => Linking.openURL(URL_EMENDAS_CONSULTA);

  return (
    <View style={{ padding: 14 }}>
      <View style={{ flexDirection: 'row', gap: 8, marginBottom: 14 }}>
        <Card padding={12} style={{ flex: 1 }}><Text style={st.kpiVal}>{kbr(emd.totalEmpenhado)}</Text><Text style={st.kpiLbl}>Empenhado</Text></Card>
        <Card padding={12} style={{ flex: 1 }}><Text style={st.kpiVal}>{kbr(emd.totalPago)}</Text><Text style={st.kpiLbl}>Pago</Text></Card>
        <Card padding={12} style={{ flex: 1 }}><Text style={st.kpiVal}>{emd.quantidade}</Text><Text style={st.kpiLbl}>Emendas</Text></Card>
      </View>
      {emd.quantidade === 0 ? (
        <Card padding={16}><Text style={st.vazio}>Nenhuma emenda atribuída a este parlamentar (autoria individual). Emendas de bancada/comissão são coletivas.</Text></Card>
      ) : (
        <>
          <SectionHeader title="Emendas individuais" sub="toque para ver o detalhe e a fonte oficial" />
          <Card padding={0}>
            {emd.linhas.slice(0, 20).map((e, i, arr) => {
              const ab = aberta === e.id;
              return (
                <View key={e.id}>
                  <Pressable onPress={() => setAberta(ab ? null : e.id)} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, padding: 14 }}>
                    <View style={{ flex: 1 }}>
                      <Text style={{ fontSize: 13, fontFamily: fonte.sb, color: cor.texto }} numberOfLines={1}>{e.finalidade ?? 'Área não informada'}</Text>
                      <Text style={{ fontSize: 11, color: cor.muted, marginTop: 2 }} numberOfLines={1}>
                        {[e.subfuncao, e.uf, String(e.ano)].filter(Boolean).join(' · ')}
                      </Text>
                    </View>
                    <Text style={{ fontSize: 14, fontFamily: fonte.b, color: cor.texto }}>{kbr(e.pago ?? 0)}</Text>
                    <View style={{ transform: [{ rotate: ab ? '90deg' : '0deg' }] }}><Icon name="chevR" size={16} color={cor.mutedSoft} /></View>
                  </Pressable>
                  {ab ? (
                    <View style={st.emendaDet}>
                      {/* Área / destino — o que a fonte federal descreve */}
                      <View style={st.detRow}><Text style={st.detK}>Área</Text><Text style={st.detV}>{[e.finalidade, e.subfuncao].filter(Boolean).join(' › ') || '—'}</Text></View>
                      <View style={st.detRow}><Text style={st.detK}>Destino</Text><Text style={st.detV}>{e.uf ?? '—'}</Text></View>
                      <View style={st.detRow}><Text style={st.detK}>Código</Text><Text selectable style={[st.detV, { fontVariant: ['tabular-nums'] }]}>{e.codigo ?? '—'}</Text></View>

                      {/* Estágios — NUNCA somados entre si (§13) */}
                      <Text style={[st.secHeadTitle, { marginTop: 10, marginBottom: 6 }]}>Execução orçamentária</Text>
                      <EstagioLinha rotulo="Empenhado" valor={e.empenhado} />
                      <EstagioLinha rotulo="Liquidado" valor={e.liquidado} />
                      <EstagioLinha rotulo="Pago" valor={e.pago} forte />
                      <EstagioLinha rotulo="Restos inscritos" valor={e.restoInscrito} />
                      <EstagioLinha rotulo="Restos pagos" valor={e.restoPago} />

                      <Text style={st.fonteOficial}>Fonte: Portal da Transparência.</Text>
                      <Pressable onPress={abrirGov} style={st.govBtn}>
                        <Icon name="doc" size={14} color={cor.white} />
                        <Text style={st.govBtnTxt}>Ver no Portal — filtre por autor e ano ↗</Text>
                      </Pressable>
                    </View>
                  ) : null}
                  {i < arr.length - 1 ? <Divider inset={14} /> : null}
                </View>
              );
            })}
          </Card>
          {emd.linhas.length > 20 ? <Text style={st.maisItens}>+ {emd.linhas.length - 20} outras emendas</Text> : null}
        </>
      )}
      <Fonte texto={`Portal da Transparência · dado real · estágios nunca somados · ${frescor(emd.frescor)}`} />
    </View>
  );
}

/* ── DISCURSOS (REAL) ── */
function TabDiscursos({ id }: { id: string }) {
  const { cor, st } = useTemaEstilos(criarSt);
  const { dado: d, erro } = useCarga<ResumoDiscursos>(() => discursosParlamentar(id), [id]);
  const [tema, setTema] = useState<string | null>(null);
  if (!d) return <Carregando erro={erro} />;
  if (d.total === 0) return <NaoColetado titulo="Sem discursos registrados" texto="Não há discurso deste parlamentar na base (2018–2026)." />;
  const lista = (tema ? d.linhas.filter((x) => x.temas.includes(tema)) : d.linhas).slice(0, 30);
  return (
    <View style={{ padding: 14 }}>
      <Text style={st.secHeadTitle}>{d.total} discursos · temas mais frequentes</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginVertical: 12 }}>
        {[{ tema: 'Todos', n: d.linhas.length }, ...d.temas].map((t) => {
          const sel = (t.tema === 'Todos' && !tema) || t.tema === tema;
          return (
            <Pressable key={t.tema} onPress={() => setTema(t.tema === 'Todos' ? null : t.tema)}
              style={[st.filtro, { backgroundColor: sel ? cor.navy : cor.cartao, borderColor: sel ? cor.navy : cor.border }]}>
              <Text style={{ color: sel ? cor.white : cor.texto, fontFamily: fonte.sb, fontSize: 11 }}>{t.tema} · {t.n}</Text>
            </Pressable>
          );
        })}
      </ScrollView>
      <View style={{ gap: 10 }}>
        {lista.map((x) => (
          <Card key={x.id} padding={14}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 8, flexWrap: 'wrap' }}>
              {x.tipo ? <Tag tone="muted">{x.tipo}</Tag> : null}
              {x.temas[0] ? <Tag tone="sky">{x.temas[0]}</Tag> : null}
              <Text style={{ marginLeft: 'auto', fontSize: 10.5, color: cor.muted, fontFamily: fonte.sb }}>{dataBR(x.data)}</Text>
            </View>
            <Text style={{ fontSize: 13, color: cor.ink, lineHeight: 20 }}>{x.sumario ?? 'Sumário não publicado pela fonte.'}</Text>
            {x.urlTexto || x.urlVideo ? (
              <View style={{ flexDirection: 'row', gap: 14, marginTop: 8 }}>
                {x.urlTexto ? <Pressable onPress={() => Linking.openURL(x.urlTexto!)}><Text style={st.link}>íntegra ↗</Text></Pressable> : null}
                {x.urlVideo ? <Pressable onPress={() => Linking.openURL(x.urlVideo!)}><Text style={st.link}>vídeo ↗</Text></Pressable> : null}
              </View>
            ) : null}
          </Card>
        ))}
      </View>
      <Fonte texto={`Câmara dos Deputados / Senado Federal · sumário e palavras-chave da fonte · ${frescor(d.frescor)}`} />
    </View>
  );
}

/* ── AGENDA (REAL: eventos dos órgãos de que é membro na data) ── */
function horaBR(iso: string | null) {
  if (!iso) return '';
  const d = new Date(iso);
  return isNaN(d.getTime()) ? '' : d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', timeZone: 'America/Sao_Paulo' });
}

function ListaEventos({ eventos }: { eventos: EventoAgenda[] }) {
  const { cor, st } = useTemaEstilos(criarSt);
  return (
    <Card padding={0}>
      {eventos.map((e, i) => (
        <View key={e.id}>
          <Pressable disabled={!e.url} onPress={() => e.url && Linking.openURL(e.url)} style={{ padding: 13, gap: 5 }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
              {e.orgao ? <Tag tone="sky">{e.orgao}</Tag> : null}
              {e.situacao ? <Tag tone="muted">{e.situacao}</Tag> : null}
              <Text style={{ marginLeft: 'auto', fontSize: 10.5, color: cor.muted, fontFamily: fonte.sb }}>{dataBR(e.inicio)} {horaBR(e.inicio)}</Text>
            </View>
            <Text style={st.votoTitulo} numberOfLines={3}>{e.titulo ?? e.tipo ?? 'Evento'}</Text>
            <Text style={st.plMeta}>{[e.tipo, e.local, e.cargo ? `como ${e.cargo.toLowerCase()}` : null].filter(Boolean).join(' · ')}</Text>
          </Pressable>
          {i < eventos.length - 1 ? <Divider inset={13} /> : null}
        </View>
      ))}
    </Card>
  );
}

function TabAgenda({ id }: { id: string }) {
  const { st } = useTemaEstilos(criarSt);
  const { dado: d, erro } = useCarga(() => agendaParlamentar(id), [id]);
  if (!d) return <Carregando erro={erro} />;
  if (!d.proximos.length && !d.recentes.length) return <NaoColetado titulo="Sem agenda de comissões"
    texto="Não há reunião registrada nos órgãos de que este parlamentar é membro. Sessões do Plenário estão na aba Calendário." />;
  return (
    <View style={{ padding: 14, gap: 12 }}>
      <Text style={st.secHeadTitle}>Próximos · {d.proximos.length}</Text>
      {d.proximos.length ? <ListaEventos eventos={d.proximos} /> : <Text style={st.vazio}>Nenhum evento futuro publicado pela fonte.</Text>}
      <Text style={st.secHeadTitle}>Recentes</Text>
      {d.recentes.length ? <ListaEventos eventos={d.recentes} /> : <Text style={st.vazio}>Nenhum evento recente.</Text>}
      <Fonte texto="Câmara dos Deputados / Senado Federal · eventos das comissões em que era membro na data · dado real" />
    </View>
  );
}

/* ── ÓRGÃOS (REAL) ── */
function TabOrgaos({ id }: { id: string }) {
  const { cor, st } = useTemaEstilos(criarSt);
  const { dado: d, erro } = useCarga(() => orgaosParlamentar(id), [id]);
  const [todos, setTodos] = useState(false);
  if (!d) return <Carregando erro={erro} />;
  if (!d.linhas.length) return <NaoColetado titulo="Sem comissões registradas"
    texto="As fontes oficiais não listam participação deste parlamentar em comissões (2015–2026)." />;
  const vigentes = d.linhas.filter((o) => o.vigente);
  const lista: OrgaoMembro[] = todos ? d.linhas : vigentes;
  return (
    <View style={{ padding: 14 }}>
      <View style={{ flexDirection: 'row', gap: 8, marginBottom: 12 }}>
        {[{ k: false, t: `Atuais · ${vigentes.length}` }, { k: true, t: `Histórico · ${d.linhas.length}` }].map((b) => (
          <Pressable key={String(b.k)} onPress={() => setTodos(b.k)}
            style={[st.filtro, { backgroundColor: todos === b.k ? cor.navy : cor.cartao, borderColor: todos === b.k ? cor.navy : cor.border }]}>
            <Text style={{ color: todos === b.k ? cor.white : cor.texto, fontFamily: fonte.sb, fontSize: 11.5 }}>{b.t}</Text>
          </Pressable>
        ))}
      </View>
      <Card padding={0}>
        {lista.length === 0 ? <Text style={[st.vazio, { padding: 14 }]}>Nenhuma participação vigente — veja o histórico.</Text> : lista.map((o, i) => (
          <View key={`${o.casa}-${o.orgaoIdFonte}-${o.cargo}-${o.dataInicio}`}>
            <View style={{ flexDirection: 'row', gap: 12, padding: 13, alignItems: 'center' }}>
              <View style={[st.orgIcon, { backgroundColor: cor.light }]}>
                <Text style={{ fontFamily: fonte.xb, fontSize: 9.5, color: cor.navy }} numberOfLines={1}>{(o.sigla ?? '').slice(0, 6)}</Text>
              </View>
              <View style={{ flex: 1, gap: 3 }}>
                <Text style={st.votoTitulo} numberOfLines={2}>{o.nome}</Text>
                <Text style={st.plMeta}>
                  {o.casa === 'senado' ? 'Senado' : 'Câmara'} · {dataBR(o.dataInicio)} – {o.dataFim ? dataBR(o.dataFim) : 'atual'}
                </Text>
              </View>
              <Tag tone={/presidente|relator|l[ií]der/i.test(o.cargo) ? 'sky' : 'muted'}>{o.cargo}</Tag>
            </View>
            {i < lista.length - 1 ? <Divider inset={63} /> : null}
          </View>
        ))}
      </Card>
      <Fonte texto={`Câmara (orgaosDeputados) / Senado (comissões do senador) · ${frescor(d.frescor)}`} />
    </View>
  );
}

const criarSt = (cor: Tema) => StyleSheet.create({
  centro: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: cor.surface },
  erro: { color: cor.neg, textAlign: 'center', paddingHorizontal: 24 },
  avatarRing: { borderRadius: 9999, borderWidth: 3, borderColor: cor.white },
  nome: { marginTop: 12, fontFamily: fonte.xb, fontSize: 24, color: cor.texto, letterSpacing: -0.4 },
  sub: { fontSize: 12.5, color: cor.muted, fontFamily: fonte.m, marginTop: 2 },
  transCard: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 12, padding: 10, borderRadius: raio.cardPequeno, backgroundColor: cor.light, borderWidth: 1, borderColor: cor.border },
  transTxt: { flex: 1, fontSize: 12, color: cor.muted, lineHeight: 16 },
  stats: { marginTop: 14, flexDirection: 'row', gap: 6, backgroundColor: cor.light, borderRadius: raio.card, paddingVertical: 12, paddingHorizontal: 14 },
  statDiv: { width: 1, backgroundColor: cor.border },
  ctaGhost: { flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 7, paddingVertical: 12, borderRadius: 9999, backgroundColor: cor.cartao, borderWidth: 1, borderColor: cor.borderStrong },
  ctaGhostTxt: { fontFamily: fonte.b, fontSize: 12.5, color: cor.texto },
  tabsWrap: { backgroundColor: cor.surface, borderBottomWidth: 1, borderBottomColor: cor.border },
  tab: { paddingHorizontal: 14, paddingVertical: 10, position: 'relative' },
  tabTxt: { fontSize: 13 },
  tabUnderline: { position: 'absolute', left: 14, right: 14, bottom: 0, height: 2, backgroundColor: cor.texto, borderRadius: 9999 },
  fonte: { fontSize: 11, color: cor.mutedSoft, marginTop: 12, fontStyle: 'italic' },
  infoNote: { flexDirection: 'row', gap: 8, alignItems: 'center', padding: 12, borderRadius: 12, backgroundColor: cor.light, borderWidth: 1, borderColor: cor.border, marginBottom: 12 },
  infoNoteTxt: { flex: 1, fontSize: 11, color: cor.muted, lineHeight: 16 },
  vazioCentro: { textAlign: 'center', paddingVertical: 30, fontSize: 13, color: cor.muted },
  vazio: { fontSize: 13, color: cor.muted, lineHeight: 19 },
  filtro: { paddingHorizontal: 11, paddingVertical: 5, borderRadius: 9999, borderWidth: 1, marginRight: 6 },
  plNum: { fontFamily: fonte.xb, fontSize: 11.5, color: cor.texto, letterSpacing: 0.4 },
  plEmenta: { fontSize: 12.5, color: cor.ink, lineHeight: 17 },
  plMeta: { fontSize: 10.5, color: cor.muted, fontFamily: fonte.m },
  iaBadge: { paddingHorizontal: 6, paddingVertical: 1, borderRadius: 9999, backgroundColor: 'rgba(46,125,209,0.12)' },
  iaBadgeTxt: { color: cor.sky, fontFamily: fonte.b, fontSize: 9.5, letterSpacing: 0.4 },
  dot: { width: 3, height: 3, borderRadius: 2, backgroundColor: cor.border },
  secHeadTitle: { fontFamily: fonte.b, fontSize: 11, color: cor.muted, letterSpacing: 1.2, textTransform: 'uppercase' },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between' },
  barLabel: { fontSize: 12, color: cor.texto, fontFamily: fonte.sb, marginBottom: 4 },
  barVal: { fontSize: 12, color: cor.texto, fontFamily: fonte.b },
  distSeg: { paddingVertical: 7, paddingHorizontal: 10, justifyContent: 'center' },
  distTxt: { color: cor.white, fontSize: 10.5, fontFamily: fonte.b, letterSpacing: 0.4 },
  votoBox: { width: 48, height: 48, borderRadius: 10, alignItems: 'center', justifyContent: 'center' },
  votoTitulo: { fontSize: 12.5, fontFamily: fonte.sb, color: cor.texto, lineHeight: 16 },
  bigPct: { fontFamily: fonte.xb, fontSize: 30, color: cor.texto, letterSpacing: -0.6 },
  kpiVal: { fontFamily: fonte.xb, fontSize: 17, color: cor.texto },
  kpiLbl: { marginTop: 4, fontFamily: fonte.b, fontSize: 9.5, color: cor.muted, letterSpacing: 0.8, textTransform: 'uppercase' },
  timeline: { position: 'absolute', left: 6, top: 6, bottom: 6, width: 2, backgroundColor: cor.border },
  timelineDot: { position: 'absolute', left: -22, top: 8, width: 14, height: 14, borderRadius: 7, backgroundColor: cor.cartao, borderWidth: 2.5, borderColor: cor.sky },
  orgIcon: { width: 38, height: 38, borderRadius: 9, alignItems: 'center', justifyContent: 'center' },
  // drill-down despesas
  lancamento: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: cor.border },
  link: { fontSize: 11, fontFamily: fonte.sb, color: cor.sky },
  maisItens: { fontSize: 11.5, color: cor.mutedSoft, textAlign: 'center', paddingVertical: 10, fontStyle: 'italic' },
  // drill-down emendas
  emendaDet: { backgroundColor: cor.surface, paddingHorizontal: 14, paddingTop: 6, paddingBottom: 14 },
  detRow: { flexDirection: 'row', paddingVertical: 4, gap: 12 },
  detK: { width: 64, fontSize: 12, color: cor.mutedSoft, fontFamily: fonte.sb },
  detV: { flex: 1, fontSize: 12.5, color: cor.ink, fontFamily: fonte.sb },
  estagioLinha: { flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 4 },
  estagioRot: { fontSize: 12.5, color: cor.muted },
  estagioVal: { fontSize: 12.5, color: cor.texto, fontFamily: fonte.sb },
  fonteOficial: { fontSize: 11.5, color: cor.mutedSoft, marginTop: 12 },
  govBtn: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 7, marginTop: 8, paddingVertical: 10, borderRadius: 9999, backgroundColor: cor.navy },
  govBtnTxt: { color: cor.white, fontFamily: fonte.b, fontSize: 12.5 },
});
