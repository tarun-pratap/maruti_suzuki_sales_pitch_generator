import { useEffect, useRef, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

export function Sheet({ title, onClose, children, foot, wide }: { title: string; onClose: () => void; children: ReactNode; foot?: ReactNode; wide?: boolean }) {
  const { t } = useTranslation()
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (d && !d.open) d.showModal?.()
  }, [])
  return (
    <dialog ref={ref} className="sheet" onClose={onClose} aria-label={title} style={wide ? { maxWidth: 'min(1100px, 96vw)' } : undefined}>
      <div className="sheet-head"><h2 style={{ fontSize: 18 }}>{title}</h2><span className="spacer" />
        <button className="btn btn-sm" onClick={() => ref.current?.close()}>{t('app.close')}</button></div>
      <div className="sheet-body">{children}</div>
      {foot && <div className="sheet-foot">{foot}</div>}
    </dialog>
  )
}
