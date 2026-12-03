'use client';
import { useEffect, useState } from 'react';
import { useAdmTheme } from '../lib/theme';
import { useAuth } from '../lib/auth';
import { Shell } from './Shell';
import { Icon } from './Icon';

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function Gate({ children }: { children: React.ReactNode }) {
  const { theme } = useAdmTheme();
  const { session, carregando, isAdmin } = useAuth();

  // Bypass de desenvolvimento: pula o gate quando NEXT_PUBLIC_ADMIN_DEV_BYPASS=1
  // (definido só no .env.local local; ausente em produção = gate ativo). Permite
  // desenvolver/ver o console sem montar auth. NUNCA ligar em produção.
  if (process.env.NEXT_PUBLIC_ADMIN_DEV_BYPASS === '1') return <Shell>{children}</Shell>;

  if (carregando) {
    return (
      <div style={{ minHeight: '100vh', background: theme.bg, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, color: theme.fgMuted, fontSize: 13 }}>
          <Icon name="sync" size={18} color={theme.fgMuted} /> Verificando acesso…
        </div>
      </div>
    );
  }

  if (!session) return <Login />;
  if (!isAdmin) return <SemAcesso />;
  return <Shell>{children}</Shell>;
}

function Mark() {
  return (
    <svg width={40} height={40} viewBox="0 0 32 32" fill="none">
      <rect width="32" height="32" rx="9" fill="url(#gm)" />
      <path d="M6 20 Q11 15 16 20 T26 20" stroke="#fff" strokeWidth="2" fill="none" strokeLinecap="round" />
      <path d="M6 15 Q11 10 16 15 T26 15" stroke="#5FA0E0" strokeWidth="2" fill="none" strokeLinecap="round" opacity="0.9" />
      <defs><linearGradient id="gm" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#0D2B5E" /><stop offset="1" stopColor="#2E7DD1" /></linearGradient></defs>
    </svg>
  );
}

