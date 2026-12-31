<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import AiDraftModal from '../../components/AiDraftModal.vue'
import {
  addAssessmentQuestion,
  createAiGradingDraft,
  confirmGradingRecords,
  createAssessmentPaper,
  fetchAssessmentPaperDetail,
  fetchAssessmentPapers,
  fetchAssignmentSubmissions,
  fetchGradingRecord,
  fetchGradingWorkbench,
  importPaperToAssignment,
  importPaperToExam,
  updateAssessmentPaper,
  updateAssessmentQuestion,
  updateAssignmentSubmission,
  updateGradingRecord,
  upsertGradingRecord,
  type AssessmentPaper,
  type AssessmentPaperDetail,
  type AssessmentPaperType,
  type AssessmentQuestion,
  type AssessmentQuestionType,
  type AiGradingDraft,
  type AssignmentSubmissionStatus,
  type AssignmentSubmissions,
  type GradingImportAssignmentResult,
  type GradingImportExamResult,
  type GradingItem,
  type GradingItemPayload,
  type GradingRecord,
  type GradingRecordUpdatePayload,
  type GradingStatus,
  type GradingSource,
  type GradingWorkbench,
  type GradingWorkbenchPending,
  type GradingWorkbenchStudent,
  type TeachingClass,
} from '../../api/teaching'
import {
  DIFFICULTY_OPTIONS,
  errorMessage,
  formatDate,
  todayIso,
} from './teaching-utils'
import { useAiDraft } from './ai-draft'

interface PaperDraft {
  title: string
  subject_name: string
  paper_date: string
  class_id: string
  wrong_threshold_percent: number
  description: string
}

interface QuestionDraft {
  sequence: number | string
  question_no: string
  question_type: AssessmentQuestionType
  prompt: string
  answer: string
  score: number | string
  sub_scores: string
  multi_rule: string
  blank_rule: string
  blank_count: number | string
  partial_score: number | string
  knowledge_points: string
  difficulty: string
}

interface GradeItemDraft {
  question_id: string
  student_answer: string
  awarded_parts: string[]
}

interface SubmissionDraftRow {
  id: string
  student_no: string
  student_name: string
  grading_record_id: string | null
  status: AssignmentSubmissionStatus
  score: string | number
  note: string
  saving: boolean
}

interface Feedback {
  tone: 'success' | 'warning'
  title: string
  detail: string
  details: string[]
}

const QUESTION_TYPE_LABELS: Record<string, string> = {
  choice: '单选',
  multi: '多选',
  judge: '判断',
  blank: '填空',
  fill: '填空',
  solution: '解答',
}

const PAPER_TYPE_LABELS: Record<string, string> = {
  exam: '试卷',
  homework: '作业',
  practice: '练习',
}

const GRADING_STATUS_LABELS: Record<string, string> = {
  ungraded: '未批',
  draft: '草稿',
  reviewed: '已复核',
  confirmed: '已确认',
}

const SOURCE_LABELS: Record<string, string> = {
  manual: '手动录入',
  xlsx: '表格导入',
  ai: 'AI 草稿',
}

const QUESTION_TYPE_OPTIONS: Array<{ value: AssessmentQuestionType; label: string }> = [
  { value: 'choice', label: '单选题' },
  { value: 'multi', label: '多选题' },
  { value: 'judge', label: '判断题' },
  { value: 'blank', label: '填空题' },
  { value: 'solution', label: '解答题' },
]

const MULTI_RULE_OPTIONS = [
  { value: 'half', label: '少选得一半分' },
  { value: 'fixed', label: '少选得固定分' },
  { value: 'each', label: '按选对比例给分' },
  { value: 'zero', label: '必须全对才得分' },
]

const BLANK_RULE_OPTIONS = [
  { value: 'each', label: '按空分别给分' },
  { value: 'all', label: '全部正确才得分' },
]

const SUBMISSION_STATUS_OPTIONS: Array<{ value: AssignmentSubmissionStatus; label: string }> = [
  { value: 'unsubmitted', label: '未交' },
  { value: 'submitted', label: '已交' },
  { value: 'graded', label: '已批改' },
  { value: 'excellent', label: '优秀' },
  { value: 'needs_correction', label: '需订正' },
]

const SUBMISSION_STATUS_LABELS: Record<string, string> = Object.fromEntries(
  SUBMISSION_STATUS_OPTIONS.map((item) => [item.value, item.label]),
)

const props = withDefaults(
  defineProps<{
    examId?: string | null
    examName?: string | null
    examFullScore?: number | null
    assignmentId?: string | null
    assignmentTitle?: string | null
    classId?: string | null
    classes?: TeachingClass[]
    paperType?: AssessmentPaperType | null
  }>(),
  {
    examId: null,
    examName: null,
    examFullScore: null,
    assignmentId: null,
    assignmentTitle: null,
    classId: null,
    classes: () => [],
    paperType: null,
  },
)

const emit = defineEmits<{
  (event: 'changed'): void
}>()

const message = useMessage()

const loading = ref(true)
const error = ref('')
const workbenchLoading = ref(false)
const papers = ref<AssessmentPaper[]>([])
const selectedPaperId = ref('')
const workbench = ref<GradingWorkbench | null>(null)
const actionBusy = ref('')
const feedback = ref<Feedback | null>(null)
const workspaceTab = ref<'grading' | 'submissions'>('grading')
let workbenchRequestId = 0

const gradeModalOpen = ref(false)
const gradeRecordLoading = ref(false)
const gradeSaving = ref(false)
const editingRecord = ref<GradingRecord | null>(null)
const gradeTarget = ref<GradingWorkbenchStudent | null>(null)
const pendingTarget = ref<GradingWorkbenchPending | null>(null)
const gradeForm = reactive({
  student_id: '',
  note: '',
})
const gradeItems = ref<GradeItemDraft[]>([])
const gradeResults = ref<Record<string, GradingItem>>({})
const gradeSourceOverride = ref<GradingSource | null>(null)

const aiGradingModalOpen = ref(false)
const aiAnswerText = ref('')
const aiImageDataUrl = ref('')
const aiImageName = ref('')
const aiImageError = ref('')
const aiImageInput = ref<HTMLInputElement | null>(null)
const {
  loading: aiGradingLoading,
  error: aiGradingError,
  response: aiGradingResponse,
  generate: generateAiGrading,
  parsePaste: parseAiGradingPaste,
  reset: resetAiGrading,
} = useAiDraft<AiGradingDraft>()

const paperModalOpen = ref(false)
const paperSaving = ref(false)
const paperEditingId = ref<string | null>(null)
const paperForm = reactive<PaperDraft>(emptyPaperDraft())

const questionModalOpen = ref(false)
const questionLoading = ref(false)
const questionSaving = ref(false)
const questionPaperDetail = ref<AssessmentPaperDetail | null>(null)
const questionEditingId = ref<string | null>(null)
const questionForm = reactive<QuestionDraft>(emptyQuestionDraft(1))

const submissions = ref<AssignmentSubmissions | null>(null)
const submissionsLoading = ref(false)
const submissionsError = ref('')
const submissionRows = ref<SubmissionDraftRow[]>([])

const selectedPaper = computed<AssessmentPaper | null>(() => {
  return papers.value.find((item) => item.id === selectedPaperId.value) ?? null
})

const questions = computed<AssessmentQuestion[]>(() => workbench.value?.questions ?? [])
const students = computed<GradingWorkbenchStudent[]>(() => workbench.value?.students ?? [])
const pendingRecords = computed<GradingWorkbenchPending[]>(
  () => workbench.value?.pending_records ?? [],
)
const summary = computed(() => workbench.value?.summary ?? null)
const needsGradingTotal = computed(() =>
  students.value.reduce((total, item) => total + item.needs_grading_count, 0),
)
const hasQuestions = computed(() => questions.value.length > 0)
const linkedClassLocked = computed(() => Boolean(props.classId))

const resolvedPaperType = computed<AssessmentPaperType>(() => {
  if (props.paperType) {
    return props.paperType
  }
  if (props.examId) {
    return 'exam'
  }
  if (props.assignmentId) {
    return 'homework'
  }
  return 'practice'
})

const targetLabel = computed(() => {
  if (props.examId) {
    return `关联考试：${props.examName || '当前考试'}`
  }
  if (props.assignmentId) {
    return `关联作业：${props.assignmentTitle || '当前作业'}`
  }
  return '独立试卷'
})

const fullScoreMismatch = computed(() => {
  if (!props.examId || props.examFullScore === null || props.examFullScore === undefined) {
    return false
  }
  if (!workbench.value) {
    return false
  }
  return Math.abs(workbench.value.paper.full_score - props.examFullScore) > 0.005
})

const fullScoreMismatchText = computed(() => {
  if (!fullScoreMismatch.value || !workbench.value) {
    return ''
  }
  return `试卷当前满分 ${formatScore(workbench.value.paper.full_score)} 与考试满分 ${formatScore(
    props.examFullScore,
  )} 不一致，请调整题目分值后再导入成绩。`
})

const gradeModalTitle = computed(() => {
  if (pendingTarget.value) {
    return '认领并复核'
  }
  if (editingRecord.value) {
    return `复核 · ${editingRecord.value.student_name || '未命名学生'}`
  }
  if (gradeTarget.value) {
    return `录入批改 · ${gradeTarget.value.student_name}`
  }
  return '录入批改'
})

const gradeStudentInfo = computed(() => {
  if (editingRecord.value) {
    return {
      no: editingRecord.value.student_no,
      name: editingRecord.value.student_name || '未识别学生',
      source: gradeSourceOverride.value ?? editingRecord.value.source,
    }
  }
  if (gradeTarget.value) {
    return {
      no: gradeTarget.value.student_no,
      name: gradeTarget.value.student_name,
      source: gradeSourceOverride.value ?? 'manual',
    }
  }
  return { no: '', name: '', source: gradeSourceOverride.value ?? 'manual' }
})

const aiGradingDraft = computed(() => aiGradingResponse.value?.draft ?? null)

const gradeStatus = computed<GradingStatus | 'ungraded'>(() => {
  return editingRecord.value?.status ?? gradeTarget.value?.status ?? 'ungraded'
})

const finalizeBlocker = computed(() => {
  if (!workbench.value?.questions.length) {
    return '请先添加题目'
  }
  if (pendingTarget.value && !gradeForm.student_id) {
    return '请先认领名册学生'
  }
  for (let index = 0; index < questions.value.length; index += 1) {
    const question = questions.value[index]
    if (question.question_type !== 'solution') {
      continue
    }
    const draft = gradeItems.value[index]
    if (!draft) {
      return `第 ${questionLabel(question)} 题尚未初始化`
    }
    if (draft.awarded_parts.some((value) => String(value).trim() !== '')) {
      const problem = solutionPartsError(question, draft)
      if (problem) {
        return problem
      }
    } else {
      return `第 ${questionLabel(question)} 题还有解答题未评分`
    }
  }
  return ''
})

