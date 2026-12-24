import { apiRequest, downloadFromApi } from './client'

export interface GrowthClass {
  id: string
  name: string
  grade_name: string
  class_no: number | null
}

export interface GrowthRecord {
  id: string
  record_type: string
  record_type_label: string
  title: string
  issuer: string
  issued_on: string | null
  expires_on: string | null
  certificate_no: string
  credit_hours: number
  verification_status: string
  verification_status_label: string
  reminder_enabled: boolean
  evidence_summary: string
  description: string
  tags: string[]
  local_path: string | null
  days_to_expiry: number | null
  is_expired: boolean
  created_at: string
  updated_at: string
}

export interface GrowthRecordPayload {
  record_type?: string
  title?: string
  issuer?: string
  issued_on?: string | null
  expires_on?: string | null
  certificate_no?: string
  credit_hours?: number
  verification_status?: string
  reminder_enabled?: boolean
  evidence_summary?: string
  description?: string
  tags?: string[]
  local_path?: string | null
}

export interface GrowthReminder {
  record_id: string
  kind: string
  kind_label: string
  title: string
  expires_on: string
  days_left: number
  level: string
  message: string
}

export interface GrowthOverview {
  record_count: number
  certificate_count: number
  honor_count: number
  training_count: number
  observation_count: number
  open_class_count: number
  research_count: number
  pending_verification_count: number
  evidence_gap_count: number
  activity_count: number
  reflection_count: number
  summary_count: number
  last_updated_at: string | null
  ai_available: boolean
  reminders: GrowthReminder[]
  recent_records: GrowthRecord[]
  classes: GrowthClass[]
}

export interface ActivityImage {
  id: string
  activity_id: string
  filename: string
  caption: string
  content_type: string
  size_bytes: number
  url: string
  created_at: string
}

export interface EducationActivity {
  id: string
  title: string
  activity_type: string
  activity_type_label: string
  role: string
  activity_date: string
  location: string
  participant_scope: string
  description: string
  outcome: string
  tags: string[]
  images: ActivityImage[]
  image_count: number
  created_at: string
  updated_at: string
}

export interface EducationActivityPayload {
  title?: string
  activity_type?: string
  role?: string
  activity_date?: string | null
  location?: string
  participant_scope?: string
  description?: string
  outcome?: string
  tags?: string[]
}

export interface AfterClassReflection {
  id: string
  class_id: string | null
  class_name: string | null
  lesson_plan_id: string | null
  lesson_title: string
  reflection_date: string
  smooth: string
  blocker: string
  next_adjustment: string
  created_at: string
  updated_at: string
}

export interface AfterClassReflectionPayload {
  class_id?: string | null
  lesson_plan_id?: string | null
  lesson_title?: string
  reflection_date?: string | null
  smooth?: string
  blocker?: string
  next_adjustment?: string
}

export interface SummaryEvidence {
  id: string
  section_key: string
  section_keys: string[]
  source_type: string
  source_type_label: string
  source_id: string
  occurred_on: string | null
  title: string
  excerpt: string
  route: string
}

export interface WorkSummarySection {
  id: string
  section_key: string
  title: string
  content: string
  sort_order: number
  source_kind: string
  ai_draft: boolean
  evidence: SummaryEvidence[]
}

export interface SummaryVersion {
  id: string
  version_no: number
  title: string
  note: string
  created_at: string
}

export interface WorkSummary {
  id: string
  title: string
  period_type: string
  period_type_label: string
  period_start: string
  period_end: string
  period_label: string
  status: string
  status_label: string
  is_sufficient: boolean
  message: string
  source_count: number
  version_no: number
  use_ai: boolean
  ai_polished: boolean
  ai_available: boolean
  generated_at: string
  created_at: string
  updated_at: string
}

export interface WorkSummaryDetail extends WorkSummary {
  stats: Record<string, number>
  sections: WorkSummarySection[]
  versions: SummaryVersion[]
}

export interface SummaryGeneratePayload {
  period_type: string
  period_start?: string | null
  period_end?: string | null
  title?: string | null
}

export interface SummaryUpdatePayload {
  title?: string
  status?: string
  version_note?: string
  sections?: Array<{ section_key: string; content: string }>
}

export interface SummaryPolishResult {
  detail: WorkSummaryDetail
  message: string
}

function withQuery(path: string, params: Record<string, string | undefined>): string {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') {
      query.set(key, value)
    }
  }
  const suffix = query.toString()
  return suffix ? `${path}?${suffix}` : path
}

export function fetchGrowthOverview(): Promise<GrowthOverview> {
  return apiRequest<GrowthOverview>('/growth/overview')
}

