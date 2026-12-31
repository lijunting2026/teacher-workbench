import { ApiError } from '../../api/client'
import type {
  PrintDocument,
  PrintDocumentPayload,
  PrintQuestion,
} from '../../api/teaching'

export {
  addDaysIso,
  formatDate,
  formatDateTime,
  todayIso,
} from '../class/class-utils'

export type TeachingViewKey =
  | 'home'
  | 'timetable'
  | 'lesson-room'
  | 'lesson-prep'
  | 'assignments'
  | 'exams'
  | 'print'
  | 'adjustments'
  | 'resources'

export type TeachingWorkKey = Exclude<TeachingViewKey, 'home'>

export const TEACHING_VIEWS: TeachingViewKey[] = [
  'home',
  'timetable',
  'lesson-room',
  'lesson-prep',
  'assignments',
  'exams',
  'print',
  'adjustments',
  'resources',
]

export const LESSON_STATUS_OPTIONS = [
  { value: 'draft', label: '草稿' },
  { value: 'ready', label: '已就绪' },
  { value: 'archived', label: '已归档' },
]

export const LESSON_STATUS_LABELS: Record<string, string> = Object.fromEntries(
  LESSON_STATUS_OPTIONS.map((item) => [item.value, item.label]),
)

export const TERM_STATUS_OPTIONS = [
  { value: 'planned', label: '计划中' },
  { value: 'in_progress', label: '进行中' },
  { value: 'done', label: '已完成' },
]

export const TERM_STATUS_LABELS: Record<string, string> = Object.fromEntries(
  TERM_STATUS_OPTIONS.map((item) => [item.value, item.label]),
)

export const ASSIGNMENT_STATUS_OPTIONS = [
  { value: 'assigned', label: '已布置' },
  { value: 'collecting', label: '收集中' },
  { value: 'grading', label: '批改中' },
  { value: 'reviewed', label: '已讲评' },
]

export const ASSIGNMENT_STATUS_LABELS: Record<string, string> = Object.fromEntries(
  ASSIGNMENT_STATUS_OPTIONS.map((item) => [item.value, item.label]),
)

export const RESOURCE_TYPE_OPTIONS = [
  { value: 'courseware', label: '课件' },
  { value: 'worksheet', label: '学案 / 练习' },
  { value: 'link', label: '链接' },
  { value: 'video', label: '视频' },
  { value: 'other', label: '其他' },
]

export const RESOURCE_TYPE_LABELS: Record<string, string> = Object.fromEntries(
  RESOURCE_TYPE_OPTIONS.map((item) => [item.value, item.label]),
)

export const QUESTION_TYPE_OPTIONS = [
  { value: 'choice', label: '选择题' },
  { value: 'fill', label: '填空题' },
  { value: 'solution', label: '解答题' },
]

export const QUESTION_TYPE_LABELS: Record<string, string> = Object.fromEntries(
  QUESTION_TYPE_OPTIONS.map((item) => [item.value, item.label]),
)

export const DIFFICULTY_OPTIONS = [
  { value: 'easy', label: '容易' },
  { value: 'medium', label: '中等' },
  { value: 'hard', label: '较难' },
]

export const DIFFICULTY_LABELS: Record<string, string> = Object.fromEntries(
  DIFFICULTY_OPTIONS.map((item) => [item.value, item.label]),
)

export const CHANGE_TYPE_OPTIONS = [
  { value: 'swap', label: '调课' },
  { value: 'substitute', label: '代课' },
  { value: 'cancel', label: '停课' },
  { value: 'extra', label: '临时增加' },
]

export const CHANGE_TYPE_LABELS: Record<string, string> = Object.fromEntries(
  CHANGE_TYPE_OPTIONS.map((item) => [item.value, item.label]),
)

export const PRINT_DOC_TYPE_OPTIONS = [
  { value: 'exam', label: '试卷' },
  { value: 'homework', label: '作业' },
  { value: 'practice', label: '巩固练习' },
]

export const PRACTICE_TYPE_OPTIONS = [
  { value: 'choice', label: '单选题' },
  { value: 'multi', label: '多选题' },
  { value: 'judge', label: '判断题' },
  { value: 'blank', label: '填空题' },
  { value: 'solution', label: '解答题' },
]

