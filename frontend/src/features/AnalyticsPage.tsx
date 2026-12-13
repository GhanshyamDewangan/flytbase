import { useQuery } from '@tanstack/react-query'
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, CardHeader, EmptyState, formatUtc } from '../components/ui'
import { api } from '../services/api'

const PIE_COLORS = ['#dc2626', '#d97706', '#0284c7', '#4f46e5']

export function AnalyticsPage() {
  const { data: activity } = useQuery({ queryKey: ['activity-by-zone'], queryFn: api.getActivityByZone })
  const { data: vehicles } = useQuery({ queryKey: ['vehicle-activity'], queryFn: api.getVehicleActivity })
  const { data: alertStats } = useQuery({ queryKey: ['alert-analytics'], queryFn: api.getAlertAnalytics })

  const severityData = Object.entries(alertStats?.by_severity ?? {}).map(([name, value]) => ({
    name: name.toUpperCase(),
    value,
  }))

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Analytics</h1>
        <p className="text-sm text-slate-500">Zone activity, alert breakdown, and tracked vehicles.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader title="Activity by Zone" subtitle="Frames, correlated events, and alerts" />
          <div className="p-5 h-72">
            {activity && activity.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={activity}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="frames" fill="#0284c7" name="Frames" />
                  <Bar dataKey="events" fill="#4f46e5" name="Events" />
                  <Bar dataKey="alerts" fill="#dc2626" name="Alerts" />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <EmptyState title="No data" description="Run a simulation to view zone analytics." />
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Alerts by Severity" subtitle={`Total alerts: ${alertStats?.total_alerts ?? 0}`} />
          <div className="p-5 h-72">
            {severityData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={severityData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={90} label>
                    {severityData.map((entry, idx) => (
                      <Cell key={entry.name} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <EmptyState title="No alerts recorded" description="Severity distribution appears once alerts exist." />
            )}
          </div>
        </Card>
      </div>

      <Card>
        <CardHeader title="Vehicle Activity Breakdown" subtitle="Tracked vehicles across property zones" />
        {vehicles && vehicles.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs text-slate-500 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-5 py-3">Entity Key</th>
                  <th className="px-5 py-3">Attributes</th>
                  <th className="px-5 py-3">Observations</th>
                  <th className="px-5 py-3">Zones Visited</th>
                  <th className="px-5 py-3">First Seen</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {vehicles.map((v) => (
                  <tr key={v.entity_key}>
                    <td className="px-5 py-3 font-mono text-xs font-semibold">{v.entity_key}</td>
                    <td className="px-5 py-3 text-xs text-slate-700">
                      {[v.color, v.brand, v.model, v.category].filter(Boolean).join(' ')}
                    </td>
                    <td className="px-5 py-3 text-xs font-medium">{v.observation_count}</td>
                    <td className="px-5 py-3 text-xs text-slate-600">{v.zones_visited.join(' -> ')}</td>
                    <td className="px-5 py-3 text-xs text-slate-500">{formatUtc(v.first_seen)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState title="No vehicles observed" description="Vehicle statistics populate after patrol frames." />
        )}
      </Card>
    </div>
  )
}
