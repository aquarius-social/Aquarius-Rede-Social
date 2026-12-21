import { useEffect, useState, useMemo } from 'react';
import { View, Text, ScrollView, ActivityIndicator, Pressable, StyleSheet } from 'react-native';
import { useLocalSearchParams, Link } from 'expo-router';
import {
  obterPartido, membrosDoPartido, resumoEmendasPartido,
  type Partido, type Parlamentar, type ResumoEmendasPartido,
} from '../../lib/dados';
import { kbr, frescor } from '../../lib/formato';
import { raio, fonte, type Tema } from '../../lib/tema';
import { useTemaEstilos } from '../../lib/theme';
import {
  Cover, Monogram, Avatar, PartyChip, Tag, SituacaoBadge, Stat, Card, SectionHeader, Divider,
  AlignmentBar, AIPill, BottomNav, Icon, FollowButton,
} from '../../components/base';
import { PARTIDO_COR } from '../../lib/mock';
import { coesaoPartido, presencaGrupo, proposicoesPartido, liderancasPartido, type ResumoProposicoes, type Lideranca } from '../../lib/atividade';

type Coesao = Awaited<ReturnType<typeof coesaoPartido>>;
type Presenca = Awaited<ReturnType<typeof presencaGrupo>>;
function pct(v: number) { return v.toFixed(1).replace('.', ','); }
/** Ano mais recente com volume suficiente (≥100 votos) — prioriza a Câmara. */
function coesaoAtual(c: Coesao | null) {
  if (!c) return null;
  const ok = c.filter((x) => x.votos >= 100 && x.percentual != null);
  const cam = ok.filter((x) => x.casa === 'camara');
  return (cam.length ? cam : ok).sort((a, b) => b.ano - a.ano)[0] ?? null;
}

const TABS = [
  { id: 'membros', label: 'Membros' }, { id: 'liderancas', label: 'Lideranças' },
  { id: 'proposicoes', label: 'Proposições' }, { id: 'emendas', label: 'Emendas' },
] as const;
type TabId = (typeof TABS)[number]['id'];
const PALETA = ['#0D2B5E', '#1A4FA0', '#2E7DD1', '#5FA0E0', '#7AB1E6', '#A0C9EF', '#C7DDF4'];

