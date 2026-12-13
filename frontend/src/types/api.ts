export interface PaginatedResponse<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}

export interface ScenarioSummary {
  scenario_id: string
  name: string
  description: string
  frame_count: number
  highlights: string[]
}

export interface VideoFileInfo {
  filename: string
  size_bytes: number
  fps: number
  total_frames: number
  duration_seconds: number
  width: number
  height: number
  public_url?: string | null
}

export interface TrackedObjectMeta {
  track_id: number
  label: string
  color: string | null
  confidence: number
  moving: boolean
  bbox: [number, number, number, number]
  trail: [number, number][]
}

export interface TrackFrameMeta {
  t: number
  frame_idx: number
  lighting: string
  person_count: number
  vehicle_count: number
  bike_count: number
  objects: TrackedObjectMeta[]
}

export interface VideoTracksResponse {
  filename: string
  fps: number
  duration_seconds: number
  detector: string
  frames: TrackFrameMeta[]
}

export interface ProcessVideoResponse {
  filename: string
  zone: string
  frames_extracted: number
  frames_processed: number
  duplicates_skipped: number
  events_touched: number
  alerts_triggered: number
  frame_ids: string[]
}

export interface SimulationStatus {
  session_id: string | null
  scenario_id: string | null
  scenario_name: string | null
  status: string
  speed_multiplier: number
  current_frame_index: number
  total_frames: number
  current_frame_id: string | null
  current_frame_description: string | null
  current_zone: string | null
  current_altitude: number | null
  current_timestamp: string | null
  last_error: string | null
}

export interface SimulationSession {
  id: string
  drone_id: string
  scenario_id: string
  scenario_name: string
  status: string
  speed_multiplier: number
  current_frame_index: number
  total_frames: number
  started_at: string | null
  ended_at: string | null
  created_at: string
}

export interface DetectedObject {
  id: number
  object_type: string
  category: string
  color: string | null
  brand: string | null
  model: string | null
  confidence: number
  attributes: Record<string, unknown> | null
}

export interface TelemetryRecord {
  id: number
  frame_id: string
  drone_id: string
  timestamp: string
  latitude: number
  longitude: number
  altitude: number
  heading: number
  speed: number
  drone_status: string
  monitored_zone: string
}

export interface FrameSummary {
  frame_id: string
  session_id: string | null
  drone_id: string
  captured_at: string
  source_type: string
  raw_description: string
  monitored_zone: string
  processing_status: string
  context_status: string
  perception_confidence: number
  indexed_summary: string
  detected_objects: DetectedObject[]
}

export interface FrameDetail extends FrameSummary {
  telemetry: TelemetryRecord | null
  related_event_ids: string[]
  related_alert_ids: string[]
  extra_metadata: Record<string, unknown> | null
}

export interface SecurityEvent {
  event_id: string
  event_type: string
  entity_key: string
  title: string
  summary: string
  primary_zone: string
  zones_visited: string[]
  status: string
  severity_hint: string
  confidence: number
  observation_count: number
  start_time: string
  end_time: string
  supporting_frame_ids: string[]
}

export interface SecurityAlert {
  alert_id: string
  rule_id: string
  title: string
  description: string
  severity: 'high' | 'medium' | 'info' | string
  status: 'active' | 'acknowledged' | 'resolved' | string
  location: string
  reason: string
  related_event_ids: string[]
  supporting_frame_ids: string[]
  triggered_at: string
  acknowledged_at: string | null
  resolved_at: string | null
}

export interface AlertRule {
  rule_id: string
  name: string
  description: string
  rule_type: string
  severity: string
  enabled: boolean
  parameters: Record<string, unknown>
}

export interface AnalyticsOverview {
  total_frames: number
  total_events: number
  vehicles_detected: number
  persons_detected: number
  active_alerts: number
  high_priority_incidents: number
  incomplete_context_frames: number
  zone_distribution: Record<string, number>
  object_distribution: Record<string, number>
}

export interface ActivityBucket {
  label: string
  frames: number
  events: number
  alerts: number
}

export interface VehicleActivity {
  entity_key: string
  category: string
  color: string | null
  brand: string | null
  model: string | null
  observation_count: number
  zones_visited: string[]
  first_seen: string
  last_seen: string
}

export interface AlertAnalytics {
  total_alerts: number
  by_severity: Record<string, number>
  by_status: Record<string, number>
  by_rule: Record<string, number>
}

export interface AssistantChatResponse {
  answer: string
  tools_used: string[]
  supporting_frame_ids: string[]
  supporting_event_ids: string[]
  evidence_count: number
  used_llm: boolean
}

export interface AssistantMessage {
  id: number
  session_id: string
  role: 'user' | 'assistant' | string
  content: string
  tools_used: string[]
  supporting_frame_ids: string[]
  supporting_event_ids: string[]
  created_at: string
}

export interface DailySummary {
  date: string
  sufficient_data: boolean
  data_limitation_note: string | null
  total_frames: number
  vehicles_observed: number
  persons_observed: number
  significant_activities: string[]
  security_alerts_count: number
  repeated_vehicle_observations: string[]
  unusual_events: string[]
  narrative_summary: string
  supporting_event_ids: string[]
}
