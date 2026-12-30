import { useCallback, useEffect, useRef, useState, type ReactNode, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Icon } from '../Icon'
import s from './Presentation.module.css'

// Manual, accessible scroll-snap carousel: swipe, arrows, keyboard; no autoplay. Returns to card 1 when
// `resetKey` changes (new revision / preferences) and announces the change.
export function Carousel({ items, resetKey, label }: { items: ReactNode[]; resetKey: string; label: string }) {
  const { t } = useTranslation()
  const track = useRef<HTMLDivElement>(null)
  const [index, setIndex] = useState(0)
  const [visible, setVisible] = useState(1)
  const [announce, setAnnounce] = useState('')
  const first = useRef(true)

  const measure = useCallback(() => {
    const el = track.current
    if (!el || !el.children.length) return
    const child = el.children[0] as HTMLElement
    const w = child.getBoundingClientRect().width || 1
    const gap = parseFloat(getComputedStyle(el).columnGap) || 0
    const per = Math.max(1, Math.round((el.clientWidth + gap) / (w + gap)))
    setVisible(per)
    setIndex(Math.round(el.scrollLeft / (w + gap)))
  }, [])

  useEffect(() => {
    measure()
    const el = track.current
    if (!el) return
    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(measure) : null
    ro?.observe(el)
    el.addEventListener('scroll', measure, { passive: true })
    return () => { ro?.disconnect(); el.removeEventListener('scroll', measure) }
  }, [measure, items.length])

  useEffect(() => {
    track.current?.scrollTo?.({ left: 0 })
    setIndex(0)
    if (first.current) { first.current = false; return }
    setAnnounce(t('present.updated'))
  }, [resetKey, t])

  const go = (i: number) => {
    const el = track.current
    if (!el || !el.children.length) return
    const clamped = Math.max(0, Math.min(items.length - 1, i))
    const child = el.children[clamped] as HTMLElement
    el.scrollTo?.({ left: child.offsetLeft - el.offsetLeft })
    setIndex(clamped)
  }
  const onKey = (e: KeyboardEvent) => {
    if (e.key === 'ArrowRight') { e.preventDefault(); go(index + 1) }
    if (e.key === 'ArrowLeft') { e.preventDefault(); go(index - 1) }
  }
  const needsNav = items.length > visible
  const last = Math.min(items.length, index + visible)
  return (
    <div className={s.carousel} role="region" aria-roledescription="carousel" aria-label={label}>
      <div ref={track} className={s.track} tabIndex={0} onKeyDown={onKey} data-testid="carousel-track">
        {items.map((it, i) => (
          <div key={i} role="group" aria-roledescription="slide" aria-label={t('present.cardOf', { n: i + 1, total: items.length })}>{it}</div>
        ))}
      </div>
      {needsNav && (
        <div className={s.carNav}>
          <div className={s.segments} aria-hidden>
            {items.map((_, i) => <span key={i} className={i >= index && i < last ? s.segOn : undefined} />)}
          </div>
          <span className={s.position} aria-live="polite">{index + 1}–{last} / {items.length}</span>
          <button className={s.navBtn} onClick={() => go(index - 1)} disabled={index <= 0} aria-label={t('present.prev')}><Icon name="chevronLeft" size={20} strokeWidth={2.2} /></button>
          <button className={s.navBtn} onClick={() => go(index + 1)} disabled={last >= items.length} aria-label={t('present.next')}><Icon name="chevronRight" size={20} strokeWidth={2.2} /></button>
        </div>
      )}
      <div className="visually-hidden" aria-live="polite">{announce}</div>
    </div>
  )
}
