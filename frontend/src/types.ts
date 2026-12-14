// Shared TypeScript types - mirror the backend Pydantic schemas.

export type RiskLevel = 'Low' | 'Medium' | 'High'

export interface User {
  id: string
  name: string
  email: string
  age: number
  gender: string
  role: 'patient' | 'admin'
  contact_number: string
  created_at: string
}

export interface AuthResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: User
  message: string
}

export interface Factor {
  factor: string
  value: string | number
  impact: string
  note: string
}

export interface Recommendation {
  category: string
  priority: number
  title: string
  detail: string
  rationale: string
}

export interface HabitReport {
  value: string | number
  points: number
  impact: 'positive' | 'neutral' | 'negative'
  note: string
}

export interface LifestyleReport {
  habits: { diet: HabitReport; activity: HabitReport; sleep: HabitReport }
  lifestyle_score: number
  contribution: string
  summary: string
  defaults_applied: boolean
  defaults_note: string
}

export interface Lifestyle {
  diet_type: string
  activity_level: string
  sleep_hours: number
  lifestyle_score: number
  report: LifestyleReport
}

export interface HealthRecord {
  id: string
  created_at: string
  age: number
  weight_kg: number
  height_cm: number
  bmi: number
  glucose: number
  family_history: boolean
  risk_level: RiskLevel
  risk_score: number
  risk_percent: number
  probabilities: Record<string, number>
  factors: Factor[]
  explanation: string
  model_version: string
  used_fallback: boolean
  lifestyle: Lifestyle | null
  recommendations: Recommendation[]
}

export interface SmartAlert {
  id: string
  severity: 'warning' | 'critical'
  message: string
  suggestion: string
  previous_level: RiskLevel
  current_level: RiskLevel
  is_read: boolean
  record_id: string | null
  triggered_at: string
}

export interface PredictResponse {
  record: HealthRecord
  disclaimer: string
  alert: SmartAlert | null
  processing_ms: number
}

export interface HistorySummary {
  total_assessments: number
  trend: string
  latest_risk: RiskLevel | null
  latest_score: number | null
  average_score: number | null
}

export interface ChartPoint {
  date: string
  iso_date: string
  score: number
  level: RiskLevel
  bmi: number
  glucose: number
}

export interface HistoryResponse {
  summary: HistorySummary
  insights: string[]
  records: HealthRecord[]
  chart_data: ChartPoint[]
  message?: string
}

export interface DashboardResponse {
  user_name: string
  summary: HistorySummary
  insights: string[]
  latest_record: HealthRecord | null
  chart_data: ChartPoint[]
  unread_alerts: SmartAlert[]
  top_recommendations: Recommendation[]
}

export interface AlertsResponse {
  unread_count: number
  alerts: SmartAlert[]
}

export interface ModelInfo {
  available: boolean
  algorithm?: string
  accuracy?: number
  macro_f1?: number
  dataset?: string
  usable_records?: number
  label_method?: string
  version?: string
  feature_importances?: Record<string, number>
  limitation?: string
  note?: string
}

// ---------------- admin ----------------
export interface AdminStats {
  users: { total: number; patients: number; active_30d: number }
  assessments: {
    total: number; last_30d: number; fallback_used: number
    risk_distribution: Record<RiskLevel, number>
    avg_risk_score: number | null; avg_bmi: number | null; avg_glucose: number | null
    daily_30d: { date: string; Low: number; Medium: number; High: number }[]
  }
  lifestyle: { diet: Record<string, number>; activity: Record<string, number> }
  alerts: { total: number; unread: number; critical: number }
  system: { cache: string; async_tasks: string; database: string }
}

export interface AIModelInfo {
  id: string; name: string; version: string; algorithm: string
  accuracy: number; macro_f1: number; cv_macro_f1: number | null; is_active: boolean
  registered_at: string; dataset: string | null; usable_records: number | null
  feature_importances: Record<string, number>
  candidates: Record<string, { accuracy: number; macro_f1: number }>
  limitation: string | null
}

export interface SystemSettingRow {
  key: string; value: number; default: number; min: number; max: number
  description: string; updated_at: string | null
}

export interface AdminUserRow {
  id: string; email: string; role: 'patient' | 'admin'; is_active: boolean
  created_at: string; last_login_at: string | null; assessments: number; locked: boolean
}

export interface AuditRow {
  id: string; user_id: string | null; action: string; detail: string
  ip_address: string; created_at: string
}