export default function PartidoScreen() {
  const { cor, st } = useTemaEstilos(criarSt);
  const { sigla } = useLocalSearchParams<{ sigla: string }>();
  const [pt, setPt] = useState<Partido | null>(null);
  const [membros, setMembros] = useState<Parlamentar[]>([]);
  const [emd, setEmd] = useState<ResumoEmendasPartido | null>(null);
  const [coesao, setCoesao] = useState<Coesao | null>(null);
  const [pres, setPres] = useState<Presenca | null>(null);
  const [tab, setTab] = useState<TabId>('membros');
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    if (!sigla) return;
    let vivo = true;
    (async () => {
      try {
        const [p, ms] = await Promise.all([obterPartido(sigla), membrosDoPartido(sigla)]);
        if (!vivo) return;
        setPt(p); setMembros(ms);
        coesaoPartido(sigla).then((c) => { if (vivo) setCoesao(c); }).catch(() => {});
        presencaGrupo(ms.map((m) => m.id)).then((r) => { if (vivo) setPres(r); }).catch(() => {});
        const ee = await resumoEmendasPartido(ms.map((m) => m.id));
        if (!vivo) return;
        setEmd(ee);
      } catch (e: any) { if (vivo) setErro(e?.message ?? 'Falha ao carregar'); }
      finally { if (vivo) setCarregando(false); }
    })();
    return () => { vivo = false; };
  }, [sigla]);

  const corPt = PARTIDO_COR[sigla ?? ''] ?? cor.navy;
  const camara = membros.filter((m) => m.casa_atual === 'camara').length;
  const senado = membros.filter((m) => m.casa_atual === 'senado').length;
  const ufs = useMemo(() => [...new Set(membros.map((m) => m.uf_atual).filter(Boolean))] as string[], [membros]);

  if (carregando) return <View style={st.centro}><ActivityIndicator color={cor.blue} /></View>;
  if (erro || !pt) return <View style={st.centro}><Text style={st.erro}>{erro ?? 'Partido não encontrado.'}</Text></View>;

  return (
    <View style={{ flex: 1, backgroundColor: cor.surface }}>
      <ScrollView contentContainerStyle={{ paddingBottom: 96 }}>
        {/* Header */}
        <View style={{ backgroundColor: cor.cartao }}>
          <Cover height={88} base={corPt} />
          <View style={{ paddingHorizontal: 16, paddingBottom: 16, marginTop: -30 }}>
            <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 14 }}>
              <View style={st.monoRing}><Monogram sigla={pt.sigla_atual} logo={pt.foto_url} size={72} color={corPt} /></View>
              <View style={{ flex: 1, paddingBottom: 6 }}>
                {pt.numero_urna ? <Tag tone="navy">{`Nº${pt.numero_urna}`}</Tag> : null}
              </View>
            </View>
            <Text style={st.nome}>
              {pt.sigla_atual} <Text style={st.nomeSub}>· {pt.nome_atual}</Text>
            </Text>
            <Text style={st.sub}>{membros.length} parlamentares · {ufs.length} UFs</Text>

            <View style={st.stats}>
              <Stat value={membros.length} label="Bancada" />
              <View style={st.statDiv} />
              <Stat value={coesaoAtual(coesao) ? `${pct(coesaoAtual(coesao)!.percentual!)}%` : '—'} label="Coesão"
                sub={coesaoAtual(coesao) ? `${coesaoAtual(coesao)!.ano} · ${coesaoAtual(coesao)!.casa === 'camara' ? 'Câmara' : 'Senado'}` : undefined} />
              <View style={st.statDiv} />
              <Stat value={kbr(emd?.totalPago ?? 0)} label="Emendas pagas" tone="pos" />
            </View>

            <View style={{ flexDirection: 'row', marginTop: 12 }}>
              <FollowButton tipo="partido" refId={pt.sigla_atual} rotulo={pt.sigla_atual} meta={{ nome: pt.nome_atual }} />
            </View>
            <Pressable style={[st.cta, { backgroundColor: cor.navy }]}>
              <Icon name="spark" size={16} color={cor.white} />
              <Text style={st.ctaTxt}>Perguntar ao Prometeus sobre o {pt.sigla_atual}</Text>
            </Pressable>
          </View>
        </View>

        {/* Abas */}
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

        {tab === 'membros' && <TabMembros membros={membros} camara={camara} senado={senado} ufs={ufs} pres={pres} />}
        {tab === 'liderancas' && <TabLiderancas sigla={pt.sigla_atual} coesao={coesao} />}
        {tab === 'proposicoes' && <TabProposicoes sigla={pt.sigla_atual} />}
        {tab === 'emendas' && <TabEmendas emd={emd} />}
      </ScrollView>
      <BottomNav active="explorar" />
    </View>
  );
}

function Fonte({ texto }: { texto: string }) { const { st } = useTemaEstilos(criarSt); return <Text style={st.fonte}>{texto}</Text>; }

