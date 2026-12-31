import { apiRequest } from './client'

export interface CurriculumSubject {
  subject_name: string
  volume_count: number
  node_count: number
  standard_count: number
  link_count: number
}

export interface CurriculumMeta {
  subjects: CurriculumSubject[]
  total_volumes: number
  total_nodes: number
  total_standards: number
  total_links: number
}

export interface TextbookVolume {
  id: string
  subject_name: string
  edition: string
  grade_name: string
  name: string
  code: string
  sort_order: number
  note: string
  created_at: string
  updated_at: string
}

export interface TextbookVolumePayload {
  subject_name?: string
  edition?: string
  grade_name?: string
  name?: string
  code?: string
  sort_order?: number
  note?: string
}

export interface TextbookNode {
  id: string
  volume_id: string
  parent_id: string | null
  node_type: string
  code: string
  title: string
  keywords: string
  standard_code: string
  sort_order: number
  note: string
  created_at: string
  updated_at: string
}

export interface TextbookNodePayload {
  volume_id?: string
  parent_id?: string | null
  node_type?: string
  code?: string
  title?: string
  keywords?: string
  standard_code?: string
  sort_order?: number
  note?: string
}

export interface CurriculumStandard {
  id: string
  subject_name: string
  edition: string
  code: string
  title: string
  content: string
  parent_id: string | null
  level: string
  sort_order: number
  note: string
  created_at: string
  updated_at: string
}

export interface CurriculumStandardPayload {
  subject_name?: string
  edition?: string
  code?: string
  title?: string
  content?: string
  parent_id?: string | null
  level?: string
  sort_order?: number
  note?: string
}

export interface ExternalResourceLink {
  id: string
  subject_name: string
  provider: string
  title: string
  url: string
  scope: string
  volume_id: string | null
  node_id: string | null
  keywords: string
  offline_hint: string
  enabled: boolean
  sort_order: number
  last_checked_at: string | null
  created_at: string
  updated_at: string
}

export interface ExternalResourceLinkPayload {
  subject_name?: string
  provider?: string
  title?: string
  url?: string
  scope?: string
  volume_id?: string | null
  node_id?: string | null
  keywords?: string
  offline_hint?: string
  enabled?: boolean
  sort_order?: number
}

export interface CurriculumImportCount {
  create: number
  update: number
  skip: number
}

export interface CurriculumImportAction {
  kind: string
  action: string
  key: string
  title: string
  detail: string
}

export interface CurriculumImportResult {
  committed: boolean
  subject_names: string[]
  volumes: CurriculumImportCount
  nodes: CurriculumImportCount
  standards: CurriculumImportCount
  links: CurriculumImportCount
  samples: CurriculumImportAction[]
  errors: string[]
  can_commit: boolean
}

export interface LessonNodeBrief {
  id: string
  title: string
  node_type: string
  code: string
}

export interface LessonRoomResource {
  id: string
  title: string
  resource_type: string
  description: string
  tags: string[]
  external_url: string | null
  favorite: boolean
  use_count: number
  updated_at: string
}

export interface LessonRoomPlan {
  id: string
  title: string
  status: string
  lesson_date: string | null
  updated_at: string
}

export interface LessonRoom {
  subject_name: string
  volume: TextbookVolume | null
  node: TextbookNode | null
  path: LessonNodeBrief[]
  standards: CurriculumStandard[]
  standard_count: number
  links: ExternalResourceLink[]
  resources: LessonRoomResource[]
  resource_count: number
  subject_resource_count: number
  lesson_plans: LessonRoomPlan[]
  lesson_plan_count: number
  subject_lesson_plan_count: number
  assignment_count: number
  exam_count: number
  search_keywords: string[]
}

function toQuery(params: Record<string, string | number | boolean | null | undefined>): string {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined) {
      continue
    }
    const text = String(value).trim()
    if (text) {
      query.set(key, text)
    }
  }
  const suffix = query.toString()
  return suffix ? `?${suffix}` : ''
}

export function fetchCurriculumMeta(): Promise<CurriculumMeta> {
  return apiRequest<CurriculumMeta>('/teaching/curriculum/meta')
}

