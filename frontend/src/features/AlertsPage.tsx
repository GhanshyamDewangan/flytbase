import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, CheckCircle2 } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Card, CardHeader, EmptyState, SeverityBadge, StatusBadge, formatUtc } from '../components/ui'
import { api } from '../services/api'

export function AlertsPage() {
  const qc = useQueryClient()
  const [severity, setSeverity] = useState('')
  const [status, setStatus] = useState('')

  const { data } = useQuery({
    queryKey: ['alerts-list', severity, status],
    queryFn: () =>
      api.listAlerts({
        severity: severity || undefined,
        status: status || undefined,
        limit: 50,
      }),
    refetchInterval: 3000,
  })

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['alerts-list'] })
    qc.invalidateQueries({ queryKey: ['overview'] })
    qc.invalidateQueries({ queryKey: ['recent-alerts'] })
  }

  const ackMut = useMutation({
    mutationFn: (id: string) => api.acknowledgeAlert(id),
    onSuccess: refresh,
  })

  const resolveMut = useMutation({
    mutationFn: (id: string) => api.resolveAlert(id),
    onSuccess: refresh,
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Security Alerts</h1>
        <p className="text-sm text-slate-500">Review rule triggers, inspect evidence, and resolve incidents.</p>
      </div>

      <Card className="p-4 flex flex-wrap gap-3">
        <select
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
        >
          <option value="">All Severities</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="info">Info</option>
        </select>
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
        >
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="acknowledged">Acknowledged</option>
          <option value="resolved">Resolved</option>
        </select>
      </Card>

      <Card>
        <CardHeader title={`Alerts (${data?.total ?? 0})`} />
        {data && data.items.length > 0 ? (
          <div className="divide-y divide-slate-100">
            {data.items.map((a) => (
              <div key={a.alert_id} className="p-5 flex flex-col md:flex-row md:items-start justify-between gap-4">
                <div className="space-y-1.5 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs text-slate-500">{a.alert_id}</span>
                    <SeverityBadge severity={a.severity} />
                    <StatusBadge status={a.status} />
                    <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                      {a.location}
                    </span>
                  </div>
                  <p className="text-sm font-semibold text-slate-900">{a.title}</p>
                  <p className="text-sm text-slate-600">{a.description}</p>
                  <p className="text-xs text-slate-500">
                    <span className="font-medium text-slate-700">Rule reason:</span> {a.reason}
                  </p>
                  <p className="text-xs text-slate-500 flex flex-wrap items-center gap-1.5">
                    <span className="font-medium text-slate-700">Evidence:</span>
                    {a.supporting_frame_ids.map((fid) => (
                      <Link
                        key={fid}
                        to={`/frames?frame=${encodeURIComponent(fid)}`}
                        className="font-mono px-1.5 py-0.5 rounded bg-slate-100 hover:bg-sky-100 text-sky-700"
                      >
                        {fid}
                      </Link>
                    ))}
                    <span>| Events [{a.related_event_ids.join(', ')}] | {formatUtc(a.triggered_at)}</span>
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {a.status === 'active' && (
                    <button
                      onClick={() => ackMut.mutate(a.alert_id)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Check className="w-3.5 h-3.5" /> Acknowledge
                    </button>
                  )}
                  {a.status !== 'resolved' && (
                    <button
                      onClick={() => resolveMut.mutate(a.alert_id)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" /> Resolve
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No alerts match the current filters"
            description="Alerts will appear here when security rules trigger during patrols."
          />
        )}
      </Card>
    </div>
  )
}
