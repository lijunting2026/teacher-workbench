import { apiRequest } from './client'

export interface TeachingClass {
  id: string
  name: string
  grade_name: string
  class_no: number | null
  student_count: number
}

export interface TeachingOverview {
  lesson_plan_count: number
  lesson_plan_draft_count: number
  term_plan_count: number
  term_plan_open_count: number
  assignment_count: number
  assignment_open_count: number
  exam_count: number
  resource_count: number
  print_document_count: number
  today_adjustment_count: number
  classes: TeachingClass[]
}

export interface LessonPlanResourceBrief {
  id: string
  title: string
  resource_type: string
  tags: string[]
}

export interface WrongQuestionBrief {
  id: string
  question_no: string
  knowledge_point: string
  wrong_count: number
  total_count: number
  difficulty: string
}

export interface LessonPlan {
  id: string
  title: string
  subject_name: string
  grade_name: string | null
  class_id: string | null
  class_name: string | null
  lesson_date: string | null
  status: string
  objectives: string
  key_points: string
  difficulties: string
  procedure: string
  board_design: string
  homework: string
  reflection: string
  weak_points: string
  resource_ids: string[]
  resource_count: number
  created_at: string
  updated_at: string
}

export interface LessonPlanDetail extends LessonPlan {
  resources: LessonPlanResourceBrief[]
  wrong_questions: WrongQuestionBrief[]
}

export interface LessonPlanPayload {
  title?: string
  subject_name?: string
  grade_name?: string | null
  class_id?: string | null
  lesson_date?: string | null
  status?: string
  objectives?: string
  key_points?: string
  difficulties?: string
  procedure?: string
  board_design?: string
  homework?: string
  reflection?: string
  weak_points?: string
  resource_ids?: string[]
}

export interface TermPlanItem {
  id: string
  semester_label: string
  subject_name: string
  week_no: number | null
  title: string
  focus: string
  status: string
  start_date: string | null
  end_date: string | null
  created_at: string
  updated_at: string
}

export interface TermPlanPayload {
  semester_label?: string
  subject_name?: string
  week_no?: number | null
  title?: string
  focus?: string
  status?: string
  start_date?: string | null
  end_date?: string | null
}

export interface TeachingResource {
  id: string
  title: string
  resource_type: string
  subject_name: string
  grade_name: string
  description: string
  tags: string[]
  external_url: string | null
  local_path: string | null
  content: string
  favorite: boolean
  use_count: number
  last_used_at: string | null
  created_at: string
  updated_at: string
}

export interface TeachingResourcePayload {
  title?: string
  resource_type?: string
  subject_name?: string
  grade_name?: string
  description?: string
  tags?: string[]
  external_url?: string | null
  local_path?: string | null
  content?: string
  favorite?: boolean
}

export interface Assignment {
  id: string
  class_id: string | null
  class_name: string | null
  resource_id: string | null
  resource_title: string | null
  title: string
  subject_name: string
  description: string
  assigned_on: string
  due_on: string | null
  status: string
  submitted_count: number
  graded_count: number
  total_students: number
  submitted_rate: number
  graded_rate: number
  grading_notes: string
  review_points: string
  layered_plan: string
  created_at: string
  updated_at: string
}

export interface AssignmentPayload {
  class_id?: string | null
  resource_id?: string | null
  title?: string
  subject_name?: string
  description?: string
  assigned_on?: string | null
  due_on?: string | null
  status?: string
  submitted_count?: number
  graded_count?: number
  grading_notes?: string
  review_points?: string
  layered_plan?: string
}

export interface ExamScore {
  id: string
  student_id: string | null
  student_no: string
  student_name: string
  score: number | null
  status: string
  source: string
  updated_at: string
}

export interface Exam {
  id: string
  class_id: string | null
  class_name: string | null
  name: string
  subject_name: string
  exam_date: string
  full_score: number
  pass_score: number
  description: string
  score_total: number
  recorded_count: number
  missing_count: number
  average: number | null
  highest: number | null
  lowest: number | null
  pass_rate: number | null
  excellent_rate: number | null
  wrong_question_count: number
  created_at: string
  updated_at: string
}

export interface WrongQuestion {
  id: string
  exam_id: string | null
  exam_name: string | null
  class_id: string | null
  class_name: string | null
  lesson_plan_id: string | null
  lesson_plan_title: string | null
  question_no: string
  knowledge_point: string
  question_type: string
  wrong_count: number
  total_count: number
  wrong_rate: number
  difficulty: string
  note: string
  created_at: string
  updated_at: string
}

export interface WrongQuestionPayload {
  exam_id?: string | null
  class_id?: string | null
  lesson_plan_id?: string | null
  question_no?: string
  knowledge_point?: string
  question_type?: string
  wrong_count?: number
  total_count?: number
  difficulty?: string
  note?: string
}

export interface LearningReport {
  id: string
  exam_id: string | null
  class_id: string | null
  student_id: string | null
  scope: string
  title: string
  content: string
  updated_at: string
}

export interface LearningReportDraft {
  title: string
  content: string
}

export interface LearningReportPayload {
  exam_id?: string | null
  class_id?: string | null
  student_id?: string | null
  scope?: 'class' | 'student'
  title?: string
  content?: string
}

export interface ExamDetail extends Exam {
  scores: ExamScore[]
  wrong_questions: WrongQuestion[]
  learning_report: LearningReport | null
}

export interface ExamPayload {
  class_id?: string | null
  name?: string
  subject_name?: string
  exam_date?: string | null
  full_score?: number
  pass_score?: number
  description?: string
}

export interface ScoreColumn {
  index: number
  letter: string
  label: string
  samples: string[]
}

export interface ExamScorePreviewRow {
  row_no: number
  student_no: string
  student_name: string
  score: number | null
  status: string
  message: string
  existing_id: string | null
}

export interface ExamScorePreview {
  exam_id: string
  exam_name: string
  filename: string
  sheet: string
  sheets: string[]
  header_row: number
  columns: ScoreColumn[]
  mapping: {
    student_no: number | null
    student_name: number | null
    score: number | null
  }
  rows: ExamScorePreviewRow[]
  summary: {
    total_rows: number
    new_count: number
    update_count: number
    unchanged_count: number
    missing_count: number
    error_count: number
    importable_count: number
  }
  issues: string[]
}

