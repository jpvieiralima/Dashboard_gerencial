'use client';
import { useQuery, useQueryClient, useMutation } from '@tanstack/react-query';
import { dashboard, etl, usuarios, DashboardFilters } from '../lib/api';
import { useFiltersStore } from '../lib/store';
import { useCallback, useEffect } from 'react';

// Auto-refresh a cada 2 minutos
const REFETCH_INTERVAL = 2 * 60 * 1000;

export function useDashboardFilters() {
  return useFiltersStore((s) => s.filters);
}

export function useKPIs() {
  const filters = useDashboardFilters();
  return useQuery({
    queryKey: ['kpis', filters],
    queryFn: () => dashboard.kpis(filters),
    refetchInterval: REFETCH_INTERVAL,
    staleTime: 60_000,
  });
}

export function useStatusDistribuicao() {
  const filters = useDashboardFilters();
  return useQuery({
    queryKey: ['status', filters],
    queryFn: () => dashboard.status(filters),
    refetchInterval: REFETCH_INTERVAL,
    staleTime: 60_000,
  });
}

export function usePrioridadeDistribuicao() {
  const filters = useDashboardFilters();
  return useQuery({
    queryKey: ['prioridade', filters],
    queryFn: () => dashboard.prioridade(filters),
    refetchInterval: REFETCH_INTERVAL,
    staleTime: 60_000,
  });
}

export function useSerieDiaria() {
  const filters = useDashboardFilters();
  return useQuery({
    queryKey: ['serie-diaria', filters],
    queryFn: () => dashboard.serieDiaria(filters),
    refetchInterval: REFETCH_INTERVAL,
    staleTime: 60_000,
  });
}

export function useSerieMensal() {
  const filters = useDashboardFilters();
  return useQuery({
    queryKey: ['serie-mensal', filters],
    queryFn: () => dashboard.serieMensal(filters),
    refetchInterval: REFETCH_INTERVAL,
    staleTime: 60_000,
  });
}

export function useRankingAtendentes(limit = 10) {
  const filters = useDashboardFilters();
  return useQuery({
    queryKey: ['ranking-atendentes', filters, limit],
    queryFn: () => dashboard.rankingAtendentes(filters, limit),
    refetchInterval: REFETCH_INTERVAL,
    staleTime: 60_000,
  });
}

export function useRankingClientes(limit = 10) {
  const filters = useDashboardFilters();
  return useQuery({
    queryKey: ['ranking-clientes', filters, limit],
    queryFn: () => dashboard.rankingClientes(filters, limit),
    refetchInterval: REFETCH_INTERVAL,
    staleTime: 60_000,
  });
}

export function useHeatmap() {
  const filters = useDashboardFilters();
  return useQuery({
    queryKey: ['heatmap', filters],
    queryFn: () => dashboard.heatmap(filters),
    refetchInterval: REFETCH_INTERVAL,
    staleTime: 60_000,
  });
}

export function useMetricasPrioridade() {
  const filters = useDashboardFilters();
  return useQuery({
    queryKey: ['metricas-prioridade', filters],
    queryFn: () => dashboard.metricasPrioridade(filters),
    refetchInterval: REFETCH_INTERVAL,
    staleTime: 60_000,
  });
}

export function useChamados(page = 1, pageSize = 50, busca?: string) {
  const filters = useDashboardFilters();
  return useQuery({
    queryKey: ['chamados', filters, page, pageSize, busca],
    queryFn: () => dashboard.chamados(filters, page, pageSize, busca),
    refetchInterval: REFETCH_INTERVAL,
    staleTime: 60_000,
  });
}

export function useFiltrosDisponiveis() {
  return useQuery({
    queryKey: ['filtros'],
    queryFn: () => dashboard.filtros(),
    staleTime: 10 * 60_000, // 10 min
  });
}

export function useSLARisco() {
  const filters = useDashboardFilters();
  return useQuery({
    queryKey: ['sla-risco', filters],
    queryFn: () => dashboard.slaRisco(filters),
    refetchInterval: REFETCH_INTERVAL,
    staleTime: 60_000,
  });
}

export function useIndicadoresMensais(ano: number) {
  return useQuery({
    queryKey: ['indicadores-mensais', ano],
    queryFn: () => dashboard.indicadoresMensais(ano),
    staleTime: 10 * 60_000,
  });
}

export function useComparativoAnual(anoAtual: number, anoAnterior: number) {
  return useQuery({
    queryKey: ['comparativo-anual', anoAtual, anoAnterior],
    queryFn: () => dashboard.comparativoAnual(anoAtual, anoAnterior),
    staleTime: 10 * 60_000,
    enabled: anoAtual > 0 && anoAnterior > 0 && anoAtual !== anoAnterior,
  });
}

export function useChamadosPorDiaAnual(ano: number, mes?: number) {
  return useQuery({
    queryKey: ['chamados-por-dia-anual', ano, mes],
    queryFn: () => dashboard.chamadosPorDiaAnual(ano, mes),
    enabled: ano > 2023,
    staleTime: 10 * 60_000,
  });
}

export function useUsuarios() {
  return useQuery({
    queryKey: ['usuarios'],
    queryFn: () => usuarios.listar(),
    staleTime: 30_000,
  });
}

export function useUsuarioMutations() {
  const qc = useQueryClient();
  const invalidate = () => qc.invalidateQueries({ queryKey: ['usuarios'] });

  const criar = useMutation({
    mutationFn: (body: { username: string; nome: string; password: string; role?: string; must_change_pw?: boolean }) =>
      usuarios.criar(body),
    onSuccess: invalidate,
  });
  const atualizar = useMutation({
    mutationFn: ({ id, ...body }: { id: number; nome?: string; role?: string; ativo?: boolean; must_change_pw?: boolean; password?: string }) =>
      usuarios.atualizar(id, body),
    onSuccess: invalidate,
  });
  const excluir = useMutation({
    mutationFn: (id: number) => usuarios.excluir(id),
    onSuccess: invalidate,
  });
  return { criar, atualizar, excluir };
}

export function useEtlStatus() {
  return useQuery({
    queryKey: ['etl-status'],
    queryFn: () => etl.status(),
    refetchInterval: 30_000, // a cada 30s
  });
}

// Hook para forçar refresh de todos os dados
export function useRefreshAll() {
  const queryClient = useQueryClient();
  return useCallback(() => {
    queryClient.invalidateQueries();
  }, [queryClient]);
}