function Casca({ children }: { children: React.ReactNode }) {
  const { theme } = useAdmTheme();
  return (
    <div style={{ minHeight: '100vh', background: theme.bg, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 24 }}>
      <div style={{ width: '100%', maxWidth: 380, background: theme.surface, border: `1px solid ${theme.border}`, borderRadius: 16, padding: 28 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
          <Mark />
          <div>
            <div style={{ fontWeight: 800, fontSize: 18, color: theme.fg, letterSpacing: '0.02em' }}>AQUARIUS</div>
            <div style={{ fontSize: 10, fontWeight: 700, letterSpacing: '0.12em', textTransform: 'uppercase', color: theme.fgSubtle }}>Admin</div>
          </div>
        </div>
        {children}
      </div>
    </div>
  );
}

// Código do e-mail: 6 a 8 dígitos (o tamanho é configuração do Supabase).
const CODIGO_RE = /^\d{6,8}$/;
const ESPERA_REENVIO_S = 60; // limite do Supabase entre envios para o mesmo e-mail

function traduzErro(msg?: string): string {
  const m = (msg ?? '').toLowerCase();
  if (m.includes('expired')) return 'Código expirado. Peça um novo abaixo.';
  if (m.includes('token') || m.includes('invalid') || m.includes('otp')) return 'Código incorreto. Confira o e-mail e tente de novo.';
  if (m.includes('rate') || m.includes('limit') || m.includes('seconds')) return 'Muitas tentativas. Aguarde um minuto e tente de novo.';
  return 'Não deu para completar agora. Tente novamente.';
}

function Login() {
  const { theme } = useAdmTheme();
  const { enviarLink, verificarCodigo } = useAuth();
  const [email, setEmail] = useState('');
  const [codigo, setCodigo] = useState('');
  const [enviando, setEnviando] = useState(false);
  const [verificando, setVerificando] = useState(false);
  const [enviado, setEnviado] = useState(false);
  const [espera, setEspera] = useState(0);
  const [erro, setErro] = useState<string | null>(null);
  const ok = EMAIL_RE.test(email.trim());
  const codigoOk = CODIGO_RE.test(codigo);

  useEffect(() => {
    if (espera <= 0) return;
    const t = setTimeout(() => setEspera((s) => s - 1), 1000);
    return () => clearTimeout(t);
  }, [espera]);

  const enviar = async () => {
    if (!ok || enviando || espera > 0) return;
    setErro(null); setEnviando(true);
    try { await enviarLink(email); setEnviado(true); setCodigo(''); setEspera(ESPERA_REENVIO_S); }
    catch (e: any) { setErro(traduzErro(e?.message)); }
    finally { setEnviando(false); }
  };

  const verificar = async (valor = codigo) => {
    if (!CODIGO_RE.test(valor) || verificando) return;
    setErro(null); setVerificando(true);
    // Sucesso: onAuthStateChange no AuthProvider troca a tela sozinho.
    try { await verificarCodigo(email, valor); }
    catch (e: any) { setErro(traduzErro(e?.message)); }
    finally { setVerificando(false); }
  };

  const inputStyle = { width: '100%', marginTop: 6, padding: '11px 12px', borderRadius: 9, border: `1.5px solid ${theme.border}`, background: theme.bg, color: theme.fg, fontSize: 14, outline: 'none' } as const;
  const botao = (ativo: boolean) => ({ width: '100%', marginTop: 14, padding: '12px', borderRadius: 9, border: 'none', cursor: ativo ? 'pointer' : 'default', background: theme.sky, color: '#fff', fontSize: 14, fontWeight: 700, opacity: ativo ? 1 : 0.5 }) as const;
  const linkBtn = { background: 'none', border: 'none', padding: 0, color: theme.sky, cursor: 'pointer', fontSize: 12.5, fontWeight: 600 } as const;

  return (
    <Casca>
      {enviado ? (
        <div>
          <h1 style={{ margin: '0 0 6px', fontSize: 18, fontWeight: 800, color: theme.fg }}>Digite o código</h1>
          <p style={{ margin: '0 0 16px', fontSize: 12.5, color: theme.fgMuted, lineHeight: 1.5 }}>
            Enviamos um código de acesso para <b style={{ color: theme.fg }}>{email.trim()}</b>. Se o e-mail trouxer um link, clicar nele também funciona.
          </p>
          <label style={{ fontSize: 10.5, fontWeight: 700, letterSpacing: '0.1em', textTransform: 'uppercase', color: theme.fgMuted }}>Código</label>
          <input
            value={codigo}
            onChange={(e) => {
              const d = e.target.value.replace(/\D/g, '').slice(0, 8);
              setCodigo(d); setErro(null);
              // Colou o código inteiro (6 dígitos é o padrão do app): entra direto.
              if (d.length === 6 && e.target.value.replace(/\D/g, '').length === 6 && (e.nativeEvent as InputEvent)?.inputType === 'insertFromPaste') void verificar(d);
            }}
            onKeyDown={(e) => e.key === 'Enter' && verificar()}
            inputMode="numeric" autoComplete="one-time-code" placeholder="000000" autoFocus
            style={{ ...inputStyle, fontSize: 22, letterSpacing: '0.3em', textAlign: 'center' }} />
          {erro ? <div style={{ marginTop: 8, fontSize: 12.5, color: theme.neg }}>{erro}</div> : null}
          <button onClick={() => verificar()} disabled={!codigoOk || verificando} style={botao(codigoOk && !verificando)}>
            {verificando ? 'Verificando…' : 'Entrar'}
          </button>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 14 }}>
            <button onClick={enviar} disabled={espera > 0 || enviando} style={{ ...linkBtn, opacity: espera > 0 ? 0.5 : 1, cursor: espera > 0 ? 'default' : 'pointer' }}>
              {espera > 0 ? `Reenviar em ${espera}s` : enviando ? 'Enviando…' : 'Reenviar código'}
            </button>
            <button onClick={() => { setEnviado(false); setCodigo(''); setErro(null); }} style={linkBtn}>Usar outro e-mail</button>
          </div>
        </div>
      ) : (
        <div>
          <h1 style={{ margin: '0 0 6px', fontSize: 18, fontWeight: 800, color: theme.fg }}>Entrar no console</h1>
          <p style={{ margin: '0 0 16px', fontSize: 12.5, color: theme.fgMuted, lineHeight: 1.5 }}>Acesso restrito à equipe. Enviamos um código de acesso para o seu e-mail.</p>
          <label style={{ fontSize: 10.5, fontWeight: 700, letterSpacing: '0.1em', textTransform: 'uppercase', color: theme.fgMuted }}>E-mail</label>
          <input value={email} onChange={(e) => { setEmail(e.target.value); setErro(null); }} onKeyDown={(e) => e.key === 'Enter' && enviar()}
            placeholder="voce@base.aq" autoFocus type="email" autoComplete="email" style={inputStyle} />
          {erro ? <div style={{ marginTop: 8, fontSize: 12.5, color: theme.neg }}>{erro}</div> : null}
          <button onClick={enviar} disabled={!ok || enviando || espera > 0} style={botao(ok && !enviando && espera === 0)}>
            {enviando ? 'Enviando…' : espera > 0 ? `Aguarde ${espera}s` : 'Enviar código de acesso'}
          </button>
        </div>
      )}
    </Casca>
  );
}

function SemAcesso() {
  const { theme } = useAdmTheme();
  const { session, sair } = useAuth();
  return (
    <Casca>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
        <Icon name="lock" size={18} color={theme.warn} />
        <span style={{ fontSize: 15, fontWeight: 700, color: theme.fg }}>Sem acesso ao console</span>
      </div>
      <p style={{ margin: '0 0 16px', fontSize: 13, color: theme.fgMuted, lineHeight: 1.5 }}>
        Você entrou como <b style={{ color: theme.fg }}>{session?.user?.email}</b>, mas essa conta não está na equipe do admin
        (<code>admin_roles</code>). Peça a um superadmin para incluir seu acesso.
      </p>
      <button onClick={sair} style={{ padding: '10px 14px', borderRadius: 9, border: `1px solid ${theme.borderStrong}`, background: 'transparent', color: theme.fg, cursor: 'pointer', fontSize: 13, fontWeight: 600 }}>Sair</button>
    </Casca>
  );
}