function emptyPaperDraft(): PaperDraft {
  return {
    title: props.examName || props.assignmentTitle || '',
    subject_name: '数学',
    paper_date: todayIso(),
    class_id: props.classId || '',
    wrong_threshold_percent: 60,
    description: '',
  }
}

function emptyQuestionDraft(sequence: number): QuestionDraft {
  return {
    sequence,
    question_no: String(sequence),
    question_type: 'choice',
    prompt: '',
    answer: '',
    score: 5,
    sub_scores: '',
    multi_rule: 'half',
    blank_rule: 'each',
    blank_count: 1,
    partial_score: '',
    knowledge_points: '',
    difficulty: 'medium',
  }
}

function formatScore(value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return '—'
  }
  return Number.isInteger(value) ? String(value) : String(Number(value.toFixed(2)))
}

function questionTypeLabel(value: string): string {
  return QUESTION_TYPE_LABELS[value] ?? value
}

function paperTypeLabel(value: string): string {
  return PAPER_TYPE_LABELS[value] ?? value
}

function gradingStatusLabel(value: string): string {
  return GRADING_STATUS_LABELS[value] ?? value
}

function gradingStatusClass(value: string): string {
  if (value === 'confirmed') {
    return 'primary'
  }
  if (value === 'reviewed') {
    return 'accent'
  }
  return 'muted'
}

function sourceLabel(value: string | null | undefined): string {
  if (!value) {
    return '手动录入'
  }
  return SOURCE_LABELS[value] ?? value
}

function questionLabel(question: AssessmentQuestion): string {
  return question.question_no || String(question.sequence)
}

function solutionPartScores(question: AssessmentQuestion): number[] {
  if (question.question_type !== 'solution') {
    return []
  }
  const parts = question.sub_scores
    .split(/[+,，]/)
    .map((item) => Number(item.trim()))
    .filter((item) => Number.isFinite(item) && item > 0)
  return parts.length ? parts : [question.score]
}

function solutionPartsError(question: AssessmentQuestion, draft: GradeItemDraft): string {
  const rawParts = draft.awarded_parts.map((value) => String(value ?? '').trim())
  const filledCount = rawParts.filter(Boolean).length
  if (filledCount === 0) {
    return `第 ${questionLabel(question)} 题还有解答题未评分`
  }
  if (filledCount !== rawParts.length) {
    return `第 ${questionLabel(question)} 题还有分问得分未填写`
  }
  const maximums = solutionPartScores(question)
  for (let index = 0; index < rawParts.length; index += 1) {
    const value = Number(rawParts[index])
    const maximum = maximums[index] ?? question.score
    if (!Number.isFinite(value)) {
      return `第 ${questionLabel(question)} 题第 ${index + 1} 问得分不是有效数字`
    }
    if (value < 0 || value > maximum + 0.005) {
      return `第 ${questionLabel(question)} 题第 ${index + 1} 问得分需在 0—${formatScore(maximum)} 之间`
    }
  }
  return ''
}

function matchesTarget(paper: AssessmentPaper): boolean {
  if (props.examId) {
    return paper.exam_id === props.examId
  }
  if (props.assignmentId) {
    return paper.assignment_id === props.assignmentId
  }
  return true
}

function setFeedback(
  tone: Feedback['tone'],
  title: string,
  detail = '',
  details: string[] = [],
): void {
  feedback.value = { tone, title, detail, details }
}

async function loadWorkbench(targetPaperId = selectedPaperId.value): Promise<void> {
  if (!targetPaperId) {
    workbench.value = null
    return
  }
  const requestId = ++workbenchRequestId
  workbenchLoading.value = true
  try {
    const data = await fetchGradingWorkbench(targetPaperId)
    if (requestId !== workbenchRequestId) {
      return
    }
    workbench.value = data
    error.value = ''
  } catch (caught) {
    if (requestId === workbenchRequestId) {
      workbench.value = null
      error.value = errorMessage(caught)
    }
  } finally {
    if (requestId === workbenchRequestId) {
      workbenchLoading.value = false
    }
  }
}

async function reloadAll(preferPaperId?: string): Promise<void> {
  loading.value = !papers.value.length
  error.value = ''
  try {
    const allPapers = await fetchAssessmentPapers()
    papers.value = allPapers.filter(matchesTarget)
    const preferred =
      preferPaperId && papers.value.some((item) => item.id === preferPaperId)
        ? preferPaperId
        : selectedPaperId.value && papers.value.some((item) => item.id === selectedPaperId.value)
          ? selectedPaperId.value
          : papers.value[0]?.id ?? ''
    selectedPaperId.value = preferred
    if (preferred) {
      await loadWorkbench(preferred)
    } else {
      workbench.value = null
    }
  } catch (caught) {
    error.value = errorMessage(caught)
  } finally {
    loading.value = false
  }
}

async function handlePaperChange(): Promise<void> {
  feedback.value = null
  workbench.value = null
  await loadWorkbench(selectedPaperId.value)
}

async function reloadCurrent(): Promise<void> {
  if (workspaceTab.value === 'submissions') {
    await loadSubmissions()
    return
  }
  if (!selectedPaperId.value) {
    await reloadAll()
    return
  }
  await reloadAll(selectedPaperId.value)
}

async function selectWorkspace(tab: 'grading' | 'submissions'): Promise<void> {
  workspaceTab.value = tab
  if (tab === 'submissions' && props.assignmentId && !submissions.value) {
    await loadSubmissions()
  }
}

function buildGradeItems(
  sourceQuestions: AssessmentQuestion[],
  record: GradingRecord | null,
): GradeItemDraft[] {
  return sourceQuestions.map((question) => {
    const savedItem = record?.items.find((item) => item.question_id === question.id)
    const partMaximums =
      question.question_type === 'solution' ? solutionPartScores(question) : []
    return {
      question_id: question.id,
      student_answer: savedItem?.student_answer ?? '',
      awarded_parts: partMaximums.map((_, index) => {
        const saved = savedItem?.awarded_parts?.[index]
        return saved === undefined ? '' : String(saved)
      }),
    }
  })
}

function clearResult(questionId: string): void {
  if (gradeResults.value[questionId]) {
    delete gradeResults.value[questionId]
  }
}

function openStudentGrade(student: GradingWorkbenchStudent): void {
  if (!workbench.value?.questions.length) {
    message.info('请先添加题目，再录入批改')
    return
  }
  pendingTarget.value = null
  gradeTarget.value = student
  editingRecord.value = null
  gradeSourceOverride.value = null
  gradeForm.student_id = student.student_id
  gradeForm.note = ''
  gradeResults.value = {}
  gradeItems.value = buildGradeItems(workbench.value.questions, null)
  gradeModalOpen.value = true
  if (student.record_id) {
    void loadRecordForGrade(student.record_id)
  }
}

function openPendingGrade(pending: GradingWorkbenchPending): void {
  if (!workbench.value?.questions.length) {
    message.info('请先添加题目，再复核记录')
    return
  }
  pendingTarget.value = pending
  gradeTarget.value = null
  editingRecord.value = null
  gradeSourceOverride.value = null
  gradeForm.student_id = ''
  gradeForm.note = ''
  gradeResults.value = {}
  gradeItems.value = buildGradeItems(workbench.value.questions, null)
  gradeModalOpen.value = true
  void loadRecordForGrade(pending.record_id)
}

async function loadRecordForGrade(recordId: string): Promise<void> {
  if (!workbench.value) {
    return
  }
  gradeRecordLoading.value = true
  try {
    const record = await fetchGradingRecord(recordId)
    editingRecord.value = record
    gradeForm.student_id = pendingTarget.value ? '' : record.student_id ?? ''
    gradeForm.note = record.note
    gradeResults.value = Object.fromEntries(record.items.map((item) => [item.question_id, item]))
    gradeItems.value = buildGradeItems(workbench.value.questions, record)
  } catch (caught) {
    message.error(errorMessage(caught))
    gradeModalOpen.value = false
  } finally {
    gradeRecordLoading.value = false
  }
}

function closeGradeModal(): void {
  if (!gradeSaving.value) {
    aiGradingModalOpen.value = false
    gradeModalOpen.value = false
  }
}

function resetAiGradingInputs(): void {
  aiAnswerText.value = ''
  aiImageDataUrl.value = ''
  aiImageName.value = ''
  aiImageError.value = ''
  if (aiImageInput.value) {
    aiImageInput.value.value = ''
  }
}

function openAiGradingModal(): void {
  if (!questions.value.length) {
    message.info('请先添加题目，再使用 AI 批改草稿')
    return
  }
  resetAiGrading()
  resetAiGradingInputs()
  aiGradingModalOpen.value = true
}

function closeAiGradingModal(): void {
  aiGradingModalOpen.value = false
}

function handleAiImageChange(event: Event): void {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  aiImageError.value = ''
  if (!file) {
    aiImageDataUrl.value = ''
    aiImageName.value = ''
    return
  }
  if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
    aiImageError.value = '仅支持 PNG、JPG、WebP 格式的答卷图片'
    input.value = ''
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    aiImageError.value = '答卷图片不能超过 5 MB，请压缩或裁剪后重试'
    input.value = ''
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    aiImageDataUrl.value = typeof reader.result === 'string' ? reader.result : ''
    aiImageName.value = file.name
  }
  reader.onerror = () => {
    aiImageError.value = '读取图片失败，请重新选择'
    aiImageDataUrl.value = ''
    aiImageName.value = ''
  }
  reader.readAsDataURL(file)
}

function clearAiImage(): void {
  aiImageDataUrl.value = ''
  aiImageName.value = ''
  aiImageError.value = ''
  if (aiImageInput.value) {
    aiImageInput.value.value = ''
  }
}

async function handleAiGradingGenerate(): Promise<void> {
  if (!selectedPaperId.value || aiGradingLoading.value) {
    return
  }
  if (!aiAnswerText.value.trim() && !aiImageDataUrl.value) {
    message.info('请填写学生作答文本或选择答卷图片')
    return
  }
  const studentId = pendingTarget.value
    ? gradeForm.student_id || null
    : gradeTarget.value?.student_id || null
  const result = await generateAiGrading(createAiGradingDraft, {
    paper_id: selectedPaperId.value,
    student_id: studentId,
    student_answer_text: aiAnswerText.value.trim(),
    image_data_url: aiImageDataUrl.value,
  })
  if (result?.mode === 'prompt') {
    message.info('未配置 DeepSeek API，已切换为提示词复制模式')
  }
}

async function handleAiGradingParsePaste(pasted: string): Promise<void> {
  const result = await parseAiGradingPaste(pasted)
  if (result?.draft) {
    message.success('已解析粘贴结果，请核对草稿后填入表单')
  }
}

