'use client';
import { useFiltersStore } from '../../lib/store';
import { useFiltrosDisponiveis } from '../../hooks/useDashboard';
import { DashboardFilters } from '../../lib/api';
import { format, subDays, startOfMonth, endOfMonth } from 'date-fns';

const presets = [
  { label: 'Hoje', getRange: () => ({ start: format(new Date(), 'yyyy-MM-dd'), end: format(new Date(), 'yyyy-MM-dd') }) },
  { label: '7d', getRange: () => ({ start: format(subDays(new Date(), 6), 'yyyy-MM-dd'), end: format(new Date(), 'yyyy-MM-dd') }) },
  { label: '30d', getRange: () => ({ start: format(subDays(new Date(), 29), 'yyyy-MM-dd'), end: format(new Date(), 'yyyy-MM-dd') }) },
  { label: 'Mes', getRange: () => ({ start: format(startOfMonth(new Date()), 'yyyy-MM-dd'), end: format(endOfMonth(new Date()), 'yyyy-MM-dd') }) },
  { label: 'Tudo', getRange: () => ({ start: '', end: '' }) },
];

interface SelectProps {
  value?: string;
  onChange: (v: string) => void;
  placeholder: string;
  options: { id: number | string; label: string }[];
}

function FilterSelect({ value, onChange, placeholder, options }: SelectProps) {
  return (
    <select
      value={value ?? ''}
      onChange={(e) => onChange(e.target.value || '')}
      className="bg-[hsl(var(--secondary))] border border-border text-foreground text-[11px] px-2.5 py-[5px] focus:outline-none focus:border-[hsl(var(--primary))] min-w-[110px]"
      style={{ borderRadius: '2px' }}
    >
      <option value="">{placeholder}</option>
      {options.map((opt) => (
        <option key={opt.id} value={String(opt.id)}>{opt.label}</option>
      ))}
    </select>
  );
}

