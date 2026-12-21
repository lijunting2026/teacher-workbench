import { apiRequest } from './client'

export interface Semester {
  id: string
  name: string
  start_date: string
  end_date: string
  is_active: boolean
}

export interface SchoolClass {
  id: string
  name: string
  grade_name: string
  class_no: number | null
}

export interface TimetableMeta {
  semesters: Semester[]
  active_semester: Semester | null
  classes: SchoolClass[]
  grades: string[]
  my_teacher_name: string
  has_data: boolean
}

export interface TimetablePeriod {
  key: string
  label: string
  period_type: string
  period_no: number | null
  start_time: string | null
  end_time: string | null
}

export interface TimetableSlot {
  id: string
  class_id: string
  class_name: string
  grade_name: string
  weekday: number
  period_type: string
  period_no: number | null
  period_key: string
  display_order: number
  start_time: string
  end_time: string
  subject_name: string
  teacher_name: string | null
  room: string | null
  week_pattern: string
  note: string | null
  is_mine: boolean
  is_adjusted?: boolean
  adjustment_id?: string | null
  adjustment_type?: string | null
  adjustment_label?: string | null
}

export interface TimetableWeekSummary {
  my_regular_count: number
  my_morning_test_count: number
  my_evening_study_count: number
  total_slots: number
  class_count: number
}

export interface TimetableWeekView {
  scope: 'personal' | 'class' | 'grade'
  target_id: string | null
  target_name: string
  semester: Semester
  week_start: string
  week_end: string
  week_number: number
  in_semester: boolean
  is_current_week: boolean
  today_weekday: number | null
  periods: TimetablePeriod[]
  classes: SchoolClass[]
  slots: TimetableSlot[]
  summary: TimetableWeekSummary
}

export interface ParseIssue {
  sheet: string
  cell: string
  reason: string
  raw_text: string
  severity: 'error' | 'warning' | string
}

export interface TeacherOption {
  index: number
  name: string
  slot_count: number
  issue_count: number
}

export interface ImportedClass {
  name: string
  grade_name: string
  class_no: number
  slot_count: number
}

export interface ImportedSlot {
  class_name: string
  grade_name: string
  class_no: number
  weekday: number
  period_type: string
  period_no: number | null
  display_order: number
  start_time: string
  end_time: string
  subject_name: string
  teacher_name: string | null
  room: string | null
  week_pattern: string
  source_sheet: string
  source_cell: string
  raw_text: string
}

export interface ImportSummary {
  slot_count: number
  regular_count: number
  morning_test_count: number
  evening_study_count: number
  class_count: number
  issue_count: number
  error_count: number
  warning_count: number
}

export interface TimetableImportPreview {
  kind: 'grade' | 'teacher'
  filename: string
  file_hash: string
  teachers: TeacherOption[]
  selected_teacher: string | null
  selected_teacher_block: number | null
  classes: ImportedClass[]
  slots: ImportedSlot[]
  issues: ParseIssue[]
  summary: ImportSummary
}

export interface TimetableImportReport {
  batch_id: string
  kind: 'grade' | 'teacher'
  filename: string
  message: string
  semester: Semester
  total_count: number
  success_count: number
  created_count: number
  updated_count: number
  skipped_count: number
  failed_count: number
  warning_count: number
  placeholders_added: number
  issues: ParseIssue[]
  created_at: string
}

export function fetchTimetableMeta(semesterId?: string): Promise<TimetableMeta> {
  const query = semesterId ? `?semester_id=${encodeURIComponent(semesterId)}` : ''
  return apiRequest<TimetableMeta>(`/timetable/meta${query}`)
}

export function updateSemester(
  semesterId: string,
  payload: { name?: string; start_date?: string; end_date?: string },
): Promise<Semester> {
  return apiRequest<Semester>(`/timetable/semesters/${semesterId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function fetchTimetableWeek(params: {
  scope: 'personal' | 'class' | 'grade'
  targetId?: string | null
  target?: string | null
  weekStart?: string | null
  semesterId?: string | null
}): Promise<TimetableWeekView> {
  const query = new URLSearchParams()
  query.set('scope', params.scope)
  if (params.targetId) {
    query.set('target_id', params.targetId)
  }
  if (params.target) {
    query.set('target', params.target)
  }
  if (params.weekStart) {
    query.set('week_start', params.weekStart)
  }
  if (params.semesterId) {
    query.set('semester_id', params.semesterId)
  }
  return apiRequest<TimetableWeekView>(`/timetable/view?${query.toString()}`)
}

function uploadTimetableFile<T>(
  path: string,
  file: File,
  params: Record<string, string | number | undefined>,
): Promise<T> {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined) {
      query.set(key, String(value))
    }
  }
  query.set('filename', file.name)
  return apiRequest<T>(`/timetable/${path}?${query.toString()}`, {
    method: 'POST',
    body: file,
    headers: {
      'Content-Type': file.type || 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    },
  })
}

export function previewTimetableImport(
  file: File,
  kind: 'grade' | 'teacher',
  options: { teacherBlock?: number | null; teacherName?: string | null } = {},
): Promise<TimetableImportPreview> {
  return uploadTimetableFile<TimetableImportPreview>('import/preview', file, {
    kind,
    teacher_block: options.teacherBlock ?? undefined,
    teacher_name: options.teacherName ?? undefined,
  })
}

export function commitTimetableImport(
  file: File,
  kind: 'grade' | 'teacher',
  options: {
    semesterId?: string | null
    teacherBlock?: number | null
    teacherName?: string | null
  } = {},
): Promise<TimetableImportReport> {
  return uploadTimetableFile<TimetableImportReport>('import/commit', file, {
    kind,
    semester_id: options.semesterId ?? undefined,
    teacher_block: options.teacherBlock ?? undefined,
    teacher_name: options.teacherName ?? undefined,
  })
}

export function claimTimetableSlot(slotId: string): Promise<TimetableSlot> {
  return apiRequest<TimetableSlot>(`/timetable/slots/${slotId}/claim`, { method: 'POST' })
}

export function releaseTimetableSlot(slotId: string): Promise<TimetableSlot> {
  return apiRequest<TimetableSlot>(`/timetable/slots/${slotId}/release`, { method: 'POST' })
}

export interface TimetableToday {
  date: string
  weekday: number
  message: string
  semester: Semester | null
  current_slot: TimetableSlot | null
  next_slot: TimetableSlot | null
  today_slots: TimetableSlot[]
}

export function fetchTimetableToday(): Promise<TimetableToday> {
  return apiRequest<TimetableToday>('/timetable/today')
}