export interface ExamScoreCommit {
  exam_id: string
  exam_name: string
  filename: string
  message: string
  total_rows: number
  created_count: number
  updated_count: number
  skipped_count: number
  failed_count: number
  recorded_count: number
  missing_count: number
  issues: string[]
}

export type AssessmentPaperType = 'exam' | 'homework' | 'practice'
export type AssessmentQuestionType = 'choice' | 'multi' | 'judge' | 'blank' | 'fill' | 'solution'
export type GradingStatus = 'draft' | 'reviewed' | 'confirmed'
export type GradingSource = 'manual' | 'xlsx' | 'ai'
export type AssignmentSubmissionStatus = 'unsubmitted' | 'submitted' | 'graded' | 'excellent' | 'needs_correction'

export interface AssessmentPaper {
  id: string
  exam_id: string | null
  exam_name: string | null
  assignment_id: string | null
  class_id: string | null
  class_name: string | null
  title: string
  paper_type: AssessmentPaperType
  subject_name: string
  paper_date: string
  full_score: number
  pass_score: number
  wrong_threshold: number
  description: string
  question_count: number
  created_at: string
  updated_at: string
}

export interface AssessmentQuestion {
  id: string
  paper_id: string
  sequence: number
  question_no: string
  question_type: AssessmentQuestionType
  prompt: string
  options: string[]
  answer: string
  score: number
  sub_scores: string
  multi_rule: string
  blank_rule: string
  blank_count: number
  partial_score: number | null
  knowledge_points: string[]
  difficulty: string
  explanation: string
  created_at: string
  updated_at: string
}

export interface AssessmentPaperDetail extends AssessmentPaper {
  questions: AssessmentQuestion[]
}

export interface AssessmentPaperPayload {
  exam_id?: string | null
  assignment_id?: string | null
  class_id?: string | null
  title?: string
  paper_type?: AssessmentPaperType
  subject_name?: string
  paper_date?: string | null
  pass_score?: number | null
  wrong_threshold?: number
  description?: string
}

export interface AssessmentQuestionPayload {
  sequence?: number
  question_no?: string
  question_type?: AssessmentQuestionType
  prompt?: string
  options?: string[]
  answer?: string
  score?: number
  sub_scores?: string
  multi_rule?: string
  blank_rule?: string
  blank_count?: number
  partial_score?: number | null
  knowledge_points?: string[]
  difficulty?: string
  explanation?: string
}

export interface GradingItemPayload {
  question_id: string
  student_answer: string
  awarded_parts?: number[]
}

export interface GradingItem {
  id: string
  question_id: string
  question_no: string
  question_type: string
  sequence: number
  student_answer: string
  normalized_answer: string
  awarded_parts: number[]
  score: number
  full_score: number
  score_rate: number
  is_full_mark: boolean
  is_wrong: boolean
  is_blank: boolean
  needs_grading: boolean
  detail: string
  graded_at: string | null
}

export interface GradingRecord {
  id: string
  paper_id: string
  class_id: string | null
  student_id: string | null
  student_no: string
  student_name: string
  source: GradingSource
  status: GradingStatus
  total_score: number
  full_score: number
  graded_question_count: number
  question_count: number
  needs_grading_count: number
  wrong_count: number
  note: string
  graded_at: string | null
  created_at: string
  updated_at: string
  items: GradingItem[]
}

export interface GradingRecordUpsertPayload {
  student_id?: string | null
  student_no?: string
  student_name?: string
  source?: GradingSource
  status?: GradingStatus
  note?: string
  items: GradingItemPayload[]
}

export interface GradingRecordUpdatePayload {
  student_id?: string | null
  student_no?: string
  student_name?: string
  status?: GradingStatus
  note?: string
  items?: GradingItemPayload[]
}

export interface GradingWorkbenchStudent {
  student_id: string
  student_no: string
  student_name: string
  record_id: string | null
  status: GradingStatus | 'ungraded'
  source: GradingSource | null
  total_score: number | null
  wrong_count: number
  needs_grading_count: number
  updated_at: string | null
}

export interface GradingWorkbenchPending {
  record_id: string
  student_id: string | null
  student_no: string
  student_name: string
  source: GradingSource | string
  status: GradingStatus | string
  total_score: number
  wrong_count: number
  needs_grading_count: number
  updated_at: string | null
  reason: string
}

export interface GradingWorkbenchSummary {
  total_students: number
  graded: number
  ungraded: number
  draft: number
  reviewed: number
  confirmed: number
  pending_count: number
  needs_review_count: number
  all_confirmed: boolean
  ready_for_import: boolean
}

export interface GradingWorkbench {
  paper: AssessmentPaper
  questions: AssessmentQuestion[]
  students: GradingWorkbenchStudent[]
  pending_records: GradingWorkbenchPending[]
  summary: GradingWorkbenchSummary
}

export interface GradingConfirmResult {
  paper_id: string
  confirmed_count: number
  skipped_count: number
  skipped: Array<{ record_id: string; student_name: string; reason: string }>
  message: string
}

export interface GradingImportRecordBrief {
  record_id: string
  student_name: string
  status: string
}

export interface GradingImportExamResult {
  paper_id: string
  exam_id: string
  exam_name: string
  created_count: number
  updated_count: number
  skipped_count: number
  skipped_records: GradingImportRecordBrief[]
  recorded_count: number
  missing_count: number
  message: string
}

export interface GradingImportAssignmentResult {
  paper_id: string
  assignment_id: string
  assignment_title: string
  created_count: number
  updated_count: number
  skipped_count: number
  skipped_records: GradingImportRecordBrief[]
  submitted_count: number
  graded_count: number
  unsubmitted_count: number
  unsubmitted_students: Array<{ student_id: string | null; student_no: string; student_name: string }>
  message: string
}

export interface AssignmentSubmission {
  id: string
  assignment_id: string
  student_id: string | null
  student_no: string
  student_name: string
  status: AssignmentSubmissionStatus
  score: number | null
  grading_record_id: string | null
  note: string
  created_at: string
  updated_at: string
}

export interface AssignmentSubmissionSummary {
  total_students: number
  submitted_count: number
  graded_count: number
  unsubmitted_count: number
  excellent_count: number
  needs_correction_count: number
}