export function FiltersBar() {
  const { filters, setFilter, setFilters, resetFilters } = useFiltersStore();
  const { data: opts } = useFiltrosDisponiveis();

  const hasActiveFilters = Object.values(filters).some(v => v !== undefined && v !== '' && v !== null);

  const applyPreset = (preset: typeof presets[0]) => {
    const { start, end } = preset.getRange();
    setFilters({ ...filters, dataInicio: start || undefined, dataFim: end || undefined });
  };

  return (
    <div className="dashboard-card space-y-3">
      {/* Row 1: Period */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[10px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">
          Periodo:
        </span>

        {/* Period presets — Helios segmented control style */}
        <div className="flex border border-border" style={{ borderRadius: '2px' }}>
          {presets.map((p, i) => (
            <button
              key={p.label}
              onClick={() => applyPreset(p)}
              className={`px-2.5 py-[4px] text-[10.5px] font-medium transition-colors ${
                i > 0 ? 'border-l border-border' : ''
              } hover:bg-[hsl(var(--primary)/0.1)] hover:text-foreground text-[hsl(var(--muted-foreground))]`}
            >
              {p.label}
            </button>
          ))}
        </div>

        {/* Custom dates */}
        <div className="flex items-center gap-1.5">
          <input
            type="date"
            value={filters.dataInicio ?? ''}
            onChange={(e) => setFilter('dataInicio', e.target.value || undefined)}
            className="bg-[hsl(var(--secondary))] border border-border text-foreground text-[11px] px-2 py-[4px] focus:outline-none focus:border-[hsl(var(--primary))]"
            style={{ borderRadius: '2px' }}
          />
          <span className="text-[10px] text-[hsl(var(--muted2))]">ate</span>
          <input
            type="date"
            value={filters.dataFim ?? ''}
            onChange={(e) => setFilter('dataFim', e.target.value || undefined)}
            className="bg-[hsl(var(--secondary))] border border-border text-foreground text-[11px] px-2 py-[4px] focus:outline-none focus:border-[hsl(var(--primary))]"
            style={{ borderRadius: '2px' }}
          />
        </div>
      </div>

      {/* Row 2: Entity filters */}
      <div className="flex flex-wrap gap-2">
        <FilterSelect
          value={filters.atendenteId}
          onChange={(v) => setFilter('atendenteId', v || undefined)}
          placeholder="Tecnico"
          options={(opts?.atendentes ?? []).map((a: any) => ({ id: a.id, label: a.nome }))}
        />
        <FilterSelect
          value={filters.clienteId}
          onChange={(v) => setFilter('clienteId', v || undefined)}
          placeholder="Cliente"
          options={(opts?.clientes ?? []).map((c: any) => ({ id: c.id, label: c.nome }))}
        />
        <FilterSelect
          value={filters.prioridadeId}
          onChange={(v) => setFilter('prioridadeId', v || undefined)}
          placeholder="Prioridade"
          options={(opts?.prioridades ?? []).map((p: any) => ({ id: p.id, label: p.descricao }))}
        />
        <FilterSelect
          value={filters.categoriaId}
          onChange={(v) => setFilter('categoriaId', v || undefined)}
          placeholder="Categoria"
          options={(opts?.categorias ?? []).map((c: any) => ({ id: c.id, label: c.descricao }))}
        />
        <FilterSelect
          value={filters.tipoChamadoId}
          onChange={(v) => setFilter('tipoChamadoId', v || undefined)}
          placeholder="Tipo"
          options={(opts?.tipos ?? []).map((t: any) => ({ id: t.id, label: t.descricao }))}
        />
        <FilterSelect
          value={filters.status}
          onChange={(v) => setFilter('status', v || undefined)}
          placeholder="Status"
          options={(opts?.statuses ?? []).map((s: any) => ({ id: s.descricao, label: s.descricao }))}
        />
        <FilterSelect
          value={filters.slaStatus}
          onChange={(v) => setFilter('slaStatus', v || undefined)}
          placeholder="SLA"
          options={[
            { id: 'DENTRO', label: 'Dentro' },
            { id: 'PROXIMO', label: 'Proximo' },
            { id: 'VIOLADO', label: 'Violado' },
          ]}
        />

        {hasActiveFilters && (
          <button
            onClick={resetFilters}
            className="flex items-center gap-1.5 px-2.5 py-[5px] text-[11px] text-[hsl(var(--muted-foreground))] border border-border hover:bg-[hsl(var(--secondary))] transition-colors"
            style={{ borderRadius: '2px' }}
          >
            ✕ Limpar
          </button>
        )}
      </div>

      {/* Active filter tags */}
      {hasActiveFilters && (
        <div className="flex flex-wrap gap-1.5">
          {Object.entries(filters).map(([key, val]) => {
            if (!val) return null;
            const labels: Record<string, string> = {
              dataInicio: 'De', dataFim: 'Ate',
              atendenteId: 'Tecnico', clienteId: 'Cliente',
              prioridadeId: 'Prioridade', categoriaId: 'Categoria',
              tipoChamadoId: 'Tipo', status: 'Status', slaStatus: 'SLA',
              encerrado: 'Encerrado',
            };
            let displayVal = val;
            if (key === 'encerrado') displayVal = val === 'true' ? 'Sim' : 'Nao';
            return (
              <span
                key={key}
                className="helios-pill"
                style={{
                  background: 'color-mix(in oklab, hsl(var(--primary)) 14%, transparent)',
                  borderColor: 'color-mix(in oklab, hsl(var(--primary)) 50%, transparent)',
                  color: 'hsl(var(--primary))',
                }}
              >
                {labels[key]}: {displayVal}
                <button onClick={() => setFilter(key as keyof DashboardFilters, undefined)} className="ml-1 hover:opacity-70">
                  ✕
                </button>
              </span>
            );
          })}
        </div>
      )}
    </div>
  );
}