/* ── MEMBROS (REAL) ── */
function TabMembros({ membros, camara, senado, ufs, pres }: { membros: Parlamentar[]; camara: number; senado: number; ufs: string[]; pres: Presenca | null }) {
  const { cor, st } = useTemaEstilos(criarSt);
  const [uf, setUf] = useState<string | null>(null);
  const lista = uf ? membros.filter((m) => m.uf_atual === uf) : membros;
  return (
    <View style={{ padding: 14 }}>
      <View style={{ flexDirection: 'row', gap: 8, marginBottom: 12 }}>
        <Card padding={12} style={{ flex: 1 }}><Text style={st.kpiVal}>{camara}</Text><Text style={st.kpiLbl}>Câmara</Text></Card>
        <Card padding={12} style={{ flex: 1 }}><Text style={st.kpiVal}>{senado}</Text><Text style={st.kpiLbl}>Senado</Text></Card>
        <Card padding={12} style={{ flex: 1 }}><Text style={st.kpiVal}>{pres?.pct != null ? `${pct(pres.pct)}%` : '—'}</Text><Text style={st.kpiLbl}>Presença</Text></Card>
      </View>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginBottom: 12 }}>
        {[null, ...ufs].map((u) => {
          const sel = u === uf;
          return (
            <Pressable key={u ?? 'todas'} onPress={() => setUf(u)} style={[st.filtro, { backgroundColor: sel ? cor.navy : cor.cartao, borderColor: sel ? cor.navy : cor.border }]}>
              <Text style={{ color: sel ? cor.white : cor.texto, fontFamily: fonte.sb, fontSize: 11.5 }}>{u ?? 'Todas UFs'}</Text>
            </Pressable>
          );
        })}
      </ScrollView>
      <Card padding={0}>
        {lista.map((m, i) => (
          <View key={m.id}>
            <Link href={{ pathname: '/parlamentar/[id]', params: { id: m.id } }} asChild>
              <Pressable style={{ flexDirection: 'row', alignItems: 'center', gap: 12, padding: 11 }}>
                <Avatar nome={m.nome} foto={m.foto_url} size={40} />
                <View style={{ flex: 1, gap: 4 }}>
                  <Text style={{ fontSize: 13.5, fontFamily: fonte.b, color: cor.texto }}>{m.nome}</Text>
                  <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6 }}>
                    <PartyChip sigla={m.partido_sigla_atual} uf={m.uf_atual} />
                    <Text style={{ fontSize: 10.5, color: cor.mutedSoft }}>{m.casa_atual === 'senado' ? 'Senado' : 'Câmara'}</Text>
                    <SituacaoBadge situacao={m.situacao} />
                  </View>
                </View>
                <Icon name="chevR" size={15} color={cor.mutedSoft} />
              </Pressable>
            </Link>
            {i < lista.length - 1 ? <Divider inset={64} /> : null}
          </View>
        ))}
        {lista.length === 0 ? <Text style={[st.vazio, { padding: 14 }]}>Nenhum membro nesta UF.</Text> : null}
      </Card>
      <Fonte texto="Bancada, UFs e presença (Σ presenças ÷ Σ sessões dos membros) · dado real" />
    </View>
  );
}

/* ── LIDERANÇAS + COESÃO ── */
function TabLiderancas({ sigla, coesao }: { sigla: string; coesao: Coesao | null }) {
  const { cor, st } = useTemaEstilos(criarSt);
  const linhas = (coesao ?? []).filter((x) => x.votos >= 100 && x.percentual != null).sort((a, b) => b.ano - a.ano || a.casa.localeCompare(b.casa));
  return (
    <View style={{ padding: 14 }}>
      <SectionHeader title="Coesão de voto" sub="membros que votaram com a maioria do partido" />
      <Card padding={14}>
        {coesao == null ? <ActivityIndicator color={cor.blue} /> : linhas.length === 0 ? (
          <Text style={st.vazio}>Sem votações nominais suficientes do {sigla} para medir coesão.</Text>
        ) : linhas.map((b) => (
          <View key={`${b.ano}-${b.casa}`} style={{ marginBottom: 10 }}>
            <View style={st.rowBetween}>
              <Text style={st.barLabel}>{b.ano} · {b.casa === 'camara' ? 'Câmara' : 'Senado'} · {b.parlamentares} parl.</Text>
              <Text style={st.barVal}>{pct(b.percentual!)}%</Text>
            </View>
            <AlignmentBar pct={b.percentual!} color={b.casa === 'camara' ? cor.navy : cor.sky} />
          </View>
        ))}
        <Text style={{ marginTop: 4, lineHeight: 15, fontSize: 10.5, color: cor.muted }}>Posição do partido = opção mais votada pelos membros (sigla na época) em cada votação nominal aberta.</Text>
      </Card>
      <View style={{ height: 14 }} />
      <SectionHeader title="Lideranças atuais" sub="líder e vice-líderes do partido" />
      <CardLiderancas sigla={sigla} />
      <Fonte texto="Câmara dos Deputados / Senado Federal · votos nominais · dado real" />
    </View>
  );
}

const CASA_LID: Record<string, string> = { CD: 'Câmara', SF: 'Senado', CN: 'Congresso' };

