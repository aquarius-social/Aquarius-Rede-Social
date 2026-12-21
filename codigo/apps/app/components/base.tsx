/**
 * Fundação de UI do app — porte FIEL de `aq-foundation.jsx` (Claude Design)
 * para React Native. Mesmas cores, raios, tipografia e componentes.
 *
 * Tema: cada componente lê a paleta ativa via `useTema()` / `useTemaEstilos`
 * (claro ou escuro). Regra de migração: `color: cor.navy → cor.texto`,
 * `backgroundColor: cor.white → cor.cartao`; `navy`/`white` seguem nos
 * preenchimentos coloridos (botões, badges, texto sobre fill). Ver lib/tema.ts.
 */
import React, { useState } from 'react';
import { View, Text, Pressable, StyleSheet, Image, type ViewStyle } from 'react-native';
import { useRouter, type Href } from 'expo-router';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Path, Circle, Polygon, Line, Rect, G, Text as SvgText, Defs, LinearGradient as SvgGrad, Stop } from 'react-native-svg';
import { raio, fonte, gradienteAvatar, iniciais, shade, type Tema } from '../lib/tema';
import { useTema, useTemaEstilos } from '../lib/theme';
import { useFollows, type TipoFollow } from '../lib/follows';
import { PARTIDO_COR } from '../lib/mock';

/* ── Ícones (subconjunto usado no perfil), 24×24, stroke 2 ─────────────── */
export type IconName =
  | 'spark' | 'plus' | 'check' | 'doc' | 'chevR' | 'building' | 'star'
  | 'info' | 'back' | 'x' | 'compass' | 'search'
  | 'home' | 'heart' | 'cal' | 'users' | 'flag'
  | 'gear' | 'logout' | 'trash' | 'download' | 'bell' | 'send';

