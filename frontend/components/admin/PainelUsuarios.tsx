'use client';
import React, { useState } from 'react';
import { useUsuarios, useUsuarioMutations } from '../../hooks/useDashboard';
import { useAuthStore } from '../../lib/store';

interface UsuarioForm {
  username: string;
  nome: string;
  password: string;
  role: string;
  must_change_pw: boolean;
}

const defaultForm: UsuarioForm = {
  username: '',
  nome: '',
  password: '',
  role: 'VIEWER',
  must_change_pw: true,
};

function RoleBadge({ role }: { role: string }) {
  const color = role === 'ADMIN' ? 'hsl(var(--primary))' : 'hsl(var(--muted-foreground))';
  return (
    <span
      className="helios-pill font-mono"
      style={{
        background: `color-mix(in oklab, ${color} 14%, transparent)`,
        borderColor: `color-mix(in oklab, ${color} 50%, transparent)`,
        color,
      }}
    >
      {role}
    </span>
  );
}

function StatusBadge({ ativo }: { ativo: boolean }) {
  const color = ativo ? 'hsl(var(--success))' : 'hsl(var(--muted-foreground))';
  return (
    <span className="inline-flex items-center gap-1.5 text-[11px]" style={{ color }}>
      <span className="w-1.5 h-1.5 rounded-full flex-shrink-0" style={{ background: color }} />
      {ativo ? 'Ativo' : 'Inativo'}
    </span>
  );
}

