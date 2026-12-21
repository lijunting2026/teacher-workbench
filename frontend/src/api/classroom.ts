import { apiRequest, downloadFromApi } from './client'

export interface ClassSummary {
  id: string
  name: string
  grade_name: string
  class_no: number | null
  student_count: number
  recycle_count: number
  has_layout: boolean
}

export interface ClassOverview {
  classes: ClassSummary[]
  total_classes: number
}

export interface RosterColumn {
  index: number
  letter: string
  label: string
  samples: string[]
}

export interface RosterMapping {
  name: number | null
  student_no: number | null
  gender: number | null
  note: number | null
}

export interface RosterPreviewRow {
  row_no: number
  name: string
  student_no: string
  gender: string
  note: string
  extra: Record<string, string>
  status: 'new' | 'duplicate' | 'recycle' | 'invalid' | string
  message: string
  existing_id: string | null
  existing_deleted: boolean
}

export interface RosterSummary {
  total_rows: number
  new_count: number
  duplicate_count: number
  recycle_count: number
  invalid_count: number
  importable_count: number
}

export interface RosterPreview {
  class_id: string
  class_name: string
  filename: string
  file_hash: string
  sheet: string
  sheets: string[]
  header_row: number
  columns: RosterColumn[]
  mapping: RosterMapping
  rows: RosterPreviewRow[]
  summary: RosterSummary
  issues: string[]
}

export interface RosterImportResult {
  class_id: string
  class_name: string
  filename: string
  message: string
  total_rows: number
  created_count: number
  restored_count: number
  skipped_count: number
  failed_count: number
  issues: string[]
}

export interface Student {
  id: string
  class_id: string
  student_no: string
  name: string
  gender: string
  note: string
  extra: Record<string, string>
  status: string
  deleted_at: string | null
  created_at: string
  updated_at: string
  seat_label: string | null
}

export interface RosterList {
  class_id: string
  class_name: string
  students: Student[]
  active_count: number
  male_count: number
  female_count: number
  recycle_count: number
}

export interface RecycleList {
  class_id: string
  class_name: string
  students: Student[]
  count: number
}

export interface TimelineRecord {
  id: string
  student_id: string
  record_type: string
  occurred_on: string
  title: string
  content: string
  subject_name: string | null
  score: number | null
  source: string
  editable: boolean
  created_at: string
}

export interface StudentTimeline {
  student: Student
  counts: Record<string, number>
  items: TimelineRecord[]
}

export interface SeatStudent {
  id: string
  name: string
  student_no: string
  gender: string
}

export interface SeatCell {
  row: number
  col: number
  seat_no: number
  seat_label: string
  student: SeatStudent | null
}

export interface SeatLayout {
  rows: number
  cols: number
  aisle_every: number
  podium_position: 'front' | 'back' | 'left' | 'right' | string
  show_student_no: boolean
  show_seat_no: boolean
  print_orientation: 'landscape' | 'portrait' | string
  print_margin_mm: number
}

export interface SeatChangeLog {
  id: string
  action: string
  note: string
  created_at: string
}

export interface SeatingData {
  class_id: string
  class_name: string
  layout: SeatLayout
  cells: SeatCell[]
  student_count: number
  seat_count: number
  unseated_count: number
  updated_at: string
  logs: SeatChangeLog[]
}

export interface SeatingLayoutUpdate {
  rows?: number
  cols?: number
  aisle_every?: number
  podium_position?: string
  show_student_no?: boolean
  show_seat_no?: boolean
  print_orientation?: string
  print_margin_mm?: number
}

export interface SeatMove {
  source_row: number
  source_col: number
  target_row: number
  target_col: number
}

export interface FamilyContact {
  id: string
  class_id: string
  student_id: string
  student_name: string
  channel: string
  contact_date: string
  contact_person: string
  topic: string
  content: string
  draft: string
  follow_up: string
  status: string
  created_at: string
  updated_at: string
}