function applyAiGradingDraft(): void {
  const draft = aiGradingResponse.value?.draft
  if (!draft) {
    return
  }
  const byId = new Map(draft.items.map((item) => [item.question_id, item]))
  questions.value.forEach((question, index) => {
    const item = byId.get(question.id)
    const row = gradeItems.value[index]
    if (!row || !item) {
      return
    }
    row.student_answer = item.student_answer || ''
    if (question.question_type === 'solution') {
      const partMaximums = solutionPartScores(question)
      row.awarded_parts = partMaximums.map((_, partIndex) => {
        const value = item.awarded_parts[partIndex]
        return value === undefined || value === null ? '' : String(value)
      })
    }
    clearResult(question.id)
  })
  if (draft.note) {
    const current = gradeForm.note.trim()
    gradeForm.note = current ? `${current}\n${draft.note}` : draft.note
  }
  gradeSourceOverride.value = 'ai'
  aiGradingModalOpen.value = false
  message.success('已填入 AI 批改草稿，请逐题核对后保存')
}

function answerPlaceholder(question: AssessmentQuestion): string {
  switch (question.question_type) {
    case 'choice':
      return '例如 A'
    case 'multi':
      return '例如 ABD'
    case 'blank':
      return '多个空用分号或换行分隔'
    case 'solution':
      return '记录学生关键步骤或答案要点'
    default:
      return '填写学生作答'
  }
}

function buildGradingPayload(): GradingItemPayload[] | null {
  const payloads: GradingItemPayload[] = []
  for (let index = 0; index < questions.value.length; index += 1) {
    const question = questions.value[index]
    const draft = gradeItems.value[index]
    if (!draft) {
      message.info(`第 ${questionLabel(question)} 题尚未初始化`)
      return null
    }
    if (question.question_type !== 'solution') {
      payloads.push({
        question_id: question.id,
        student_answer: draft.student_answer.trim(),
      })
      continue
    }
    const hasAnyPart = draft.awarded_parts.some((value) => String(value).trim() !== '')
    if (!hasAnyPart) {
      payloads.push({
        question_id: question.id,
        student_answer: draft.student_answer.trim(),
      })
      continue
    }
    const problem = solutionPartsError(question, draft)
    if (problem) {
      message.info(problem)
      return null
    }
    payloads.push({
      question_id: question.id,
      student_answer: draft.student_answer.trim(),
      awarded_parts: draft.awarded_parts.map((value) => Number(value)),
    })
  }
  return payloads
}

async function saveGrade(status: GradingStatus): Promise<void> {
  if (!selectedPaperId.value || !workbench.value || gradeSaving.value) {
    return
  }
  if (status !== 'draft' && finalizeBlocker.value) {
    message.info(finalizeBlocker.value)
    return
  }
  const items = buildGradingPayload()
  if (!items) {
    return
  }
  gradeSaving.value = true
  try {
    let saved: GradingRecord
    if (editingRecord.value) {
      const payload: GradingRecordUpdatePayload = {
        status,
        note: gradeForm.note,
        items,
      }
      if (pendingTarget.value && gradeForm.student_id) {
        payload.student_id = gradeForm.student_id
      }
      saved = await updateGradingRecord(editingRecord.value.id, payload)
    } else if (gradeTarget.value) {
      saved = await upsertGradingRecord(selectedPaperId.value, {
        student_id: gradeTarget.value.student_id,
        student_no: gradeTarget.value.student_no,
        student_name: gradeTarget.value.student_name,
        source: gradeSourceOverride.value ?? 'manual',
        status,
        note: gradeForm.note,
        items,
      })
    } else {
      return
    }
    gradeModalOpen.value = false
    message.success(
      `${saved.student_name || '该学生'}的批改已保存为${gradingStatusLabel(status)}`,
    )
    await loadWorkbench(selectedPaperId.value)
    emit('changed')
  } catch (caught) {
    message.error(errorMessage(caught))
  } finally {
    gradeSaving.value = false
  }
}

async function batchConfirm(): Promise<void> {
  if (!selectedPaperId.value || actionBusy.value) {
    return
  }
  actionBusy.value = 'confirm'
  try {
    const result = await confirmGradingRecords(selectedPaperId.value)
    setFeedback(
      result.confirmed_count > 0 ? 'success' : 'warning',
      result.message,
      result.confirmed_count > 0 ? '确认后的记录才可导入成绩或作业。' : '没有可确认的新记录。',
      result.skipped.map(
        (item) => `${item.student_name || '未命名学生'}：${item.reason}`,
      ),
    )
    message.info(result.message)
    await loadWorkbench(selectedPaperId.value)
    emit('changed')
  } catch (caught) {
    const detail = errorMessage(caught)
    setFeedback('warning', '批量确认失败', detail)
    message.error(detail)
  } finally {
    actionBusy.value = ''
  }
}

async function importToExam(): Promise<void> {
  if (!selectedPaperId.value || !props.examId || actionBusy.value) {
    return
  }
  actionBusy.value = 'import-exam'
  try {
    const result: GradingImportExamResult = await importPaperToExam(
      selectedPaperId.value,
      props.examId,
    )
    setFeedback(
      'success',
      result.message,
      `新增 ${result.created_count} 条，更新 ${result.updated_count} 条，跳过 ${result.skipped_count} 条；已录入 ${result.recorded_count} 人，未录入 ${result.missing_count} 人。`,
      result.skipped_records.map(
        (item) => `${item.student_name || '未命名学生'}（${gradingStatusLabel(item.status)}）`,
      ),
    )
    message.success(result.message)
    await loadWorkbench(selectedPaperId.value)
    emit('changed')
  } catch (caught) {
    const detail = errorMessage(caught)
    setFeedback('warning', '导入成绩失败', detail)
    message.error(detail)
  } finally {
    actionBusy.value = ''
  }
}

async function importToAssignment(): Promise<void> {
  if (!selectedPaperId.value || !props.assignmentId || actionBusy.value) {
    return
  }
  actionBusy.value = 'import-assignment'
  try {
    const result: GradingImportAssignmentResult = await importPaperToAssignment(
      selectedPaperId.value,
      props.assignmentId,
    )
    const unsubmitted = result.unsubmitted_students
    const unsubmittedDetails = unsubmitted
      .slice(0, 12)
      .map((item) => `${item.student_no ? `${item.student_no} ` : ''}${item.student_name}`)
    if (unsubmitted.length > 12) {
      unsubmittedDetails.push(`其余 ${unsubmitted.length - 12} 人请在提交明细中查看`)
    }
    setFeedback(
      'success',
      result.message,
      `新增 ${result.created_count} 条，更新 ${result.updated_count} 条，跳过 ${result.skipped_count} 条；已提交 ${result.submitted_count} 人，已批改 ${result.graded_count} 人，未交 ${result.unsubmitted_count} 人。`,
      unsubmittedDetails,
    )
    message.success(result.message)
    await loadWorkbench(selectedPaperId.value)
    submissions.value = null
    if (workspaceTab.value === 'submissions') {
      await loadSubmissions()
    }
    emit('changed')
  } catch (caught) {
    const detail = errorMessage(caught)
    setFeedback('warning', '导入作业失败', detail)
    message.error(detail)
  } finally {
    actionBusy.value = ''
  }
}

function openPaperCreate(): void {
  paperEditingId.value = null
  Object.assign(paperForm, emptyPaperDraft())
  paperModalOpen.value = true
}

function openPaperEdit(): void {
  const current = workbench.value?.paper ?? selectedPaper.value
  if (!current) {
    return
  }
  paperEditingId.value = current.id
  paperForm.title = current.title
  paperForm.subject_name = current.subject_name
  paperForm.paper_date = current.paper_date
  paperForm.class_id = current.class_id ?? props.classId ?? ''
  paperForm.wrong_threshold_percent = Number((current.wrong_threshold * 100).toFixed(1))
  paperForm.description = current.description
  paperModalOpen.value = true
}

function closePaperModal(): void {
  if (!paperSaving.value) {
    paperModalOpen.value = false
  }
}

async function savePaper(): Promise<void> {
  if (paperSaving.value) {
    return
  }
  const title = paperForm.title.trim()
  if (!title) {
    message.info('请填写试卷标题')
    return
  }
  const thresholdPercent = Number(paperForm.wrong_threshold_percent)
  if (!Number.isFinite(thresholdPercent) || thresholdPercent < 0 || thresholdPercent > 100) {
    message.info('主观题错题阈值需在 0—100 之间')
    return
  }
  const editingId = paperEditingId.value
  paperSaving.value = true
  try {
    let saved: AssessmentPaperDetail
    const common = {
      title,
      subject_name: paperForm.subject_name.trim() || '数学',
      paper_date: paperForm.paper_date || todayIso(),
      wrong_threshold: thresholdPercent / 100,
      description: paperForm.description,
    }
    if (editingId) {
      saved = await updateAssessmentPaper(editingId, common)
      message.success('试卷设置已更新')
    } else {
      saved = await createAssessmentPaper({
        ...common,
        paper_type: resolvedPaperType.value,
        class_id: paperForm.class_id || props.classId || null,
        exam_id: props.examId || null,
        assignment_id: props.examId ? null : props.assignmentId || null,
      })
      message.success('试卷已创建，请继续添加题目')
    }
    paperModalOpen.value = false
    await reloadAll(saved.id)
    if (!editingId && !saved.questions.length) {
      await openQuestionManager()
    }
  } catch (caught) {
    message.error(errorMessage(caught))
  } finally {
    paperSaving.value = false
  }
}

function resetQuestionForm(sequence: number): void {
  questionEditingId.value = null
  Object.assign(questionForm, emptyQuestionDraft(sequence))
}

function nextQuestionSequence(): number {
  const items = questionPaperDetail.value?.questions ?? []
  return Math.max(0, ...items.map((item) => item.sequence)) + 1
}

async function loadQuestionDetail(): Promise<void> {
  if (!selectedPaperId.value) {
    return
  }
  questionLoading.value = true
  try {
    questionPaperDetail.value = await fetchAssessmentPaperDetail(selectedPaperId.value)
  } catch (caught) {
    message.error(errorMessage(caught))
  } finally {
    questionLoading.value = false
  }
}

async function openQuestionManager(): Promise<void> {
  if (!selectedPaperId.value) {
    return
  }
  questionModalOpen.value = true
  await loadQuestionDetail()
  resetQuestionForm(nextQuestionSequence())
}

function closeQuestionModal(): void {
  if (!questionSaving.value) {
    questionModalOpen.value = false
  }
}

function editQuestion(question: AssessmentQuestion): void {
  questionEditingId.value = question.id
  questionForm.sequence = question.sequence
  questionForm.question_no = question.question_no
  questionForm.question_type = question.question_type
  questionForm.prompt = question.prompt
  questionForm.answer = question.answer
  questionForm.score = question.score
  questionForm.sub_scores = question.sub_scores
  questionForm.multi_rule = question.multi_rule || 'half'
  questionForm.blank_rule = question.blank_rule || 'each'
  questionForm.blank_count = question.blank_count
  questionForm.partial_score = question.partial_score === null ? '' : question.partial_score
  questionForm.knowledge_points = question.knowledge_points.join('，')
  questionForm.difficulty = question.difficulty || 'medium'
}

function parseSubScores(text: string): number[] | null {
  if (!text.trim()) {
    return []
  }
  const rawParts = text.split(/[+,，]/).map((item) => item.trim())
  if (rawParts.some((item) => item === '')) {
    return null
  }
  const parts = rawParts.map((item) => Number(item))
  if (parts.some((item) => !Number.isFinite(item) || item <= 0)) {
    return null
  }
  return parts
}