export function PainelUsuarios() {
  const { user: currentUser } = useAuthStore();
  const { data: usuarios, isLoading } = useUsuarios();
  const { criar, atualizar, excluir } = useUsuarioMutations();

  const [showModal, setShowModal] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState<UsuarioForm>(defaultForm);
  const [confirmDelete, setConfirmDelete] = useState<number | null>(null);
  const [error, setError] = useState('');

  // Guard: only ADMIN can see this
  if (currentUser?.role !== 'ADMIN') {
    return (
      <div className="dashboard-card text-center py-12">
        <p className="text-muted-foreground">Acesso restrito a administradores.</p>
      </div>
    );
  }

  const openCreate = () => {
    setForm(defaultForm);
    setEditingId(null);
    setError('');
    setShowModal(true);
  };

  const openEdit = (u: any) => {
    setForm({
      username: u.username,
      nome: u.nome,
      password: '',
      role: u.role,
      must_change_pw: u.must_change_pw,
    });
    setEditingId(u.id);
    setError('');
    setShowModal(true);
  };

  const handleSubmit = async () => {
    setError('');
    try {
      if (editingId) {
        const body: any = { nome: form.nome, role: form.role, must_change_pw: form.must_change_pw };
        if (form.password) body.password = form.password;
        await atualizar.mutateAsync({ id: editingId, ...body });
      } else {
        if (!form.username || !form.nome || !form.password) {
          setError('Preencha todos os campos obrigatorios.');
          return;
        }
        await criar.mutateAsync(form);
      }
      setShowModal(false);
    } catch (err: any) {
      setError(err?.message || 'Erro ao salvar usuario.');
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await excluir.mutateAsync(id);
      setConfirmDelete(null);
    } catch (err: any) {
      setError(err?.message || 'Erro ao excluir usuario.');
    }
  };

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <span className="text-muted-foreground text-sm">
          {usuarios?.length ?? 0} usuarios cadastrados
        </span>
        <button
          onClick={openCreate}
          className="px-3 py-1.5 text-sm bg-primary text-primary-foreground font-medium rounded-sm hover:opacity-90 transition-opacity"
        >
          + Novo usuario
        </button>
      </div>

      {/* Table */}
      <div className="overflow-x-auto border border-border" style={{ borderRadius: '2px' }}>
        <table className="w-full text-[12px]">
          <thead>
            <tr className="border-b border-border bg-[hsl(var(--secondary))]">
              <th className="text-left px-3 py-2 text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">Nome</th>
              <th className="text-left px-3 py-2 text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">Username</th>
              <th className="text-left px-3 py-2 text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">Perfil</th>
              <th className="text-left px-3 py-2 text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">Status</th>
              <th className="text-right px-3 py-2 text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">Acoes</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              [...Array(3)].map((_, i) => (
                <tr key={i} className="border-b border-border/50">
                  {[...Array(5)].map((_, j) => (
                    <td key={j} className="px-3 py-[9px]"><div className="h-4 bg-muted/20 animate-pulse rounded" /></td>
                  ))}
                </tr>
              ))
            ) : (
              (usuarios ?? []).map((u: any) => (
                <tr key={u.id} className="border-b border-border/50 hover:bg-[hsl(var(--secondary)/0.5)] transition-colors">
                  <td className="px-3 py-[9px] font-medium text-foreground">{u.nome}</td>
                  <td className="px-3 py-[9px] text-muted-foreground font-mono text-xs">{u.username}</td>
                  <td className="px-3 py-[9px]"><RoleBadge role={u.role} /></td>
                  <td className="px-3 py-[9px]"><StatusBadge ativo={u.ativo} /></td>
                  <td className="px-3 py-[9px] text-right">
                    <div className="flex items-center justify-end gap-2">
                      <button
                        onClick={() => openEdit(u)}
                        className="text-xs text-primary hover:underline"
                      >
                        Editar
                      </button>
                      {/* Toggle ativo */}
                      <button
                        onClick={() => atualizar.mutate({ id: u.id, ativo: !u.ativo })}
                        className="text-xs text-muted-foreground hover:text-foreground"
                      >
                        {u.ativo ? 'Desativar' : 'Ativar'}
                      </button>
                      {/* Delete with inline confirmation */}
                      {confirmDelete === u.id ? (
                        <span className="flex items-center gap-1">
                          <button
                            onClick={() => handleDelete(u.id)}
                            className="text-xs text-red-400 hover:text-red-300 font-medium"
                          >
                            Confirmar
                          </button>
                          <button
                            onClick={() => setConfirmDelete(null)}
                            className="text-xs text-muted-foreground hover:text-foreground"
                          >
                            Cancelar
                          </button>
                        </span>
                      ) : (
                        <button
                          onClick={() => setConfirmDelete(u.id)}
                          disabled={u.id === currentUser?.id}
                          className="text-xs text-red-400/60 hover:text-red-400 disabled:opacity-30 disabled:cursor-not-allowed"
                          title={u.id === currentUser?.id ? 'Nao pode excluir a si mesmo' : 'Excluir'}
                        >
                          Excluir
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Modal */}
      {showModal && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4" onClick={() => setShowModal(false)}>
          <div className="bg-card border border-border w-full max-w-md p-5 space-y-4" style={{ borderRadius: '2px', boxShadow: '0 20px 60px rgba(0,0,0,.5)' }} onClick={(e) => e.stopPropagation()}>
            <h3 className="text-base font-semibold text-foreground">
              {editingId ? 'Editar usuario' : 'Novo usuario'}
            </h3>

            {error && (
              <div className="text-xs text-red-400 bg-red-500/10 border border-red-500/20 px-3 py-2 rounded-sm">
                {error}
              </div>
            )}

            <div className="space-y-3">
              {!editingId && (
                <div>
                  <label className="block text-xs text-muted-foreground mb-1">Username *</label>
                  <input
                    type="text"
                    value={form.username}
                    onChange={(e) => setForm({ ...form, username: e.target.value })}
                    className="w-full px-3 py-1.5 text-[12px] bg-[hsl(var(--secondary))] border border-border text-foreground focus:outline-none focus:border-[hsl(var(--primary))]"
                  />
                </div>
              )}
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Nome completo *</label>
                <input
                  type="text"
                  value={form.nome}
                  onChange={(e) => setForm({ ...form, nome: e.target.value })}
                  className="w-full px-3 py-1.5 text-[12px] bg-[hsl(var(--secondary))] border border-border text-foreground focus:outline-none focus:border-[hsl(var(--primary))]"
                />
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">
                  Senha {editingId ? '(deixe vazio para nao alterar)' : '*'}
                </label>
                <input
                  type="password"
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                  className="w-full px-3 py-1.5 text-[12px] bg-[hsl(var(--secondary))] border border-border text-foreground focus:outline-none focus:border-[hsl(var(--primary))]"
                />
              </div>
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Perfil</label>
                <select
                  value={form.role}
                  onChange={(e) => setForm({ ...form, role: e.target.value })}
                  className="w-full px-3 py-1.5 text-[12px] bg-[hsl(var(--secondary))] border border-border text-foreground focus:outline-none focus:border-[hsl(var(--primary))]"
                >
                  <option value="VIEWER">VIEWER</option>
                  <option value="ADMIN">ADMIN</option>
                </select>
              </div>
              <div className="flex items-center gap-2">
                <input
                  type="checkbox"
                  id="must_change_pw"
                  checked={form.must_change_pw}
                  onChange={(e) => setForm({ ...form, must_change_pw: e.target.checked })}
                  className="rounded-sm"
                />
                <label htmlFor="must_change_pw" className="text-xs text-muted-foreground">
                  Forcar troca de senha no proximo login
                </label>
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                onClick={() => setShowModal(false)}
                className="px-3 py-1.5 text-sm border border-border text-muted-foreground rounded-sm hover:text-foreground transition-colors"
              >
                Cancelar
              </button>
              <button
                onClick={handleSubmit}
                disabled={criar.isPending || atualizar.isPending}
                className="px-3 py-1.5 text-sm bg-primary text-primary-foreground font-medium rounded-sm hover:opacity-90 transition-opacity disabled:opacity-50"
              >
                {criar.isPending || atualizar.isPending ? 'Salvando...' : 'Salvar'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
