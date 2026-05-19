'use client';
import { useEffect, useRef, useCallback, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useAuthStore, useUIStore } from '../../lib/store';
import { useTheme } from '../../lib/theme';
import { FiltersBar } from '../../components/dashboard/Filters';
import { KPICards } from '../../components/dashboard/KPICards';
import { Sidebar } from '../../components/dashboard/Sidebar';
import { SerieDiariaChart, SerieMensalChart, StatusDonutChart, PrioridadeChart, SLAGauge, TMAChart } from '../../components/dashboard/Charts';
import { HeatmapChart } from '../../components/dashboard/Heatmap';
import { ChamadosPorDiaAnual } from '../../components/dashboard/ChamadosPorDiaAnual';
import { RankingAtendentes, RankingClientes } from '../../components/dashboard/Ranking';
import { SLARiscoPanel } from '../../components/dashboard/SLARisco';
import { IndicadoresMensaisTable } from '../../components/dashboard/IndicadoresMensais';
import { ComparativoAnual } from '../../components/dashboard/ComparativoAnual';
import { TabelaChamados } from '../../components/dashboard/TabelaChamados';
import { PainelUsuarios } from '../../components/admin/PainelUsuarios';
import { useKPIs, useMetricasPrioridade, useEtlStatus } from '../../hooks/useDashboard';
import { useFiltersStore } from '../../lib/store';
import { format } from 'date-fns';
import { ptBR } from 'date-fns/locale';

function SectionCard({ title, children, className = '' }: { title: string; children: React.ReactNode; className?: string }) {
  return (
    <div className={`dashboard-card ${className}`}>
      <h2 className="label-xs mb-4">{title}</h2>
      {children}
    </div>
  );
}

function BottomTicker() {
  const { data: etlStatus } = useEtlStatus();
  const { data: kpis } = useKPIs();

  const items = [
    { label: 'Chamados DB', value: etlStatus?.totalChamadosDB?.toLocaleString('pt-BR') ?? '—' },
    { label: 'Abertos', value: kpis?.abertos?.toLocaleString('pt-BR') ?? '—' },
    { label: 'SLA', value: kpis?.taxa_dentro_sla != null ? `${kpis.taxa_dentro_sla}%` : '—', up: (kpis?.taxa_dentro_sla ?? 0) >= 95 },
    { label: 'TMA', value: kpis?.tma_horas != null ? `${kpis.tma_horas}h` : '—' },
    { label: 'Violados', value: kpis?.violados?.toLocaleString('pt-BR') ?? '—' },
    { label: 'Encerrados', value: kpis?.encerrados?.toLocaleString('pt-BR') ?? '—' },
    { label: 'Backlog', value: kpis?.backlog?.toLocaleString('pt-BR') ?? '—' },
    { label: 'Reabertura', value: kpis?.taxa_reabertura != null ? `${kpis.taxa_reabertura}%` : '—' },
  ];

  // Duplicate for seamless loop
  const doubled = [...items, ...items];

  return (
    <div className="ticker-bar">
      <div className="ticker-track">
        {doubled.map((item, i) => (
          <span key={i} className="ticker-item">
            <span className="text-[hsl(var(--muted2))]">{item.label}</span>
            <span className={item.up !== undefined ? (item.up ? 'text-[hsl(var(--success))]' : 'text-[hsl(var(--danger))]') : 'text-foreground'}>
              {item.value}
            </span>
            {i < doubled.length - 1 && <span className="ticker-sep ml-2">·</span>}
          </span>
        ))}
      </div>
    </div>
  );
}