export interface AssignmentSubmissions {
  assignment_id: string
  assignment_title: string
  summary: AssignmentSubmissionSummary
  items: AssignmentSubmission[]
}

export interface AssignmentSubmissionUpdatePayload {
  status?: AssignmentSubmissionStatus
  score?: number | null
  note?: string
}

export interface PrintQuestion {
  number: string
  question_type: string
  prompt: string
  score: number
  answer_space_mm: number
  options: string[]
}

export interface PrintDocument {
  id: string
  title: string
  doc_type: string
  subject_name: string
  class_name: string
  exam_date: string | null
  duration_minutes: number | null
  orientation: 'portrait' | 'landscape' | string
  margin_mm: number
  header_text: string
  footer_text: string
  show_answer_card: boolean
  answer_card_content: string
  show_answer_page: boolean
  answer_content: string
  questions: PrintQuestion[]
  question_count: number
  total_score: number
  created_at: string
  updated_at: string
}

export interface PrintDocumentPayload {
  title?: string
  doc_type?: string
  subject_name?: string
  class_name?: string
  exam_date?: string | null
  duration_minutes?: number | null
  orientation?: string
  margin_mm?: number
  header_text?: string
  footer_text?: string
  show_answer_card?: boolean
  answer_card_content?: string
  show_answer_page?: boolean
  answer_content?: string
  questions?: PrintQuestion[]
}

export interface TeachingAdjustment {
  id: string
  base_slot_id: string | null
  change_date: string
  change_type: string
  change_type_label: string
  class_id: string | null
  class_name: string
  subject_name: string
  start_time: string
  end_time: string
  room: string | null
  original_text: string
  after_text: string
  reason: string
  confirmed_at: string | null
  created_at: string
}

export interface TeachingAdjustmentPayload {
  base_slot_id?: string | null
  change_date: string
  change_type: string
  class_id?: string | null
  class_name?: string
  subject_name?: string
  start_time?: string
  end_time?: string
  room?: string | null
  reason?: string
  confirmed?: boolean
}

function uploadScoreFile<T>(
  examId: string,
  action: 'preview' | 'commit',
  file: File,
  sheet?: string | null,
): Promise<T> {
  const query = new URLSearchParams()
  query.set('filename', file.name)
  if (sheet) {
    query.set('sheet', sheet)
  }
  return apiRequest<T>(
    `/teaching/exams/${encodeURIComponent(examId)}/scores/${action}?${query.toString()}`,
    {
      method: 'POST',
      body: file,
      headers: {
        'Content-Type':
          file.type || 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      },
    },
  )
}

export function fetchTeachingOverview(): Promise<TeachingOverview> {
  return apiRequest<TeachingOverview>('/teaching/overview')
}

export function fetchLessonPlans(options: { classId?: string; search?: string } = {}): Promise<LessonPlan[]> {
  const query = new URLSearchParams()
  if (options.classId) {
    query.set('class_id', options.classId)
  }
  if (options.search?.trim()) {
    query.set('search', options.search.trim())
  }
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiRequest<LessonPlan[]>(`/teaching/lesson-plans${suffix}`)
}

