import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Film, Pause, Play, RotateCcw, Square } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Card, CardHeader, EmptyState, StatusBadge, formatUtc } from '../components/ui'
import { TrackedVideoPlayer } from '../components/TrackedVideoPlayer'
import { api, apiAssetUrl } from '../services/api'

const ZONES = ['Main Gate', 'Parking Area', 'Warehouse', 'Garage', 'Boundary Area', 'Loading Zone']

export function LiveMonitoringPage() {
  const qc = useQueryClient()
  const [scenarioId, setScenarioId] = useState('full_day_patrol')
  const [speed, setSpeed] = useState(1.5)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [selectedVideo, setSelectedVideo] = useState('')
  const [videoZone, setVideoZone] = useState('Main Gate')
  const [videoInterval, setVideoInterval] = useState(2)
  const [videoMaxFrames, setVideoMaxFrames] = useState(5)
  const [videoResult, setVideoResult] = useState<string | null>(null)
  const [streamMode, setStreamMode] = useState<'annotated' | 'raw'>('annotated')
  const [frameScope, setFrameScope] = useState<'video' | 'all'>('video')

  const { data: scenarios } = useQuery({
    queryKey: ['scenarios'],
    queryFn: api.getScenarios,
  })
  const { data: videos } = useQuery({
    queryKey: ['footage-videos'],
    queryFn: api.listFootageVideos,
  })
  const { data: tracksData } = useQuery({
    queryKey: ['footage-tracks', selectedVideo],
    queryFn: () => api.getFootageTracks(selectedVideo),
    enabled: Boolean(selectedVideo),
    staleTime: Infinity,
  })

  useEffect(() => {
    if (!selectedVideo && videos && videos.length > 0) {
      setSelectedVideo(videos[0].filename)
    }
  }, [videos, selectedVideo])
  const { data: status } = useQuery({
    queryKey: ['simulation-status'],
    queryFn: api.getSimulationStatus,
    refetchInterval: 1000,
  })
  const activeVideoFilter =
    frameScope === 'video' && selectedVideo && status?.status !== 'running' ? selectedVideo : undefined

  const { data: recentFrames } = useQuery({
    queryKey: ['live-frames', activeVideoFilter ?? 'all'],
    queryFn: () => api.searchFrames({ limit: 8, q: activeVideoFilter }),
    refetchInterval: 1500,
  })

  const invalidateAll = () => {
    qc.invalidateQueries({ queryKey: ['simulation-status'] })
    qc.invalidateQueries({ queryKey: ['live-frames'] })
    qc.invalidateQueries({ queryKey: ['overview'] })
    qc.invalidateQueries({ queryKey: ['recent-events'] })
    qc.invalidateQueries({ queryKey: ['recent-alerts'] })
  }

  const runAction = useMutation({
    mutationFn: async (fn: () => Promise<unknown>) => {
      setErrorMsg(null)
      return fn()
    },
    onSuccess: invalidateAll,
    onError: (err: Error) => setErrorMsg(err.message),
  })

  const processVideoMut = useMutation({
    mutationFn: () =>
      api.processFootageVideo({
        filename: selectedVideo,
        zone: videoZone,
        sample_interval_seconds: videoInterval,
        max_frames: videoMaxFrames,
      }),
    onSuccess: (res) => {
      setErrorMsg(null)
      setVideoResult(
        `Processed ${res.frames_processed} new frame(s) from ${res.filename} in ${res.zone} ` +
          `(${res.duplicates_skipped} skipped, ${res.events_touched} event(s), ${res.alerts_triggered} alert(s)).`
      )
      invalidateAll()
    },
    onError: (err: Error) => setErrorMsg(err.message),
  })

  const simState = status?.status ?? 'idle'

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Live & CCTV</h1>
          <p className="text-sm text-slate-500">Run simulated drone patrols or analyze MP4 CCTV footage.</p>
        </div>
        <Link
          to="/frames"
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          Frame Explorer <ArrowRight className="w-3.5 h-3.5" />
        </Link>
      </div>

      {errorMsg && (
        <div className="px-4 py-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      <Card>
        <CardHeader
          title="Simulation Controls"
          subtitle="Select a patrol scenario and playback speed"
          action={<StatusBadge status={simState} />}
        />
        <div className="p-5 grid grid-cols-1 lg:grid-cols-3 gap-5 items-end">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">Scenario</label>
            <select
              value={scenarioId}
              onChange={(e) => setScenarioId(e.target.value)}
              disabled={simState === 'running' || simState === 'paused'}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white disabled:bg-slate-100"
            >
              {(scenarios ?? []).map((s) => (
                <option key={s.scenario_id} value={s.scenario_id}>
                  {s.name} ({s.frame_count} frames)
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">
              Speed Multiplier ({speed}x)
            </label>
            <input
              type="range"
              min={0.5}
              max={5}
              step={0.5}
              value={speed}
              onChange={(e) => setSpeed(Number(e.target.value))}
              className="w-full accent-slate-900"
            />
          </div>

          <div className="flex flex-wrap gap-2">
            {(simState === 'idle' || simState === 'completed' || simState === 'stopped' || simState === 'failed') && (
              <button
                onClick={() => runAction.mutate(() => api.startSimulation(scenarioId, speed))}
                disabled={runAction.isPending}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 disabled:opacity-50"
              >
                <Play className="w-4 h-4" /> Start
              </button>
            )}
            {simState === 'running' && (
              <button
                onClick={() => runAction.mutate(() => api.pauseSimulation())}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-amber-600 text-white text-sm font-medium hover:bg-amber-700"
              >
                <Pause className="w-4 h-4" /> Pause
              </button>
            )}
            {simState === 'paused' && (
              <button
                onClick={() => runAction.mutate(() => api.resumeSimulation())}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-600 text-white text-sm font-medium hover:bg-emerald-700"
              >
                <Play className="w-4 h-4" /> Resume
              </button>
            )}
            {(simState === 'running' || simState === 'paused') && (
              <button
                onClick={() => runAction.mutate(() => api.stopSimulation())}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50"
              >
                <Square className="w-4 h-4" /> Stop
              </button>
            )}
            <button
              onClick={() => runAction.mutate(() => api.resetSimulation())}
              disabled={runAction.isPending}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50"
            >
              <RotateCcw className="w-4 h-4" /> Reset
            </button>
          </div>
        </div>
      </Card>

      <Card>
        <CardHeader
          title="Real CCTV Footage Processor (OpenCV + Groq AI)"
          subtitle="Extract frames from MP4 footage in footage/, run OpenCV detection, and ingest into the pipeline"
        />
        <div className="p-5 space-y-4">
          {videos && videos.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-5 gap-4 items-end">
              <div className="md:col-span-2">
                <label className="block text-xs font-medium text-slate-700 mb-1.5">Video File</label>
                <select
                  value={selectedVideo}
                  onChange={(e) => setSelectedVideo(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                >
                  {videos.map((v) => (
                    <option key={v.filename} value={v.filename}>
                      {v.filename} ({v.duration_seconds}s, {v.width}x{v.height})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1.5">Zone</label>
                <select
                  value={videoZone}
                  onChange={(e) => setVideoZone(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                >
                  {ZONES.map((z) => (
                    <option key={z} value={z}>
                      {z}
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1.5">Interval (s)</label>
                  <input
                    type="number"
                    min={0.5}
                    max={10}
                    step={0.5}
                    value={videoInterval}
                    onChange={(e) => setVideoInterval(Number(e.target.value))}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1.5">Max Frames</label>
                  <input
                    type="number"
                    min={1}
                    max={20}
                    value={videoMaxFrames}
                    onChange={(e) => setVideoMaxFrames(Number(e.target.value))}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                  />
                </div>
              </div>
              <div>
                <button
                  onClick={() => processVideoMut.mutate()}
                  disabled={!selectedVideo || processVideoMut.isPending}
                  className="w-full inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-lg bg-sky-600 text-white text-sm font-medium hover:bg-sky-700 disabled:opacity-50"
                >
                  <Film className="w-4 h-4" />
                  {processVideoMut.isPending ? 'Processing...' : 'Analyze Footage'}
                </button>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">No MP4/AVI/MOV files found in footage directory.</p>
          )}
          {videoResult && (
            <div className="px-4 py-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">
              {videoResult}
            </div>
          )}
          {selectedVideo && (
            <div className="pt-2 space-y-2">
              <div className="flex items-center justify-between">
                <p className="text-xs font-medium text-slate-700">
                  CCTV Feed: <span className="font-mono">{selectedVideo}</span>
                </p>
                <div className="inline-flex rounded-lg border border-slate-200 p-0.5 bg-slate-100 text-xs">
                  <button
                    onClick={() => setStreamMode('annotated')}
                    className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                      streamMode === 'annotated' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600'
                    }`}
                  >
                    OpenCV Tracking
                  </button>
                  <button
                    onClick={() => setStreamMode('raw')}
                    className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                      streamMode === 'raw' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600'
                    }`}
                  >
                    Original Video
                  </button>
                </div>
              </div>
              <TrackedVideoPlayer
                src={
                  videos?.find((v) => v.filename === selectedVideo)?.public_url ||
                  apiAssetUrl(`/api/v1/footage/stream/${encodeURIComponent(selectedVideo)}`)
                }
                zone={videoZone}
                tracks={tracksData}
                showOverlay={streamMode === 'annotated'}
              />
            </div>
          )}
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2">
          <CardHeader title="Current Frame Feed" subtitle="Latest simulated observation processed by backend" />
          <div className="p-5">
            {status?.current_frame_id ? (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs px-2.5 py-1 rounded bg-slate-100 text-slate-800 font-semibold">
                    Frame {status.current_frame_id}
                  </span>
                  <span className="text-xs text-slate-500">{formatUtc(status.current_timestamp)}</span>
                </div>
                <div className="p-4 rounded-lg bg-slate-900 text-slate-100 text-sm leading-relaxed">
                  {status.current_frame_description}
                </div>
                <div className="grid grid-cols-3 gap-4 text-xs">
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                    <span className="text-slate-500">Monitored Zone</span>
                    <p className="font-semibold text-slate-900 mt-1">{status.current_zone ?? '—'}</p>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                    <span className="text-slate-500">Drone Altitude</span>
                    <p className="font-semibold text-slate-900 mt-1">
                      {status.current_altitude !== null ? `${status.current_altitude} m` : '—'}
                    </p>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                    <span className="text-slate-500">Progress</span>
                    <p className="font-semibold text-slate-900 mt-1">
                      {status.current_frame_index} / {status.total_frames}
                    </p>
                  </div>
                </div>
              </div>
            ) : (
              <EmptyState
                title="Simulation Idle"
                description="Click Start above to stream simulated drone frames and telemetry."
              />
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Scenario Highlights" subtitle={scenarioId} />
          <div className="p-5">
            <ul className="space-y-2 text-xs text-slate-600">
              {(scenarios?.find((s) => s.scenario_id === scenarioId)?.highlights ?? []).map((h) => (
                <li key={h} className="flex items-start gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-sky-600 mt-1.5 shrink-0" />
                  <span>{h}</span>
                </li>
              ))}
            </ul>
          </div>
        </Card>
      </div>

      <Card>
        <CardHeader
          title="Recent Processed Observations"
          subtitle={
            activeVideoFilter
              ? `Indexed frames for ${activeVideoFilter}`
              : 'Live feed from all indexed frames'
          }
          action={
            selectedVideo && (
              <div className="inline-flex rounded-lg border border-slate-200 p-0.5 bg-slate-100 text-xs">
                <button
                  onClick={() => setFrameScope('video')}
                  className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                    frameScope === 'video' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600'
                  }`}
                >
                  Selected Video
                </button>
                <button
                  onClick={() => setFrameScope('all')}
                  className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                    frameScope === 'all' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600'
                  }`}
                >
                  All Frames
                </button>
              </div>
            )
          }
        />
        <div className="divide-y divide-slate-100">
          {recentFrames && recentFrames.items.length > 0 ? (
            recentFrames.items.map((f) => (
              <div key={f.frame_id} className="px-5 py-3 flex items-center justify-between gap-4">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-slate-900">{f.frame_id}</span>
                    <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                      {f.monitored_zone}
                    </span>
                    <StatusBadge status={f.context_status} />
                  </div>
                  <p className="text-sm text-slate-700 mt-1 truncate">{f.raw_description}</p>
                </div>
                <span className="text-xs text-slate-400 shrink-0">{formatUtc(f.captured_at)}</span>
              </div>
            ))
          ) : (
            <EmptyState
              title="No frames processed yet"
              description="Processed frames will appear here in real time."
            />
          )}
        </div>
      </Card>
    </div>
  )
}
