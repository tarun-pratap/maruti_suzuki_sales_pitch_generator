import { useQuery } from '@tanstack/react-query'
import { get, ApiError } from './client'
import type { Me } from './types'

export function useMe() {
  return useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      try { return await get<Me>('/me') } catch (e) { if (e instanceof ApiError && e.status === 401) return null; throw e }
    },
    staleTime: 60_000,
  })
}

export function rolesOf(me: Me | null | undefined): Set<string> {
  return new Set((me?.dealers ?? []).flatMap((d) => d.roles))
}

export function dealerOf(me: Me | null | undefined, ...roles: string[]): number | null {
  const d = (me?.dealers ?? []).find((x) => x.dealer_id != null && x.roles.some((r) => roles.includes(r)))
  return d?.dealer_id ?? null
}