export interface FamilyContactList {
  class_id: string
  contacts: FamilyContact[]
  count: number
}

export interface FamilyContactPayload {
  student_id?: string
  channel?: string
  contact_date?: string | null
  contact_person?: string
  topic?: string
  content?: string
  draft?: string
  follow_up?: string
  status?: string
}

export interface WeeklyReportSection {
  key: string
  title: string
  summary: string
  items: string[]
  count: number
}

export interface SavedWeeklyReport {
  id: string
  class_id: string
  class_name: string
  week_start: string
  week_end: string
  title: string
  content: string
  status: string
  updated_at: string
}

export interface WeeklyReport {
  class_id: string
  class_name: string
  week_start: string
  week_end: string
  week_number: number
  is_current_week: boolean
  is_sufficient: boolean
  message: string
  student_count: number
  sections: WeeklyReportSection[]
  default_title: string
  default_content: string
  saved: SavedWeeklyReport | null
}

export function fetchClassOverview(): Promise<ClassOverview> {
  return apiRequest<ClassOverview>('/class/overview')
}

export function createClass(payload: {
  name: string
  grade_name?: string | null
  class_no?: number | null
}): Promise<ClassSummary> {
  return apiRequest<ClassSummary>('/class/classes', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

function uploadRosterFile<T>(
  action: 'preview' | 'commit',
  file: File,
  classId: string,
  options: {
    sheet?: string | null
    headerRow?: number | null
    mapping?: Partial<RosterMapping> | null
  } = {},
): Promise<T> {
  const query = new URLSearchParams()
  query.set('class_id', classId)
  query.set('filename', file.name)
  if (options.sheet) {
    query.set('sheet', options.sheet)
  }
  if (options.headerRow) {
    query.set('header_row', String(options.headerRow))
  }
  if (options.mapping) {
    query.set('mapping', JSON.stringify(options.mapping))
  }
  return apiRequest<T>(`/class/roster/${action}?${query.toString()}`, {
    method: 'POST',
    body: file,
    headers: {
      'Content-Type':
        file.type || 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    },
  })
}

export function previewRoster(
  file: File,
  classId: string,
  options: {
    sheet?: string | null
    headerRow?: number | null
    mapping?: Partial<RosterMapping> | null
  } = {},
): Promise<RosterPreview> {
  return uploadRosterFile<RosterPreview>('preview', file, classId, options)
}

export function commitRoster(
  file: File,
  classId: string,
  options: {
    sheet?: string | null
    headerRow?: number | null
    mapping?: Partial<RosterMapping> | null
  } = {},
): Promise<RosterImportResult> {
  return uploadRosterFile<RosterImportResult>('commit', file, classId, options)
}

export function downloadRosterTemplate(): Promise<string> {
  return downloadFromApi('/class/roster/template', '名册模板.xlsx')
}

export function fetchRoster(classId: string, search = ''): Promise<RosterList> {
  const query = new URLSearchParams({ class_id: classId })
  if (search.trim()) {
    query.set('search', search.trim())
  }
  return apiRequest<RosterList>(`/class/roster?${query.toString()}`)
}

export function fetchRecycleBin(classId: string): Promise<RecycleList> {
  const query = new URLSearchParams({ class_id: classId })
  return apiRequest<RecycleList>(`/class/roster/recycle?${query.toString()}`)
}

export function updateStudent(
  studentId: string,
  payload: { name?: string; student_no?: string; gender?: string; note?: string | null },
): Promise<Student> {
  return apiRequest<Student>(`/class/students/${encodeURIComponent(studentId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteStudent(studentId: string, confirm = true): Promise<{ ok: boolean; message: string }> {
  return apiRequest<{ ok: boolean; message: string }>(
    `/class/students/${encodeURIComponent(studentId)}?confirm=${confirm ? 'true' : 'false'}`,
    { method: 'DELETE' },
  )
}

export function restoreStudent(studentId: string): Promise<Student> {
  return apiRequest<Student>(`/class/students/${encodeURIComponent(studentId)}/restore`, {
    method: 'POST',
  })
}

export function fetchStudentTimeline(studentId: string): Promise<StudentTimeline> {
  return apiRequest<StudentTimeline>(
    `/class/students/${encodeURIComponent(studentId)}/timeline`,
  )
}

export function createTimelineRecord(
  studentId: string,
  payload: {
    record_type: string
    occurred_on?: string | null
    title: string
    content?: string
    subject_name?: string | null
    score?: number | null
  },
): Promise<TimelineRecord> {
  return apiRequest<TimelineRecord>(
    `/class/students/${encodeURIComponent(studentId)}/timeline`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  )
}

export function deleteTimelineRecord(recordId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(
    `/class/timeline/${encodeURIComponent(recordId)}?confirm=true`,
    { method: 'DELETE' },
  )
}

export function fetchSeating(classId: string): Promise<SeatingData> {
  const query = new URLSearchParams({ class_id: classId })
  return apiRequest<SeatingData>(`/class/seating?${query.toString()}`)
}

export function updateSeatingLayout(
  classId: string,
  payload: SeatingLayoutUpdate,
): Promise<SeatingData> {
  const query = new URLSearchParams({ class_id: classId })
  return apiRequest<SeatingData>(`/class/seating/layout?${query.toString()}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function moveSeat(classId: string, payload: SeatMove): Promise<SeatingData> {
  const query = new URLSearchParams({ class_id: classId })
  return apiRequest<SeatingData>(`/class/seating/move?${query.toString()}`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchFamilyContacts(
  classId: string,
  studentId?: string | null,
): Promise<FamilyContactList> {
  const query = new URLSearchParams({ class_id: classId })
  if (studentId) {
    query.set('student_id', studentId)
  }
  return apiRequest<FamilyContactList>(`/class/family-contacts?${query.toString()}`)
}

export function createFamilyContact(
  classId: string,
  payload: FamilyContactPayload,
): Promise<FamilyContact> {
  const query = new URLSearchParams({ class_id: classId })
  return apiRequest<FamilyContact>(`/class/family-contacts?${query.toString()}`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateFamilyContact(
  contactId: string,
  payload: FamilyContactPayload,
): Promise<FamilyContact> {
  return apiRequest<FamilyContact>(
    `/class/family-contacts/${encodeURIComponent(contactId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(payload),
    },
  )
}

export function deleteFamilyContact(contactId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(
    `/class/family-contacts/${encodeURIComponent(contactId)}?confirm=true`,
    { method: 'DELETE' },
  )
}

export function generateContactDraft(
  classId: string,
  payload: { student_id: string; channel: string; topic: string; content: string },
): Promise<{ draft: string }> {
  const query = new URLSearchParams({ class_id: classId })
  return apiRequest<{ draft: string }>(`/class/family-contacts/draft?${query.toString()}`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchWeeklyReport(
  classId: string,
  weekStart?: string | null,
): Promise<WeeklyReport> {
  const query = new URLSearchParams({ class_id: classId })
  if (weekStart) {
    query.set('week_start', weekStart)
  }
  return apiRequest<WeeklyReport>(`/class/weekly-report?${query.toString()}`)
}

export function saveWeeklyReport(payload: {
  class_id: string
  week_start: string
  title: string
  content: string
  status: 'draft' | 'final'
}): Promise<SavedWeeklyReport> {
  return apiRequest<SavedWeeklyReport>('/class/weekly-report', {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export function exportWeeklyReport(classId: string, weekStart?: string | null): Promise<string> {
  const query = new URLSearchParams({ class_id: classId })
  if (weekStart) {
    query.set('week_start', weekStart)
  }
  return downloadFromApi(
    `/class/weekly-report/export?${query.toString()}`,
    '班级周报.txt',
  )
}