async function saveQuestion(): Promise<void> {
  if (!selectedPaperId.value || questionSaving.value) {
    return
  }
  const sequence = Number(questionForm.sequence)
  if (!Number.isInteger(sequence) || sequence <= 0) {
    message.info('题序必须是大于 0 的整数')
    return
  }
  const questionType = questionForm.question_type
  const score = Number(questionForm.score)
  if (!Number.isFinite(score) || score <= 0) {
    message.info('题目分值必须大于 0')
    return
  }
  const answer = questionForm.answer.trim()
  if (questionType !== 'solution' && !answer) {
    message.info('请填写参考答案')
    return
  }
  const subScoresText = ['blank', 'solution'].includes(questionType)
    ? questionForm.sub_scores.trim()
    : ''
  const subParts = parseSubScores(subScoresText)
  if (subParts === null) {
    message.info('分项分值格式不正确，请使用 3+3+4 这样的写法')
    return
  }
  if (subParts.length) {
    const total = subParts.reduce((sum, item) => sum + item, 0)
    if (Math.abs(total - score) > 0.005) {
      message.info(`分项分值合计 ${formatScore(total)} 必须等于题目分值 ${formatScore(score)}`)
      return
    }
  }
  let blankCount = Math.max(1, Number(questionForm.blank_count) || 1)
  if (questionType === 'blank' && subParts.length) {
    blankCount = subParts.length
  }
  let partialScore: number | null = null
  if (questionType === 'multi' && questionForm.multi_rule === 'fixed') {
    partialScore = Number(questionForm.partial_score)
    if (!Number.isFinite(partialScore) || partialScore < 0 || partialScore > score) {
      message.info('固定部分分需在 0 与题目分值之间')
      return
    }
  }
  const knowledgePoints = questionForm.knowledge_points
    .split(/[，,、;；\n]+/)
    .map((item) => item.trim())
    .filter(Boolean)
  questionSaving.value = true
  try {
    const payload = {
      sequence,
      question_no: questionForm.question_no.trim() || String(sequence),
      question_type: questionType,
      prompt: questionForm.prompt.trim(),
      answer,
      score,
      sub_scores: subScoresText,
      multi_rule: questionForm.multi_rule,
      blank_rule: questionForm.blank_rule,
      blank_count: questionType === 'blank' ? blankCount : 1,
      partial_score: partialScore,
      knowledge_points: knowledgePoints,
      difficulty: questionForm.difficulty,
    }
    if (questionEditingId.value) {
      await updateAssessmentQuestion(selectedPaperId.value, questionEditingId.value, payload)
      message.success('题目已更新')
    } else {
      await addAssessmentQuestion(selectedPaperId.value, payload)
      message.success('题目已添加')
    }
    await Promise.all([
      loadQuestionDetail(),
      reloadAll(selectedPaperId.value),
    ])
    resetQuestionForm(nextQuestionSequence())
  } catch (caught) {
    message.error(errorMessage(caught))
  } finally {
    questionSaving.value = false
  }
}

async function loadSubmissions(): Promise<void> {
  if (!props.assignmentId) {
    return
  }
  submissionsLoading.value = true
  submissionsError.value = ''
  try {
    const data = await fetchAssignmentSubmissions(props.assignmentId)
    submissions.value = data
    submissionRows.value = data.items.map((item) => ({
      id: item.id,
      student_no: item.student_no,
      student_name: item.student_name,
      grading_record_id: item.grading_record_id,
      status: item.status,
      score: item.score === null ? '' : String(item.score),
      note: item.note,
      saving: false,
    }))
  } catch (caught) {
    submissionsError.value = errorMessage(caught)
  } finally {
    submissionsLoading.value = false
  }
}

function submissionStatusLabel(value: string): string {
  return SUBMISSION_STATUS_LABELS[value] ?? value
}

function submissionStatusClass(value: string): string {
  if (value === 'excellent') {
    return 'accent'
  }
  if (value === 'needs_correction') {
    return 'danger'
  }
  if (value === 'graded' || value === 'submitted') {
    return 'primary'
  }
  return 'muted'
}

async function saveSubmission(row: SubmissionDraftRow): Promise<void> {
  if (!props.assignmentId || row.saving) {
    return
  }
  let score: number | null = null
  if (row.status !== 'unsubmitted') {
    const raw = String(row.score ?? '').trim()
    if (raw !== '') {
      const value = Number(raw)
      if (!Number.isFinite(value) || value < 0 || value > 1000) {
        message.info('提交得分需在 0—1000 之间')
        return
      }
      score = value
    }
  }
  row.saving = true
  try {
    await updateAssignmentSubmission(props.assignmentId, row.id, {
      status: row.status,
      score,
      note: row.note,
    })
    message.success(`${row.student_name}的提交状态已更新`)
    await loadSubmissions()
    emit('changed')
  } catch (caught) {
    message.error(errorMessage(caught))
  } finally {
    row.saving = false
  }
}

watch(
  () => [props.examId, props.assignmentId, props.classId],
  () => {
    selectedPaperId.value = ''
    papers.value = []
    workbench.value = null
    feedback.value = null
    submissions.value = null
    submissionRows.value = []
    workspaceTab.value = 'grading'
    void reloadAll()
  },
)

onMounted(() => {
  void reloadAll()
  if (props.assignmentId) {
    void loadSubmissions()
  }
})
</script>

