import { useQuery } from '@tanstack/react-query'
import { get, post } from './client'
import type { VehicleRow } from './types'
import type { Locale } from '../i18n'

export function useVehicles(q = '') {
  return useQuery({ queryKey: ['vehicles', q], queryFn: () => get<{ vehicles: VehicleRow[] }>(`/vehicles${q ? `?q=${encodeURIComponent(q)}` : ''}`) })
}

export async function newVisit(locale: Locale) {
  return (await post<{ visit_id: number }>('/visits', { locale })).visit_id
}
