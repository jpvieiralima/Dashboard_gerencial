'use client';
import { useUIStore, useAuthStore } from '../../lib/store';
import { useEtlStatus } from '../../hooks/useDashboard';
import { format } from 'date-fns';
import { ptBR } from 'date-fns/locale';
import { etl } from '../../lib/api';
import { useQueryClient } from '@tanstack/react-query';

const navItems = [
  { id: 'overview',     label: 'Painel geral',        icon: '▦' },
  { id: 'sla',          label: 'SLA & Prazos',        icon: '◷' },
  { id: 'atendentes',   label: 'Tecnicos',            icon: '◉' },
  { id: 'clientes',     label: 'Clientes',            icon: '◇' },
  { id: 'temporal',     label: 'Evolucao Temporal',    icon: '▤' },
  { id: 'indicadores',  label: 'Indicadores Mensais', icon: '◈' },
  { id: 'comparativo',  label: 'Comparativo Anual',   icon: '◫' },
  { id: 'chamados',     label: 'Lista de Chamados',   icon: '▣' },
];

const adminItems = [
  { id: 'admin-usuarios', label: 'Usuarios', icon: '⊞' },
];

export function Sidebar({ onTabChange }: { onTabChange?: (tab: string) => void } = {}) {
  const { sidebarOpen, toggleSidebar, activeTab, setActiveTab } = useUIStore();
  const { logout, user } = useAuthStore();
  const { data: etlStatus } = useEtlStatus();
  const queryClient = useQueryClient();

  const handleTabClick = (tab: string) => {
    if (onTabChange) {
      onTabChange(tab);
    } else {
      setActiveTab(tab);
    }
  };

  const handleSync = async () => {
    try {
      await etl.sync();
      setTimeout(() => queryClient.invalidateQueries(), 3000);
    } catch {}
  };

  const renderNavItem = (item: typeof navItems[0]) => {
    const isActive = activeTab === item.id;
    return (
      <button
        key={item.id}
        onClick={() => handleTabClick(item.id)}
        className={`
          w-full flex items-center gap-3 px-3 py-[7px] text-left transition-colors
          ${isActive
            ? 'bg-[hsl(var(--primary)/0.10)] text-foreground border-l-2 border-primary pl-[10px]'
            : 'text-[hsl(var(--muted-foreground))] hover:text-foreground hover:bg-[hsl(var(--secondary))]'
          }
        `}
        title={!sidebarOpen ? item.label : undefined}
        style={{ borderRadius: '2px' }}
      >
        <span className="w-5 text-center text-sm flex-shrink-0" style={{ fontFamily: 'var(--font-plex-sans), system-ui' }}>
          {item.icon}
        </span>
        {sidebarOpen && (
          <span className="text-[12.5px] font-medium truncate">{item.label}</span>
        )}
      </button>
    );
  };

  return (
    <>
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-20 lg:hidden"
          onClick={toggleSidebar}
        />
      )}

      <aside
        className={`
          fixed left-0 top-0 h-full z-30 bg-card border-r border-border
          flex flex-col transition-all duration-200
          ${sidebarOpen ? 'w-[220px]' : 'w-[52px]'}
        `}
      >
        {/* Brand — logo */}
        <div className="flex items-center gap-2.5 px-3 h-14 border-b border-border">
          <img
            src="/logo-placeholder.svg"
            alt="-"
            className="flex-shrink-0"
            style={{
              height: sidebarOpen ? 28 : 22,
              width: 'auto',
              objectFit: 'contain',
            }}
          />
          {sidebarOpen && (
            <div className="flex-1 min-w-0">
              <div className="text-[12.5px] font-bold tracking-[0.14em] text-foreground">DASHBOARD</div>
              <div className="text-[9.5px] text-[hsl(var(--muted-foreground))] tracking-[0.04em]">Operacao</div>
            </div>
          )}
        </div>

        {/* Nav */}
        <nav className="flex-1 py-2 px-1.5 space-y-[2px] overflow-y-auto">
          {navItems.map(renderNavItem)}

          {/* Admin section */}
          {user?.role === 'ADMIN' && (
            <>
              <div className="my-2 mx-1.5 border-t border-border" />
              {sidebarOpen && (
                <span className="px-3 text-[9px] uppercase tracking-[0.14em] text-[hsl(var(--muted2))] font-medium">
                  Admin
                </span>
              )}
              {adminItems.map(renderNavItem)}
            </>
          )}
        </nav>

        {/* Footer */}
        <div className="border-t border-border p-2.5 space-y-2">
          {sidebarOpen && etlStatus && (
            <div className="text-[10px] text-[hsl(var(--muted-foreground))] font-mono px-1.5 py-1">
              <span>{etlStatus.totalChamadosDB?.toLocaleString('pt-BR') ?? '0'} chamados</span>
              {etlStatus.ultimaExecucao && (
                <span className="ml-1">
                  · {format(new Date(etlStatus.ultimaExecucao), "dd/MM HH:mm", { locale: ptBR })}
                </span>
              )}
            </div>
          )}

          <button
            onClick={handleSync}
            className="w-full flex items-center gap-3 px-3 py-1.5 text-[11px] text-[hsl(var(--muted-foreground))] hover:text-foreground hover:bg-[hsl(var(--secondary))] transition-colors border border-border"
            title={!sidebarOpen ? 'Sincronizar' : undefined}
            style={{ borderRadius: '2px' }}
          >
            <span className="flex-shrink-0">↻</span>
            {sidebarOpen && <span>Sincronizar</span>}
          </button>

          {/* Status LED */}
          <div className="flex items-center gap-2 px-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-[hsl(var(--success))] animate-pulse" />
            {sidebarOpen && (
              <span className="text-[10px] text-[hsl(var(--muted-foreground))]">Sistemas operacionais</span>
            )}
          </div>

          <div className={`flex ${sidebarOpen ? 'items-center justify-between' : 'justify-center'} px-1.5`}>
            {sidebarOpen && (
              <div className="min-w-0">
                <p className="text-[12px] text-foreground font-medium truncate">{user?.nome ?? user?.username}</p>
                <p className="text-[10px] text-[hsl(var(--muted-foreground))] font-mono">{user?.role}</p>
              </div>
            )}
            <button
              onClick={logout}
              className="p-1.5 text-[hsl(var(--muted-foreground))] hover:text-[hsl(var(--destructive))] hover:bg-[hsl(var(--destructive)/0.1)] transition-colors flex-shrink-0"
              title="Sair"
              style={{ borderRadius: '2px' }}
            >
              <span className="text-sm">⏻</span>
            </button>
          </div>

          {/* Collapse toggle */}
          <button
            onClick={toggleSidebar}
            className="w-full flex justify-center py-1 text-[hsl(var(--muted-foreground))] hover:text-foreground transition-colors text-xs"
            title={sidebarOpen ? 'Recolher' : 'Expandir'}
          >
            {sidebarOpen ? '‹' : '›'}
          </button>

          {sidebarOpen && (
            <div className="text-[9px] text-[hsl(var(--muted2))] font-mono text-center">
              v1.0.0 · build 0508
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