<template>
  <section class="grading-workbench">
    <div v-if="assignmentId" class="cls-segmented grading-workspace-tabs" role="tablist" aria-label="作业批改视图">
      <button
        type="button"
        class="grading-tab-workbench"
        :class="{ active: workspaceTab === 'grading' }"
        :aria-selected="workspaceTab === 'grading'"
        @click="selectWorkspace('grading')"
      >
        逐题批改
      </button>
      <button
        type="button"
        class="grading-tab-submissions"
        :class="{ active: workspaceTab === 'submissions' }"
        :aria-selected="workspaceTab === 'submissions'"
        @click="selectWorkspace('submissions')"
      >
        提交明细
      </button>
    </div>

    <div v-if="workspaceTab === 'grading'" class="grading-top">
      <label class="grading-paper-picker">
        <span>批改试卷</span>
        <select
          v-if="papers.length"
          v-model="selectedPaperId"
          class="cls-select grading-paper-select"
          @change="handlePaperChange"
        >
          <option v-for="item in papers" :key="item.id" :value="item.id">
            {{ item.title }}（{{ item.question_count }} 题 / {{ formatScore(item.full_score) }} 分）
          </option>
        </select>
        <span v-else class="grading-no-paper">尚未关联试卷</span>
      </label>
      <div class="grading-top-actions">
        <button
          type="button"
          class="cls-btn small"
          :class="papers.length ? 'ghost' : 'primary'"
          @click="openPaperCreate"
        >
          <AppIcon name="plus" :size="14" />
          新建试卷
        </button>
        <button
          v-if="selectedPaper"
          type="button"
          class="cls-btn ghost small grading-paper-edit-btn"
          @click="openPaperEdit"
        >
          <AppIcon name="edit" :size="14" />
          试卷设置
        </button>
        <button type="button" class="cls-btn ghost small grading-refresh-btn" @click="reloadCurrent">
          <AppIcon name="refresh" :size="14" />
          刷新
        </button>
      </div>
    </div>

    <div v-else class="grading-top grading-submissions-top">
      <div>
        <strong>{{ assignmentTitle || submissions?.assignment_title || '作业提交明细' }}</strong>
        <p>批改台导入后会生成逐生提交状态，也可在这里人工调整。</p>
      </div>
      <button type="button" class="cls-btn ghost small" @click="loadSubmissions">
        <AppIcon name="refresh" :size="14" />
        刷新
      </button>
    </div>

    <template v-if="workspaceTab === 'grading'">
      <div v-if="loading && !papers.length" class="cls-loading">正在读取试卷与批改数据…</div>

      <p v-else-if="error" class="cls-error grading-load-error" role="alert">
        <span>{{ error }}</span>
        <button type="button" class="cls-btn ghost small" @click="reloadAll()">重试</button>
      </p>

      <div v-else-if="!selectedPaper" class="cls-empty grading-empty">
        <strong>还没有与{{ examId ? '这场考试' : assignmentId ? '这项作业' : '当前工作项' }}关联的试卷</strong>
        <p>先新建试卷并添加题目，之后可按班级名册录入、复核并导入成绩或作业。</p>
        <button type="button" class="cls-btn primary grading-empty-btn" @click="openPaperCreate">
          <AppIcon name="plus" :size="15" />
          新建试卷
        </button>
      </div>

      <div v-else-if="workbenchLoading && !workbench" class="cls-loading">正在读取批改台…</div>

      <template v-else-if="workbench">
        <div class="grading-paper-meta">
          <div>
            <strong>{{ workbench.paper.title }}</strong>
            <span>
              {{ paperTypeLabel(workbench.paper.paper_type) }} · {{ workbench.paper.subject_name }} ·
              {{ formatDate(workbench.paper.paper_date) }} · 满分
              {{ formatScore(workbench.paper.full_score) }} · {{ workbench.paper.question_count }} 题
            </span>
          </div>
          <span class="cls-tag">{{ workbench.paper.class_name || '未关联班级' }}</span>
        </div>

        <p v-if="!hasQuestions" class="grading-warning">
          试卷还没有题目，当前无法录入批改。请先完成题目与参考答案配置。
        </p>
        <p v-else-if="!workbench.paper.class_id" class="grading-warning">
          试卷未关联班级，系统无法自动合并名册；已有记录会进入待确认队列。
        </p>
        <p v-if="fullScoreMismatch" class="grading-warning">{{ fullScoreMismatchText }}</p>

        <div v-if="summary" class="grading-stats">
          <div class="grading-stat">
            <small>名册人数</small>
            <strong>{{ summary.total_students }}</strong>
          </div>
          <div class="grading-stat">
            <small>已批</small>
            <strong>{{ summary.graded }}</strong>
          </div>
          <div class="grading-stat">
            <small>未批</small>
            <strong>{{ summary.ungraded }}</strong>
          </div>
          <div class="grading-stat">
            <small>草稿 / 待复核</small>
            <strong>{{ summary.draft + summary.reviewed }}</strong>
          </div>
          <div class="grading-stat" :class="{ warning: needsGradingTotal > 0 }">
            <small>待评分题</small>
            <strong>{{ needsGradingTotal }}</strong>
          </div>
          <div class="grading-stat" :class="{ warning: summary.pending_count > 0 }">
            <small>待确认队列</small>
            <strong>{{ summary.pending_count }}</strong>
          </div>
          <div class="grading-stat">
            <small>已确认</small>
            <strong>{{ summary.confirmed }}</strong>
          </div>
        </div>

        <div class="grading-toolbar">
          <div class="grading-toolbar-group">
            <button
              type="button"
              class="cls-btn small grading-questions-btn"
              @click="openQuestionManager"
            >
              <AppIcon name="document" :size="14" />
              题目设置
            </button>
            <button
              type="button"
              class="cls-btn secondary small grading-confirm-btn"
              :disabled="
                actionBusy === 'confirm' ||
                !summary ||
                summary.draft + summary.reviewed <= 0
              "
              @click="batchConfirm"
            >
              <AppIcon name="check" :size="14" />
              {{ actionBusy === 'confirm' ? '确认中…' : '批量确认' }}
            </button>
            <button
              v-if="examId"
              type="button"
              class="cls-btn primary small grading-import-exam-btn"
              :disabled="
                actionBusy === 'import-exam' ||
                !summary?.ready_for_import ||
                fullScoreMismatch
              "
              @click="importToExam"
            >
              <AppIcon name="download" :size="14" />
              {{ actionBusy === 'import-exam' ? '导入中…' : '导入成绩' }}
            </button>
            <button
              v-if="assignmentId"
              type="button"
              class="cls-btn primary small grading-import-assignment-btn"
              :disabled="actionBusy === 'import-assignment' || !summary?.ready_for_import"
              @click="importToAssignment"
            >
              <AppIcon name="download" :size="14" />
              {{ actionBusy === 'import-assignment' ? '导入中…' : '导入作业' }}
            </button>
          </div>
          <span class="grading-toolbar-hint">
            仅“已确认”记录会进入成绩或作业；未评分解答题会跳过。
          </span>
        </div>

        <div v-if="feedback" class="grading-feedback" :class="feedback.tone">
          <strong>{{ feedback.title }}</strong>
          <p v-if="feedback.detail">{{ feedback.detail }}</p>
          <ul v-if="feedback.details.length">
            <li v-for="(line, index) in feedback.details" :key="index">{{ line }}</li>
          </ul>
        </div>

        <div v-if="students.length" class="cls-table-wrap grading-table-wrap">
          <table class="cls-table grading-table">
            <thead>
              <tr>
                <th>学号</th>
                <th>姓名</th>
                <th>状态</th>
                <th>总分</th>
                <th>错题</th>
                <th>待评分</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="student in students" :key="student.student_id" class="grading-student-row">
                <td class="num">{{ student.student_no || '—' }}</td>
                <td>
                  <strong>{{ student.student_name }}</strong>
                  <small v-if="student.source" class="grading-source">
                    {{ sourceLabel(student.source) }}
                  </small>
                </td>
                <td>
                  <span class="cls-tag" :class="gradingStatusClass(student.status)">
                    {{ gradingStatusLabel(student.status) }}
                  </span>
                </td>
                <td class="num">
                  <template v-if="student.total_score !== null">
                    <strong>{{ formatScore(student.total_score) }}</strong>
                    <small class="grading-full-score"> / {{ formatScore(workbench.paper.full_score) }}</small>
                  </template>
                  <span v-else class="muted">—</span>
                </td>
                <td class="num">{{ student.wrong_count }}</td>
                <td class="num">
                  <span :class="{ 'grading-needs-score': student.needs_grading_count > 0 }">
                    {{ student.needs_grading_count }}
                  </span>
                </td>
                <td>
                  <button
                    type="button"
                    class="cls-action-link grading-open-student-btn"
                    :disabled="!hasQuestions"
                    @click="openStudentGrade(student)"
                  >
                    {{ student.record_id ? '复核' : '录入' }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-else class="cls-empty grading-roster-empty">
          <strong>暂无名册学生</strong>
          <p>请先为试卷关联班级并导入学生名册；已录记录可在下方待确认队列中处理。</p>
        </div>

        <section v-if="pendingRecords.length" class="grading-pending">
          <header class="grading-section-head">
            <div>
              <h4>待确认队列</h4>
              <p>未识别、非本班或重复的记录集中在这里；认领学生后移出队列。</p>
            </div>
            <span class="cls-chip danger">{{ pendingRecords.length }} 条待处理</span>
          </header>
          <div class="grading-pending-list">
            <article
              v-for="pending in pendingRecords"
              :key="pending.record_id"
              class="grading-pending-item"
            >
              <div class="grading-pending-main">
                <strong>{{ pending.student_name || '未识别学生' }}</strong>
                <span v-if="pending.student_no" class="grading-pending-no">
                  学号 {{ pending.student_no }}
                </span>
                <p>{{ pending.reason }}</p>
              </div>
              <div class="grading-pending-meta">
                <span class="cls-tag" :class="gradingStatusClass(pending.status)">
                  {{ gradingStatusLabel(pending.status) }}
                </span>
                <span>总分 {{ formatScore(pending.total_score) }}</span>
                <span>待评分 {{ pending.needs_grading_count }}</span>
              </div>
              <button
                type="button"
                class="cls-btn secondary small grading-claim-btn"
                :disabled="!hasQuestions"
                @click="openPendingGrade(pending)"
              >
                认领复核
              </button>
            </article>
          </div>
        </section>
      </template>
    </template>

    <template v-else>
      <p v-if="submissionsError" class="cls-error grading-load-error" role="alert">
        <span>{{ submissionsError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadSubmissions">重试</button>
      </p>

      <template v-if="submissions">
        <div class="grading-stats submission-stats">
          <div class="grading-stat">
            <small>班级人数</small>
            <strong>{{ submissions.summary.total_students }}</strong>
          </div>
          <div class="grading-stat">
            <small>已提交</small>
            <strong>{{ submissions.summary.submitted_count }}</strong>
          </div>
          <div class="grading-stat">
            <small>已批改</small>
            <strong>{{ submissions.summary.graded_count }}</strong>
          </div>
          <div class="grading-stat" :class="{ warning: submissions.summary.unsubmitted_count > 0 }">
            <small>未交</small>
            <strong>{{ submissions.summary.unsubmitted_count }}</strong>
          </div>
          <div class="grading-stat">
            <small>优秀</small>
            <strong>{{ submissions.summary.excellent_count }}</strong>
          </div>
          <div class="grading-stat" :class="{ warning: submissions.summary.needs_correction_count > 0 }">
            <small>需订正</small>
            <strong>{{ submissions.summary.needs_correction_count }}</strong>
          </div>
        </div>
      </template>

      <div v-if="submissionsLoading && !submissionRows.length" class="cls-loading">正在读取提交明细…</div>

      <div v-else-if="submissionRows.length" class="cls-table-wrap grading-table-wrap">
        <table class="cls-table grading-table submission-table">
          <thead>
            <tr>
              <th>学号</th>
              <th>姓名</th>
              <th>当前状态</th>
              <th>调整状态</th>
              <th>分数</th>
              <th>备注</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in submissionRows" :key="row.id" class="submission-row">
              <td class="num">{{ row.student_no || '—' }}</td>
              <td>
                <strong>{{ row.student_name }}</strong>
                <small v-if="row.grading_record_id" class="grading-source">来自批改台</small>
              </td>
              <td>
                <span class="cls-tag" :class="submissionStatusClass(row.status)">
                  {{ submissionStatusLabel(row.status) }}
                </span>
              </td>
              <td>
                <select v-model="row.status" class="cls-select small submission-status-select">
                  <option v-for="option in SUBMISSION_STATUS_OPTIONS" :key="option.value" :value="option.value">
                    {{ option.label }}
                  </option>
                </select>
              </td>
              <td>
                <input
                  v-model="row.score"
                  class="cls-input small submission-score-input"
                  type="number"
                  min="0"
                  max="1000"
                  step="0.5"
                  :disabled="row.status === 'unsubmitted'"
                  placeholder="分数"
                />
              </td>
              <td>
                <input
                  v-model="row.note"
                  class="cls-input small submission-note-input"
                  type="text"
                  maxlength="200"
                  placeholder="订正要求或备注"
                />
              </td>
              <td>
                <button
                  type="button"
                  class="cls-btn small primary submission-save-btn"
                  :disabled="row.saving"
                  @click="saveSubmission(row)"
                >
                  {{ row.saving ? '保存中…' : '保存' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-else-if="!submissionsLoading" class="cls-empty grading-empty">
        <strong>还没有逐生提交明细</strong>
        <p>在“逐题批改”中确认记录并导入作业后，这里会生成提交状态和未交名单。</p>
      </div>
    </template>

    <Teleport to="body">
      <div
        v-if="gradeModalOpen"
        class="cls-modal-layer grading-inner-layer"
        role="dialog"
        aria-modal="true"
        aria-label="批改录入"
      >
        <div class="cls-modal-backdrop" @click="closeGradeModal"></div>
        <div class="cls-modal grading-modal">
          <header class="cls-modal-head">
            <div>
              <h2>{{ gradeModalTitle }}</h2>
              <p>客观题按参考答案自动判分；解答题填写分问得分后再确认。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeGradeModal">
              <AppIcon name="close" :size="17" />
            </button>
          </header>

          <div class="cls-modal-body">
            <div v-if="gradeRecordLoading" class="cls-loading">正在读取批改记录…</div>

            <template v-else>
              <div class="grading-student-bar">
                <template v-if="pendingTarget">
                  <label class="cls-field grading-student-select-field">
                    <span>认领到名册学生</span>
                    <select
                      v-model="gradeForm.student_id"
                      class="cls-select grading-student-select"
                      :disabled="!students.length"
                    >
                      <option value="">请选择学生</option>
                      <option
                        v-for="student in students"
                        :key="student.student_id"
                        :value="student.student_id"
                        :disabled="Boolean(student.record_id)"
                      >
                        {{ student.student_no ? `${student.student_no} · ` : '' }}{{ student.student_name }}{{
                          student.record_id ? '（已有记录）' : ''
                        }}
                      </option>
                    </select>
                  </label>
                  <p v-if="!students.length" class="grading-inline-warning">
                    试卷尚未关联班级名册，暂时无法认领学生。
                  </p>
                  <div class="grading-student-source">
                    <span>原记录：{{ pendingTarget.student_name || '未识别学生' }}</span>
                    <span v-if="pendingTarget.student_no">学号 {{ pendingTarget.student_no }}</span>
                  </div>
                </template>
                <template v-else>
                  <div class="grading-student-identity">
                    <span class="grading-student-no">{{ gradeStudentInfo.no || '无学号' }}</span>
                    <strong>{{ gradeStudentInfo.name }}</strong>
                  </div>
                  <div class="grading-student-source">
                    <span class="cls-tag" :class="gradingStatusClass(gradeStatus)">
                      {{ gradingStatusLabel(gradeStatus) }}
                    </span>
                    <span>{{ sourceLabel(gradeStudentInfo.source) }}</span>
                    <span v-if="workbench">满分 {{ formatScore(workbench.paper.full_score) }}</span>
                  </div>
                </template>
              </div>

              <div class="ai-grading-bar">
                <div>
                  <strong>AI 批改草稿</strong>
                  <span>支持粘贴作答文本或上传答卷图片；应用后仍可修改，不会自动保存。</span>
                </div>
                <button
                  type="button"
                  class="cls-btn secondary small ai-grading-open-btn"
                  :disabled="!questions.length || gradeRecordLoading"
                  @click="openAiGradingModal"
                >
                  <AppIcon name="knowledge" :size="14" />
                  AI 批改草稿
                </button>
              </div>

              <div v-if="!questions.length" class="cls-empty">
                <strong>试卷还没有题目</strong>
                <p>请先关闭批改窗口，在“题目设置”中添加题目和参考答案。</p>
              </div>

              <div v-else class="grade-question-list">
                <article
                  v-for="(question, qIndex) in questions"
                  :key="question.id"
                  class="grade-question-card"
                >
                  <header class="grade-question-head">
                    <div class="grade-question-title">
                      <strong>第 {{ question.question_no || question.sequence }} 题</strong>
                      <span class="cls-tag">{{ questionTypeLabel(question.question_type) }}</span>
                      <span class="grade-question-score">{{ formatScore(question.score) }} 分</span>
                    </div>
                    <span
                      v-if="gradeResults[question.id]"
                      class="cls-tag grade-saved-tag"
                      :class="
                        gradeResults[question.id].needs_grading
                          ? 'accent'
                          : gradeResults[question.id].is_full_mark
                            ? 'primary'
                            : gradeResults[question.id].is_wrong
                              ? 'danger'
                              : 'muted'
                      "
                    >
                      上次保存：
                      {{
                        gradeResults[question.id].needs_grading
                          ? '待评分'
                          : `${formatScore(gradeResults[question.id].score)} 分`
                      }}
                    </span>
                  </header>

                  <p v-if="question.prompt" class="grade-question-prompt">{{ question.prompt }}</p>
                  <p v-if="question.answer" class="grade-reference">
                    参考答案：{{ question.answer }}
                  </p>
                  <p v-if="question.sub_scores" class="grade-subscore-hint">
                    分问 / 分空分值：{{ question.sub_scores }}
                  </p>

                  <label class="cls-field grade-answer-field">
                    <span>学生作答</span>
                    <select
                      v-if="question.question_type === 'judge'"
                      v-model="gradeItems[qIndex].student_answer"
                      class="cls-select"
                      @change="clearResult(question.id)"
                    >
                      <option value="">未作答</option>
                      <option value="对">对</option>
                      <option value="错">错</option>
                    </select>
                    <textarea
                      v-else-if="question.question_type === 'solution'"
                      v-model="gradeItems[qIndex].student_answer"
                      class="cls-textarea grade-answer-textarea"
                      rows="2"
                      :placeholder="answerPlaceholder(question)"
                      @input="clearResult(question.id)"
                    ></textarea>
                    <input
                      v-else
                      v-model="gradeItems[qIndex].student_answer"
                      class="cls-input"
                      type="text"
                      :placeholder="answerPlaceholder(question)"
                      @input="clearResult(question.id)"
                    />
                  </label>

                  <div v-if="question.question_type === 'solution'" class="grade-part-grid">
                    <label
                      v-for="(partMax, pIndex) in solutionPartScores(question)"
                      :key="pIndex"
                      class="cls-field grade-part-field"
                    >
                      <span>第 {{ pIndex + 1 }} 问得分 / {{ formatScore(partMax) }}</span>
                      <input
                        v-model="gradeItems[qIndex].awarded_parts[pIndex]"
                        class="cls-input grade-part-input"
                        type="number"
                        min="0"
                        :max="partMax"
                        step="0.5"
                        placeholder="留空待评"
                        @input="clearResult(question.id)"
                      />
                    </label>
                  </div>

                  <div v-if="gradeResults[question.id]" class="grade-result">
                    <strong>
                      得分 {{ formatScore(gradeResults[question.id].score) }} /
                      {{ formatScore(gradeResults[question.id].full_score) }}
                      <template v-if="gradeResults[question.id].is_wrong"> · 计入错题</template>
                    </strong>
                    <span>{{ gradeResults[question.id].detail }}</span>
                  </div>
                </article>
              </div>

              <label class="cls-field grade-note-field">
                <span>批改备注</span>
                <textarea
                  v-model="gradeForm.note"
                  class="cls-textarea"
                  rows="2"
                  placeholder="典型错误、书写问题或面批提示"
                ></textarea>
              </label>
            </template>
          </div>

          <footer class="cls-modal-foot grade-modal-foot">
            <span v-if="finalizeBlocker && questions.length" class="grading-finalize-hint">
              {{ finalizeBlocker }}
            </span>
            <button type="button" class="cls-btn ghost" :disabled="gradeSaving" @click="closeGradeModal">
              取消
            </button>
            <button
              type="button"
              class="cls-btn secondary grade-save-draft-btn"
              :disabled="gradeSaving || gradeRecordLoading || !questions.length"
              @click="saveGrade('draft')"
            >
              {{ gradeSaving ? '保存中…' : '保存草稿' }}
            </button>
            <button
              type="button"
              class="cls-btn grade-save-reviewed-btn"
              :disabled="gradeSaving || gradeRecordLoading || Boolean(finalizeBlocker)"
              @click="saveGrade('reviewed')"
            >
              保存并复核
            </button>
            <button
              type="button"
              class="cls-btn primary grade-save-confirmed-btn"
              :disabled="gradeSaving || gradeRecordLoading || Boolean(finalizeBlocker)"
              @click="saveGrade('confirmed')"
            >
              确认批改
            </button>
          </footer>
        </div>
      </div>
    </Teleport>

    <AiDraftModal
      :open="aiGradingModalOpen"
      title="AI 批改草稿"
      subtitle="根据题目、参考答案和评分规则生成建议评分；学生姓名会先脱敏，结果仅作草稿。"
      :response="aiGradingResponse"
      :loading="aiGradingLoading"
      :error="aiGradingError"
      generate-label="生成批改草稿"
      apply-label="填入批改表单"
      :generate-disabled="!aiAnswerText.trim() && !aiImageDataUrl"
      generate-disabled-hint="请填写学生作答文本或选择答卷图片"
      @close="closeAiGradingModal"
      @generate="handleAiGradingGenerate"
      @parse-paste="handleAiGradingParsePaste"
      @apply="applyAiGradingDraft"
    >
      <template #controls>
        <div class="ai-grading-form">
          <p class="ai-grading-tip">
            应用草稿会覆盖当前批改表单中的作答与分问得分，但不会自动保存；图片仅在配置视觉模型时发送。
          </p>
          <label class="cls-field">
            <span>学生作答文本</span>
            <textarea
              v-model="aiAnswerText"
              class="cls-textarea ai-grading-textarea"
              rows="4"
              placeholder="可粘贴 OCR 识别文本或手写作答转写，例如：1. A  2. ..."
            ></textarea>
          </label>
          <div class="ai-grading-image-row">
            <label class="cls-btn secondary small ai-image-pick-btn">
              <input
                ref="aiImageInput"
                class="ai-image-input"
                type="file"
                accept="image/png,image/jpeg,image/webp"
                @change="handleAiImageChange"
              />
              <AppIcon name="document" :size="14" />
              选择答卷图片
            </label>
            <span v-if="aiImageName" class="ai-image-name">{{ aiImageName }}</span>
            <button v-if="aiImageDataUrl" type="button" class="cls-btn ghost small" @click="clearAiImage">
              移除图片
            </button>
            <span class="ai-image-hint">PNG / JPG / WebP，≤ 5 MB</span>
          </div>
          <p v-if="aiImageError" class="ai-image-error">{{ aiImageError }}</p>
        </div>
      </template>
      <template #draft>
        <div v-if="aiGradingDraft" class="ai-grading-preview">
          <p v-if="aiGradingDraft.recognized_text" class="ai-grading-recognized">
            <strong>识别文本：</strong>{{ aiGradingDraft.recognized_text }}
          </p>
          <div v-if="aiGradingDraft.warnings.length" class="cls-notice warning ai-grading-warnings">
            <ul>
              <li v-for="warning in aiGradingDraft.warnings" :key="warning">{{ warning }}</li>
            </ul>
          </div>
          <div v-if="aiGradingDraft.items.length" class="cls-table-wrap">
            <table class="cls-table ai-grading-table">
              <thead>
                <tr>
                  <th>题号</th>
                  <th>识别作答</th>
                  <th>建议得分</th>
                  <th>置信度</th>
                  <th>依据 / 待复核</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in aiGradingDraft.items" :key="item.question_id">
                  <td>
                    <strong>{{ item.question_no }}</strong>
                    <span class="cls-tag muted">{{ questionTypeLabel(item.question_type) }}</span>
                  </td>
                  <td>{{ item.student_answer || '—' }}</td>
                  <td class="num">
                    {{
                      item.suggested_score === null
                        ? '待人工评分'
                        : `${formatScore(item.suggested_score)} / ${formatScore(item.full_score)}`
                    }}
                  </td>
                  <td>
                    {{ item.confidence === 'high' ? '高' : item.confidence === 'low' ? '低' : '中' }}
                  </td>
                  <td>
                    <span v-if="item.needs_review" class="cls-tag danger">需复核</span>
                    <span>{{ item.reason || item.score_detail || '—' }}</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <p v-else class="overview-muted">草稿未包含可回填本试卷的题目。</p>
          <p v-if="aiGradingDraft.note" class="ai-grading-note">
            <strong>整体备注：</strong>{{ aiGradingDraft.note }}
          </p>
        </div>
      </template>
    </AiDraftModal>

    <Teleport to="body">
      <div
        v-if="paperModalOpen"
        class="cls-modal-layer grading-inner-layer"
        role="dialog"
        aria-modal="true"
        aria-label="试卷设置"
      >
        <div class="cls-modal-backdrop" @click="closePaperModal"></div>
        <form class="cls-modal paper-modal" @submit.prevent="savePaper">
          <header class="cls-modal-head">
            <div>
              <h2>{{ paperEditingId ? '试卷设置' : '新建试卷' }}</h2>
              <p>{{ targetLabel }} · {{ paperTypeLabel(resolvedPaperType) }}</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closePaperModal">
              <AppIcon name="close" :size="17" />
            </button>
          </header>

          <div class="cls-modal-body">
            <div class="paper-link-note">
              <span class="cls-tag">{{ paperTypeLabel(resolvedPaperType) }}</span>
              <span>{{ targetLabel }}</span>
              <span v-if="paperEditingId && workbench">
                当前 {{ workbench.paper.question_count }} 题 / 满分
                {{ formatScore(workbench.paper.full_score) }}
              </span>
            </div>

            <div class="cls-form-grid paper-form-grid">
              <label class="cls-field paper-title-field">
                <span>试卷标题</span>
                <input
                  v-model="paperForm.title"
                  class="cls-input paper-title-input"
                  type="text"
                  maxlength="160"
                  placeholder="例如：高二数学 10 月月考"
                />
              </label>
              <label class="cls-field">
                <span>学科</span>
                <input v-model="paperForm.subject_name" class="cls-input" type="text" maxlength="80" />
              </label>
              <label class="cls-field">
                <span>日期</span>
                <input v-model="paperForm.paper_date" class="cls-input" type="date" />
              </label>
              <label class="cls-field">
                <span>班级</span>
                <select
                  v-model="paperForm.class_id"
                  class="cls-select paper-class-select"
                  :disabled="linkedClassLocked || Boolean(paperEditingId)"
                >
                  <option value="">暂不关联班级</option>
                  <option
                    v-if="paperForm.class_id && !classes.some((item) => item.id === paperForm.class_id)"
                    :value="paperForm.class_id"
                  >
                    当前班级
                  </option>
                  <option v-for="item in classes" :key="item.id" :value="item.id">
                    {{ item.name }}（{{ item.student_count }} 人）
                  </option>
                </select>
              </label>
              <label class="cls-field">
                <span>主观题错题阈值（%）</span>
                <input
                  v-model.number="paperForm.wrong_threshold_percent"
                  class="cls-input paper-threshold-input"
                  type="number"
                  min="0"
                  max="100"
                  step="5"
                />
                <small>解答题得分低于此百分比时计入错题，默认 60%。</small>
              </label>
              <label class="cls-field paper-desc-field">
                <span>说明</span>
                <textarea
                  v-model="paperForm.description"
                  class="cls-textarea"
                  rows="2"
                  placeholder="考试范围、命题说明或作业要求"
                ></textarea>
              </label>
            </div>
          </div>

          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost" :disabled="paperSaving" @click="closePaperModal">
              取消
            </button>
            <button type="submit" class="cls-btn primary paper-save-btn" :disabled="paperSaving">
              {{ paperSaving ? '保存中…' : paperEditingId ? '保存设置' : '创建并添加题目' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>

    <Teleport to="body">
      <div
        v-if="questionModalOpen"
        class="cls-modal-layer grading-inner-layer"
        role="dialog"
        aria-modal="true"
        aria-label="题目设置"
      >
        <div class="cls-modal-backdrop" @click="closeQuestionModal"></div>
        <div class="cls-modal question-modal">
          <header class="cls-modal-head">
            <div>
              <h2>题目设置</h2>
              <p>
                {{ workbench?.paper.title || '当前试卷' }} · 配置题型、参考答案与分值；客观题自动判分，解答题按分问给分。
              </p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeQuestionModal">
              <AppIcon name="close" :size="17" />
            </button>
          </header>

          <div class="cls-modal-body question-modal-body">
            <div class="question-layout">
              <aside class="question-list-pane">
                <div class="question-list-head">
                  <strong>题目列表</strong>
                  <span>{{ questionPaperDetail?.questions.length ?? 0 }} 题</span>
                </div>
                <div v-if="questionLoading && !questionPaperDetail" class="cls-loading">读取中…</div>
                <div v-else-if="questionPaperDetail?.questions.length" class="question-list">
                  <button
                    v-for="question in questionPaperDetail.questions"
                    :key="question.id"
                    type="button"
                    class="question-list-item"
                    :class="{ active: questionEditingId === question.id }"
                    @click="editQuestion(question)"
                  >
                    <span class="question-list-top">
                      <strong>第 {{ question.question_no || question.sequence }} 题</strong>
                      <span>{{ formatScore(question.score) }} 分</span>
                    </span>
                    <span class="question-list-meta">
                      {{ questionTypeLabel(question.question_type) }}
                      <template v-if="question.knowledge_points.length">
                        · {{ question.knowledge_points.slice(0, 2).join('、') }}
                      </template>
                    </span>
                    <span class="question-list-prompt">
                      {{ question.prompt || '未填写题干' }}
                    </span>
                  </button>
                </div>
                <div v-else class="cls-empty question-list-empty">
                  <strong>还没有题目</strong>
                  <p>从右侧添加第一道题。</p>
                </div>
                <button
                  type="button"
                  class="cls-btn secondary small question-new-btn"
                  @click="resetQuestionForm(nextQuestionSequence())"
                >
                  <AppIcon name="plus" :size="14" />
                  新增题目
                </button>
              </aside>

              <form class="question-form" @submit.prevent="saveQuestion">
                <div class="question-form-head">
                  <h3>
                    {{ questionEditingId ? `编辑第 ${questionForm.question_no || questionForm.sequence} 题` : '新增题目' }}
                  </h3>
                  <span v-if="questionEditingId" class="cls-tag accent">编辑中</span>
                </div>

                <div class="cls-form-grid question-grid">
                  <label class="cls-field">
                    <span>题序</span>
                    <input
                      v-model.number="questionForm.sequence"
                      class="cls-input question-sequence-input"
                      type="number"
                      min="1"
                      step="1"
                    />
                  </label>
                  <label class="cls-field">
                    <span>题号</span>
                    <input
                      v-model="questionForm.question_no"
                      class="cls-input question-no-input"
                      type="text"
                      maxlength="40"
                      placeholder="如 1、17(1)"
                    />
                  </label>
                  <label class="cls-field">
                    <span>题型</span>
                    <select
                      v-model="questionForm.question_type"
                      class="cls-select question-type-select"
                    >
                      <option v-for="item in QUESTION_TYPE_OPTIONS" :key="item.value" :value="item.value">
                        {{ item.label }}
                      </option>
                    </select>
                  </label>
                  <label class="cls-field">
                    <span>分值</span>
                    <input
                      v-model.number="questionForm.score"
                      class="cls-input question-score-input"
                      type="number"
                      min="0.5"
                      step="0.5"
                    />
                  </label>
                  <label class="cls-field">
                    <span>难度</span>
                    <select v-model="questionForm.difficulty" class="cls-select">
                      <option v-for="item in DIFFICULTY_OPTIONS" :key="item.value" :value="item.value">
                        {{ item.label }}
                      </option>
                    </select>
                  </label>
                  <label class="cls-field">
                    <span>知识点</span>
                    <input
                      v-model="questionForm.knowledge_points"
                      class="cls-input question-points-input"
                      type="text"
                      placeholder="多个用逗号分隔"
                    />
                  </label>
                </div>

                <label class="cls-field question-block-field">
                  <span>题干</span>
                  <textarea
                    v-model="questionForm.prompt"
                    class="cls-textarea question-prompt-input"
                    rows="3"
                    placeholder="可留空，仅用题号与参考答案批改"
                  ></textarea>
                </label>

                <label class="cls-field question-block-field">
                  <span>参考答案</span>
                  <textarea
                    v-model="questionForm.answer"
                    class="cls-textarea question-answer-input"
                    rows="2"
                    :placeholder="
                      questionForm.question_type === 'choice'
                        ? '例如 A'
                        : questionForm.question_type === 'multi'
                          ? '例如 ABD'
                          : questionForm.question_type === 'judge'
                            ? '对 或 错'
                            : questionForm.question_type === 'blank'
                              ? '多个空用分号分隔；同一空多种写法用 | 或“或”'
                              : '参考解答，可留空'
                    "
                  ></textarea>
                </label>

                <div v-if="questionForm.question_type === 'multi'" class="question-rule-row">
                  <label class="cls-field">
                    <span>多选评分规则</span>
                    <select v-model="questionForm.multi_rule" class="cls-select question-multi-rule-select">
                      <option v-for="item in MULTI_RULE_OPTIONS" :key="item.value" :value="item.value">
                        {{ item.label }}
                      </option>
                    </select>
                  </label>
                  <label v-if="questionForm.multi_rule === 'fixed'" class="cls-field">
                    <span>固定部分分</span>
                    <input
                      v-model.number="questionForm.partial_score"
                      class="cls-input question-partial-score-input"
                      type="number"
                      min="0"
                      step="0.5"
                    />
                  </label>
                </div>

                <div v-if="questionForm.question_type === 'blank'" class="question-rule-row">
                  <label class="cls-field">
                    <span>空数</span>
                    <input
                      v-model.number="questionForm.blank_count"
                      class="cls-input question-blank-count-input"
                      type="number"
                      min="1"
                      step="1"
                    />
                  </label>
                  <label class="cls-field">
                    <span>填空评分规则</span>
                    <select v-model="questionForm.blank_rule" class="cls-select question-blank-rule-select">
                      <option v-for="item in BLANK_RULE_OPTIONS" :key="item.value" :value="item.value">
                        {{ item.label }}
                      </option>
                    </select>
                  </label>
                </div>

                <label
                  v-if="['blank', 'solution'].includes(questionForm.question_type)"
                  class="cls-field question-block-field"
                >
                  <span>{{ questionForm.question_type === 'solution' ? '分问分值' : '分空分值' }}</span>
                  <input
                    v-model="questionForm.sub_scores"
                    class="cls-input question-sub-scores-input"
                    type="text"
                    placeholder="例如 3+3+4；合计须等于题目分值，留空则自动均分"
                  />
                  <small>
                    {{
                      questionForm.question_type === 'solution'
                        ? '解答题按分问填写得分；留空则按整题一个得分。'
                        : '填空题按空给分时，分空数量应与空数一致。'
                    }}
                  </small>
                </label>

                <div class="question-form-actions">
                  <button
                    v-if="questionEditingId"
                    type="button"
                    class="cls-btn ghost small"
                    @click="resetQuestionForm(nextQuestionSequence())"
                  >
                    取消编辑
                  </button>
                  <button
                    type="submit"
                    class="cls-btn primary small question-save-btn"
                    :disabled="questionSaving"
                  >
                    {{ questionSaving ? '保存中…' : questionEditingId ? '保存题目' : '添加题目' }}
                  </button>
                </div>
              </form>
            </div>
          </div>

          <footer class="cls-modal-foot">
            <span class="question-foot-hint">
              当前试卷满分
              {{ formatScore(questionPaperDetail?.full_score ?? workbench?.paper.full_score) }} 分，
              共 {{ questionPaperDetail?.questions.length ?? 0 }} 题。
            </span>
            <button type="button" class="cls-btn primary question-done-btn" @click="closeQuestionModal">
              完成
            </button>
          </footer>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.grading-workbench {
  min-width: 0;
  margin-top: 12px;
}

.grading-workspace-tabs {
  margin-bottom: 10px;
}

.grading-top {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 14px;
  margin-bottom: 10px;
}

.grading-paper-picker {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  color: var(--color-muted);
  font-size: 14px;
  font-weight: 600;
}

.grading-paper-select {
  width: min(430px, 62vw);
  min-width: 240px;
}

.grading-no-paper {
  color: var(--color-muted);
  font-weight: 500;
}

.grading-top-actions,
.grading-toolbar-group {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
}

.grading-submissions-top {
  align-items: center;
}

.grading-submissions-top strong {
  font-size: 16px;
}

.grading-submissions-top p {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 14px;
}

.grading-load-error {
  margin: 8px 0 0;
}

.grading-empty {
  margin-top: 10px;
  padding: 26px 18px;
}

.grading-empty-btn {
  margin-top: 10px;
}

.grading-paper-meta {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(241, 236, 226, 0.5);
}

.grading-paper-meta div {
  min-width: 0;
}

.grading-paper-meta strong,
.grading-paper-meta span {
  display: block;
}

.grading-paper-meta strong {
  font-size: 16px;
  line-height: 1.4;
}

.grading-paper-meta div span {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.grading-warning {
  margin-top: 9px;
  padding: 8px 11px;
  border: 1px solid #dfc8a1;
  border-radius: 10px;
  background: rgba(250, 241, 226, 0.85);
  color: #72501f;
  font-size: 14px;
  line-height: 1.5;
}

.grading-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(105px, 1fr));
  gap: 7px;
  margin-top: 10px;
}

.grading-stat {
  padding: 7px 10px;
  border: 1px solid var(--color-line-soft);
  border-radius: 10px;
  background: rgba(240, 236, 227, 0.55);
}

.grading-stat.warning {
  border-color: #dfc8a1;
  background: #faf1e2;
}

.grading-stat small,
.grading-stat strong {
  display: block;
}

.grading-stat small {
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.35;
}

.grading-stat strong {
  margin-top: 1px;
  color: var(--color-ink);
  font-size: 18px;
  font-variant-numeric: tabular-nums;
  line-height: 1.3;
}

.submission-stats {
  margin-bottom: 10px;
}

.grading-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
  margin-top: 10px;
}

.grading-toolbar-hint {
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.grading-feedback {
  margin-top: 10px;
  padding: 9px 11px;
  border-radius: 10px;
  font-size: 14px;
  line-height: 1.5;
}

.grading-feedback.success {
  border: 1px solid #c3d7d0;
  background: rgba(231, 243, 238, 0.78);
  color: #23594e;
}

.grading-feedback.warning {
  border: 1px solid #dfc8a1;
  background: rgba(250, 241, 226, 0.85);
  color: #72501f;
}

.grading-feedback strong {
  display: block;
  font-size: 14.5px;
}

.grading-feedback p {
  margin-top: 2px;
}

.grading-feedback ul {
  margin: 5px 0 0 18px;
  padding: 0;
}

.grading-feedback li {
  margin-top: 2px;
}

.grading-table-wrap {
  max-height: 430px;
  margin-top: 10px;
  overflow-y: auto;
}

.grading-table {
  min-width: 720px;
}

.grading-table th,
.grading-table td {
  padding: 8px 10px;
}

.grading-student-row strong {
  font-size: 15px;
}

.grading-source,
.grading-full-score {
  display: block;
  margin-top: 1px;
  color: var(--color-muted-2);
  font-size: 12.5px;
  line-height: 1.35;
}

.grading-full-score {
  display: inline;
}

.grading-needs-score {
  color: #8a5a1c;
  font-weight: 700;
}

.grading-open-student-btn {
  min-height: 30px;
  font-size: 14px;
}

.grading-workbench .cls-action-link:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.grading-roster-empty {
  margin-top: 10px;
  padding: 18px;
}

.grading-pending {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--color-line-soft);
}

.grading-section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.grading-section-head h4 {
  font-size: 16px;
  line-height: 1.4;
}

.grading-section-head p {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.grading-pending-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 8px;
  margin-top: 9px;
}

.grading-pending-item {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 6px 10px;
  padding: 10px;
  border: 1px solid #dfc8a1;
  border-radius: 11px;
  background: rgba(250, 241, 226, 0.55);
}

.grading-pending-main {
  min-width: 0;
}

.grading-pending-main strong {
  font-size: 15px;
}

.grading-pending-no {
  margin-left: 6px;
  color: var(--color-muted);
  font-size: 13px;
}

.grading-pending-main p {
  margin-top: 2px;
  color: #72501f;
  font-size: 13.5px;
  line-height: 1.4;
}

.grading-pending-meta {
  grid-column: 1 / -1;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 10px;
  color: var(--color-muted);
  font-size: 13px;
}

.grading-claim-btn {
  align-self: start;
}

.grading-inner-layer {
  z-index: 150;
}

.grading-modal {
  width: min(1120px, 100%);
}

.grading-student-bar {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 14px;
  padding: 10px 12px;
  border: 1px solid var(--color-line-soft);
  border-radius: 11px;
  background: rgba(240, 236, 227, 0.55);
}

.grading-student-select-field {
  min-width: min(380px, 100%);
}

.grading-student-identity {
  display: flex;
  align-items: baseline;
  gap: 9px;
}

.grading-student-identity strong {
  font-size: 18px;
}

.grading-student-no {
  color: var(--color-muted);
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}

.grading-student-source {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  color: var(--color-muted);
  font-size: 13.5px;
}

.grading-inline-warning {
  flex-basis: 100%;
  color: #72501f;
  font-size: 13.5px;
}

.grade-question-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
  margin-top: 11px;
}

.grade-question-card {
  padding: 11px 12px;
  border: 1px solid var(--color-line);
  border-radius: 12px;
  background: rgba(255, 253, 248, 0.78);
}

.grade-question-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 10px;
}

.grade-question-title {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
}

.grade-question-title strong {
  font-size: 15.5px;
}

.grade-question-score {
  color: var(--color-muted);
  font-size: 13.5px;
  font-weight: 600;
}

.grade-saved-tag {
  white-space: normal;
}

.grade-question-prompt {
  margin-top: 6px;
  color: var(--color-ink-2);
  font-size: 14.5px;
  line-height: 1.55;
  white-space: pre-wrap;
}

.grade-reference,
.grade-subscore-hint {
  margin-top: 4px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
  white-space: pre-wrap;
}

.grade-reference {
  color: #386359;
}

.grade-answer-field {
  margin-top: 8px;
}

.grade-answer-textarea {
  min-height: 64px;
}

.grade-part-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 8px;
  margin-top: 8px;
}

.grade-part-field > span {
  color: #6f542a;
}

.grade-result {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 4px 10px;
  margin-top: 8px;
  padding: 6px 9px;
  border-radius: 8px;
  background: rgba(235, 231, 221, 0.65);
  font-size: 13.5px;
  line-height: 1.45;
}

.grade-result strong {
  color: var(--color-ink);
  font-variant-numeric: tabular-nums;
}

.grade-result span {
  color: var(--color-muted);
}

.grade-note-field {
  margin-top: 11px;
}

.grade-modal-foot {
  flex-wrap: wrap;
}

.grading-finalize-hint {
  margin-right: auto;
  color: #8a5a1c;
  font-size: 13.5px;
  line-height: 1.4;
}

.paper-modal {
  width: min(680px, 100%);
}

.paper-link-note {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px 10px;
  margin-bottom: 11px;
  padding: 8px 10px;
  border-radius: 10px;
  background: rgba(235, 231, 221, 0.62);
  color: var(--color-muted);
  font-size: 14px;
}

.paper-form-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.paper-title-field,
.paper-desc-field {
  grid-column: 1 / -1;
}

.question-modal {
  width: min(1140px, 100%);
}

.question-modal-body {
  padding-top: 12px;
}

.question-layout {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 14px;
  min-height: 420px;
}

.question-list-pane {
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding-right: 12px;
  border-right: 1px solid var(--color-line-soft);
}

.question-list-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 7px;
}

.question-list-head strong {
  font-size: 15px;
}

.question-list-head span {
  color: var(--color-muted);
  font-size: 13px;
}

.question-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-height: 0;
  overflow-y: auto;
}