export function fetchGrowthRecords(
  options: { recordType?: string; verificationStatus?: string; search?: string } = {},
): Promise<GrowthRecord[]> {
  return apiRequest<GrowthRecord[]>(
    withQuery('/growth/records', {
      record_type: options.recordType,
      verification_status: options.verificationStatus,
      search: options.search?.trim(),
    }),
  )
}

export function createGrowthRecord(payload: GrowthRecordPayload): Promise<GrowthRecord> {
  return apiRequest<GrowthRecord>('/growth/records', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateGrowthRecord(
  recordId: string,
  payload: GrowthRecordPayload,
): Promise<GrowthRecord> {
  return apiRequest<GrowthRecord>(`/growth/records/${encodeURIComponent(recordId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteGrowthRecord(recordId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/growth/records/${encodeURIComponent(recordId)}`, {
    method: 'DELETE',
  })
}

export function fetchGrowthReminders(): Promise<GrowthReminder[]> {
  return apiRequest<GrowthReminder[]>('/growth/reminders')
}

export function fetchActivities(search = ''): Promise<EducationActivity[]> {
  return apiRequest<EducationActivity[]>(
    withQuery('/growth/activities', { search: search.trim() }),
  )
}

export function createActivity(payload: EducationActivityPayload): Promise<EducationActivity> {
  return apiRequest<EducationActivity>('/growth/activities', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateActivity(
  activityId: string,
  payload: EducationActivityPayload,
): Promise<EducationActivity> {
  return apiRequest<EducationActivity>(`/growth/activities/${encodeURIComponent(activityId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteActivity(activityId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/growth/activities/${encodeURIComponent(activityId)}`, {
    method: 'DELETE',
  })
}

export function uploadActivityImage(
  activityId: string,
  file: File,
  caption = '',
): Promise<ActivityImage> {
  const path = withQuery(`/growth/activities/${encodeURIComponent(activityId)}/images`, {
    filename: file.name,
    caption: caption.trim(),
  })
  return apiRequest<ActivityImage>(path, {
    method: 'POST',
    body: file,
    headers: {
      'Content-Type': file.type || 'image/jpeg',
    },
  })
}

export function deleteActivityImage(
  activityId: string,
  imageId: string,
): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(
    `/growth/activities/${encodeURIComponent(activityId)}/images/${encodeURIComponent(imageId)}`,
    { method: 'DELETE' },
  )
}

export function fetchReflections(): Promise<AfterClassReflection[]> {
  return apiRequest<AfterClassReflection[]>('/growth/reflections')
}

export function createReflection(
  payload: AfterClassReflectionPayload,
): Promise<AfterClassReflection> {
  return apiRequest<AfterClassReflection>('/growth/reflections', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateReflection(
  reflectionId: string,
  payload: AfterClassReflectionPayload,
): Promise<AfterClassReflection> {
  return apiRequest<AfterClassReflection>(
    `/growth/reflections/${encodeURIComponent(reflectionId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(payload),
    },
  )
}

export function deleteReflection(reflectionId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/growth/reflections/${encodeURIComponent(reflectionId)}`, {
    method: 'DELETE',
  })
}

export function fetchSummaries(): Promise<WorkSummary[]> {
  return apiRequest<WorkSummary[]>('/growth/summaries')
}

export function generateSummary(payload: SummaryGeneratePayload): Promise<WorkSummaryDetail> {
  return apiRequest<WorkSummaryDetail>('/growth/summaries', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchSummaryDetail(summaryId: string): Promise<WorkSummaryDetail> {
  return apiRequest<WorkSummaryDetail>(`/growth/summaries/${encodeURIComponent(summaryId)}`)
}

export function updateSummary(
  summaryId: string,
  payload: SummaryUpdatePayload,
): Promise<WorkSummaryDetail> {
  return apiRequest<WorkSummaryDetail>(`/growth/summaries/${encodeURIComponent(summaryId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteSummary(summaryId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/growth/summaries/${encodeURIComponent(summaryId)}`, {
    method: 'DELETE',
  })
}

export function polishSummary(summaryId: string): Promise<SummaryPolishResult> {
  return apiRequest<SummaryPolishResult>(
    `/growth/summaries/${encodeURIComponent(summaryId)}/polish`,
    { method: 'POST' },
  )
}

export function exportSummary(
  summaryId: string,
  format: 'docx' | 'pdf',
): Promise<string> {
  return downloadFromApi(
    `/growth/summaries/${encodeURIComponent(summaryId)}/export?format=${format}`,
    `工作总结.${format}`,
  )
}
