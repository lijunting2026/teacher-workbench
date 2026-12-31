import { apiRequest, downloadFromApi } from './client'

export interface ApplicationSection {
  id: string
  project_id: string
  section_type: string
  section_type_label: string
  title: string
  content: string
  sort_order: number
  enabled: boolean
  material_count: number
  updated_at: string
}

export interface ApplicationCriterion {
  id: string
  project_id: string
  criterion_code: string
  category: string
  title: string
  requirement_text: string
  hard_requirement: boolean
  source_title: string
  source_locator: string
  sort_order: number
  material_count: number
  included_material_count: number
  covered: boolean
  updated_at: string
}

export interface ApplicationMaterial {
  id: string
  project_id: string
  criterion_id: string | null
  criterion_title: string
  section_id: string | null
  section_title: string
  title: string
  material_type: string
  material_type_label: string
  description: string
  evidence_date: string | null
  source_note: string
  included: boolean
  sort_order: number
  updated_at: string
}

export interface ApplicationGap {
  id: string
  project_id: string
  criterion_id: string | null
  criterion_title: string
  gap_type: string
  gap_type_label: string
  source: string
  source_label: string
  severity: string
  severity_label: string
  title: string
  detail: string
  suggested_action: string
  due_date: string | null
  status: string
  status_label: string
  resolved_at: string | null
  sort_order: number
  created_at: string
  updated_at: string
}

export interface ApplicationSnapshot {
  id: string
  project_id: string
  version: number
  label: string
  trigger: string
  trigger_label: string
  criteria_count: number
  material_count: number
  gap_count: number
  completeness_percent: number | null
  created_at: string
}

export interface ApplicationMetrics {
  criteria_count: number
  covered_criteria_count: number
  completeness_percent: number | null
  material_count: number
  included_material_count: number
  section_count: number
  section_filled_count: number
  open_gap_count: number
  blocking_open_gap_count: number
  message: string
}

export interface ApplicationProject {
  id: string
  project_type: string
  project_type_label: string
  name: string
  cutoff_date: string | null
  days_to_cutoff: number | null
  status: string
  status_label: string
  applicant_name: string
  notes: string
  completeness_percent: number | null
  criteria_count: number
  material_count: number
  open_gap_count: number
  snapshot_count: number
  created_at: string
  updated_at: string
}

export interface ApplicationProjectDetail extends ApplicationProject {
  sections: ApplicationSection[]
  criteria: ApplicationCriterion[]
  materials: ApplicationMaterial[]
  gaps: ApplicationGap[]
  snapshots: ApplicationSnapshot[]
  metrics: ApplicationMetrics
}

export interface ApplicationOverview {
  project_count: number
  active_project_count: number
  archived_project_count: number
  open_gap_count: number
  blocking_gap_count: number
  material_count: number
  current_project: ApplicationProject | null
  projects: ApplicationProject[]
}

export interface PreviewTocItem {
  title: string
  page_no: number
}

export interface PreviewPage {
  page_no: number
  section_type: string
  title: string
  lines: string[]
}

export interface ApplicationPreview {
  project_id: string
  project_name: string
  page_count: number
  toc: PreviewTocItem[]
  pages: PreviewPage[]
  completeness_percent: number | null
  open_gap_count: number
}

export interface ApplicationProjectPayload {
  name?: string
  project_type?: string
  cutoff_date?: string | null
  status?: string
  applicant_name?: string
  notes?: string
}

export interface ApplicationSectionPayload {
  section_type?: string
  title?: string
  content?: string
  enabled?: boolean
  sort_order?: number
}

export interface ApplicationCriterionPayload {
  criterion_code?: string
  category?: string
  title?: string
  requirement_text?: string
  hard_requirement?: boolean
  source_title?: string
  source_locator?: string
  sort_order?: number
}

export interface ApplicationMaterialPayload {
  criterion_id?: string | null
  section_id?: string | null
  title?: string
  material_type?: string
  description?: string
  evidence_date?: string | null
  source_note?: string
  included?: boolean
  sort_order?: number
}

export interface ApplicationGapPayload {
  criterion_id?: string | null
  gap_type?: string
  severity?: string
  title?: string
  detail?: string
  suggested_action?: string
  due_date?: string | null
  status?: string
  sort_order?: number
}

function query(format: string): string {
  return `?format=${encodeURIComponent(format)}`
}

export function fetchApplicationOverview(): Promise<ApplicationOverview> {
  return apiRequest<ApplicationOverview>('/application/overview')
}

export function fetchApplicationProjects(): Promise<ApplicationProject[]> {
  return apiRequest<ApplicationProject[]>('/application/projects')
}

export function fetchApplicationProject(projectId: string): Promise<ApplicationProjectDetail> {
  return apiRequest<ApplicationProjectDetail>(`/application/projects/${projectId}`)
}

