import { Info } from 'lucide-react'
import type { ReactNode } from 'react'

export function PageGuide({
  whatItIs,
  whatToDo,
  action,
}: {
  whatItIs: string
  whatToDo: string
  action?: ReactNode
}) {
  return (
    <div className="bg-sky-50/70 border border-sky-200/80 rounded-xl px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
      <div className="flex items-start gap-2.5 text-xs text-slate-700 leading-relaxed">
        <Info className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-slate-900">What is happening: </span>
          <span>{whatItIs}</span>
          <span className="mx-1.5 text-slate-300">|</span>
          <span className="font-semibold text-slate-900">What to do: </span>
          <span>{whatToDo}</span>
        </div>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  )
}

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <div className={`bg-white border border-slate-200 rounded-xl shadow-sm ${className}`}>
      {children}
    </div>
  )
}

export function CardHeader({
  title,
  subtitle,
  action,
}: {
  title: string
  subtitle?: string
  action?: ReactNode
}) {
  return (
    <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between gap-4">
      <div>
        <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
        {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}

export function SeverityBadge({ severity }: { severity: string }) {
  const styles: Record<string, string> = {
    high: 'bg-red-50 text-red-700 border-red-200',
    medium: 'bg-amber-50 text-amber-700 border-amber-200',
    info: 'bg-sky-50 text-sky-700 border-sky-200',
    low: 'bg-slate-100 text-slate-700 border-slate-200',
  }
  const cls = styles[severity.toLowerCase()] ?? styles.low
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border ${cls}`}>
      {severity.toUpperCase()}
    </span>
  )
}

export function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    active: 'bg-red-50 text-red-700 border-red-200',
    running: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    completed: 'bg-sky-50 text-sky-700 border-sky-200',
    acknowledged: 'bg-amber-50 text-amber-700 border-amber-200',
    paused: 'bg-amber-50 text-amber-700 border-amber-200',
    resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    idle: 'bg-slate-100 text-slate-600 border-slate-200',
    stopped: 'bg-slate-100 text-slate-600 border-slate-200',
    complete: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    incomplete_context: 'bg-amber-50 text-amber-700 border-amber-200',
  }
  const cls = styles[status.toLowerCase()] ?? 'bg-slate-100 text-slate-700 border-slate-200'
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border ${cls}`}>
      {status.replace('_', ' ')}
    </span>
  )
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string
  description: string
  action?: ReactNode
}) {
  return (
    <div className="py-12 px-6 text-center">
      <p className="text-sm font-medium text-slate-900">{title}</p>
      <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function formatUtc(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return d.toISOString().replace('T', ' ').slice(0, 19) + ' UTC'
}