export function Icon({ name, size = 22, color, stroke = 2 }: {
  name: IconName; size?: number; color?: string; stroke?: number;
}) {
  const cor = useTema();
  const c = color ?? cor.texto;
  const p = { stroke: c, strokeWidth: stroke, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const, fill: 'none' as const };
  const svg = (children: React.ReactNode) => (
    <Svg width={size} height={size} viewBox="0 0 24 24">{children}</Svg>
  );
  switch (name) {
    case 'spark': return svg(<><Path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1" {...p} /><Circle cx="12" cy="12" r="4" fill={c} /></>);
    case 'plus': return svg(<Path d="M12 5v14M5 12h14" {...p} />);
    case 'check': return svg(<Path d="M5 12l4 4 10-10" {...p} />);
    case 'doc': return svg(<><Path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z" {...p} /><Path d="M14 3v6h6M8 14h8M8 18h5" {...p} /></>);
    case 'chevR': return svg(<Path d="M9 6l6 6-6 6" {...p} />);
    case 'building': return svg(<><Path d="M4 21V7l8-4 8 4v14" {...p} /><Path d="M9 21V11M15 21V11M4 21h16" {...p} /></>);
    case 'star': return svg(<Polygon points="12,3 14.5,9.5 21.5,10 16,14.6 17.8,21 12,17.4 6.2,21 8,14.6 2.5,10 9.5,9.5" {...p} />);
    case 'info': return svg(<><Circle cx="12" cy="12" r="9" {...p} /><Path d="M12 8v.01M11 12h1v5h1" {...p} /></>);
    case 'back': return svg(<Path d="M15 6l-6 6 6 6" {...p} />);
    case 'x': return svg(<Path d="M6 6l12 12M18 6L6 18" {...p} />);
    case 'compass': return svg(<><Circle cx="12" cy="12" r="9" {...p} /><Polygon points="16,8 13,13 8,16 11,11" fill={c} /></>);
    case 'search': return svg(<><Circle cx="11" cy="11" r="7" {...p} /><Path d="m20 20-4.3-4.3" {...p} /></>);
    case 'home': return svg(<Path d="M3 11l9-8 9 8M5 10v10h14V10M9 21v-6h6v6" {...p} />);
    case 'heart': return svg(<Path d="M12 21s-7-4.6-9.4-8.3C.9 10 2.4 5.5 6.2 5.5c2 0 3.2 1.3 3.8 2.3.6-1 1.8-2.3 3.8-2.3 3.8 0 5.3 4.5 3.6 7.2C19 16.4 12 21 12 21Z" {...p} />);
    case 'cal': return svg(<><Rect x="3" y="5" width="18" height="16" rx="2" {...p} /><Path d="M8 3v4M16 3v4M3 11h18" {...p} /></>);
    case 'users': return svg(<><Circle cx="9" cy="8" r="3.5" {...p} /><Path d="M3 21v-1a6 6 0 0 1 12 0v1M17 11a3 3 0 1 0 0-6M22 21v-1a6 6 0 0 0-5-5.9" {...p} /></>);
    case 'flag': return svg(<Path d="M4 21V4M4 4h13l-2 4 2 4H4" {...p} />);
    case 'gear': return svg(<><Circle cx="12" cy="12" r="3" {...p} /><Path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" {...p} /></>);
    case 'logout': return svg(<Path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" {...p} />);
    case 'trash': return svg(<Path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" {...p} />);
    case 'download': return svg(<Path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3" {...p} />);
    case 'bell': return svg(<Path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.73 21a2 2 0 0 1-3.46 0" {...p} />);
    case 'send': return svg(<Path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z" {...p} />);
    default: return null;
  }
}

/* ── Logo — porte FIEL de AqLogo (aq-foundation.jsx) ───────────────────────
 * Símbolo: cúpula Câmara + cúpula invertida Senado + 2 torres + "Onda Sky".
 * Wordmark: AQUARIUS em Inter ExtraBold, letterSpacing 0.04em, navy.        */
export function Logo({ height = 22, dark = false, mark = true, wordmark = true }: {
  height?: number; dark?: boolean; mark?: boolean; wordmark?: boolean;
}) {
  const cor = useTema();
  const tinta = dark ? cor.white : cor.texto;
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, height }}>
      {mark && (
        <Svg width={height * 1.15} height={height} viewBox="0 0 28 24">
          <Path d="M3 14 Q3 9 8 9 Q8 14 8 14 Z" fill={tinta} />
          <Path d="M16 9 Q21 9 21 14 L16 14 Z" fill={tinta} />
          <Rect x="11" y="2.5" width="2" height="11.5" rx="0.5" fill={tinta} />
          <Rect x="14.5" y="2.5" width="2" height="11.5" rx="0.5" fill={tinta} />
          <Path d="M2 19 Q7 16 12 19 T22 19 T26 19" stroke={cor.sky} strokeWidth="2" fill="none" strokeLinecap="round" />
        </Svg>
      )}
      {wordmark && (
        <Text style={{ fontFamily: fonte.xb, color: tinta, fontSize: height * 0.78, letterSpacing: height * 0.78 * 0.04, lineHeight: height }}>
          AQUARIUS
        </Text>
      )}
    </View>
  );
}

/* ── Imagem oficial (foto de parlamentar, logo de partido) ──────────────
 * As fontes oficiais ainda servem parte das URLs em http:// (fotos do Senado);
 * em página https o navegador bloqueia. Os mesmos arquivos respondem em https. */
export function urlOficial(url: string | null | undefined): string | null {
  const u = (url ?? '').trim();
  if (!u) return null;
  return u.replace(/^http:\/\/(www\.)?(senado|camara)\.leg\.br\//i, 'https://www.$2.leg.br/');
}

/* ── Avatar — foto oficial; sem foto (ou se ela falhar), gradiente + iniciais ── */
export function Avatar({ nome, size = 40, ring = false, foto }: {
  nome: string; size?: number; ring?: boolean; foto?: string | null;
}) {
  const cor = useTema();
  const [a, b] = gradienteAvatar(nome);
  const uri = urlOficial(foto);
  const [falhou, setFalhou] = useState<string | null>(null);
  const mostrarFoto = !!uri && falhou !== uri;
  return (
    <LinearGradient
      colors={[a, b]}
      start={{ x: 0, y: 0 }}
      end={{ x: 1, y: 1 }}
      style={{
        width: size, height: size, borderRadius: size / 2, overflow: 'hidden',
        alignItems: 'center', justifyContent: 'center',
        ...(ring ? { borderWidth: 3.5, borderColor: cor.sky } : null),
      }}
    >
      <Text style={{ color: cor.white, fontFamily: fonte.b, fontSize: size * 0.36, letterSpacing: 0.4 }}>
        {iniciais(nome)}
      </Text>
      {mostrarFoto ? (
        <Image
          source={{ uri: uri! }}
          accessibilityLabel={`Foto oficial de ${nome}`}
          onError={() => setFalhou(uri)}
          resizeMode="cover"
          style={[StyleSheet.absoluteFillObject, { width: '100%', height: '100%' }]}
        />
      ) : null}
    </LinearGradient>
  );
}

/* ── Monograma de partido/órgão (círculo colorido com sigla; logo oficial se houver) ── */
export function Monogram({ sigla, size = 72, color, logo }: {
  sigla: string; size?: number; color?: string; logo?: string | null;
}) {
  const cor = useTema();
  const base = color ?? cor.navy;
  const txt = sigla.length > 4 ? sigla.slice(0, 1) : sigla.slice(0, 4);
  const uri = urlOficial(logo);
  const [falhou, setFalhou] = useState<string | null>(null);
  if (uri && falhou !== uri) {
    return (
      <View style={{
        width: size, height: size, borderRadius: size / 2, overflow: 'hidden',
        backgroundColor: '#FFFFFF', alignItems: 'center', justifyContent: 'center',
        borderWidth: 1, borderColor: cor.border,
      }}>
        <Image
          source={{ uri }}
          accessibilityLabel={`Logo oficial do ${sigla}`}
          onError={() => setFalhou(uri)}
          resizeMode="contain"
          style={{ width: size * 0.74, height: size * 0.74 }}
        />
      </View>
    );
  }
  return (
    <LinearGradient
      colors={[base, shade(base, -0.18)]}
      start={{ x: 0, y: 0 }}
      end={{ x: 1, y: 1 }}
      style={{ width: size, height: size, borderRadius: size / 2, alignItems: 'center', justifyContent: 'center' }}
    >
      <Text style={{ color: cor.white, fontFamily: fonte.xb, fontSize: size * 0.34, letterSpacing: -0.3 }}>{txt}</Text>
    </LinearGradient>
  );
}

/* ── Avatar de GRUPO (comissão, frente, bancada, bloco) ───────────────────
 * Grupos não têm foto nem logo oficial em nenhuma das Casas — então nada de
 * imagem inventada. Forma QUADRADA arredondada (pessoas são círculos), cor e
 * ícone por tipo, e a sigla oficial quando existe (encolhe para caber: nunca
 * é cortada para uma letra só). */
export type TipoGrupo = 'comissao' | 'frente' | 'bancada' | 'bloco';

const GRUPO_ICONE: Record<TipoGrupo, IconName> = {
  comissao: 'building', frente: 'users', bancada: 'flag', bloco: 'users',
};

export function tamanhoSigla(sigla: string, size: number): number {
  return size * Math.min(0.36, 1.25 / Math.max(sigla.length, 2));
}

export function GrupoAvatar({ tipo, sigla, size = 44 }: {
  tipo: TipoGrupo; sigla?: string | null; size?: number;
}) {
  const cor = useTema();
  const base = { comissao: cor.navy, frente: cor.sky, bancada: cor.gold, bloco: cor.blue }[tipo];
  const txt = (sigla ?? '').trim();
  return (
    <LinearGradient
      colors={[base, shade(base, -0.2)]}
      start={{ x: 0, y: 0 }}
      end={{ x: 1, y: 1 }}
      style={{ width: size, height: size, borderRadius: size * 0.28, alignItems: 'center', justifyContent: 'center' }}
    >
      {txt ? (
        <Text numberOfLines={1} style={{
          color: cor.white, fontFamily: fonte.xb, fontSize: tamanhoSigla(txt, size), letterSpacing: -0.3,
        }}>{txt}</Text>
      ) : (
        <Icon name={GRUPO_ICONE[tipo]} size={size * 0.46} color={cor.white} />
      )}
    </LinearGradient>
  );
}

/* ── Banner cover com onda Sky (cor base opcional p/ partido) ──────────── */
export function Cover({ height = 88, base }: { height?: number; base?: string }) {
  const cor = useTema();
  const colors = base ? [base, shade(base, 0.18), cor.sky] : [cor.navy, cor.blue, cor.sky];
  return (
    <View style={{ height, position: 'relative' }}>
      <LinearGradient
        colors={colors as [string, string, string]}
        locations={[0, 0.7, 1]}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
        style={StyleSheet.absoluteFill}
      />
      <Svg width="100%" height={height} viewBox="0 0 400 88" preserveAspectRatio="none" style={StyleSheet.absoluteFill}>
        <Path d="M-10 64 Q60 40 130 64 T270 64 T410 64" stroke="rgba(255,255,255,0.4)" strokeWidth={2.5} fill="none" strokeLinecap="round" />
        <Path d="M-10 78 Q60 54 130 78 T270 78 T410 78" stroke="rgba(255,255,255,0.22)" strokeWidth={2.5} fill="none" strokeLinecap="round" />
      </Svg>
    </View>
  );
}

/* ── Party chip ────────────────────────────────────────────────────────── */
export function PartyChip({ sigla, uf }: { sigla: string | null; uf?: string | null }) {
  const { cor, st: s } = useTemaEstilos(criarS);
  if (!sigla) return null;
  const dot = PARTIDO_COR[sigla] ?? cor.muted;
  return (
    <View style={s.partyChip}>
      <View style={{ width: 6, height: 6, borderRadius: 3, backgroundColor: dot }} />
      <Text style={s.partyChipTxt}>{sigla}</Text>
      {uf ? <Text style={s.partyChipUf}>·{uf}</Text> : null}
    </View>
  );
}

/* ── Tag ───────────────────────────────────────────────────────────────── */
type Tone = 'muted' | 'navy' | 'sky' | 'pos' | 'neg' | 'warn' | 'gold';
function tons(cor: Tema): Record<Tone, { bg: string; fg: string }> {
  return {
    muted: { bg: cor.light, fg: cor.muted },
    navy: { bg: cor.navy, fg: cor.white },
    sky: { bg: cor.sky, fg: cor.white },
    pos: { bg: 'rgba(30,142,92,0.15)', fg: cor.pos },
    neg: { bg: 'rgba(198,58,58,0.15)', fg: cor.neg },
    warn: { bg: 'rgba(217,123,46,0.16)', fg: cor.warn },
    gold: { bg: 'rgba(200,164,0,0.18)', fg: cor.gold },
  };
}
export function Tag({ children, tone = 'muted' }: { children: React.ReactNode; tone?: Tone }) {
  const { cor, st: s } = useTemaEstilos(criarS);
  const t = tons(cor)[tone];
  return (
    <View style={[s.tag, { backgroundColor: t.bg }]}>
      <Text style={[s.tagTxt, { color: t.fg }]}>{children}</Text>
    </View>
  );
}

/* ── Selo de situação (licenciado / suplente em exercício) ─────────────── */
export function SituacaoBadge({ situacao }: { situacao: string | null | undefined }) {
  if (situacao === 'licenciado') return <Tag tone="warn">Licenciado</Tag>;
  if (situacao === 'suplente_em_exercicio') return <Tag tone="sky">Suplente em exercício</Tag>;
  return null; // em exercício (normal) → sem selo
}

/* ── Stat (célula da faixa de KPIs) ────────────────────────────────────── */
export function Stat({ value, label, sub, tone }: { value: React.ReactNode; label: string; sub?: string; tone?: 'pos' | 'neg' }) {
  const { cor, st: s } = useTemaEstilos(criarS);
  return (
    <View style={{ flex: 1, minWidth: 0 }}>
      <Text style={s.statValue}>{value}</Text>
      <Text style={s.statLabel}>{label}</Text>
      {sub ? <Text style={[s.statSub, { color: tone === 'pos' ? cor.pos : tone === 'neg' ? cor.neg : cor.muted }]}>{sub}</Text> : null}
    </View>
  );
}

/* ── Card / SectionHeader / Divider / AlignmentBar ─────────────────────── */
export function Card({ children, padding = 14, style }: { children: React.ReactNode; padding?: number; style?: ViewStyle }) {
  const { st: s } = useTemaEstilos(criarS);
  return <View style={[s.card, { padding }, style]}>{children}</View>;
}
export function SectionHeader({ title, sub, action }: { title: string; sub?: string; action?: React.ReactNode }) {
  const { st: s } = useTemaEstilos(criarS);
  return (
    <View style={s.secHead}>
      <View>
        <Text style={s.secHeadTitle}>{title}</Text>
        {sub ? <Text style={s.secHeadSub}>{sub}</Text> : null}
      </View>
      {action}
    </View>
  );
}
export function Divider({ inset = 0 }: { inset?: number }) {
  const cor = useTema();
  return <View style={{ height: 1, backgroundColor: cor.border, marginLeft: inset }} />;
}
export function AlignmentBar({ pct, color, height = 8 }: { pct: number; color?: string; height?: number }) {
  const cor = useTema();
  return (
    <View style={{ backgroundColor: cor.light, borderRadius: 9999, height, overflow: 'hidden' }}>
      <View style={{ width: `${pct}%`, height: '100%', backgroundColor: color ?? cor.sky, borderRadius: 9999 }} />
    </View>
  );
}

/* ── Tratamentos de IA (pill / card / banner) ──────────────────────────── */
export function AIPill({ label, onPress }: { label: string; onPress?: () => void }) {
  const { cor, st: s } = useTemaEstilos(criarS);
  return (
    <Pressable onPress={onPress} style={s.aiPill}>
      <Icon name="spark" size={14} color={cor.sky} />
      <Text style={s.aiPillTxt}>{label}</Text>
    </Pressable>
  );
}
export function AICard({ title, body, onAsk }: { title: string; body: string; onAsk?: () => void }) {
  const { cor, st: s } = useTemaEstilos(criarS);
  return (
    <LinearGradient colors={[cor.light, cor.cartao]} start={{ x: 0, y: 0 }} end={{ x: 0, y: 1 }} style={s.aiCard}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 7, marginBottom: 8 }}>
        <View style={s.aiCardBadge}><Icon name="spark" size={13} color={cor.white} /></View>
        <Text style={s.aiCardTitle}>{title}</Text>
      </View>
      <Text style={s.aiCardBody}>{body}</Text>
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 10 }}>
        <Pressable onPress={onAsk} style={s.aiCardBtnPrim}>
          <Icon name="spark" size={13} color={cor.white} />
          <Text style={s.aiCardBtnPrimTxt}>Perguntar</Text>
        </Pressable>
        <Pressable style={s.aiCardBtnGhost}><Text style={s.aiCardBtnGhostTxt}>Regenerar</Text></Pressable>
      </View>
    </LinearGradient>
  );
}
export function AIBanner({ hint, cta = 'Resumir', onPress }: { hint: string; cta?: string; onPress?: () => void }) {
  const { cor, st: s } = useTemaEstilos(criarS);
  return (
    <Pressable onPress={onPress} style={s.aiBanner}>
      <View style={s.aiBannerIcon}><Icon name="spark" size={15} color={cor.white} /></View>
      <Text style={s.aiBannerHint}>{hint}</Text>
      <View style={s.aiBannerCta}><Text style={s.aiBannerCtaTxt}>{cta}</Text></View>
    </Pressable>
  );
}

/* ── Botão Seguir (persistido via useFollows) ──────────────────────────── */
export function FollowButton({ tipo, refId, rotulo, meta }: {
  tipo: TipoFollow; refId: string; rotulo?: string; meta?: Record<string, unknown>;
}) {
  const { cor, st: s } = useTemaEstilos(criarS);
  const { estaSeguindo, seguir, deixarDeSeguir } = useFollows();
  const f = estaSeguindo(tipo, refId);
  const onPress = () => {
    if (f) deixarDeSeguir(tipo, refId);
    else seguir({ tipo, ref_id: refId, rotulo, meta });
  };
  return (
    <Pressable onPress={onPress} style={[s.cta, { flex: 1, backgroundColor: f ? cor.light : cor.navy, borderWidth: f ? 1 : 0, borderColor: cor.borderStrong }]}>
      <Icon name={f ? 'check' : 'plus'} size={15} color={f ? cor.texto : cor.white} stroke={2.4} />
      <Text style={[s.ctaTxt, { color: f ? cor.texto : cor.white }]}>{f ? 'Seguindo' : 'Seguir'}</Text>
    </Pressable>
  );
}

/* ── Bottom nav (shell) — 5 abas do protótipo, com IA central ──────────── */
type NavId = 'feed' | 'explorar' | 'prometeus' | 'interesses' | 'calendario';
export function BottomNav({ active = 'explorar' }: { active?: NavId }) {
  const { cor, st: s } = useTemaEstilos(criarS);
  const router = useRouter();
  // Destino por aba; null = ainda não construída (inerte por ora).
  const cel = (id: NavId, icon: IconName, label: string, destino: Href | null) => {
    const sel = id === active;
    const cl = sel ? cor.texto : cor.mutedSoft;
    return (
      <Pressable key={id} style={s.navCell} disabled={!destino || sel}
        onPress={() => { if (destino) router.push(destino); }}>
        <Icon name={icon} size={20} color={cl} />
        <Text style={[s.navCellTxt, { color: cl }]}>{label}</Text>
      </Pressable>
    );
  };
  return (
    <View style={s.nav5}>
      {cel('feed', 'home', 'Feed', '/feed')}
      {cel('explorar', 'compass', 'Explorar', '/')}
      <Pressable style={s.navCenter} onPress={() => router.push('/prometeus')}>
        <Icon name="spark" size={22} color={cor.white} />
      </Pressable>
      {cel('interesses', 'heart', 'Interesses', '/interesses')}
      {cel('calendario', 'cal', 'Calendário', '/calendario')}
    </View>
  );
}

/* ── Charts (SVG) ──────────────────────────────────────────────────────── */
export function Donut({ data, w = 130, valueLabel, sub }: {
  data: { valor: number; cor: string }[]; w?: number; valueLabel: string; sub?: string;
}) {
  const cor = useTema();
  const total = data.reduce((s2, d) => s2 + d.valor, 0) || 1;
  const r = w / 2 - 14, cx = w / 2, cy = w / 2, strokeW = 22;
  const C = 2 * Math.PI * r;
  let acc = 0;
  return (
    <Svg width={w} height={w}>
      <Circle cx={cx} cy={cy} r={r} fill="none" stroke={cor.light} strokeWidth={strokeW} />
      {data.map((d, i) => {
        const dash = (d.valor / total) * C;
        const offset = (-acc / total) * C;
        acc += d.valor;
        return (
          <Circle key={i} cx={cx} cy={cy} r={r} fill="none" stroke={d.cor} strokeWidth={strokeW}
            strokeDasharray={`${dash} ${C - dash}`} strokeDashoffset={offset}
            transform={`rotate(-90 ${cx} ${cy})`} />
        );
      })}
      <SvgText x={cx} y={cy + 3} textAnchor="middle" fontFamily="Inter_800ExtraBold" fontSize="18" fill={cor.texto}>{valueLabel}</SvgText>
      {sub ? <SvgText x={cx} y={cy + 16} textAnchor="middle" fontFamily="Inter_600SemiBold" fontSize="9" fill={cor.muted}>{sub}</SvgText> : null}
    </Svg>
  );
}

export function LineChart({ data, labels, w = 320, h = 120, accent, min, max }: {
  data: number[]; labels?: string[]; w?: number; h?: number; accent?: string; min?: number; max?: number;
}) {
  const cor = useTema();
  const ac = accent ?? cor.sky;
  const _min = min ?? Math.min(...data), _max = max ?? Math.max(...data);
  const pad = { l: 8, r: 8, t: 14, b: 18 };
  const iW = w - pad.l - pad.r, iH = h - pad.t - pad.b;
  const pts = data.map((v, i) => [pad.l + (i / (data.length - 1)) * iW, pad.t + (1 - (v - _min) / (_max - _min || 1)) * iH] as const);
  const d = pts.map((pt, i) => (i === 0 ? 'M' : 'L') + pt[0].toFixed(1) + ' ' + pt[1].toFixed(1)).join(' ');
  const dArea = d + ` L${pad.l + iW},${pad.t + iH} L${pad.l},${pad.t + iH} Z`;
  return (
    <Svg width={w} height={h}>
      <Defs>
        <SvgGrad id="lineFill" x1="0" x2="0" y1="0" y2="1">
          <Stop offset="0%" stopColor={ac} stopOpacity={0.22} />
          <Stop offset="100%" stopColor={ac} stopOpacity={0} />
        </SvgGrad>
      </Defs>
      {[0, 0.5, 1].map((g, i) => (
        <Line key={i} x1={pad.l} x2={w - pad.r} y1={pad.t + iH * g} y2={pad.t + iH * g} stroke={cor.border} strokeDasharray={g === 0 ? undefined : '2 3'} />
      ))}
      <Path d={dArea} fill="url(#lineFill)" />
      <Path d={d} fill="none" stroke={ac} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
      {pts.map((pt, i) => (i % 2 === 0 ? <Circle key={i} cx={pt[0]} cy={pt[1]} r={2.5} fill={ac} /> : null))}
      {labels?.map((l, i) => <SvgText key={'l' + i} x={pts[i][0]} y={h - 4} textAnchor="middle" fontSize="9" fill={cor.muted} fontFamily="Inter_600SemiBold">{l}</SvgText>)}
    </Svg>
  );
}

export function BarChart({ data, labels, w = 320, h = 120, accent, max }: {
  data: number[]; labels?: string[]; w?: number; h?: number; accent?: string; max?: number;
}) {
  const cor = useTema();
  const ac = accent ?? cor.navy;
  const m = max ?? Math.max(...data);
  const pad = { l: 8, r: 8, t: 8, b: 18 };
  const iW = w - pad.l - pad.r, iH = h - pad.t - pad.b;
  const step = iW / data.length, bw = step * 0.62;
  return (
    <Svg width={w} height={h}>
      {[0, 0.5, 1].map((g, i) => (
        <Line key={i} x1={pad.l} x2={w - pad.r} y1={pad.t + iH * (1 - g)} y2={pad.t + iH * (1 - g)} stroke={cor.border} strokeDasharray={g === 0 ? undefined : '2 3'} />
      ))}
      {data.map((v, i) => {
        const x = pad.l + step * i + (step - bw) / 2;
        const bh = (v / m) * iH;
        return (
          <G key={i}>
            <Rect x={x} y={pad.t + iH - bh} width={bw} height={bh} rx={3} fill={ac} />
            {labels?.[i] ? <SvgText x={x + bw / 2} y={h - 4} textAnchor="middle" fontSize="9.5" fill={cor.muted} fontFamily="Inter_600SemiBold">{labels[i]}</SvgText> : null}
          </G>
        );
      })}
    </Svg>
  );
}

const criarS = (cor: Tema) => StyleSheet.create({
  partyChip: { flexDirection: 'row', alignItems: 'center', gap: 5, paddingHorizontal: 7, paddingVertical: 3, borderRadius: 9999, backgroundColor: cor.cartao, borderWidth: 1, borderColor: cor.border },
  partyChipTxt: { fontSize: 10.5, fontFamily: fonte.sb, color: cor.texto, letterSpacing: 0.2 },
  partyChipUf: { fontSize: 10.5, fontFamily: fonte.m, color: cor.muted },
  tag: { paddingHorizontal: 8, paddingVertical: 3, borderRadius: 9999, alignSelf: 'flex-start' },
  tagTxt: { fontSize: 10.5, fontFamily: fonte.sb, letterSpacing: 0.5, textTransform: 'uppercase' },
  statValue: { fontFamily: fonte.xb, fontSize: 20, color: cor.texto, letterSpacing: -0.2 },
  statLabel: { marginTop: 4, fontFamily: fonte.b, fontSize: 9.5, color: cor.muted, letterSpacing: 1, textTransform: 'uppercase' },
  statSub: { marginTop: 3, fontSize: 10.5, fontFamily: fonte.sb },
  card: { backgroundColor: cor.cartao, borderRadius: raio.card, borderWidth: 1, borderColor: cor.border },
  secHead: { flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'space-between', marginBottom: 10, paddingLeft: 2 },
  secHeadTitle: { fontFamily: fonte.b, fontSize: 11, color: cor.muted, letterSpacing: 1.4, textTransform: 'uppercase' },
  secHeadSub: { marginTop: 3, fontSize: 12, color: cor.muted },
  aiPill: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 7, paddingVertical: 10, paddingHorizontal: 14, borderRadius: 9999, borderWidth: 1, borderColor: cor.borderStrong, backgroundColor: cor.light },
  aiPillTxt: { fontFamily: fonte.sb, fontSize: 12.5, color: cor.texto },
  aiCard: { borderRadius: raio.card, padding: 14, borderWidth: 1, borderColor: cor.border },
  aiCardBadge: { width: 22, height: 22, borderRadius: 11, backgroundColor: cor.navy, alignItems: 'center', justifyContent: 'center' },
  aiCardTitle: { fontFamily: fonte.b, fontSize: 11, color: cor.texto, letterSpacing: 1.4, textTransform: 'uppercase' },
  aiCardBody: { fontSize: 13.5, lineHeight: 21, color: cor.ink },
  aiCardBtnPrim: { flex: 1, flexDirection: 'row', gap: 6, paddingVertical: 8, borderRadius: 9999, backgroundColor: cor.navy, alignItems: 'center', justifyContent: 'center' },
  aiCardBtnPrimTxt: { color: cor.white, fontFamily: fonte.sb, fontSize: 12 },
  aiCardBtnGhost: { paddingVertical: 8, paddingHorizontal: 12, borderRadius: 9999, borderWidth: 1, borderColor: cor.borderStrong },
  aiCardBtnGhostTxt: { color: cor.texto, fontFamily: fonte.sb, fontSize: 12 },
  aiBanner: { flexDirection: 'row', alignItems: 'center', gap: 12, padding: 12, borderRadius: raio.card, backgroundColor: cor.navy },
  aiBannerIcon: { width: 28, height: 28, borderRadius: 14, backgroundColor: 'rgba(255,255,255,0.14)', alignItems: 'center', justifyContent: 'center' },
  aiBannerHint: { flex: 1, color: cor.white, fontSize: 13, fontFamily: fonte.m, lineHeight: 17 },
  aiBannerCta: { paddingHorizontal: 11, paddingVertical: 5, borderRadius: 9999, backgroundColor: cor.sky },
  aiBannerCtaTxt: { color: cor.white, fontFamily: fonte.sb, fontSize: 11.5, letterSpacing: 0.4 },
  cta: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 7, paddingVertical: 12, borderRadius: 9999 },
  ctaTxt: { fontFamily: fonte.b, fontSize: 12.5 },
  nav5: { position: 'absolute', left: 0, right: 0, bottom: 0, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-around', backgroundColor: cor.cartao, borderTopWidth: 1, borderTopColor: cor.border, paddingTop: 8, paddingBottom: 20, paddingHorizontal: 4 },
  navCell: { flex: 1, alignItems: 'center', gap: 3 },
  navCellTxt: { fontSize: 10.5, fontFamily: fonte.sb },
  navCenter: { width: 52, height: 52, borderRadius: 26, backgroundColor: cor.navy, alignItems: 'center', justifyContent: 'center', marginTop: -18 },
});