export function fetchVolumes(subjectName = ''): Promise<TextbookVolume[]> {
  return apiRequest<TextbookVolume[]>(`/teaching/curriculum/volumes${toQuery({ subject_name: subjectName })}`)
}

export function createVolume(payload: TextbookVolumePayload): Promise<TextbookVolume> {
  return apiRequest<TextbookVolume>('/teaching/curriculum/volumes', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateVolume(
  volumeId: string,
  payload: TextbookVolumePayload,
): Promise<TextbookVolume> {
  return apiRequest<TextbookVolume>(`/teaching/curriculum/volumes/${volumeId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteVolume(volumeId: string): Promise<{ deleted: boolean }> {
  return apiRequest<{ deleted: boolean }>(`/teaching/curriculum/volumes/${volumeId}`, {
    method: 'DELETE',
  })
}

export function fetchNodes(volumeId: string): Promise<TextbookNode[]> {
  return apiRequest<TextbookNode[]>(`/teaching/curriculum/volumes/${volumeId}/nodes`)
}

export function createNode(payload: TextbookNodePayload): Promise<TextbookNode> {
  return apiRequest<TextbookNode>('/teaching/curriculum/nodes', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateNode(
  nodeId: string,
  payload: TextbookNodePayload,
): Promise<TextbookNode> {
  return apiRequest<TextbookNode>(`/teaching/curriculum/nodes/${nodeId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteNode(nodeId: string): Promise<{ deleted: boolean }> {
  return apiRequest<{ deleted: boolean }>(`/teaching/curriculum/nodes/${nodeId}`, {
    method: 'DELETE',
  })
}

export function fetchStandards(params: {
  subject_name?: string
  edition?: string
  search?: string
} = {}): Promise<CurriculumStandard[]> {
  return apiRequest<CurriculumStandard[]>(`/teaching/curriculum/standards${toQuery(params)}`)
}

export function createStandard(
  payload: CurriculumStandardPayload,
): Promise<CurriculumStandard> {
  return apiRequest<CurriculumStandard>('/teaching/curriculum/standards', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateStandard(
  standardId: string,
  payload: CurriculumStandardPayload,
): Promise<CurriculumStandard> {
  return apiRequest<CurriculumStandard>(`/teaching/curriculum/standards/${standardId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteStandard(standardId: string): Promise<{ deleted: boolean }> {
  return apiRequest<{ deleted: boolean }>(`/teaching/curriculum/standards/${standardId}`, {
    method: 'DELETE',
  })
}

export function fetchLinks(params: {
  subject_name?: string
  volume_id?: string
  node_id?: string
  scope?: string
  enabled?: boolean
} = {}): Promise<ExternalResourceLink[]> {
  return apiRequest<ExternalResourceLink[]>(`/teaching/curriculum/links${toQuery(params)}`)
}

export function createLink(
  payload: ExternalResourceLinkPayload,
): Promise<ExternalResourceLink> {
  return apiRequest<ExternalResourceLink>('/teaching/curriculum/links', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateLink(
  linkId: string,
  payload: ExternalResourceLinkPayload,
): Promise<ExternalResourceLink> {
  return apiRequest<ExternalResourceLink>(`/teaching/curriculum/links/${linkId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteLink(linkId: string): Promise<{ deleted: boolean }> {
  return apiRequest<{ deleted: boolean }>(`/teaching/curriculum/links/${linkId}`, {
    method: 'DELETE',
  })
}

export function fetchImportSample(): Promise<Record<string, unknown>> {
  return apiRequest<Record<string, unknown>>('/teaching/curriculum/import/sample')
}

export function previewCurriculumImport(
  payload: Record<string, unknown>,
): Promise<CurriculumImportResult> {
  return apiRequest<CurriculumImportResult>('/teaching/curriculum/import/preview', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function commitCurriculumImport(
  payload: Record<string, unknown>,
): Promise<CurriculumImportResult> {
  return apiRequest<CurriculumImportResult>('/teaching/curriculum/import/commit', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchLessonRoom(params: {
  subject_name: string
  volume_id?: string
  node_id?: string
}): Promise<LessonRoom> {
  return apiRequest<LessonRoom>(`/teaching/curriculum/lesson-room${toQuery(params)}`)
}
