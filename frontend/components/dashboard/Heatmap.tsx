'use client';
import { useHeatmap } from '../../hooks/useDashboard';

const DIAS = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'];
const HORAS = Array.from({ length: 24 }, (_, i) => `${String(i).padStart(2, '0')}h`);

export function HeatmapChart() {
  const { data, isLoading } = useHeatmap();

  if (isLoading) {
    return <div className="h-48 bg-muted/20 animate-pulse" style={{ borderRadius: '2px' }} />;
  }

  if (!data?.length) {
    return <div className="h-48 flex items-center justify-center text-muted-foreground text-sm">Sem dados</div>;
  }

  // Reconstrói a matriz 7x24
  const matrix: number[][] = Array.from({ length: 7 }, () => new Array(24).fill(0));
  for (const cell of data) {
    const diaIdx = DIAS.indexOf(cell.dia);
    if (diaIdx >= 0 && cell.hora >= 0 && cell.hora < 24) {
      matrix[diaIdx][cell.hora] = cell.valor;
    }
  }

  const maxVal = Math.max(...matrix.flat(), 1);

  const getColor = (value: number): string => {
    if (value === 0) return 'hsl(var(--secondary))';
    const ratio = value / maxVal;
    const alpha = 0.3 + ratio * 0.7;
    if (ratio < 0.25) return `hsla(177, 77%, 37%, ${alpha})`;
    if (ratio < 0.6)  return `hsla(39, 100%, 48%, ${alpha})`;
    return `hsla(0, 84%, 60%, ${alpha})`;
  };

  return (
    <div className="overflow-x-auto">
      <div className="min-w-[600px]">
        {/* Header horas */}
        <div className="flex mb-1">
          <div className="w-8 flex-shrink-0" />
          {HORAS.map((h) => (
            <div key={h} className="flex-1 text-center text-[10px] text-[hsl(var(--muted-foreground))] font-mono" style={{ minWidth: 20 }}>
              {parseInt(h) % 4 === 0 ? h : ''}
            </div>
          ))}
        </div>

        {/* Linhas por dia */}
        {DIAS.map((dia, diaIdx) => (
          <div key={dia} className="flex items-center mb-1">
            <div className="w-8 flex-shrink-0 text-[10px] text-[hsl(var(--muted-foreground))] font-mono text-right pr-2">{dia}</div>
            {matrix[diaIdx].map((val, hora) => (
              <div
                key={hora}
                className="flex-1 rounded-sm mx-px"
                style={{
                  height: 20,
                  minWidth: 20,
                  backgroundColor: getColor(val),
                  cursor: val > 0 ? 'default' : undefined,
                }}
                title={val > 0 ? `${dia} ${HORAS[hora]}: ${val} chamados` : undefined}
              />
            ))}
          </div>
        ))}

        {/* Legenda */}
        <div className="flex items-center gap-2 mt-3 justify-end">
          <span className="text-[10px] text-[hsl(var(--muted-foreground))] font-mono">Menos</span>
          {[0, 0.15, 0.4, 0.7, 1.0].map((ratio, i) => (
            <div
              key={i}
              className="w-4 h-4 rounded-sm"
              style={{ backgroundColor: getColor(Math.round(ratio * maxVal)) }}
            />
          ))}
          <span className="text-[10px] text-[hsl(var(--muted-foreground))] font-mono">Mais</span>
        </div>
      </div>
    </div>
  );
}
