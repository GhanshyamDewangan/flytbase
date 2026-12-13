import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Card, EmptyState, formatUtc } from '../components/ui'
import { api } from '../services/api'

export function TimelinePage() {
  const { data: timeline, isLoading } = useQuery({
    queryKey: ['event-timeline'],
    queryFn: () => api.getEventTimeline(100),
    refetchInterval: 4000,
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Timeline</h1>
        <p className="text-sm text-slate-500">Chronological sequence of correlated events.</p>
      </div>

      <Card className="p-6">
        {isLoading ? (
          <p className="text-sm text-slate-500">Loading timeline...</p>
        ) : timeline && timeline.length > 0 ? (
          <div className="relative border-l-2 border-slate-200 ml-3 space-y-6">
            {timeline.map((evt) => (
              <div key={evt.event_id} className="relative pl-6">
                <span className="absolute -left-[9px] top-1.5 w-4 h-4 rounded-full bg-white border-2 border-sky-600" />
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-slate-900">
                      {evt.event_id}
                    </span>
                    <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                      {evt.event_type}
                    </span>
                  </div>
                  <span className="text-xs text-slate-500">
                    {formatUtc(evt.start_time)} — {formatUtc(evt.end_time)}
                  </span>
                </div>
                <p className="text-sm font-medium text-slate-900 mt-1">{evt.title}</p>
                <p className="text-sm text-slate-600 mt-0.5">{evt.summary}</p>
                <div className="flex flex-wrap items-center gap-2 mt-2 text-xs text-slate-500">
                  <span>Zones: {evt.zones_visited.join(' -> ')}</span>
                  <span>|</span>
                  <span>Frames:</span>
                  {evt.supporting_frame_ids.map((fid) => (
                    <Link
                      key={fid}
                      to={`/frames?frame=${encodeURIComponent(fid)}`}
                      className="font-mono px-1.5 py-0.5 rounded bg-slate-100 hover:bg-sky-100 text-sky-700"
                    >
                      {fid}
                    </Link>
                  ))}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            title="Timeline is empty"
            description="Start a simulation to record chronological surveillance events."
          />
        )}
      </Card>
    </div>
  )
}