function LiveClock() {
  const [now, setNow] = useState(new Date());
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  return (
    <span className="font-mono text-[11px] text-foreground tabular-nums">
      {now.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
      <span className="text-[hsl(var(--muted-foreground))] ml-1">BRT</span>
    </span>
  );
}

// ─── Overview Tab ──────────────────────────────────────────────────────────
function OverviewTab() {
  const { data: metricasPrioridade } = useMetricasPrioridade();
  const { data: kpis } = useKPIs();

  return (
    <div className="space-y-4">
      <KPICards />

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="xl:col-span-2">
          <SectionCard title="Chamados por dia">
            <ChamadosPorDiaAnual />
          </SectionCard>
        </div>

        <div className="flex flex-col gap-4">
          <SectionCard title="SLA — Taxa de cumprimento">
            <div className="flex justify-center">
              <SLAGauge
                taxa={kpis?.taxa_dentro_sla ?? null}
                meta={95}
                label="SLA dentro do prazo"
              />
            </div>
          </SectionCard>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">
        <SectionCard title="Distribuicao por status">
          <StatusDonutChart />
        </SectionCard>

        <SectionCard title="Distribuicao por prioridade">
          <PrioridadeChart />
        </SectionCard>

        <SectionCard title="TMA por prioridade">
          <TMAChart data={metricasPrioridade ?? []} />
        </SectionCard>
      </div>

      <SectionCard title="Heatmap de abertura">
        <HeatmapChart />
      </SectionCard>
    </div>
  );
}

// ─── SLA Tab ───────────────────────────────────────────────────────────────
function SLATab() {
  const { data: kpis } = useKPIs();

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Dentro do Prazo', value: kpis?.dentro_prazo },
          { label: 'Proximo do Vencimento', value: kpis?.pendentes },
          { label: 'Violados', value: kpis?.violados },
          { label: 'Taxa de Cumprimento', value: kpis?.taxa_dentro_sla != null ? `${kpis.taxa_dentro_sla}%` : null },
        ].map((item) => (
          <div key={item.label} className="dashboard-card text-center">
            <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground mb-2">{item.label}</p>
            <p className="text-3xl font-semibold tabular-nums text-foreground">{item.value ?? '\u2014'}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <SectionCard title="Chamados em risco de SLA">
          <SLARiscoPanel />
        </SectionCard>

        <SectionCard title="TMA por prioridade x Meta SLA">
          <MetricasPrioridadeDetalhada />
        </SectionCard>
      </div>
    </div>
  );
}

function MetricasPrioridadeDetalhada() {
  const { data, isLoading } = useMetricasPrioridade();
  if (isLoading) return <div className="h-32 bg-muted/20 animate-pulse rounded" />;

  return (
    <div className="space-y-3">
      {(data ?? []).map((item: any) => (
        <div key={item.prioridade} className="flex items-center gap-3">
          <div className="w-16 text-sm text-muted-foreground flex-shrink-0">{item.prioridade}</div>
          <div className="flex-1">
            <div className="flex items-center justify-between text-xs text-muted-foreground mb-1">
              <span>{item.tma_horas ? `${item.tma_horas}h TMA` : '\u2014'}</span>
              <span>Meta: {item.sla_horas_ideal ? `${item.sla_horas_ideal}h` : '\u2014'}</span>
            </div>
            {item.tma_horas && item.sla_horas_ideal ? (
              <div className="h-1 bg-muted/30 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full ${
                    item.tma_horas <= item.sla_horas_ideal ? 'bg-emerald-500' : 'bg-red-500'
                  }`}
                  style={{ width: `${Math.min((item.tma_horas / item.sla_horas_ideal) * 100, 100)}%` }}
                />
              </div>
            ) : (
              <div className="h-1 bg-muted/30 rounded-full" />
            )}
          </div>
          <div className="w-12 text-right text-sm font-semibold tabular-nums">{item.total}</div>
        </div>
      ))}
    </div>
  );
}

// ─── Atendentes Tab ────────────────────────────────────────────────────────
function AtendentesTab() {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <SectionCard title="Ranking de tecnicos">
          <RankingAtendentes />
        </SectionCard>
        <SectionCard title="Distribuicao mensal">
          <SerieMensalChart />
        </SectionCard>
      </div>
    </div>
  );
}

// ─── Clientes Tab ──────────────────────────────────────────────────────────
function ClientesTab() {
  return (
    <div className="space-y-4">
      <SectionCard title="Ranking de clientes">
        <RankingClientes />
      </SectionCard>
    </div>
  );
}

// ─── Temporal Tab ──────────────────────────────────────────────────────────
function TemporalTab() {
  return (
    <div className="space-y-4">
      <SectionCard title="Evolucao diaria (por ano)">
        <ChamadosPorDiaAnual />
      </SectionCard>
      <SectionCard title="Evolucao mensal">
        <SerieMensalChart />
      </SectionCard>
      <SectionCard title="Heatmap de abertura">
        <HeatmapChart />
      </SectionCard>
    </div>
  );
}

// ─── Chamados Tab ──────────────────────────────────────────────────────────
function ChamadosTab() {
  return (
    <div className="dashboard-card">
      <TabelaChamados />
    </div>
  );
}

// ─── Export Excel Button ──────────────────────────────────────────────────
function ExportExcelButton() {
  const { filters } = useFiltersStore();
  const { token } = useAuthStore();
  const [loading, setLoading] = useState(false);

  const handleExport = async () => {
    setLoading(true);
    try {
      const dataInicio = filters.dataInicio || '2024-01-01';
      const dataFim = filters.dataFim || format(new Date(), 'yyyy-MM-dd');
      const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:4000/api';
      const res = await fetch(
        `${API_URL}/dashboard/relatorio-excel?data_inicio=${dataInicio}&data_fim=${dataFim}`,
        { headers: { Authorization: `Bearer ${token || localStorage.getItem('token') || ''}` } }
      );
      if (!res.ok) throw new Error('Erro ao gerar relatório');
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `relatorio_${dataInicio}_a_${dataFim}.xlsx`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Erro export Excel:', err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <button
      onClick={handleExport}
      disabled={loading}
      className="p-1.5 text-[hsl(var(--muted-foreground))] hover:text-foreground transition-colors disabled:opacity-50"
      title="Exportar para Excel"
      style={{ borderRadius: '2px' }}
    >
      <span className="text-sm">{loading ? '...' : '▤'}</span>
    </button>
  );
}

// ─── Page principal ────────────────────────────────────────────────────────
export default function DashboardPage() {
  const { token } = useAuthStore();
  const { sidebarOpen, activeTab, setActiveTab } = useUIStore();
  const router = useRouter();
  const { theme, toggle, init } = useTheme();

  // Scroll position persistence per tab
  const scrollPositions = useRef<Record<string, number>>({});
  const contentRef = useRef<HTMLDivElement>(null);
  const prevTabRef = useRef(activeTab);

  const handleTabChange = useCallback((newTab: string) => {
    // Save current scroll position before switching
    if (contentRef.current) {
      scrollPositions.current[prevTabRef.current] = contentRef.current.scrollTop;
    }
    setActiveTab(newTab);
  }, [setActiveTab]);

  // Restore scroll position when tab changes
  useEffect(() => {
    prevTabRef.current = activeTab;
    if (contentRef.current) {
      const saved = scrollPositions.current[activeTab] ?? 0;
      contentRef.current.scrollTop = saved;
    }
  }, [activeTab]);

  useEffect(() => { init(); }, []);

  useEffect(() => {
    if (!token && typeof window !== 'undefined') {
      if (!localStorage.getItem('token')) {
        router.replace('/login');
      }
    }
  }, [token, router]);

  const tabs: Record<string, React.ReactNode> = {
    overview:    <OverviewTab />,
    sla:         <SLATab />,
    atendentes:  <AtendentesTab />,
    clientes:    <ClientesTab />,
    temporal:    <TemporalTab />,
    indicadores: <IndicadoresMensaisTable />,
    comparativo: <ComparativoAnual />,
    chamados:    <ChamadosTab />,
    'admin-usuarios': <PainelUsuarios />,
  };

  const tabLabels: Record<string, string> = {
    overview: 'Visao Geral', sla: 'SLA & Prazos', atendentes: 'Tecnicos',
    clientes: 'Clientes', temporal: 'Evolucao Temporal',
    indicadores: 'Indicadores Mensais', comparativo: 'Comparativo Anual',
    chamados: 'Lista de Chamados', 'admin-usuarios': 'Usuarios',
  };

  return (
    <div className="min-h-screen bg-background flex">
      <Sidebar onTabChange={handleTabChange} />

      <main
        className={`flex-1 flex flex-col min-h-screen transition-all duration-200 ${sidebarOpen ? 'ml-[220px]' : 'ml-[52px]'}`}
      >
        {/* Topbar — Helios style */}
        <header className="h-12 bg-card border-b border-border flex items-center justify-between px-5 sticky top-0 z-10">
          <div className="flex items-center gap-4">
            <h1 className="text-[13px] font-semibold text-foreground">{tabLabels[activeTab] ?? 'Dashboard'}</h1>
            <span className="text-[10px] text-[hsl(var(--muted-foreground))]">
              {format(new Date(), "dd/MM/yyyy", { locale: ptBR })}
            </span>
          </div>

          <div className="flex items-center gap-3">
            {/* Live ticker */}
            <div className="hidden md:flex items-center gap-2 text-[10.5px] font-mono tabular-nums">
              <span className="w-1.5 h-1.5 rounded-full bg-[hsl(var(--success))] animate-pulse" />
              <span className="text-[hsl(var(--muted-foreground))]">Auto-sync 2min</span>
            </div>

            <span className="text-[hsl(var(--border))]">|</span>

            {/* Excel export */}
            <ExportExcelButton />

            {/* Theme toggle — Unicode */}
            <button
              onClick={toggle}
              className="p-1.5 text-[hsl(var(--muted-foreground))] hover:text-foreground transition-colors"
              title={theme === 'dark' ? 'Modo claro' : 'Modo escuro'}
              style={{ borderRadius: '2px' }}
            >
              <span className="text-sm">{theme === 'dark' ? '☀' : '☾'}</span>
            </button>

            <span className="text-[hsl(var(--border))]">|</span>

            {/* Clock */}
            <LiveClock />
          </div>
        </header>

        <div ref={contentRef} className="flex-1 p-4 pb-10 space-y-4 overflow-auto">
          <FiltersBar />
          {tabs[activeTab] ?? <OverviewTab />}
        </div>
      </main>

      {/* Bottom ticker */}
      <BottomTicker />
    </div>
  );
}