export function createLessonPlan(payload: LessonPlanPayload): Promise<LessonPlan> {
  return apiRequest<LessonPlan>('/teaching/lesson-plans', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchLessonPlanDetail(lessonId: string): Promise<LessonPlanDetail> {
  return apiRequest<LessonPlanDetail>(`/teaching/lesson-plans/${encodeURIComponent(lessonId)}`)
}

export function updateLessonPlan(
  lessonId: string,
  payload: LessonPlanPayload,
): Promise<LessonPlan> {
  return apiRequest<LessonPlan>(`/teaching/lesson-plans/${encodeURIComponent(lessonId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function fetchTermPlan(semesterLabel = ''): Promise<TermPlanItem[]> {
  const query = new URLSearchParams()
  if (semesterLabel.trim()) {
    query.set('semester_label', semesterLabel.trim())
  }
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiRequest<TermPlanItem[]>(`/teaching/term-plan${suffix}`)
}

export function createTermPlanItem(payload: TermPlanPayload): Promise<TermPlanItem> {
  return apiRequest<TermPlanItem>('/teaching/term-plan', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateTermPlanItem(
  itemId: string,
  payload: TermPlanPayload,
): Promise<TermPlanItem> {
  return apiRequest<TermPlanItem>(`/teaching/term-plan/${encodeURIComponent(itemId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function fetchTeachingResources(options: { type?: string; search?: string } = {}): Promise<TeachingResource[]> {
  const query = new URLSearchParams()
  if (options.type) {
    query.set('resource_type', options.type)
  }
  if (options.search?.trim()) {
    query.set('search', options.search.trim())
  }
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiRequest<TeachingResource[]>(`/teaching/resources${suffix}`)
}

export function createTeachingResource(
  payload: TeachingResourcePayload,
): Promise<TeachingResource> {
  return apiRequest<TeachingResource>('/teaching/resources', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateTeachingResource(
  resourceId: string,
  payload: TeachingResourcePayload,
): Promise<TeachingResource> {
  return apiRequest<TeachingResource>(`/teaching/resources/${encodeURIComponent(resourceId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function useTeachingResource(resourceId: string): Promise<TeachingResource> {
  return apiRequest<TeachingResource>(
    `/teaching/resources/${encodeURIComponent(resourceId)}/use`,
    { method: 'POST' },
  )
}

export function fetchAssignments(options: { classId?: string; status?: string } = {}): Promise<Assignment[]> {
  const query = new URLSearchParams()
  if (options.classId) {
    query.set('class_id', options.classId)
  }
  if (options.status) {
    query.set('status', options.status)
  }
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiRequest<Assignment[]>(`/teaching/assignments${suffix}`)
}

export function createAssignment(payload: AssignmentPayload): Promise<Assignment> {
  return apiRequest<Assignment>('/teaching/assignments', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateAssignment(
  assignmentId: string,
  payload: AssignmentPayload,
): Promise<Assignment> {
  return apiRequest<Assignment>(`/teaching/assignments/${encodeURIComponent(assignmentId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function fetchExams(classId?: string): Promise<Exam[]> {
  const query = new URLSearchParams()
  if (classId) {
    query.set('class_id', classId)
  }
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiRequest<Exam[]>(`/teaching/exams${suffix}`)
}

export function createExam(payload: ExamPayload): Promise<Exam> {
  return apiRequest<Exam>('/teaching/exams', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateExam(examId: string, payload: ExamPayload): Promise<Exam> {
  return apiRequest<Exam>(`/teaching/exams/${encodeURIComponent(examId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function fetchExamDetail(examId: string): Promise<ExamDetail> {
  return apiRequest<ExamDetail>(`/teaching/exams/${encodeURIComponent(examId)}`)
}

export function previewExamScores(
  examId: string,
  file: File,
  sheet?: string | null,
): Promise<ExamScorePreview> {
  return uploadScoreFile<ExamScorePreview>(examId, 'preview', file, sheet)
}

export function commitExamScores(
  examId: string,
  file: File,
  sheet?: string | null,
): Promise<ExamScoreCommit> {
  return uploadScoreFile<ExamScoreCommit>(examId, 'commit', file, sheet)
}

export function updateExamScore(
  examId: string,
  scoreId: string,
  payload: { score?: number | null; status?: 'recorded' | 'missing' },
): Promise<ExamScore> {
  return apiRequest<ExamScore>(
    `/teaching/exams/${encodeURIComponent(examId)}/scores/${encodeURIComponent(scoreId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(payload),
    },
  )
}

export function fetchWrongQuestions(options: { examId?: string; classId?: string } = {}): Promise<WrongQuestion[]> {
  const query = new URLSearchParams()
  if (options.examId) {
    query.set('exam_id', options.examId)
  }
  if (options.classId) {
    query.set('class_id', options.classId)
  }
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiRequest<WrongQuestion[]>(`/teaching/wrong-questions${suffix}`)
}

export function createWrongQuestion(payload: WrongQuestionPayload): Promise<WrongQuestion> {
  return apiRequest<WrongQuestion>('/teaching/wrong-questions', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateWrongQuestion(
  questionId: string,
  payload: WrongQuestionPayload,
): Promise<WrongQuestion> {
  return apiRequest<WrongQuestion>(`/teaching/wrong-questions/${encodeURIComponent(questionId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function fetchLearningReports(
  options: { examId?: string; scope?: string; studentId?: string } = {},
): Promise<LearningReport[]> {
  const query = new URLSearchParams()
  if (options.examId) {
    query.set('exam_id', options.examId)
  }
  if (options.scope) {
    query.set('scope', options.scope)
  }
  if (options.studentId) {
    query.set('student_id', options.studentId)
  }
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiRequest<LearningReport[]>(`/teaching/learning-reports${suffix}`)
}

export function buildLearningReportDraft(payload: {
  exam_id: string
  scope: 'class' | 'student'
  student_id?: string | null
}): Promise<LearningReportDraft> {
  return apiRequest<LearningReportDraft>('/teaching/learning-reports/draft', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function saveLearningReport(payload: LearningReportPayload): Promise<LearningReport> {
  return apiRequest<LearningReport>('/teaching/learning-reports', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchPrintDocuments(docType?: string): Promise<PrintDocument[]> {
  const query = new URLSearchParams()
  if (docType) {
    query.set('doc_type', docType)
  }
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiRequest<PrintDocument[]>(`/teaching/print-documents${suffix}`)
}

export function createPrintDocument(payload: PrintDocumentPayload): Promise<PrintDocument> {
  return apiRequest<PrintDocument>('/teaching/print-documents', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updatePrintDocument(
  documentId: string,
  payload: PrintDocumentPayload,
): Promise<PrintDocument> {
  return apiRequest<PrintDocument>(`/teaching/print-documents/${encodeURIComponent(documentId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function fetchAdjustments(changeDate?: string): Promise<TeachingAdjustment[]> {
  const query = new URLSearchParams()
  if (changeDate) {
    query.set('change_date', changeDate)
  }
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiRequest<TeachingAdjustment[]>(`/teaching/adjustments${suffix}`)
}

export function createAdjustment(
  payload: TeachingAdjustmentPayload,
): Promise<TeachingAdjustment> {
  return apiRequest<TeachingAdjustment>('/teaching/adjustments', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchAssessmentPapers(
  options: { classId?: string; paperType?: string } = {},
): Promise<AssessmentPaper[]> {
  const query = new URLSearchParams()
  if (options.classId) {
    query.set('class_id', options.classId)
  }
  if (options.paperType) {
    query.set('paper_type', options.paperType)
  }
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiRequest<AssessmentPaper[]>(`/teaching/assessment-papers${suffix}`)
}

export function createAssessmentPaper(
  payload: AssessmentPaperPayload,
): Promise<AssessmentPaperDetail> {
  return apiRequest<AssessmentPaperDetail>('/teaching/assessment-papers', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchAssessmentPaperDetail(paperId: string): Promise<AssessmentPaperDetail> {
  return apiRequest<AssessmentPaperDetail>(
    `/teaching/assessment-papers/${encodeURIComponent(paperId)}`,
  )
}

export function updateAssessmentPaper(
  paperId: string,
  payload: AssessmentPaperPayload,
): Promise<AssessmentPaperDetail> {
  return apiRequest<AssessmentPaperDetail>(
    `/teaching/assessment-papers/${encodeURIComponent(paperId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(payload),
    },
  )
}

export function addAssessmentQuestion(
  paperId: string,
  payload: AssessmentQuestionPayload,
): Promise<AssessmentQuestion> {
  return apiRequest<AssessmentQuestion>(
    `/teaching/assessment-papers/${encodeURIComponent(paperId)}/questions`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  )
}

export function updateAssessmentQuestion(
  paperId: string,
  questionId: string,
  payload: AssessmentQuestionPayload,
): Promise<AssessmentQuestion> {
  return apiRequest<AssessmentQuestion>(
    `/teaching/assessment-papers/${encodeURIComponent(paperId)}/questions/${encodeURIComponent(questionId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(payload),
    },
  )
}

export function fetchGradingWorkbench(paperId: string): Promise<GradingWorkbench> {
  return apiRequest<GradingWorkbench>(
    `/teaching/assessment-papers/${encodeURIComponent(paperId)}/grading-workbench`,
  )
}

export function fetchGradingRecord(recordId: string): Promise<GradingRecord> {
  return apiRequest<GradingRecord>(`/teaching/grading-records/${encodeURIComponent(recordId)}`)
}

export function upsertGradingRecord(
  paperId: string,
  payload: GradingRecordUpsertPayload,
): Promise<GradingRecord> {
  return apiRequest<GradingRecord>(
    `/teaching/assessment-papers/${encodeURIComponent(paperId)}/grading-records/upsert`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  )
}

export function updateGradingRecord(
  recordId: string,
  payload: GradingRecordUpdatePayload,
): Promise<GradingRecord> {
  return apiRequest<GradingRecord>(`/teaching/grading-records/${encodeURIComponent(recordId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function confirmGradingRecords(
  paperId: string,
  recordIds?: string[],
): Promise<GradingConfirmResult> {
  return apiRequest<GradingConfirmResult>(
    `/teaching/assessment-papers/${encodeURIComponent(paperId)}/grading-records/confirm`,
    {
      method: 'POST',
      body: JSON.stringify(recordIds?.length ? { record_ids: recordIds } : {}),
    },
  )
}

export function importPaperToExam(
  paperId: string,
  examId?: string | null,
): Promise<GradingImportExamResult> {
  return apiRequest<GradingImportExamResult>(
    `/teaching/assessment-papers/${encodeURIComponent(paperId)}/import-to-exam`,
    {
      method: 'POST',
      body: JSON.stringify(examId ? { exam_id: examId } : {}),
    },
  )
}

export function importPaperToAssignment(
  paperId: string,
  assignmentId?: string | null,
): Promise<GradingImportAssignmentResult> {
  return apiRequest<GradingImportAssignmentResult>(
    `/teaching/assessment-papers/${encodeURIComponent(paperId)}/import-to-assignment`,
    {
      method: 'POST',
      body: JSON.stringify(assignmentId ? { assignment_id: assignmentId } : {}),
    },
  )
}

export function fetchAssignmentSubmissions(assignmentId: string): Promise<AssignmentSubmissions> {
  return apiRequest<AssignmentSubmissions>(
    `/teaching/assignments/${encodeURIComponent(assignmentId)}/submissions`,
  )
}

export function updateAssignmentSubmission(
  assignmentId: string,
  submissionId: string,
  payload: AssignmentSubmissionUpdatePayload,
): Promise<AssignmentSubmission> {
  return apiRequest<AssignmentSubmission>(
    `/teaching/assignments/${encodeURIComponent(assignmentId)}/submissions/${encodeURIComponent(submissionId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(payload),
    },
  )
}

export interface DistributionBand {
  label: string
  lower: number
  upper: number
  count: number
  rate: number
  upper_inclusive: boolean
}

export interface ExamItemScore {
  question_id: string
  question_no: string
  question_type: string
  prompt: string
  full_score: number
  attempts: number
  average_score: number
  score_rate: number
  wrong_rate: number
}

export interface ExamEvaluationSummary {
  exam_id: string
  exam_name: string
  subject_name: string
  exam_date: string
  class_id: string | null
  class_name: string | null
  full_score: number
  pass_score: number
  excellent_line: number
  low_score_line: number
  score_total: number
  recorded_count: number
  missing_count: number
  average: number | null
  average_score_rate: number | null
  highest: number | null
  lowest: number | null
  std_dev: number | null
  pass_rate: number | null
  excellent_rate: number | null
  low_rate: number | null
  distribution: DistributionBand[]
  item_scores: ExamItemScore[]
  has_paper: boolean
  paper_id: string | null
  paper_title: string | null
  sample_warning: string
}

export interface ClassComparisonRow {
  exam_id: string
  class_id: string | null
  class_name: string
  is_current: boolean
  rank: number | null
  score_total: number
  recorded_count: number
  missing_count: number
  average: number | null
  average_score_rate: number | null
  pass_rate: number | null
  excellent_rate: number | null
  low_rate: number | null
  std_dev: number | null
  sample_warning: string
}

export interface ClassComparison {
  exam_name: string
  exam_date: string
  subject_name: string
  full_score: number
  pass_score: number
  class_count: number
  sample_warning: string
  rows: ClassComparisonRow[]
}

export interface ExamTrendPoint {
  exam_id: string
  exam_name: string
  exam_date: string
  full_score: number
  recorded_count: number
  missing_count: number
  average: number | null
  average_score_rate: number | null
  pass_rate: number | null
  excellent_rate: number | null
  low_rate: number | null
  std_dev: number | null
  class_rank: number | null
  class_count: number
}

export interface ExamTrend {
  class_id: string | null
  class_name: string | null
  subject_name: string
  points: ExamTrendPoint[]
}

export interface ExamOverviewStudent {
  student_id: string | null
  student_no: string
  student_name: string
  score: number | null
  score_rate: number | null
  status: string
  source: string
  rank: number | null
  previous_exam_id: string | null
  previous_exam_name: string | null
  previous_score_rate: number | null
  score_rate_change: number | null
  previous_rank: number | null
  rank_change: number | null
}

export interface ExamEvaluationOverview {
  summary: ExamEvaluationSummary
  classes: ClassComparison
  trends: ExamTrend
  students: ExamOverviewStudent[]
}

export interface StudentProfileExamPoint {
  exam_id: string
  exam_name: string
  exam_date: string
  full_score: number
  score: number | null
  score_rate: number | null
  class_average: number | null
  class_rank: number | null
  class_size: number
  status: string
  score_rate_change: number | null
  rank_change: number | null
}

export interface StudentProfileItem {
  question_id: string
  paper_id: string
  paper_title: string
  paper_date: string
  paper_type: string
  exam_id: string | null
  exam_name: string | null
  question_no: string
  question_type: string
  prompt: string
  full_score: number
  score: number
  score_rate: number
  is_wrong: boolean
  is_blank: boolean
  knowledge_points: string[]
}

export interface StudentProfileHomework {
  assignment_id: string
  assignment_title: string
  subject_name: string
  assigned_on: string
  due_on: string | null
  status: string
  score: number | null
  note: string
}

export interface StudentProfileReport {
  id: string
  exam_id: string | null
  title: string
  content: string
  updated_at: string
}

export interface StudentProfileSummary {
  subject_name: string
  exam_count: number
  latest_score_rate: number | null
  average_score_rate: number | null
  latest_class_rank: number | null
  latest_class_size: number
  homework_count: number
  unsubmitted_count: number
  wrong_count: number
  trend_label: string
  trend_delta: number | null
}

export interface StudentProfile {
  student_id: string
  student_no: string
  student_name: string
  class_id: string | null
  class_name: string | null
  exam_history: StudentProfileExamPoint[]
  latest_items: StudentProfileItem[]
  wrong_questions: StudentProfileItem[]
  homework: StudentProfileHomework[]
  learning_report: StudentProfileReport | null
  summary: StudentProfileSummary
}

export function fetchExamEvaluationOverview(
  examId: string,
  trendLimit = 12,
): Promise<ExamEvaluationOverview> {
  const query = new URLSearchParams({ exam_id: examId, trend_limit: String(trendLimit) })
  return apiRequest<ExamEvaluationOverview>(`/teaching/evaluation/exam-overview?${query.toString()}`)
}

export function fetchStudentEvaluationProfile(
  studentId: string,
  subjectName?: string | null,
): Promise<StudentProfile> {
  const query = new URLSearchParams({ student_id: studentId })
  if (subjectName) {
    query.set('subject_name', subjectName)
  }
  return apiRequest<StudentProfile>(`/teaching/evaluation/student-profile?${query.toString()}`)
}


export interface AttentionRules {
  pass_band_percent: number
  excellent_band_percent: number
  progress_rank_delta: number
  regress_rank_delta: number
  consecutive_regress_exams: number
  consecutive_regress_total: number
  multi_fail_window: number
  multi_fail_count: number
  multi_subject_fail_count: number
  subject_bias_percent: number
  updated_at: string | null
}

export interface AttentionFlag {
  code: string
  label: string
  level: string
  detail: string
}

export interface StudentTarget {
  id: string
  student_id: string
  student_no: string
  student_name: string
  class_id: string | null
  class_name: string | null
  subject_name: string
  category: string
  target_exam_id: string | null
  target_exam_name: string | null
  target_score: number | null
  target_score_rate: number | null
  focus_subjects: string[]
  focus_points: string
  follow_up_cycle: string
  next_follow_up_on: string | null
  owner_name: string
  status: string
  note: string
  created_at: string
  updated_at: string
}

export interface AttentionExamInfo {
  id: string
  name: string
  subject_name: string
  exam_date: string
  class_id: string | null
  class_name: string | null
  full_score: number
  pass_score: number
  excellent_line: number
  low_score_line: number
  recorded_count: number
  missing_count: number
}

export interface AttentionExamOption {
  id: string
  name: string
  subject_name: string
  exam_date: string
  full_score: number
  pass_score: number
  is_current: boolean
}

export interface AttentionStudent {
  student_id: string | null
  student_no: string
  student_name: string
  status: string
  score: number | null
  score_rate: number | null
  rank: number | null
  class_size: number
  score_rate_change: number | null
  rank_change: number | null
  flags: AttentionFlag[]
  needs_attention: boolean
  target: StudentTarget | null
}

export interface AttentionTagCount {
  code: string
  label: string
  count: number
}

export interface AttentionSummary {
  student_count: number
  attention_count: number
  target_count: number
  active_target_count: number
  progress_count: number
  tag_counts: AttentionTagCount[]
}

export interface AttentionView {
  exam: AttentionExamInfo
  rules: AttentionRules
  summary: AttentionSummary
  students: AttentionStudent[]
  class_exams: AttentionExamOption[]
  notes: string[]
}

export interface StudentTargetPayload {
  category: string
  target_exam_id: string | null
  target_score: number | null
  target_score_rate: number | null
  focus_subjects: string[]
  focus_points: string
  follow_up_cycle: string
  next_follow_up_on: string | null
  owner_name: string
  status: string
  note: string
}

export interface StudentTargetCreatePayload extends StudentTargetPayload {
  student_id: string
  class_id: string | null
  subject_name: string
}

export function fetchAttentionView(examId: string): Promise<AttentionView> {
  const query = new URLSearchParams({ exam_id: examId })
  return apiRequest<AttentionView>(`/teaching/evaluation/attention?${query.toString()}`)
}

export function fetchAttentionRules(): Promise<AttentionRules> {
  return apiRequest<AttentionRules>('/teaching/evaluation/attention/rules')
}

export function updateAttentionRules(payload: Partial<AttentionRules>): Promise<AttentionRules> {
  return apiRequest<AttentionRules>('/teaching/evaluation/attention/rules', {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export function createStudentTarget(payload: StudentTargetCreatePayload): Promise<StudentTarget> {
  return apiRequest<StudentTarget>('/teaching/evaluation/targets', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateStudentTarget(
  targetId: string,
  payload: Partial<StudentTargetPayload>,
): Promise<StudentTarget> {
  return apiRequest<StudentTarget>(`/teaching/evaluation/targets/${encodeURIComponent(targetId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteStudentTarget(targetId: string): Promise<void> {
  return apiRequest<void>(`/teaching/evaluation/targets/${encodeURIComponent(targetId)}`, {
    method: 'DELETE',
  })
}

export interface EvaluationCommonError {
  answer: string
  normalized_answer: string
  count: number
  rate: number
  is_blank: boolean
}

export interface EvaluationStudentRef {
  student_id: string | null
  student_no: string
  student_name: string
  score: number
  full_score: number
  is_blank: boolean
}

export interface EvaluationQuestionTypeRow {
  question_type: string
  label: string
  attempts: number
  wrong_count: number
  wrong_rate: number
  score_rate: number
  question_count: number
}

export interface EvaluationWrongQuestion {
  question_id: string
  paper_id: string
  paper_title: string
  paper_type: string
  subject_name: string
  paper_date: string
  exam_id: string | null
  exam_name: string | null
  class_id: string | null
  class_name: string | null
  question_no: string
  question_type: string
  question_type_label: string
  prompt: string
  full_score: number
  knowledge_points: string[]
  resolved_knowledge_points: string[]
  attempts: number
  wrong_count: number
  wrong_rate: number
  score_rate: number
  average_score: number
  full_mark_count: number
  blank_count: number
  common_errors: EvaluationCommonError[]
  wrong_students: EvaluationStudentRef[]
}

export interface EvaluationSummaryStats {
  paper_count: number
  record_count: number
  student_count: number
  question_count: number
  attempts: number
  wrong_count: number
  wrong_rate: number
  score_rate: number
  knowledge_point_count: number
  unmapped_knowledge_point_count: number
  untagged_attempts: number
}

export interface EvaluationAnalysis {
  summary: EvaluationSummaryStats
  by_question_type: EvaluationQuestionTypeRow[]
  by_question: EvaluationWrongQuestion[]
}

export function fetchEvaluationAnalysis(
  options: { examId?: string; paperId?: string; classId?: string } = {},
): Promise<EvaluationAnalysis> {
  const query = new URLSearchParams()
  if (options.examId) query.set('exam_id', options.examId)
  if (options.paperId) query.set('paper_id', options.paperId)
  if (options.classId) query.set('class_id', options.classId)
  const suffix = query.toString()
  return apiRequest<EvaluationAnalysis>(
    `/teaching/evaluation/analysis${suffix ? `?${suffix}` : ''}`,
  )
}

export type PracticeDifficulty = 'easy' | 'medium' | 'hard'

export interface QuestionBankItem {
  id: string
  subject_name: string
  question_type: string
  question_type_label: string
  prompt: string
  options: string[]
  answer: string
  explanation: string
  knowledge_points: string[]
  difficulty: string
  difficulty_label: string
  score: number
  source: string
  source_question_id: string | null
  tags: string[]
  usage_count: number
  last_used_at: string | null
  created_at: string
  updated_at: string
}

export interface QuestionBankItemPayload {
  subject_name?: string
  question_type?: string
  prompt: string
  options?: string[]
  answer?: string
  explanation?: string
  knowledge_points?: string[]
  difficulty?: PracticeDifficulty
  score?: number
  source?: string
  tags?: string[]
}

export interface PracticeImportExamResult {
  exam_id: string
  added_count: number
  skipped_count: number
  bank_count: number
  message: string
}

export interface PracticeBasketItem {
  id: string
  position: number
  source_type: string
  source_type_label: string
  source_question_id: string | null
  bank_item_id: string | null
  subject_name: string
  question_type: string
  question_type_label: string
  prompt: string
  options: string[]
  answer: string
  explanation: string
  knowledge_points: string[]
  difficulty: string
  difficulty_label: string
  score: number
  source_label: string
  match_reason: string
  created_at: string
  updated_at: string
}

export interface PracticeBasket {
  items: PracticeBasketItem[]
  count: number
  total_score: number
}

export interface PracticeBasketAddPayload {
  bank_item_id?: string
  source_type?: 'bank' | 'variant'
  subject_name?: string
  source_label?: string
  question_type?: string
  prompt?: string
  options?: string[]
  answer?: string
  explanation?: string
  knowledge_points?: string[]
  difficulty?: PracticeDifficulty
  score?: number
}

export interface PracticeBasketItemUpdatePayload {
  position?: number
  source_label?: string
  question_type?: string
  prompt?: string
  options?: string[]
  answer?: string
  explanation?: string
  knowledge_points?: string[]
  difficulty?: PracticeDifficulty
  score?: number
}

export interface PracticeGeneratePayload {
  question_id: string
  exam_id?: string
  class_id?: string
  student_id?: string
  similar_count?: number
  include_original?: boolean
}

export interface PracticeGenerateResult {
  basket: PracticeBasket
  added_count: number
  added_items: PracticeBasketItem[]
  skipped_original: boolean
  notes: string[]
}

export interface PracticeToPrintPayload {
  title?: string
  subject_name?: string
  class_name?: string
  exam_date?: string | null
  duration_minutes?: number | null
  orientation?: 'portrait' | 'landscape'
  margin_mm?: number
  header_text?: string
  footer_text?: string
  show_answer_card?: boolean
  show_answer_page?: boolean
  answer_card_content?: string
}

export function fetchQuestionBank(
  options: { subjectName?: string; questionType?: string; keyword?: string } = {},
): Promise<QuestionBankItem[]> {
  const query = new URLSearchParams()
  if (options.subjectName) query.set('subject_name', options.subjectName)
  if (options.questionType) query.set('question_type', options.questionType)
  if (options.keyword) query.set('keyword', options.keyword)
  const suffix = query.toString()
  return apiRequest<QuestionBankItem[]>(
    `/teaching/evaluation/practice/bank${suffix ? `?${suffix}` : ''}`,
  )
}

export function createQuestionBankItem(
  payload: QuestionBankItemPayload,
): Promise<QuestionBankItem> {
  return apiRequest<QuestionBankItem>('/teaching/evaluation/practice/bank', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateQuestionBankItem(
  itemId: string,
  payload: Partial<QuestionBankItemPayload>,
): Promise<QuestionBankItem> {
  return apiRequest<QuestionBankItem>(
    `/teaching/evaluation/practice/bank/${encodeURIComponent(itemId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(payload),
    },
  )
}

export function deleteQuestionBankItem(itemId: string): Promise<void> {
  return apiRequest<void>(`/teaching/evaluation/practice/bank/${encodeURIComponent(itemId)}`, {
    method: 'DELETE',
  })
}

export function importExamQuestionsToBank(examId: string): Promise<PracticeImportExamResult> {
  return apiRequest<PracticeImportExamResult>('/teaching/evaluation/practice/bank/import-exam', {
    method: 'POST',
    body: JSON.stringify({ exam_id: examId }),
  })
}

export function fetchPracticeBasket(): Promise<PracticeBasket> {
  return apiRequest<PracticeBasket>('/teaching/evaluation/practice/basket')
}

export function generatePracticeFromWrongQuestion(
  payload: PracticeGeneratePayload,
): Promise<PracticeGenerateResult> {
  return apiRequest<PracticeGenerateResult>('/teaching/evaluation/practice/basket/from-wrong-question', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function addPracticeBasketItem(
  payload: PracticeBasketAddPayload,
): Promise<PracticeBasketItem> {
  return apiRequest<PracticeBasketItem>('/teaching/evaluation/practice/basket/items', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updatePracticeBasketItem(
  itemId: string,
  payload: PracticeBasketItemUpdatePayload,
): Promise<PracticeBasketItem> {
  return apiRequest<PracticeBasketItem>(
    `/teaching/evaluation/practice/basket/items/${encodeURIComponent(itemId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(payload),
    },
  )
}

export function deletePracticeBasketItem(itemId: string): Promise<void> {
  return apiRequest<void>(
    `/teaching/evaluation/practice/basket/items/${encodeURIComponent(itemId)}`,
    { method: 'DELETE' },
  )
}

export function clearPracticeBasket(): Promise<void> {
  return apiRequest<void>('/teaching/evaluation/practice/basket/clear', {
    method: 'POST',
  })
}

export function createPracticePrintDocument(
  payload: PracticeToPrintPayload,
): Promise<PrintDocument> {
  return apiRequest<PrintDocument>('/teaching/evaluation/practice/basket/to-print', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export type AiMode = 'auto' | 'prompt' | 'paste'
export type AiDraftMode = 'api' | 'prompt' | 'paste'
export type AiCommentTone = 'warm' | 'objective' | 'concise'
export type AiPracticeLayerMode = 'same' | 'layered'

export interface AiStatus {
  available: boolean
  provider: string
  model: string
  vision_model: string
  vision_configured: boolean
  key_source: string
  prompt_fallback: boolean
  privacy_mode: string
  message: string
}

export interface AiPrivacyMeta {
  strategy: string
  desensitized: boolean
  restored: boolean
  student_count: number
}

export interface AiResponse<T = Record<string, unknown>> {
  available: boolean
  provider: string
  model: string
  mode: AiDraftMode
  prompt: string
  draft: T | null
  message: string
  draft_only: boolean
  degraded: boolean
  privacy: AiPrivacyMeta
}

export interface AiDraftCommonPayload {
  mode?: AiMode
  pasted_result?: string
}

export interface AiGradingDraftItem {
  question_id: string
  question_no: string
  question_type: string
  student_answer: string
  awarded_parts: number[]
  suggested_score: number | null
  full_score: number
  is_blank: boolean
  confidence: 'high' | 'medium' | 'low' | string
  reason: string
  score_detail: string
  needs_review: boolean
}

export interface AiGradingDraft {
  paper_id: string
  paper_title: string
  recognized_text: string
  items: AiGradingDraftItem[]
  note: string
  warnings: string[]
}

export interface AiGradingDraftPayload extends AiDraftCommonPayload {
  paper_id: string
  student_id?: string | null
  student_answer_text?: string
  image_data_url?: string
  question_ids?: string[]
}

export interface AiLectureOutlineError {
  question_no: string
  knowledge_points: string[]
  error_pattern: string
  teaching_strategy: string
}

export interface AiLectureOutlineStage {
  stage: string
  minutes: number
  content: string
  interaction: string
}

export interface AiLectureOutlineDraft {
  title: string
  overview: string
  objectives: string[]
  key_points: string[]
  common_errors: AiLectureOutlineError[]
  structure: AiLectureOutlineStage[]
  board_design: string
  homework: string[]
  remediation: string[]
  cautions: string[]
}

export interface AiLectureOutlinePayload extends AiDraftCommonPayload {
  exam_id?: string | null
  paper_id?: string | null
  class_id?: string | null
  focus?: string
}

export interface AiPracticeVariant {
  prompt: string
  question_type: string
  options: string[]
  answer: string
  explanation: string
  knowledge_points: string[]
  difficulty: PracticeDifficulty | string
  score: number
  layer: string
}

export interface AiPracticeDraft {
  source_question_id: string
  source_question_no: string
  source_prompt: string
  layer_mode: AiPracticeLayerMode | string
  variants: AiPracticeVariant[]
  notes: string[]
  warnings: string[]
}

export interface AiPracticeDraftPayload extends AiDraftCommonPayload {
  question_id?: string | null
  exam_id?: string | null
  class_id?: string | null
  student_id?: string | null
  count?: number
  layer_mode?: AiPracticeLayerMode
  difficulty?: PracticeDifficulty
  focus?: string
}

export interface AiStudentCommentDraft {
  subject_name: string
  tone: AiCommentTone | string
  comment: string
  strengths: string[]
  growth_areas: string[]
  suggestions: string[]
  homework_focus: string
  cautions: string[]
}

export interface AiStudentCommentPayload extends AiDraftCommonPayload {
  student_id: string
  subject_name?: string | null
  tone?: AiCommentTone
  extra_notes?: string
}

export interface AiTutoringWeek {
  week: string
  focus: string
  tasks: string[]
  check: string
}

export interface AiTutoringPlanDraft {
  subject_name: string
  goal: string
  current_status: string
  strengths: string[]
  weaknesses: string[]
  weekly_plan: AiTutoringWeek[]
  practice_strategy: string[]
  follow_up: string[]
  cautions: string[]
}

export interface AiTutoringPlanPayload extends AiDraftCommonPayload {
  student_id: string
  target_id?: string | null
  exam_id?: string | null
  subject_name?: string | null
  focus?: string
}

export function fetchAiStatus(): Promise<AiStatus> {
  return apiRequest<AiStatus>('/teaching/evaluation/ai/status')
}

export function createAiGradingDraft(
  payload: AiGradingDraftPayload,
): Promise<AiResponse<AiGradingDraft>> {
  return apiRequest<AiResponse<AiGradingDraft>>('/teaching/evaluation/ai/grading-draft', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function createAiLectureOutline(
  payload: AiLectureOutlinePayload,
): Promise<AiResponse<AiLectureOutlineDraft>> {
  return apiRequest<AiResponse<AiLectureOutlineDraft>>('/teaching/evaluation/ai/lecture-outline', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function createAiPracticeDraft(
  payload: AiPracticeDraftPayload,
): Promise<AiResponse<AiPracticeDraft>> {
  return apiRequest<AiResponse<AiPracticeDraft>>('/teaching/evaluation/ai/practice-draft', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function createAiStudentComment(
  payload: AiStudentCommentPayload,
): Promise<AiResponse<AiStudentCommentDraft>> {
  return apiRequest<AiResponse<AiStudentCommentDraft>>('/teaching/evaluation/ai/student-comment', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function createAiTutoringPlan(
  payload: AiTutoringPlanPayload,
): Promise<AiResponse<AiTutoringPlanDraft>> {
  return apiRequest<AiResponse<AiTutoringPlanDraft>>('/teaching/evaluation/ai/tutoring-plan', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