function CardLiderancas({ sigla }: { sigla: string }) {
  const { cor, st } = useTemaEstilos(criarSt);
  const [d, setD] = useState<{ linhas: Lideranca[]; frescor: string | null } | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  useEffect(() => {
    let vivo = true;
    liderancasPartido(sigla).then((r) => { if (vivo) setD(r); }).catch((e) => { if (vivo) setErro(e?.message ?? 'Falha'); });
    return () => { vivo = false; };
  }, [sigla]);
  if (!d) return <Card padding={14}>{erro ? <Text style={st.erro}>{erro}</Text> : <ActivityIndicator color={cor.blue} />}</Card>;
  if (!d.linhas.length) return <Card padding={14}><Text style={st.vazio}>A fonte oficial não lista liderança atual do {sigla} (pode atuar dentro de um bloco).</Text></Card>;
  return (
    <Card padding={0}>
      {d.linhas.map((l, i) => {
        const linha = (
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, padding: 11 }}>
            <Avatar nome={l.nome} foto={l.foto} size={36} />
            <View style={{ flex: 1, gap: 3 }}>
              <Text style={{ fontSize: 13.5, fontFamily: fonte.b, color: cor.texto }}>{l.nome}</Text>
              <Text style={{ fontSize: 11, color: cor.muted }}>{l.tipo} · {CASA_LID[l.casa] ?? l.casa}</Text>
            </View>
            {l.parlamentarId ? <Icon name="chevR" size={15} color={cor.mutedSoft} /> : null}
          </View>
        );
        return (
          <View key={`${l.casa}-${l.tipo}-${l.nome}-${i}`}>
            {l.parlamentarId ? (
              <Link href={{ pathname: '/parlamentar/[id]', params: { id: l.parlamentarId } }} asChild><Pressable>{linha}</Pressable></Link>
            ) : linha}
            {i < d.linhas.length - 1 ? <Divider inset={58} /> : null}
          </View>
        );
      })}
      <Text style={[st.fonte, { paddingHorizontal: 11, paddingBottom: 10 }]}>Senado Federal · composição de lideranças · {frescor(d.frescor)}</Text>
    </Card>
  );
}

/* ── PROPOSIÇÕES (REAL) ── */
function TabProposicoes({ sigla }: { sigla: string }) {
  const { cor, st } = useTemaEstilos(criarSt);
  const [d, setD] = useState<ResumoProposicoes | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  useEffect(() => {
    let vivo = true;
    proposicoesPartido(sigla).then((r) => { if (vivo) setD(r); }).catch((e) => { if (vivo) setErro(e?.message ?? 'Falha'); });
    return () => { vivo = false; };
  }, [sigla]);
  if (!d) return <View style={{ padding: 14 }}>{erro ? <Text style={st.erro}>{erro}</Text> : <ActivityIndicator color={cor.blue} />}</View>;
  return (
    <View style={{ padding: 14 }}>
      <SectionHeader title={`${d.total} proposições apresentadas`} sub={`autor principal filiado ao ${sigla} na época`} />
      <Card padding={0}>
        {d.linhas.length === 0 ? <Text style={[st.vazio, { padding: 14 }]}>Nenhuma proposição na base.</Text> : d.linhas.map((pl, i) => (
          <View key={pl.proposicaoId}>
            <View style={{ padding: 14 }}>
              <Text style={st.plNum}>{pl.identificador ?? pl.tipo}</Text>
              <Text style={st.plEmenta} numberOfLines={2}>{pl.ementa ?? 'Ementa não publicada pela fonte.'}</Text>
            </View>
            {i < d.linhas.length - 1 ? <Divider inset={14} /> : null}
          </View>
        ))}
      </Card>
      <Fonte texto={`Câmara: proposicoesAutores · Senado: autoria do processo · ${frescor(d.frescor)}`} />
    </View>
  );
}

