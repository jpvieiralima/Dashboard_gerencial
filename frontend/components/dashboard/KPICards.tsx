'use client';
import React from 'react';
import { useKPIs } from '../../hooks/useDashboard';
import { useFiltersStore, useUIStore } from '../../lib/store';
import { DashboardFilters } from '../../lib/api';

/* ─── Helios-style KPI Card ──────────────────────────────── */

interface KPICardProps {
  label: string;
  value: string | number | null;
  unit?: string;
  icon: string;           // Unicode glyph
  subtitle?: string;
  loading?: boolean;
  onClick?: () => void;
  color?: string;         // CSS color for accent
}

const KPICard = React.memo(function KPICard({ label, value, unit, icon, subtitle, loading, onClick, color }: KPICardProps) {
  return (
    <div
      className={`kpi-card ${onClick ? 'cursor-pointer group' : ''}`}
      onClick={onClick}
      role={onClick ? 'button' : undefined}
      tabIndex={onClick ? 0 : undefined}
      onKeyDown={onClick ? (e) => { if (e.key === 'Enter' || e.key === ' ') onClick(); } : undefined}
    >
      {/* Header row */}
      <div className="flex items-center justify-between mb-2">
        <span className="label-xs">{label}</span>
        <span className="text-base" style={{ color: color ?? 'hsl(var(--muted-foreground))' }}>{icon}</span>
      </div>

      {/* Value */}
      <div className="flex items-end gap-1">
        {loading ? (
          <div className="h-7 w-20 bg-muted/30 animate-pulse" style={{ borderRadius: '2px' }} />
        ) : (
          <>
            <span className="text-[22px] font-semibold font-mono tabular-nums text-foreground leading-none">
              {value !== null && value !== undefined ? value : '—'}
            </span>
            {unit && <span className="text-[hsl(var(--muted-foreground))] text-[11px] mb-0.5 font-mono">{unit}</span>}
          </>
        )}
      </div>

      {/* Subtitle */}
      {subtitle && (
        <p className="text-[10px] text-[hsl(var(--muted-foreground))] mt-1.5 font-mono tabular-nums">{subtitle}</p>
      )}
    </div>
  );
});

export function KPICards() {
  const { data: kpis, isLoading } = useKPIs();
  const { setFilter } = useFiltersStore();
  const { setActiveTab } = useUIStore();

  const navigateToChamados = (extraFilters: Partial<DashboardFilters>) => {
    setFilter('slaStatus', undefined);
    setFilter('encerrado', undefined);
    for (const [key, value] of Object.entries(extraFilters)) {
      setFilter(key as keyof DashboardFilters, value);
    }
    setActiveTab('chamados');
  };

  const cards: KPICardProps[] = [
    {
      label: 'Total de Chamados',
      value: kpis?.total != null ? kpis.total.toLocaleString('pt-BR') : null,
      icon: '▦',
      subtitle: 'Periodo selecionado',
      loading: isLoading,
      onClick: () => navigateToChamados({}),
      color: 'hsl(var(--primary))',
    },
    {
      label: 'Chamados Abertos',
      value: kpis?.abertos != null ? kpis.abertos.toLocaleString('pt-BR') : null,
      icon: '◈',
      subtitle: `Backlog: ${kpis?.backlog ?? '—'}`,
      loading: isLoading,
      onClick: () => navigateToChamados({ encerrado: 'false' }),
      color: 'hsl(var(--warning))',
    },
    {
      label: 'Encerrados',
      value: kpis?.encerrados != null ? kpis.encerrados.toLocaleString('pt-BR') : null,
      icon: '◇',
      loading: isLoading,
      onClick: () => navigateToChamados({ encerrado: 'true' }),
      color: 'hsl(var(--success))',
    },
    {
      label: 'SLA Dentro do Prazo',
      value: kpis?.taxa_dentro_sla != null ? `${kpis.taxa_dentro_sla}` : null,
      unit: '%',
      icon: '▲',
      subtitle: `${kpis?.violados ?? 0} violados · Meta: 95%`,
      loading: isLoading,
      onClick: () => navigateToChamados({ slaStatus: 'DENTRO' }),
      color: kpis?.taxa_dentro_sla != null && kpis.taxa_dentro_sla >= 95
        ? 'hsl(var(--success))'
        : 'hsl(var(--danger))',
    },
    {
      label: 'Violacoes de SLA',
      value: kpis?.violados != null ? kpis.violados.toLocaleString('pt-BR') : null,
      icon: '▼',
      loading: isLoading,
      onClick: () => navigateToChamados({ slaStatus: 'VIOLADO' }),
      color: 'hsl(var(--danger))',
    },
    {
      label: 'TMA',
      value: kpis?.tma_horas != null
        ? kpis.tma_horas >= 24
          ? `${Math.floor(kpis.tma_horas / 24)}d ${Math.round(kpis.tma_horas % 24)}h`
          : `${kpis.tma_horas}`
        : null,
      unit: kpis?.tma_horas != null && kpis.tma_horas < 24 ? 'h' : undefined,
      icon: '◷',
      subtitle: 'Tempo medio atendimento',
      loading: isLoading,
    },
    {
      label: 'TME',
      value: kpis?.tme_min != null
        ? kpis.tme_min >= 60
          ? `${Math.floor(kpis.tme_min / 60)}h${Math.round(kpis.tme_min % 60)}m`
          : `${Math.round(kpis.tme_min)}`
        : null,
      unit: kpis?.tme_min != null && kpis.tme_min < 60 ? 'min' : undefined,
      icon: '◉',
      subtitle: 'Ate primeiro atendimento',
      loading: isLoading,
    },
    {
      label: 'FCR',
      value: kpis?.fcr_percentual != null ? `${kpis.fcr_percentual}` : null,
      unit: '%',
      icon: '✓',
      subtitle: `${kpis?.fcr_mesmo_dia ?? 0} no mesmo dia`,
      loading: isLoading,
      color: kpis?.fcr_percentual != null && kpis.fcr_percentual >= 50
        ? 'hsl(var(--success))'
        : 'hsl(var(--warning))',
    },
  ];

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
      {cards.map((card) => (
        <KPICard key={card.label} {...card} />
      ))}
    </div>
  );
}
