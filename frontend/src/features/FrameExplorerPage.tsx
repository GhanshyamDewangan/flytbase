import { useQuery } from '@tanstack/react-query'
import { Search, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Card, CardHeader, EmptyState, StatusBadge, formatUtc } from '../components/ui'
import { api, apiAssetUrl } from '../services/api'

const ZONES = ['', 'Main Gate', 'Parking Area', 'Warehouse', 'Garage', 'Boundary Area', 'Loading Zone']
const OBJECT_TYPES = ['', 'vehicle', 'person']

export function FrameExplorerPage() {
  const [searchParams] = useSearchParams()
  const [q, setQ] = useState('')
  const [zone, setZone] = useState('')
  const [objectType, setObjectType] = useState('')
  const [color, setColor] = useState('')
  const [offset, setOffset] = useState(0)
  const [selectedFrameId, setSelectedFrameId] = useState<string | null>(searchParams.get('frame'))
  const limit = 12

  useEffect(() => {
    const paramFrame = searchParams.get('frame')
    if (paramFrame) setSelectedFrameId(paramFrame)
  }, [searchParams])

  const clearFilters = () => {
    setQ('')
    setZone('')
    setObjectType('')
    setColor('')
    setOffset(0)
  }

  const { data, isLoading } = useQuery({
    queryKey: ['frames-search', q, zone, objectType, color, offset],
    queryFn: () =>
      api.searchFrames({
        q: q || undefined,
        zone: zone || undefined,
        object_type: objectType || undefined,
        color: color || undefined,
        limit,
        offset,
      }),
  })

  const { data: detail } = useQuery({
    queryKey: ['frame-detail', selectedFrameId],
    queryFn: () => api.getFrameDetail(selectedFrameId!),
    enabled: Boolean(selectedFrameId),
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Frame Explorer & Search</h1>
          <p className="text-sm text-slate-500">
            Search every indexed drone and CCTV frame by description, zone, object type, or color.
          </p>
        </div>
        {(q || zone || objectType || color) && (
          <button
            onClick={clearFilters}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <X className="w-3.5 h-3.5" /> Clear Filters
          </button>
        )}
      </div>

      <Card className="p-4">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              value={q}
              onChange={(e) => {
                setQ(e.target.value)
                setOffset(0)
              }}
              placeholder="Search text, Ford, F150, F001..."
              className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
          </div>
          <select
            value={zone}
            onChange={(e) => {
              setZone(e.target.value)
              setOffset(0)
            }}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
          >
            <option value="">All Zones</option>
            {ZONES.filter(Boolean).map((z) => (
              <option key={z} value={z}>
                {z}
              </option>
            ))}
          </select>
          <select
            value={objectType}
            onChange={(e) => {
              setObjectType(e.target.value)
              setOffset(0)
            }}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
          >
            <option value="">All Object Types</option>
            {OBJECT_TYPES.filter(Boolean).map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          <input
            value={color}
            onChange={(e) => {
              setColor(e.target.value)
              setOffset(0)
            }}
            placeholder="Filter by color (e.g. blue)"
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2">
          <CardHeader
            title={`Indexed Frames (${data?.total ?? 0})`}
            subtitle="Click any frame to inspect telemetry, objects, and correlated events"
          />
          {isLoading ? (
            <div className="p-6 text-sm text-slate-500">Searching frames...</div>
          ) : data && data.items.length > 0 ? (
            <>
              <div className="divide-y divide-slate-100">
                {data.items.map((f) => (
                  <button
                    key={f.frame_id}
                    onClick={() => setSelectedFrameId(f.frame_id)}
                    className={`w-full text-left px-5 py-3.5 hover:bg-slate-50 transition-colors ${
                      selectedFrameId === f.frame_id ? 'bg-sky-50/60' : ''
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-semibold text-slate-900">
                          {f.frame_id}
                        </span>
                        <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                          {f.monitored_zone}
                        </span>
                        <StatusBadge status={f.context_status} />
                      </div>
                      <span className="text-xs text-slate-400">{formatUtc(f.captured_at)}</span>
                    </div>
                    <p className="text-sm text-slate-700 mt-1">{f.raw_description}</p>
                  </button>
                ))}
              </div>
              <div className="px-5 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                <span>
                  Showing {offset + 1}–{Math.min(offset + limit, data.total)} of {data.total}
                </span>
                <div className="flex gap-2">
                  <button
                    disabled={offset === 0}
                    onClick={() => setOffset(Math.max(0, offset - limit))}
                    className="px-3 py-1 rounded border border-slate-300 disabled:opacity-40"
                  >
                    Previous
                  </button>
                  <button
                    disabled={offset + limit >= data.total}
                    onClick={() => setOffset(offset + limit)}
                    className="px-3 py-1 rounded border border-slate-300 disabled:opacity-40"
                  >
                    Next
                  </button>
                </div>
              </div>
            </>
          ) : (
            <EmptyState
              title="No matching frames found"
              description="Adjust your search filters or run a simulation scenario."
            />
          )}
        </Card>

        <Card>
          <CardHeader title="Frame Inspector" subtitle={selectedFrameId ?? 'Select a frame'} />
          <div className="p-5 text-xs space-y-4">
            {detail ? (
              <>
                {typeof detail.extra_metadata?.image_url === 'string' && (
                  <div>
                    <span className="text-slate-500">Extracted CCTV Frame</span>
                    <img
                      src={apiAssetUrl(detail.extra_metadata.image_url)}
                      alt={detail.frame_id}
                      className="mt-1.5 w-full rounded-lg border border-slate-200 object-cover"
                    />
                  </div>
                )}
                <div>
                  <span className="text-slate-500">Description</span>
                  <p className="text-sm text-slate-900 mt-1">{detail.raw_description}</p>
                </div>
                <div>
                  <span className="text-slate-500">Detected Objects</span>
                  <div className="mt-1.5 space-y-1.5">
                    {detail.detected_objects.map((o) => (
                      <div key={o.id} className="p-2.5 rounded bg-slate-50 border border-slate-200">
                        <p className="font-medium text-slate-900">
                          {o.object_type} / {o.category}
                        </p>
                        <p className="text-slate-600 mt-0.5">
                          {[o.color, o.brand, o.model].filter(Boolean).join(' ') || 'No brand/color stated'}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
                <div>
                  <span className="text-slate-500">Telemetry</span>
                  {detail.telemetry ? (
                    <div className="mt-1.5 p-2.5 rounded bg-slate-50 border border-slate-200 space-y-1">
                      <p>Lat/Lon: {detail.telemetry.latitude}, {detail.telemetry.longitude}</p>
                      <p>Altitude: {detail.telemetry.altitude}m | Speed: {detail.telemetry.speed} m/s</p>
                      <p>Status: {detail.telemetry.drone_status}</p>
                    </div>
                  ) : (
                    <p className="mt-1 text-amber-700">Missing telemetry (incomplete_context)</p>
                  )}
                </div>
                <div>
                  <span className="text-slate-500">Related Events & Alerts</span>
                  <p className="mt-1 text-slate-700">
                    Events: {detail.related_event_ids.join(', ') || 'None'}
                  </p>
                  <p className="text-slate-700">
                    Alerts: {detail.related_alert_ids.join(', ') || 'None'}
                  </p>
                </div>
              </>
            ) : (
              <p className="text-slate-500">Click a frame on the left to view full details.</p>
            )}
          </div>
        </Card>
      </div>
    </div>
  )
}