.question-list-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  width: 100%;
  padding: 8px 9px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.72);
  color: var(--color-ink-2);
  text-align: left;
  transition:
    border-color var(--motion-fast) var(--ease-out),
    background var(--motion-fast) var(--ease-out);
}

.question-list-item:hover {
  border-color: #c7b89f;
  background: #fffdf8;
}

.question-list-item.active {
  border-color: var(--color-primary-2);
  background: var(--color-primary-soft);
}

.question-list-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
  font-size: 14px;
}

.question-list-top span {
  color: var(--color-primary);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.question-list-meta {
  color: var(--color-muted);
  font-size: 12.5px;
}

.question-list-prompt {
  overflow: hidden;
  color: var(--color-muted);
  font-size: 12.5px;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.question-list-empty {
  padding: 18px 10px;
}

.question-new-btn {
  margin-top: auto;
  align-self: flex-start;
}

.question-form {
  min-width: 0;
}

.question-form-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 9px;
}

.question-form-head h3 {
  font-size: 17px;
}

.question-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.question-block-field {
  margin-top: 10px;
}

.question-rule-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-top: 10px;
}

.question-form-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 12px;
}

.question-foot-hint {
  margin-right: auto;
  color: var(--color-muted);
  font-size: 13.5px;
}

.submission-table {
  min-width: 900px;
}