export const PRACTICE_TYPE_LABELS: Record<string, string> = Object.fromEntries(
  PRACTICE_TYPE_OPTIONS.map((item) => [item.value, item.label]),
)

export function parseListInput(text: string): string[] {
  const result: string[] = []
  const seen = new Set<string>()
  for (const part of text.split(/[\n,，、;；]+/)) {
    const value = part.trim()
    if (value && !seen.has(value)) {
      seen.add(value)
      result.push(value)
    }
  }
  return result
}

export const PRINT_DOC_TYPE_LABELS: Record<string, string> = Object.fromEntries(
  PRINT_DOC_TYPE_OPTIONS.map((item) => [item.value, item.label]),
)

export interface PrintDraft {
  title: string
  doc_type: string
  subject_name: string
  class_name: string
  exam_date: string
  duration_minutes: number | null
  orientation: 'portrait' | 'landscape'
  margin_mm: number
  header_text: string
  footer_text: string
  show_answer_card: boolean
  answer_card_content: string
  show_answer_page: boolean
  answer_content: string
  questions: PrintQuestion[]
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : '操作失败，请稍后重试'
}

export function weekdayIso(iso: string): number {
  const day = new Date(`${iso}T00:00:00Z`).getUTCDay()
  return day === 0 ? 7 : day
}

export function weekStartIso(iso: string): string {
  const shifted = new Date(`${iso}T00:00:00Z`)
  shifted.setUTCDate(shifted.getUTCDate() - (weekdayIso(iso) - 1))
  return shifted.toISOString().slice(0, 10)
}

export function emptyQuestion(index: number): PrintQuestion {
  return {
    number: String(index),
    question_type: 'solution',
    prompt: '',
    score: 10,
    answer_space_mm: 35,
    options: [],
  }
}

export function emptyPrintDraft(): PrintDraft {
  return {
    title: '',
    doc_type: 'exam',
    subject_name: '数学',
    class_name: '',
    exam_date: '',
    duration_minutes: 120,
    orientation: 'portrait',
    margin_mm: 15,
    header_text: '',
    footer_text: '',
    show_answer_card: true,
    answer_card_content: '选择题请用 2B 铅笔填涂；主观题请在对应答题区域作答。',
    show_answer_page: true,
    answer_content: '',
    questions: [],
  }
}

export function printDraftFromDocument(document: PrintDocument): PrintDraft {
  return {
    title: document.title,
    doc_type: document.doc_type,
    subject_name: document.subject_name,
    class_name: document.class_name,
    exam_date: document.exam_date ?? '',
    duration_minutes: document.duration_minutes,
    orientation: document.orientation === 'landscape' ? 'landscape' : 'portrait',
    margin_mm: document.margin_mm,
    header_text: document.header_text,
    footer_text: document.footer_text,
    show_answer_card: document.show_answer_card,
    answer_card_content: document.answer_card_content,
    show_answer_page: document.show_answer_page,
    answer_content: document.answer_content,
    questions: document.questions.map((item) => ({
      ...item,
      options: [...item.options],
    })),
  }
}

export function printDraftPayload(draft: PrintDraft): PrintDocumentPayload {
  return {
    title: draft.title.trim(),
    doc_type: draft.doc_type,
    subject_name: draft.subject_name.trim() || '数学',
    class_name: draft.class_name.trim(),
    exam_date: draft.exam_date || null,
    duration_minutes: draft.duration_minutes ? Number(draft.duration_minutes) : null,
    orientation: draft.orientation,
    margin_mm: Number(draft.margin_mm),
    header_text: draft.header_text.trim(),
    footer_text: draft.footer_text.trim(),
    show_answer_card: draft.show_answer_card,
    answer_card_content: draft.answer_card_content.trim(),
    show_answer_page: draft.show_answer_page,
    answer_content: draft.answer_content.trim(),
    questions: draft.questions.map((item, index) => ({
      number: item.number.trim() || String(index + 1),
      question_type: item.question_type,
      prompt: item.prompt.trim(),
      score: Number(item.score) || 0,
      answer_space_mm: Number(item.answer_space_mm) || 0,
      options: item.options.map((option) => option.trim()).filter(Boolean),
    })),
  }
}
