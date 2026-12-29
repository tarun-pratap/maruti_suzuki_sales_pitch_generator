/** Extracts the opaque stock token from a scanned label URL; anything else is ignored. */
export function tokenFromUrl(text: string): string | null {
  try {
    const u = new URL(text, window.location.origin)
    const m = u.pathname.match(/^\/c\/([A-Za-z0-9_-]{16,})$/)
    return m ? m[1] : null
  } catch { return null }
}
