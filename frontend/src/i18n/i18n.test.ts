import { describe, expect, it } from 'vitest'
import en from './en'
import hi from './hi'

const keys = (o: object, p = ''): string[] =>
  Object.entries(o).flatMap(([k, v]) => (typeof v === 'object' && v ? keys(v, `${p}${k}.`) : [`${p}${k}`]))
const leaves = (o: object): string[] => Object.values(o).flatMap((v) => (typeof v === 'object' && v ? leaves(v) : [v as string]))

describe('i18n', () => {
  it('Hindi has exactly the English keys', () => {
    expect(keys(hi).sort()).toEqual(keys(en).sort())
  })
  it('no empty strings and Hindi is actually Hindi', () => {
    expect(leaves(en).every((s) => s.trim().length > 0)).toBe(true)
    expect(leaves(hi).every((s) => s.trim().length > 0)).toBe(true)
    const deva = leaves(hi).filter((s) => /[\u0900-\u097F]/.test(s)).length
    expect(deva / leaves(hi).length).toBeGreaterThan(0.85)
  })
  it('interpolation placeholders match between languages', () => {
    const ph = (s: string) => (s.match(/\{\{\w+\}\}/g) ?? []).sort().join(',')
    const enK = keys(en)
    const get = (o: object, k: string) => k.split('.').reduce<unknown>((a, x) => (a as Record<string, unknown>)[x], o) as string
    for (const k of enK) expect(ph(get(hi, k)), k).toBe(ph(get(en, k)))
  })
})