export function createApplicationProject(
  payload: ApplicationProjectPayload,
): Promise<ApplicationProjectDetail> {
  return apiRequest<ApplicationProjectDetail>('/application/projects', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateApplicationProject(
  projectId: string,
  payload: ApplicationProjectPayload,
): Promise<ApplicationProjectDetail> {
  return apiRequest<ApplicationProjectDetail>(`/application/projects/${projectId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteApplicationProject(projectId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/application/projects/${projectId}`, {
    method: 'DELETE',
  })
}

export function duplicateApplicationProject(
  projectId: string,
): Promise<ApplicationProjectDetail> {
  return apiRequest<ApplicationProjectDetail>(`/application/projects/${projectId}/duplicate`, {
    method: 'POST',
  })
}

export function createApplicationSection(
  projectId: string,
  payload: ApplicationSectionPayload,
): Promise<ApplicationSection> {
  return apiRequest<ApplicationSection>(`/application/projects/${projectId}/sections`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateApplicationSection(
  sectionId: string,
  payload: ApplicationSectionPayload,
): Promise<ApplicationSection> {
  return apiRequest<ApplicationSection>(`/application/sections/${sectionId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteApplicationSection(sectionId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/application/sections/${sectionId}`, {
    method: 'DELETE',
  })
}

export function reorderApplicationSections(
  projectId: string,
  sectionIds: string[],
): Promise<ApplicationProjectDetail> {
  return apiRequest<ApplicationProjectDetail>(
    `/application/projects/${projectId}/sections/reorder`,
    {
      method: 'POST',
      body: JSON.stringify({ section_ids: sectionIds }),
    },
  )
}

export function createApplicationCriterion(
  projectId: string,
  payload: ApplicationCriterionPayload,
): Promise<ApplicationCriterion> {
  return apiRequest<ApplicationCriterion>(`/application/projects/${projectId}/criteria`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateApplicationCriterion(
  criterionId: string,
  payload: ApplicationCriterionPayload,
): Promise<ApplicationCriterion> {
  return apiRequest<ApplicationCriterion>(`/application/criteria/${criterionId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteApplicationCriterion(
  criterionId: string,
): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/application/criteria/${criterionId}`, {
    method: 'DELETE',
  })
}

export function createApplicationMaterial(
  projectId: string,
  payload: ApplicationMaterialPayload,
): Promise<ApplicationMaterial> {
  return apiRequest<ApplicationMaterial>(`/application/projects/${projectId}/materials`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateApplicationMaterial(
  materialId: string,
  payload: ApplicationMaterialPayload,
): Promise<ApplicationMaterial> {
  return apiRequest<ApplicationMaterial>(`/application/materials/${materialId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteApplicationMaterial(materialId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/application/materials/${materialId}`, {
    method: 'DELETE',
  })
}

export function createApplicationGap(
  projectId: string,
  payload: ApplicationGapPayload,
): Promise<ApplicationGap> {
  return apiRequest<ApplicationGap>(`/application/projects/${projectId}/gaps`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateApplicationGap(
  gapId: string,
  payload: ApplicationGapPayload,
): Promise<ApplicationGap> {
  return apiRequest<ApplicationGap>(`/application/gaps/${gapId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteApplicationGap(gapId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/application/gaps/${gapId}`, {
    method: 'DELETE',
  })
}

export function refreshApplicationGaps(projectId: string): Promise<ApplicationProjectDetail> {
  return apiRequest<ApplicationProjectDetail>(
    `/application/projects/${projectId}/gaps/refresh`,
    { method: 'POST' },
  )
}

export function fetchApplicationSnapshots(projectId: string): Promise<ApplicationSnapshot[]> {
  return apiRequest<ApplicationSnapshot[]>(`/application/projects/${projectId}/snapshots`)
}

export function createApplicationSnapshot(
  projectId: string,
  label: string,
): Promise<ApplicationSnapshot> {
  return apiRequest<ApplicationSnapshot>(`/application/projects/${projectId}/snapshots`, {
    method: 'POST',
    body: JSON.stringify({ label }),
  })
}

export function restoreApplicationSnapshot(
  projectId: string,
  snapshotId: string,
): Promise<ApplicationProjectDetail> {
  return apiRequest<ApplicationProjectDetail>(
    `/application/projects/${projectId}/snapshots/${snapshotId}/restore`,
    { method: 'POST' },
  )
}

export function fetchApplicationPreview(projectId: string): Promise<ApplicationPreview> {
  return apiRequest<ApplicationPreview>(`/application/projects/${projectId}/preview`)
}

export function exportApplicationProject(
  projectId: string,
  format: 'docx' | 'pdf',
): Promise<string> {
  return downloadFromApi(
    `/application/projects/${projectId}/export${query(format)}`,
    `申报材料包.${format}`,
  )
}
