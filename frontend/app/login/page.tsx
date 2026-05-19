'use client';
import { useState, FormEvent, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { auth } from '../../lib/api';
import { useAuthStore } from '../../lib/store';
import { useTheme } from '../../lib/theme';

export default function LoginPage() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const setAuth = useAuthStore((s) => s.setAuth);
  const router = useRouter();
  const { init } = useTheme();

  useEffect(() => { init(); }, []);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const data = await auth.login(username, password);
      setAuth(data.access_token, data.user);
      router.push('/dashboard');
    } catch (err: any) {
      setError(err.message || 'Credenciais invalidas');
    } finally {
      setLoading(false);
    }
  }

  const inputCls = "w-full bg-[hsl(var(--input))] border border-border px-3 py-2 text-[12px] text-foreground placeholder:text-[hsl(var(--muted2))] focus:outline-none focus:border-[hsl(var(--primary))] transition-colors";

  return (
    <div className="min-h-screen flex items-center justify-center bg-background p-4">
      <div className="w-full max-w-sm">
        {/* Brand */}
        <div className="text-center mb-8">
          <div className="flex items-center justify-center mb-3">
            <img
              src="/logo-placeholder.svg"
              alt="-"
              style={{ height: 40, width: 'auto', objectFit: 'contain' }}
            />
          </div>
          <h1 className="text-[16px] font-bold tracking-wide text-foreground">DASHBOARD GERENCIAL</h1>
          <p className="text-[10px] text-[hsl(var(--muted-foreground))] mt-1 tracking-[0.08em]">Plataforma de gestao · Suporte tecnico</p>
        </div>

        <div className="dashboard-card">
          {error && (
            <div className="flex items-center gap-2 p-3 text-[hsl(var(--danger))] text-[12px] mb-4 border border-[hsl(var(--danger)/0.3)]" style={{ borderRadius: '2px', background: 'color-mix(in oklab, hsl(var(--danger)) 10%, transparent)' }}>
              <span>▲</span>
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-[11px] font-medium text-foreground mb-1.5">
                Usuario
              </label>
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="admin"
                required
                className={inputCls}
                style={{ borderRadius: '2px' }}
              />
            </div>

            <div>
              <label className="block text-[11px] font-medium text-foreground mb-1.5">
                Senha
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                className={inputCls}
                style={{ borderRadius: '2px' }}
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-[hsl(var(--primary))] hover:opacity-90 disabled:opacity-50 text-white font-medium py-2 transition-opacity text-[12px] flex items-center justify-center gap-2"
              style={{ borderRadius: '2px' }}
            >
              {loading ? 'Entrando...' : 'Entrar'}
            </button>
          </form>
        </div>

        <p className="text-center text-[hsl(var(--muted2))] text-[10px] mt-6 tracking-[0.08em]">
          Acesso restrito a gestores autorizados
        </p>
      </div>
    </div>
  );
}