.submission-row td {
  vertical-align: middle;
}

.submission-status-select {
  width: 110px;
}

.submission-score-input {
  width: 90px;
}

.submission-note-input {
  min-width: 190px;
}

@media (max-width: 860px) {
  .question-layout {
    grid-template-columns: 1fr;
  }

  .question-list-pane {
    padding-right: 0;
    padding-bottom: 10px;
    border-right: 0;
    border-bottom: 1px solid var(--color-line-soft);
  }

  .question-list {
    max-height: 190px;
  }

  .question-new-btn {
    margin-top: 8px;
  }
}

@media (max-width: 720px) {
  .grading-paper-select {
    width: 100%;
  }

  .paper-form-grid,
  .question-grid,
  .question-rule-row {
    grid-template-columns: 1fr;
  }

  .paper-title-field,
  .paper-desc-field {
    grid-column: auto;
  }

  .grading-finalize-hint,
  .question-foot-hint {
    flex-basis: 100%;
    margin-right: 0;
  }
}
.ai-grading-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
  padding: 10px 12px;
  border: 1px solid rgba(31, 91, 82, 0.2);
  border-radius: 12px;
  background: linear-gradient(135deg, rgba(220, 235, 229, 0.6), rgba(255, 253, 248, 0.9));
}

.ai-grading-bar strong {
  display: block;
  color: var(--color-ink);
  font-size: 14.5px;
}