/* ── EMENDAS (REAL) ── */
function TabEmendas({ emd }: { emd: ResumoEmendasPartido | null }) {
  const { cor, st } = useTemaEstilos(criarSt);
  if (!emd) return <View style={{ padding: 14 }}><ActivityIndicator color={cor.blue} /></View>;
  const max = emd.areas[0]?.total ?? 0;
  return (
    <View style={{ padding: 14 }}>
      <View style={{ flexDirection: 'row', gap: 8, marginBottom: 12 }}>
        <Card padding={12} style={{ flex: 1 }}><Text style={st.kpiVal2}>{kbr(emd.totalEmpenhado)}</Text><Text style={st.kpiLbl}>Empenhado</Text></Card>
        <Card padding={12} style={{ flex: 1 }}><Text style={st.kpiVal2}>{kbr(emd.totalPago)}</Text><Text style={st.kpiLbl}>Pago</Text></Card>
        <Card padding={12} style={{ flex: 1 }}><Text style={st.kpiVal2}>{emd.quantidade}</Text><Text style={st.kpiLbl}>Emendas</Text></Card>
      </View>
      {emd.quantidade === 0 ? (
        <Card padding={16}><Text style={st.vazio}>Nenhuma emenda individual atribuída aos membros deste partido nesta base.</Text></Card>
      ) : (
        <>
          <AIPill label="Comparar com a média dos partidos" />
          <View style={{ height: 14 }} />
          <SectionHeader title="Por área funcional" />
          <Card padding={14}>
            {emd.areas.slice(0, 8).map((a, i) => (
              <View key={a.funcao} style={{ marginBottom: 10 }}>
                <View style={st.rowBetween}>
                  <Text style={st.barLabel} numberOfLines={1}>{a.funcao}</Text>
                  <Text style={st.barVal}>{kbr(a.total)}</Text>
                </View>
                <View style={st.trilho}>
                  <View style={[st.preenche, { width: `${max ? (a.total / max) * 100 : 0}%`, backgroundColor: PALETA[i % PALETA.length] }]} />
                </View>
              </View>
            ))}
          </Card>
        </>
      )}
      <Fonte texto={`Portal da Transparência · dado real · estágios nunca somados · ${frescor(emd.frescor)}`} />
    </View>
  );
}

const criarSt = (cor: Tema) => StyleSheet.create({
  centro: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: cor.surface },
  erro: { color: cor.neg, textAlign: 'center', paddingHorizontal: 24 },
  monoRing: { borderRadius: 9999, borderWidth: 3, borderColor: cor.cartao },
  nome: { marginTop: 12, fontFamily: fonte.xb, fontSize: 24, color: cor.texto, letterSpacing: -0.4 },
  nomeSub: { color: cor.muted, fontFamily: fonte.sb, fontSize: 18 },
  sub: { fontSize: 12.5, color: cor.muted, fontFamily: fonte.m, marginTop: 2 },
  stats: { marginTop: 14, flexDirection: 'row', gap: 6, backgroundColor: cor.light, borderRadius: raio.card, paddingVertical: 12, paddingHorizontal: 14 },
  statDiv: { width: 1, backgroundColor: cor.border },
  cta: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, marginTop: 12, paddingVertical: 12, borderRadius: 9999 },
  ctaTxt: { color: cor.white, fontFamily: fonte.b, fontSize: 13 },
  tabsWrap: { backgroundColor: cor.surface, borderBottomWidth: 1, borderBottomColor: cor.border },
  tab: { paddingHorizontal: 14, paddingVertical: 10, position: 'relative' },
  tabTxt: { fontSize: 13 },
  tabUnderline: { position: 'absolute', left: 14, right: 14, bottom: 0, height: 2, backgroundColor: cor.texto, borderRadius: 9999 },
  fonte: { fontSize: 11, color: cor.mutedSoft, marginTop: 12, fontStyle: 'italic' },
  kpiVal: { fontFamily: fonte.xb, fontSize: 18, color: cor.texto },
  kpiVal2: { fontFamily: fonte.xb, fontSize: 16, color: cor.texto },
  kpiLbl: { marginTop: 4, fontFamily: fonte.b, fontSize: 9.5, color: cor.muted, letterSpacing: 0.8, textTransform: 'uppercase' },
  filtro: { paddingHorizontal: 11, paddingVertical: 5, borderRadius: 9999, borderWidth: 1, marginRight: 6 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between' },
  barLabel: { flex: 1, fontSize: 12, color: cor.texto, fontFamily: fonte.sb, marginBottom: 4 },
  barVal: { fontSize: 12, color: cor.texto, fontFamily: fonte.b },
  trilho: { height: 8, borderRadius: 4, backgroundColor: cor.light, overflow: 'hidden' },
  preenche: { height: 8, borderRadius: 4 },
  plNum: { fontFamily: fonte.xb, fontSize: 11.5, color: cor.texto, letterSpacing: 0.4, marginBottom: 4 },
  plEmenta: { fontSize: 12.5, color: cor.ink, lineHeight: 17 },
  vazio: { fontSize: 13, color: cor.muted, lineHeight: 19 },
});
