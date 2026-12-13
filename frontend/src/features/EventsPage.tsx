import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Card, CardHeader, EmptyState, formatUtc } from '../components/ui'
import { api } from '../services/api'

export function EventsPage() {
  const [eventType, setEventType] = useState('')
  const [q, setQ] = useState('')

  const { data } = useQuery({
    queryKey: ['events-list', eventType, q],
    queryFn: () =>
      api.listEvents({
        event_type: eventType || undefined,
        q: q || undefined,
        limit: 50,
      }),
    refetchInterval: 4000,
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Events</h1>
        <p className="text-sm text-slate-500">Multi-frame correlated object and activity events.</p>
      </div>

      <Card className="p-4 flex flex-wrap gap-3">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search events..."
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg flex-1 min-w-[200px]"
        />
        <select
          value={eventType}
          onChange={(e) => setEventType(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
        >
          <option value="">All Event Types</option>
          <option value="vehicle_activity">Vehicle Activity</option>
          <option value="person_activity">Person Activity</option>
        </select>
      </Card>

      <Card>
        <CardHeader title={`Events (${data?.total ?? 0})`} />
        {data && data.items.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs text-slate-500 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-5 py-3">Event ID</th>
                  <th className="px-5 py-3">Title & Summary</th>
                  <th className="px-5 py-3">Zones Visited</th>
                  <th className="px-5 py-3">Frames</th>
                  <th className="px-5 py-3">Window</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((e) => (
                  <tr key={e.event_id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3.5 font-mono text-xs font-semibold">{e.event_id}</td>
                    <td className="px-5 py-3.5 max-w-md">
                      <p className="font-medium text-slate-900">{e.title}</p>
                      <p className="text-xs text-slate-600 mt-0.5">{e.summary}</p>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-700">
                      {e.zones_visited.join(' -> ')}
                    </td>
                    <td className="px-5 py-3.5 font-mono text-xs text-slate-600">
                      <div className="flex flex-wrap gap-1">
                        {e.supporting_frame_ids.map((fid) => (
                          <Link
                            key={fid}
                            to={`/frames?frame=${encodeURIComponent(fid)}`}
                            className="px-1.5 py-0.5 rounded bg-slate-100 hover:bg-sky-100 text-sky-700 transition-colors"
                          >
                            {fid}
                          </Link>
                        ))}
                      </div>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-500">
                      {formatUtc(e.start_time)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            title="No correlated events"
            description="Run a simulation to correlate observations into events."
          />
        )}
      </Card>
    </div>
  )
}
