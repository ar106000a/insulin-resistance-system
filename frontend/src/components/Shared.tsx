import type { ReactNode } from 'react'
import type { Recommendation, SmartAlert } from '../types'

const fmtDate = (iso: string) =>
  new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })

export function AlertStrip({ alert, onDismiss }: { alert: SmartAlert; onDismiss?: (id: string) => void }) {
  return (
    <div className={`alert-strip ${alert.severity} ${alert.is_read ? 'read' : ''}`} role={alert.is_read ? undefined : 'alert'}>
      <div className="body">
        <strong>Your risk went from {alert.previous_level} to {alert.current_level}.</strong>
        <p>{alert.suggestion}</p>
        <time dateTime={alert.triggered_at}>{fmtDate(alert.triggered_at)}</time>
      </div>
      {onDismiss && !alert.is_read && (
        <button className="btn btn-quiet btn-sm" onClick={() => onDismiss(alert.id)}>Dismiss</button>
      )}
    </div>
  )
}

const AREA: Record<string, string> = {
  diet: 'Diet', exercise: 'Exercise', sleep: 'Sleep', medical: 'Medical', monitoring: 'Follow-up',
}

export function NextSteps({ items }: { items: Recommendation[] }) {
  if (items.length === 0) return <p className="muted">Complete a risk check to get recommendations.</p>
  return (
    <ol className="next-steps">
      {items.map((r) => (
        <li key={`${r.priority}-${r.title}`}>
          <div>
            <div className="area">{AREA[r.category] ?? r.category}</div>
            <h3>{r.title}</h3>
            <p>{r.detail}</p>
            <p className="why">{r.rationale}</p>
          </div>
        </li>
      ))}
    </ol>
  )
}

export function Loading({ label = 'Loading' }: { label?: string }) {
  return <div className="loading" role="status" aria-live="polite">{label}</div>
}

export function ErrorNotice({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="notice notice-error" role="alert">
      {message}
      {onRetry && <button className="link-btn" onClick={onRetry}>Try again</button>}
    </div>
  )
}

export function Insights({ items }: { items: string[] }) {
  if (items.length === 0) return null
  return <ul className="insights">{items.map((t) => <li key={t}>{t}</li>)}</ul>
}

export function Empty({ title, children, action }: { title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="surface empty">
      <h2>{title}</h2>
      <p>{children}</p>
      {action}
    </div>
  )
}

export { fmtDate }
