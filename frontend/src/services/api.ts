import type {
  ActivityBucket,
  AlertAnalytics,
  AlertRule,
  AnalyticsOverview,
  AssistantChatResponse,
  AssistantMessage,
  DailySummary,
  FrameDetail,
  FrameSummary,
  PaginatedResponse,
  ProcessVideoResponse,
  ScenarioSummary,
  SecurityAlert,
  SecurityEvent,
  SimulationSession,
  SimulationStatus,
  VehicleActivity,
  VideoFileInfo,
  VideoTracksResponse,
} from '../types/api'

const BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1'

export function apiAssetUrl(apiPath: string): string {
  if (BASE_URL.startsWith('http')) {
    const origin = BASE_URL.replace(/\/api\/v1\/?$/, '')
    return `${origin}${apiPath.startsWith('/') ? apiPath : `/${apiPath}`}`
  }
  return apiPath
}

export async function checkBackendReady(timeoutMs = 5000): Promise<boolean> {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), timeoutMs)
  try {
    const res = await fetch(`${BASE_URL}/health/ready`, { signal: controller.signal })
    return res.ok
  } catch {
    return false
  } finally {
    window.clearTimeout(timer)
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  })
  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (body?.error?.message) message = body.error.message
    } catch {
      // ignore non-json body
    }
    throw new Error(message)
  }
  return res.json() as Promise<T>
}

function qs(params: Record<string, string | number | undefined | null>): string {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') {
      sp.set(k, String(v))
    }
  }
  const str = sp.toString()
  return str ? `?${str}` : ''
}

export const api = {
  // Simulation
  getScenarios: () => request<ScenarioSummary[]>('/simulation/scenarios'),
  getSimulationStatus: () => request<SimulationStatus>('/simulation/status'),
  getSimulationSessions: () => request<SimulationSession[]>('/simulation/sessions'),
  startSimulation: (scenario_id: string, speed_multiplier: number) =>
    request<SimulationStatus>('/simulation/start', {
      method: 'POST',
      body: JSON.stringify({ scenario_id, speed_multiplier }),
    }),
  pauseSimulation: () => request<SimulationStatus>('/simulation/pause', { method: 'POST' }),
  resumeSimulation: () => request<SimulationStatus>('/simulation/resume', { method: 'POST' }),
  stopSimulation: () => request<SimulationStatus>('/simulation/stop', { method: 'POST' }),
  resetSimulation: () => request<SimulationStatus>('/simulation/reset?clear_data=true', { method: 'POST' }),
  replaySimulation: (speed_multiplier?: number) =>
    request<SimulationStatus>(`/simulation/replay${qs({ speed_multiplier })}`, { method: 'POST' }),

  // Frames
  searchFrames: (params: Record<string, string | number | undefined>) =>
    request<PaginatedResponse<FrameSummary>>(`/frames/search${qs(params)}`),
  getFrameDetail: (frameId: string) => request<FrameDetail>(`/frames/${encodeURIComponent(frameId)}`),

  // Events
  listEvents: (params: Record<string, string | number | undefined>) =>
    request<PaginatedResponse<SecurityEvent>>(`/events${qs(params)}`),
  getEventTimeline: (limit = 50) => request<SecurityEvent[]>(`/events/timeline?limit=${limit}`),

  // Alerts & Rules
  listAlerts: (params: Record<string, string | number | undefined>) =>
    request<PaginatedResponse<SecurityAlert>>(`/alerts${qs(params)}`),
  acknowledgeAlert: (alertId: string) =>
    request<SecurityAlert>(`/alerts/${encodeURIComponent(alertId)}/acknowledge`, { method: 'PATCH' }),
  resolveAlert: (alertId: string) =>
    request<SecurityAlert>(`/alerts/${encodeURIComponent(alertId)}/resolve`, { method: 'PATCH' }),
  listRules: () => request<AlertRule[]>('/alerts/rules'),
  updateRule: (ruleId: string, body: { enabled?: boolean; severity?: string; parameters?: Record<string, unknown> }) =>
    request<AlertRule>(`/alerts/rules/${encodeURIComponent(ruleId)}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),

  // Analytics & Summary
  getOverview: () => request<AnalyticsOverview>('/analytics/overview'),
  getActivityByZone: () => request<ActivityBucket[]>('/analytics/activity'),
  getVehicleActivity: () => request<VehicleActivity[]>('/analytics/vehicles'),
  getAlertAnalytics: () => request<AlertAnalytics>('/analytics/alerts'),
  getDailySummary: () => request<DailySummary>('/summary/daily'),

  // Footage
  listFootageVideos: () => request<VideoFileInfo[]>('/footage/videos'),
  getFootageTracks: (filename: string) =>
    request<VideoTracksResponse>(`/footage/tracks/${encodeURIComponent(filename)}`),
  processFootageVideo: (body: {
    filename: string
    zone: string
    sample_interval_seconds: number
    max_frames: number
  }) =>
    request<ProcessVideoResponse>('/footage/process', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  // Assistant
  chatAssistant: (query: string, session_id = 'default') =>
    request<AssistantChatResponse>('/assistant/chat', {
      method: 'POST',
      body: JSON.stringify({ query, session_id }),
    }),
  getAssistantHistory: (session_id = 'default') =>
    request<AssistantMessage[]>(`/assistant/history${qs({ session_id })}`),
}