.ai-grading-bar span {
  display: block;
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.ai-grading-open-btn {
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.ai-grading-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-grading-tip {
  margin: 0;
  padding: 8px 11px;
  border-radius: 10px;
  background: rgba(236, 231, 220, 0.6);
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

.ai-grading-textarea {
  width: 100%;
}

.ai-grading-image-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.ai-image-input {
  display: none;
}

.ai-image-pick-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
}

.ai-image-name {
  color: var(--color-ink-2);
  font-size: 13.5px;
  word-break: break-all;
}

.ai-image-hint {
  color: var(--color-muted);
  font-size: 13px;
}

.ai-image-error {
  margin: 0;
  color: #b14b3f;
  font-size: 13.5px;
}

.ai-grading-preview {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-grading-recognized,
.ai-grading-note {
  margin: 0;
  padding: 9px 11px;
  border: 1px solid var(--color-line-soft);
  border-radius: 10px;
  background: rgba(246, 242, 233, 0.65);
  color: var(--color-ink-2);
  font-size: 14px;
  line-height: 1.55;
  white-space: pre-wrap;
}

.ai-grading-warnings {
  margin: 0;
}

.ai-grading-warnings ul {
  margin: 0;
  padding-left: 18px;
}

.ai-grading-table td {
  vertical-align: top;
}

.ai-grading-table .cls-tag {
  margin-left: 5px;
}

</style>
