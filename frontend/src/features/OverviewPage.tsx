import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, Car, Eye, Film, ShieldAlert, User } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, CardHeader, EmptyState, SeverityBadge, StatusBadge, formatUtc } from '../components/ui'
import { api } from '../services/api'

export function OverviewPage() {
  const { data: overview } = useQuery({
    queryKey: ['overview'],
    queryFn: api.getOverview,
    refetchInterval: 3000,
  })
  const { data: activity } = useQuery({
    queryKey: ['activity-by-zone'],
    queryFn: api.getActivityByZone,
    refetchInterval: 3000,
  })
  const { data: events } = useQuery({
    queryKey: ['recent-events'],
    queryFn: () => api.listEvents({ limit: 5 }),
    refetchInterval: 3000,
  })
  const { data: alerts } = useQuery({
    queryKey: ['recent-alerts'],
    queryFn: () => api.listAlerts({ limit: 5 }),
    refetchInterval: 3000,
  })
  const { data: summary } = useQuery({
    queryKey: ['daily-summary'],
    queryFn: api.getDailySummary,
    refetchInterval: 5000,
  })

  const stats = [
    { label: 'Frames', value: overview?.total_frames ?? 0, icon: Film, tone: 'text-slate-700' },
    { label: 'Events', value: overview?.total_events ?? 0, icon: Eye, tone: 'text-sky-700' },
    { label: 'Vehicles', value: overview?.vehicles_detected ?? 0, icon: Car, tone: 'text-indigo-700' },
    { label: 'Persons', value: overview?.persons_detected ?? 0, icon: User, tone: 'text-emerald-700' },
    { label: 'Active Alerts', value: overview?.active_alerts ?? 0, icon: AlertTriangle, tone: 'text-amber-700' },
    { label: 'High Priority', value: overview?.high_priority_incidents ?? 0, icon: ShieldAlert, tone: 'text-red-700' },
  ]

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Overview</h1>
          <p className="text-sm text-slate-500">Live surveillance metrics and recent activity.</p>
        </div>
        <Link
          to="/live"
          className="px-4 py-2 bg-slate-900 text-white text-sm font-medium rounded-lg hover:bg-slate-800 transition-colors"
        >
          Live & CCTV
        </Link>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        {stats.map((s) => {
          const Icon = s.icon
          return (
            <Card key={s.label} className="p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">{s.label}</span>
                <Icon className={`w-4 h-4 ${s.tone}`} />
              </div>
              <p className="text-2xl font-semibold text-slate-900 mt-2">{s.value}</p>
            </Card>
          )
        })}
      </div>

      {summary && (
        <Card>
          <CardHeader title={`Daily Summary (${summary.date})`} />
          <div className="p-5 text-sm text-slate-700 leading-relaxed">
            <p>{summary.narrative_summary}</p>
          </div>
        </Card>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader title="Zone Activity" />
          <div className="p-5 h-64">
            {activity && activity.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={activity}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="frames" fill="#0284c7" name="Frames" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="events" fill="#4f46e5" name="Events" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="alerts" fill="#dc2626" name="Alerts" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <EmptyState title="No activity yet" description="Start a patrol or analyze CCTV footage in Live & CCTV." />
            )}
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Latest Alerts"
            action={
              <Link to="/alerts" className="text-xs font-medium text-sky-700 hover:underline">
                View all
              </Link>
            }
          />
          <div className="divide-y divide-slate-100">
            {alerts && alerts.items.length > 0 ? (
              alerts.items.map((a) => (
                <div key={a.alert_id} className="px-5 py-3 flex items-start justify-between gap-4">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <SeverityBadge severity={a.severity} />
                      <StatusBadge status={a.status} />
                      <span className="text-xs text-slate-500">{a.location}</span>
                    </div>
                    <p className="text-sm font-medium text-slate-900 mt-1 truncate">{a.title}</p>
                  </div>
                  <span className="text-xs text-slate-400 shrink-0">{formatUtc(a.triggered_at)}</span>
                </div>
              ))
            ) : (
              <EmptyState title="No alerts" description="Rule triggers will appear here." />
            )}
          </div>
        </Card>
      </div>

      <Card>
        <CardHeader
          title="Recent Events"
          action={
            <Link to="/events" className="text-xs font-medium text-sky-700 hover:underline">
              View all
            </Link>
          }
        />
        <div className="divide-y divide-slate-100">
          {events && events.items.length > 0 ? (
            events.items.map((e) => (
              <div key={e.event_id} className="px-5 py-3">
                <div className="flex items-center justify-between gap-4">
                  <p className="text-sm font-medium text-slate-900">{e.title}</p>
                  <span className="text-xs text-slate-500 font-mono">{e.observation_count} frame(s)</span>
                </div>
                <p className="text-xs text-slate-600 mt-0.5">{e.summary}</p>
              </div>
            ))
          ) : (
            <EmptyState title="No events" description="Correlated events will appear here." />
          )}
        </div>
      </Card>
    </div>
  )
}
