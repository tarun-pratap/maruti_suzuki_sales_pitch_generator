// Indian digit grouping for client-side display of user-entered amounts (server renders record figures).
export function groupIndian(n: number): string {
  const s = Math.abs(Math.round(n)).toString()
  if (s.length <= 3) return (n < 0 ? '-' : '') + s
  const tail = s.slice(-3)
  let head = s.slice(0, -3)
  const parts: string[] = []
  while (head.length > 2) { parts.unshift(head.slice(-2)); head = head.slice(0, -2) }
  if (head) parts.unshift(head)
  return (n < 0 ? '-' : '') + parts.join(',') + ',' + tail
}
export const inr = (n: number | null | undefined) => (n == null ? '—' : `₹${groupIndian(n)}`)
export const km = (n: number | null | undefined) => (n == null ? '—' : groupIndian(n))
