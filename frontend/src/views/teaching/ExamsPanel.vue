<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import AiDraftModal from '../../components/AiDraftModal.vue'
import AttentionPanel from './AttentionPanel.vue'
import ExamOverviewPanel from './ExamOverviewPanel.vue'
import GradingWorkbenchPanel from './GradingWorkbenchPanel.vue'
import PracticePanel from './PracticePanel.vue'
import { fetchRoster, type Student } from '../../api/classroom'
import {
  buildLearningReportDraft,
  createAiLectureOutline,
  commitExamScores,
  createExam,
  createWrongQuestion,
  fetchExamDetail,
  fetchExams,
  fetchLearningReports,
  fetchLessonPlans,
  previewExamScores,
  saveLearningReport,
  updateExam,
  updateExamScore,
  updateWrongQuestion,
  type Exam,
  type AiLectureOutlineDraft,
  type ExamDetail,
  type ExamPayload,
  type ExamScore,
  type ExamScoreCommit,
  type ExamScorePreview,
  type ExamScorePreviewRow,
  type LearningReport,
  type LessonPlan,
  type TeachingClass,
  type WrongQuestion,
} from '../../api/teaching'
import {
  DIFFICULTY_LABELS,
  DIFFICULTY_OPTIONS,
  errorMessage,
  formatDate,
  formatDateTime,
  todayIso,
} from './teaching-utils'
import { useAiDraft } from './ai-draft'

interface ExamDraft {
  class_id: string
  name: string
  subject_name: string
  exam_date: string
  full_score: number
  pass_score: number
  description: string
}

interface WrongDraft {
  question_no: string
  knowledge_point: string
  question_type: string
  wrong_count: number
  total_count: number
  difficulty: string
  note: string
  lesson_plan_id: string
}

interface ScoreDraft {
  status: 'recorded' | 'missing'
  score: string | number
}

type DetailTab = 'scores' | 'grading' | 'overview' | 'attention' | 'wrongs' | 'practice' | 'reports'

const WRONG_QUESTION_TYPES = ['选择题', '填空题', '解答题', '证明题', '应用题']

defineProps<{
  classes: TeachingClass[]
}>()

const emit = defineEmits<{
  (event: 'changed'): void
  (event: 'open-print', documentId: string): void
}>()

function handleOpenPracticePrint(documentId: string): void {
  emit('open-print', documentId)
}

const message = useMessage()
const exams = ref<Exam[]>([])
const loading = ref(true)
const loadError = ref('')
const filterClassId = ref('')
const selectedExamId = ref<string | null>(null)
const detail = ref<ExamDetail | null>(null)
const detailLoading = ref(false)
const detailError = ref('')
const detailTab = ref<DetailTab>('scores')
const overviewRefreshKey = ref(0)

const lessons = ref<LessonPlan[]>([])
const students = ref<Student[]>([])
const reports = ref<LearningReport[]>([])

const examModalOpen = ref(false)
const examEditingId = ref<string | null>(null)
const examSaving = ref(false)
const examForm = reactive<ExamDraft>(emptyExamDraft())

const scoreModalOpen = ref(false)
const editingScore = ref<ExamScore | null>(null)
const scoreSaving = ref(false)
const scoreForm = reactive<ScoreDraft>({ status: 'recorded', score: '' })

const uploadFile = ref<File | null>(null)
const uploadPreview = ref<ExamScorePreview | null>(null)
const uploadSheet = ref('')
const uploadBusy = ref<'preview' | 'commit' | null>(null)
const uploadError = ref('')
const commitResult = ref<ExamScoreCommit | null>(null)
const fileInputKey = ref(0)

const wrongModalOpen = ref(false)
const wrongEditingId = ref<string | null>(null)
const wrongSaving = ref(false)
const wrongForm = reactive<WrongDraft>(emptyWrongDraft())

const reportScope = ref<'class' | 'student'>('class')
const reportStudentId = ref('')
const reportTitle = ref('')
const reportContent = ref('')
const reportUpdatedAt = ref('')
const reportGenerating = ref(false)
const reportSaving = ref(false)

const aiLectureModalOpen = ref(false)
const aiLectureFocus = ref('')
const {
  loading: aiLectureLoading,
  error: aiLectureError,
  response: aiLectureResponse,
  generate: generateAiLecture,
  parsePaste: parseAiLecturePaste,
  reset: resetAiLecture,
} = useAiDraft<AiLectureOutlineDraft>()

const aiLectureDraft = computed(() => aiLectureResponse.value?.draft ?? null)

const selectedExam = computed<Exam | null>(() => {
  if (detail.value) {
    return detail.value
  }
  return exams.value.find((item) => item.id === selectedExamId.value) ?? null
})

const studentChoices = computed(() => {
  const rosterChoices = students.value.map((student) => ({
    id: student.id,
    label: student.student_no ? `${student.student_no} · ${student.name}` : student.name,
  }))
  if (rosterChoices.length) {
    return rosterChoices
  }
  const seen = new Set<string>()
  const result: Array<{ id: string; label: string }> = []
  for (const row of detail.value?.scores ?? []) {
    if (!row.student_id || seen.has(row.student_id)) {
      continue
    }
    seen.add(row.student_id)
    result.push({
      id: row.student_id,
      label: row.student_no ? `${row.student_no} · ${row.student_name}` : row.student_name,
    })
  }
  return result
})

const firstStudentId = computed(() => studentChoices.value[0]?.id ?? '')

function emptyExamDraft(): ExamDraft {
  return {
    class_id: '',
    name: '',
    subject_name: '数学',
    exam_date: todayIso(),
    full_score: 100,
    pass_score: 60,
    description: '',
  }
}

function emptyWrongDraft(): WrongDraft {
  return {
    question_no: '',
    knowledge_point: '',
    question_type: '解答题',
    wrong_count: 0,
    total_count: 0,
    difficulty: 'medium',
    note: '',
    lesson_plan_id: '',
  }
}

function formatMetric(value: number | null | undefined, suffix = ''): string {
  if (value === null || value === undefined) {
    return '—'
  }
  return `${value}${suffix}`
}

function previewStatusLabel(status: string): string {
  switch (status) {
    case 'new':
      return '新增'
    case 'update':
      return '更新'
    case 'unchanged':
      return '无变化'
    case 'missing':
      return '未录入'
    case 'error':
      return '错误'
    default:
      return status
  }
}

function previewStatusClass(status: string): string {
  if (status === 'new' || status === 'update') {
    return 'primary'
  }
  if (status === 'error') {
    return 'danger'
  }
  if (status === 'missing' || status === 'unchanged') {
    return 'muted'
  }
  return ''
}

function previewRowLabel(row: ExamScorePreviewRow): string {
  if (row.score === null || row.score === undefined) {
    return '未录入'
  }
  return `${row.score} 分`
}

function scoreStatusLabel(status: string): string {
  return status === 'recorded' ? '已录入' : '未录入'
}

function scoreSourceLabel(source: string): string {
  return source === 'xlsx' ? 'Excel 导入' : '手动录入'
}

function wrongRateLabel(item: WrongQuestion): string {
  return `${item.wrong_rate}%`
}

async function loadExams(preferId?: string): Promise<void> {
  loading.value = !exams.value.length
  loadError.value = ''
  try {
    exams.value = await fetchExams(filterClassId.value || undefined)
    const targetId =
      preferId ??
      (selectedExamId.value && exams.value.some((item) => item.id === selectedExamId.value)
        ? selectedExamId.value
        : exams.value[0]?.id ?? null)
    if (targetId) {
      await selectExam(targetId)
    } else {
      selectedExamId.value = null
      detail.value = null
      reports.value = []
      students.value = []
      reportTitle.value = ''
      reportContent.value = ''
      reportUpdatedAt.value = ''
    }
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

async function loadLessons(): Promise<void> {
  try {
    lessons.value = await fetchLessonPlans()
  } catch {
    lessons.value = []
  }
}

async function loadRoster(classId: string | null): Promise<void> {
  students.value = []
  if (!classId) {
    return
  }
  try {
    const data = await fetchRoster(classId)
    students.value = data.students
  } catch {
    students.value = []
  }
}

function loadReportEditor(): void {
  if (!detail.value) {
    reportTitle.value = ''
    reportContent.value = ''
    reportUpdatedAt.value = ''
    return
  }
  if (reportScope.value === 'student' && !reportStudentId.value) {
    reportTitle.value = ''
    reportContent.value = ''
    reportUpdatedAt.value = ''
    return
  }
  const target = reports.value.find((item) => {
    if (item.scope !== reportScope.value) {
      return false
    }
    if (reportScope.value === 'student') {
      return item.student_id === reportStudentId.value
    }
    return !item.student_id
  })
  reportTitle.value = target?.title ?? ''
  reportContent.value = target?.content ?? ''
  reportUpdatedAt.value = target?.updated_at ?? ''
}

async function selectExam(examId: string): Promise<void> {
  const changed = selectedExamId.value !== examId
  selectedExamId.value = examId
  if (changed) {
    detailTab.value = 'scores'
    reportScope.value = 'class'
    reportStudentId.value = ''
    commitResult.value = null
    uploadError.value = ''
    uploadPreview.value = null
    uploadFile.value = null
    uploadSheet.value = ''
    fileInputKey.value += 1
  }
  detailLoading.value = true
  detailError.value = ''
  try {
    const data = await fetchExamDetail(examId)
    detail.value = data
    await Promise.all([
      loadRoster(data.class_id),
      fetchLearningReports({ examId }).then((rows) => {
        reports.value = rows
      }),
    ])
    if (reportScope.value === 'student' && !reportStudentId.value) {
      reportStudentId.value = firstStudentId.value
    }
    loadReportEditor()
  } catch (error) {
    detailError.value = errorMessage(error)
  } finally {
    detailLoading.value = false
  }
}

async function reloadDetail(): Promise<void> {
  if (selectedExamId.value) {
    await selectExam(selectedExamId.value)
  }
}

async function handleGradingChanged(): Promise<void> {
  await loadExams(selectedExamId.value ?? undefined)
  overviewRefreshKey.value += 1
  emit('changed')
}

function openExamCreate(): void {
  examEditingId.value = null
  Object.assign(examForm, emptyExamDraft(), {
    class_id: filterClassId.value || '',
  })
  examModalOpen.value = true
}

function openExamEdit(): void {
  const current = selectedExam.value
  if (!current) {
    return
  }
  examEditingId.value = current.id
  examForm.class_id = current.class_id ?? ''
  examForm.name = current.name
  examForm.subject_name = current.subject_name
  examForm.exam_date = current.exam_date
  examForm.full_score = current.full_score
  examForm.pass_score = current.pass_score
  examForm.description = current.description
  examModalOpen.value = true
}

function closeExamModal(): void {
  if (!examSaving.value) {
    examModalOpen.value = false
  }
}

async function saveExam(): Promise<void> {
  if (examSaving.value) {
    return
  }
  const name = examForm.name.trim()
  if (!name) {
    message.info('请填写考试名称')
    return
  }
  const fullScore = Number(examForm.full_score)
  const passScore = Number(examForm.pass_score)
  if (!Number.isFinite(fullScore) || fullScore <= 0) {
    message.info('满分必须大于 0')
    return
  }
  if (!Number.isFinite(passScore) || passScore < 0 || passScore > fullScore) {
    message.info('及格分需在 0 和满分之间')
    return
  }
  examSaving.value = true
  try {
    const payload: ExamPayload = {
      class_id: examForm.class_id || null,
      name,
      subject_name: examForm.subject_name.trim() || '数学',
      exam_date: examForm.exam_date || null,
      full_score: fullScore,
      pass_score: passScore,
      description: examForm.description,
    }
    const saved = examEditingId.value
      ? await updateExam(examEditingId.value, payload)
      : await createExam(payload)
    examModalOpen.value = false
    await loadExams(saved.id)
    overviewRefreshKey.value += 1
    message.success(examEditingId.value ? '考试信息已更新' : '考试已创建')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    examSaving.value = false
  }
}

function openScoreModal(row: ExamScore): void {
  editingScore.value = row
  scoreForm.status = row.status === 'missing' || row.score === null ? 'missing' : 'recorded'
  scoreForm.score = row.score === null || row.score === undefined ? '' : String(row.score)
  scoreModalOpen.value = true
}

function closeScoreModal(): void {
  if (!scoreSaving.value) {
    scoreModalOpen.value = false
  }
}

async function saveScore(): Promise<void> {
  if (scoreSaving.value || !selectedExamId.value || !editingScore.value) {
    return
  }
  const fullScore = selectedExam.value?.full_score ?? 100
  let payload: { score?: number | null; status?: 'recorded' | 'missing' }
  if (scoreForm.status === 'missing') {
    payload = { score: null, status: 'missing' }
  } else {
    const rawScore = String(scoreForm.score ?? '').trim()
    if (rawScore === '') {
      message.info('请填写分数；无法确认时可选择“未录入”')
      return
    }
    const value = Number(rawScore)
    if (!Number.isFinite(value) || value < 0 || value > fullScore) {
      message.info(`成绩必须在 0—${fullScore} 之间`)
      return
    }
    payload = { score: value, status: 'recorded' }
  }

  scoreSaving.value = true
  try {
    await updateExamScore(selectedExamId.value, editingScore.value.id, payload)
    scoreModalOpen.value = false
    message.success(payload.status === 'missing' ? '已标记为未录入' : '成绩已更新')
    await Promise.all([reloadDetail(), loadExams(selectedExamId.value)])
    overviewRefreshKey.value += 1
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    scoreSaving.value = false
  }
}

async function previewScores(sheet = ''): Promise<void> {
  if (!selectedExamId.value || !uploadFile.value) {
    return
  }
  uploadBusy.value = 'preview'
  uploadError.value = ''
  commitResult.value = null
  try {
    const data = await previewExamScores(
      selectedExamId.value,
      uploadFile.value,
      sheet || undefined,
    )
    uploadPreview.value = data
    uploadSheet.value = data.sheet
  } catch (error) {
    uploadPreview.value = null
    uploadError.value = errorMessage(error)
  } finally {
    uploadBusy.value = null
  }
}

async function handleScoreFileChange(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0] ?? null
  uploadFile.value = file
  uploadPreview.value = null
  uploadSheet.value = ''
  commitResult.value = null
  uploadError.value = ''
  if (file) {
    await previewScores('')
  }
}

async function handleSheetChange(): Promise<void> {
  await previewScores(uploadSheet.value)
}

async function commitScores(): Promise<void> {
  if (
    uploadBusy.value ||
    !selectedExamId.value ||
    !uploadFile.value ||
    !uploadPreview.value ||
    uploadPreview.value.summary.importable_count <= 0
  ) {
    return
  }
  uploadBusy.value = 'commit'
  uploadError.value = ''
  try {
    const result = await commitExamScores(
      selectedExamId.value,
      uploadFile.value,
      uploadSheet.value || undefined,
    )
    commitResult.value = result
    message.success(result.message)
    uploadPreview.value = null
    uploadFile.value = null
    uploadSheet.value = ''
    fileInputKey.value += 1
    await Promise.all([reloadDetail(), loadExams(selectedExamId.value)])
    overviewRefreshKey.value += 1
    emit('changed')
  } catch (error) {
    uploadError.value = errorMessage(error)
    message.error(uploadError.value)
  } finally {
    uploadBusy.value = null
  }
}

function openWrongCreate(): void {
  wrongEditingId.value = null
  Object.assign(wrongForm, emptyWrongDraft(), {
    total_count: detail.value?.recorded_count || 0,
  })
  wrongModalOpen.value = true
}

function openWrongEdit(item: WrongQuestion): void {
  wrongEditingId.value = item.id
  wrongForm.question_no = item.question_no
  wrongForm.knowledge_point = item.knowledge_point
  wrongForm.question_type = item.question_type
  wrongForm.wrong_count = item.wrong_count
  wrongForm.total_count = item.total_count
  wrongForm.difficulty = item.difficulty
  wrongForm.note = item.note
  wrongForm.lesson_plan_id = item.lesson_plan_id ?? ''
  wrongModalOpen.value = true
}

function closeWrongModal(): void {
  if (!wrongSaving.value) {
    wrongModalOpen.value = false
  }
}

async function saveWrongQuestion(): Promise<void> {
  if (wrongSaving.value || !selectedExamId.value) {
    return
  }
  const knowledgePoint = wrongForm.knowledge_point.trim()
  if (!knowledgePoint) {
    message.info('请填写知识点')
    return
  }
  const wrongCount = Number(wrongForm.wrong_count) || 0
  const totalCount = Number(wrongForm.total_count) || 0
  if (wrongCount < 0 || totalCount < 0) {
    message.info('错题人数不能为负数')
    return
  }
  if (totalCount > 0 && wrongCount > totalCount) {
    message.info('答错人数不能超过参考人数')
    return
  }

  wrongSaving.value = true
  try {
    const common = {
      lesson_plan_id: wrongForm.lesson_plan_id || null,
      question_no: wrongForm.question_no.trim(),
      knowledge_point: knowledgePoint,
      question_type: wrongForm.question_type,
      wrong_count: wrongCount,
      total_count: totalCount,
      difficulty: wrongForm.difficulty,
      note: wrongForm.note,
    }
    if (wrongEditingId.value) {
      await updateWrongQuestion(wrongEditingId.value, common)
      message.success('错题记录已更新')
    } else {
      await createWrongQuestion({
        ...common,
        exam_id: selectedExamId.value,
        class_id: detail.value?.class_id ?? null,
      })
      message.success('错题记录已添加')
    }
    wrongModalOpen.value = false
    await Promise.all([reloadDetail(), loadExams(selectedExamId.value)])
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    wrongSaving.value = false
  }
}

function setReportScope(scope: 'class' | 'student'): void {
  if (reportScope.value === scope) {
    return
  }
  reportScope.value = scope
  if (scope === 'student' && !reportStudentId.value) {
    reportStudentId.value = firstStudentId.value
  }
  loadReportEditor()
}

function openAiLectureModal(): void {
  if (!selectedExamId.value) {
    return
  }
  resetAiLecture()
  aiLectureFocus.value = ''
  aiLectureModalOpen.value = true
}

function closeAiLectureModal(): void {
  if (!aiLectureLoading.value) {
    aiLectureModalOpen.value = false
  }
}

async function handleAiLectureGenerate(): Promise<void> {
  if (!selectedExamId.value || aiLectureLoading.value) {
    return
  }
  const result = await generateAiLecture(createAiLectureOutline, {
    exam_id: selectedExamId.value,
    class_id: detail.value?.class_id ?? null,
    focus: aiLectureFocus.value.trim(),
  })
  if (result?.mode === 'prompt') {
    message.info('未配置 DeepSeek API，已切换为提示词复制模式')
  }
}

async function handleAiLectureParsePaste(pasted: string): Promise<void> {
  const result = await parseAiLecturePaste(pasted)
  if (result?.draft) {
    message.success('已解析讲评提纲，请核对后填入报告编辑区')
  }
}

function formatAiLectureContent(draft: AiLectureOutlineDraft): string {
  const blocks: string[] = []
  const cleanList = (items: string[]): string[] =>
    items.map((item) => item.trim()).filter(Boolean)
  const toBullets = (items: string[]): string => items.map((item) => `- ${item}`).join('\n')

  if (draft.overview.trim()) {
    blocks.push(`【学情概述】\n${draft.overview.trim()}`)
  }
  const objectives = cleanList(draft.objectives)
  if (objectives.length) {
    blocks.push(`【讲评目标】\n${toBullets(objectives)}`)
  }
  const keyPoints = cleanList(draft.key_points)
  if (keyPoints.length) {
    blocks.push(`【讲评重点】\n${toBullets(keyPoints)}`)
  }
  if (draft.common_errors.length) {
    const lines = draft.common_errors.map((item) => {
      const points = cleanList(item.knowledge_points)
      const head = [item.question_no ? `第 ${item.question_no} 题` : '', points.length ? `（${points.join('、')}）` : '']
        .join('')
      const first = `- ${head ? `${head}：` : ''}${item.error_pattern.trim() || '待补充典型错因'}`
      const strategy = item.teaching_strategy.trim()
      return strategy ? `${first}\n  讲评策略：${strategy}` : first
    })
    blocks.push(`【典型错因与讲评策略】\n${lines.join('\n')}`)
  }
  if (draft.structure.length) {
    const lines = draft.structure.map((item, index) => {
      const title = `${index + 1}. ${item.stage || `环节${index + 1}`}${item.minutes ? `（${item.minutes} 分钟）` : ''}`
      const details: string[] = []
      if (item.content.trim()) {
        details.push(`   内容：${item.content.trim()}`)
      }
      if (item.interaction.trim()) {
        details.push(`   互动/检测：${item.interaction.trim()}`)
      }
      return [title, ...details].join('\n')
    })
    blocks.push(`【课堂流程】\n${lines.join('\n')}`)
  }
  if (draft.board_design.trim()) {
    blocks.push(`【板书设计】\n${draft.board_design.trim()}`)
  }
  const homework = cleanList(draft.homework)
  if (homework.length) {
    blocks.push(`【课后作业】\n${toBullets(homework)}`)
  }
  const remediation = cleanList(draft.remediation)
  if (remediation.length) {
    blocks.push(`【个别辅导】\n${toBullets(remediation)}`)
  }
  const cautions = cleanList(draft.cautions)
  if (cautions.length) {
    blocks.push(`【注意事项】\n${toBullets(cautions)}`)
  }
  return blocks.join('\n\n')
}

function applyAiLectureDraft(): void {
  const draft = aiLectureDraft.value
  if (!draft) {
    return
  }
  const title = draft.title.trim() || '错题讲评提纲'
  reportScope.value = 'class'
  reportStudentId.value = ''
  reportTitle.value = `${selectedExam.value?.name || '本次考试'} · ${title}`
  reportContent.value = formatAiLectureContent(draft)
  reportUpdatedAt.value = ''
  detailTab.value = 'reports'
  aiLectureModalOpen.value = false
  message.success('讲评提纲已填入报告编辑区，请核对修改后手动保存')
}

async function generateReportDraft(): Promise<void> {
  if (!selectedExamId.value || reportGenerating.value) {
    return
  }
  if (reportScope.value === 'student' && !reportStudentId.value) {
    message.info('请先选择学生')
    return
  }
  reportGenerating.value = true
  try {
    const draft = await buildLearningReportDraft({
      exam_id: selectedExamId.value,
      scope: reportScope.value,
      student_id: reportScope.value === 'student' ? reportStudentId.value : null,
    })
    reportTitle.value = draft.title
    reportContent.value = draft.content
    reportUpdatedAt.value = ''
    message.info('已生成学情草案，请核对后保存')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    reportGenerating.value = false
  }
}

async function saveReport(): Promise<void> {
  if (!selectedExamId.value || reportSaving.value) {
    return
  }
  if (reportScope.value === 'student' && !reportStudentId.value) {
    message.info('请先选择学生')
    return
  }
  if (!reportTitle.value.trim() && !reportContent.value.trim()) {
    message.info('请先生成学情草案或填写报告内容')
    return
  }
  reportSaving.value = true
  try {
    const saved = await saveLearningReport({
      exam_id: selectedExamId.value,
      class_id: detail.value?.class_id ?? null,
      student_id: reportScope.value === 'student' ? reportStudentId.value : null,
      scope: reportScope.value,
      title: reportTitle.value.trim(),
      content: reportContent.value,
    })
    reportUpdatedAt.value = saved.updated_at
    reports.value = await fetchLearningReports({ examId: selectedExamId.value })
    message.success('学情报告已保存，仅作教师内部参考，不会自动发送')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    reportSaving.value = false
  }
}

watch(filterClassId, () => {
  void loadExams()
})

watch(reportStudentId, () => {
  if (reportScope.value === 'student') {
    loadReportEditor()
  }
})

onMounted(() => {
  void Promise.all([loadExams(), loadLessons()])
})
</script>

<template>
  <section class="cls-page exams-panel">
    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>考试、成绩与学情</h2>
          <p>
            成绩表先预览后提交；未录入与 0 分分开统计。错题可关联教案，学情报告由真实成绩生成草案后再人工修改。
          </p>
        </div>
        <button type="button" class="cls-btn primary new-exam-btn" @click="openExamCreate">
          <AppIcon name="plus" :size="16" />
          新建考试
        </button>
      </div>

      <div class="cls-toolbar">
        <div class="cls-toolbar-group">
          <label class="filter-field">
            <span>班级</span>
            <select v-model="filterClassId" class="cls-select small exam-filter-class">
              <option value="">全部班级</option>
              <option v-for="item in classes" :key="item.id" :value="item.id">{{ item.name }}</option>
            </select>
          </label>
        </div>
        <span class="toolbar-hint">共 {{ exams.length }} 场考试 · 数据默认只保存在本机</span>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadExams()">重试</button>
      </p>

      <div v-if="loading && !exams.length" class="cls-loading">正在加载考试数据…</div>

      <div v-else class="exam-layout">
        <aside class="exam-list" aria-label="考试列表">
          <article
            v-for="item in exams"
            :key="item.id"
            class="exam-item"
            :class="{ active: selectedExamId === item.id }"
            role="button"
            tabindex="0"
            @click="selectExam(item.id)"
            @keydown.enter="selectExam(item.id)"
          >
            <div class="exam-item-head">
              <h3>{{ item.name }}</h3>
              <span class="cls-tag" :class="item.missing_count ? 'accent' : 'primary'">
                {{ item.recorded_count }}/{{ item.score_total }}
              </span>
            </div>
            <p>{{ item.class_name || '未关联班级' }} · {{ formatDate(item.exam_date) }}</p>
            <small>
              {{ item.subject_name }} · 满分 {{ item.full_score }} · 平均
              {{ formatMetric(item.average) }}
            </small>
          </article>

          <div v-if="!exams.length" class="cls-empty">
            <strong>还没有考试记录</strong>
            <p>新建考试后，可导入 xlsx 成绩表并分析错题与学情。</p>
          </div>
        </aside>

        <div class="exam-detail cls-card">
          <div v-if="!selectedExam" class="cls-empty">
            <strong>请选择或新建一场考试</strong>
            <p>没有考试时，右侧会显示为空。</p>
          </div>

          <div v-else-if="detailLoading && !detail" class="cls-loading">正在读取考试详情…</div>

          <template v-else-if="selectedExam">
            <header class="exam-detail-head">
              <div class="exam-head-copy">
                <p class="exam-kicker">
                  {{ selectedExam.class_name || '未关联班级' }} · {{ formatDate(selectedExam.exam_date) }}
                </p>
                <h3>{{ selectedExam.name }}</h3>
                <p class="exam-meta">
                  {{ selectedExam.subject_name }} · 满分 {{ selectedExam.full_score }} · 及格线
                  {{ selectedExam.pass_score }}
                  <template v-if="selectedExam.description"> · {{ selectedExam.description }}</template>
                </p>
              </div>
              <button type="button" class="cls-btn small edit-exam-btn" @click="openExamEdit">
                <AppIcon name="edit" :size="14" />
                编辑考试
              </button>
            </header>

            <div class="exam-stats">
              <div class="stat-tile">
                <small>已录入</small>
                <strong>{{ selectedExam.recorded_count }} / {{ selectedExam.score_total }}</strong>
              </div>
              <div class="stat-tile" :class="{ warning: selectedExam.missing_count > 0 }">
                <small>未录入</small>
                <strong>{{ selectedExam.missing_count }}</strong>
              </div>
              <div class="stat-tile">
                <small>平均分</small>
                <strong>{{ formatMetric(selectedExam.average) }}</strong>
              </div>
              <div class="stat-tile">
                <small>最高 / 最低</small>
                <strong>{{ formatMetric(selectedExam.highest) }} / {{ formatMetric(selectedExam.lowest) }}</strong>
              </div>
              <div class="stat-tile">
                <small>及格率</small>
                <strong>{{ formatMetric(selectedExam.pass_rate, '%') }}</strong>
              </div>
              <div class="stat-tile">
                <small>优秀率</small>
                <strong>{{ formatMetric(selectedExam.excellent_rate, '%') }}</strong>
              </div>
            </div>

            <p v-if="detailError" class="cls-error" role="alert">
              <span>{{ detailError }}</span>
              <button type="button" class="cls-btn ghost small" @click="reloadDetail">重试</button>
            </p>

            <div class="detail-tab-row">
              <div class="cls-segmented" role="tablist" aria-label="考试详情">
                <button
                  type="button"
                  class="exam-tab-scores"
                  :class="{ active: detailTab === 'scores' }"
                  :aria-selected="detailTab === 'scores'"
                  @click="detailTab = 'scores'"
                >
                  成绩
                </button>
                <button
                  type="button"
                  class="exam-tab-grading"
                  :class="{ active: detailTab === 'grading' }"
                  :aria-selected="detailTab === 'grading'"
                  @click="detailTab = 'grading'"
                >
                  批改台
                </button>
                <button
                  type="button"
                  class="exam-tab-overview"
                  :class="{ active: detailTab === 'overview' }"
                  :aria-selected="detailTab === 'overview'"
                  @click="detailTab = 'overview'"
                >
                  汇总对比
                </button>
                <button
                  type="button"
                  class="exam-tab-attention"
                  :class="{ active: detailTab === 'attention' }"
                  :aria-selected="detailTab === 'attention'"
                  @click="detailTab = 'attention'"
                >
                  关注目标
                </button>
                <button
                  type="button"
                  class="exam-tab-wrongs"
                  :class="{ active: detailTab === 'wrongs' }"
                  :aria-selected="detailTab === 'wrongs'"
                  @click="detailTab = 'wrongs'"
                >
                  错题 {{ detail?.wrong_questions.length ?? 0 }}
                </button>
                <button
                  type="button"
                  class="exam-tab-practice"
                  :class="{ active: detailTab === 'practice' }"
                  :aria-selected="detailTab === 'practice'"
                  @click="detailTab = 'practice'"
                >
                  重练
                </button>
                <button
                  type="button"
                  class="exam-tab-reports"
                  :class="{ active: detailTab === 'reports' }"
                  :aria-selected="detailTab === 'reports'"
                  @click="detailTab = 'reports'"
                >
                  学情报告
                </button>
              </div>
              <span v-if="detailLoading" class="updating-tag">更新中…</span>
            </div>

            <template v-if="detailTab === 'scores'">
              <section class="score-upload-card">
                <div class="upload-head">
                  <div>
                    <h4>从 Excel 导入成绩</h4>
                    <p>支持 .xlsx；系统先识别列并预览，确认后才写入，未录入和 0 分严格区分。</p>
                  </div>
                  <label class="cls-btn secondary small choose-score-file-btn">
                    <AppIcon name="download" :size="14" />
                    {{ uploadFile ? '更换成绩表' : '选择成绩表' }}
                    <input
                      :key="fileInputKey"
                      class="exam-score-file-input"
                      type="file"
                      accept=".xlsx"
                      @change="handleScoreFileChange"
                    />
                  </label>
                </div>

                <div v-if="uploadFile || uploadPreview" class="upload-current">
                  <span v-if="uploadFile" class="upload-file-name">{{ uploadFile.name }}</span>
                  <label v-if="uploadPreview && uploadPreview.sheets.length > 1" class="sheet-picker">
                    <span>工作表</span>
                    <select
                      v-model="uploadSheet"
                      class="cls-select small score-sheet-select"
                      :disabled="uploadBusy === 'preview'"
                      @change="handleSheetChange"
                    >
                      <option v-for="sheet in uploadPreview.sheets" :key="sheet" :value="sheet">
                        {{ sheet }}
                      </option>
                    </select>
                  </label>
                  <span v-if="uploadBusy === 'preview'" class="upload-hint">正在解析预览…</span>
                </div>

                <p v-if="uploadError" class="cls-error upload-error" role="alert">{{ uploadError }}</p>

                <template v-if="uploadPreview">
                  <div class="score-preview-summary">
                    <span class="cls-chip">识别 {{ uploadPreview.summary.total_rows }} 行</span>
                    <span class="cls-chip primary">可导入 {{ uploadPreview.summary.importable_count }}</span>
                    <span class="cls-chip">新增 {{ uploadPreview.summary.new_count }}</span>
                    <span class="cls-chip">更新 {{ uploadPreview.summary.update_count }}</span>
                    <span class="cls-chip">无变化 {{ uploadPreview.summary.unchanged_count }}</span>
                    <span class="cls-chip accent">未录入 {{ uploadPreview.summary.missing_count }}</span>
                    <span class="cls-chip danger">错误 {{ uploadPreview.summary.error_count }}</span>
                  </div>

                  <p class="preview-mapping">
                    工作表：{{ uploadPreview.sheet }} · 表头第 {{ uploadPreview.header_row }} 行
                    <template v-if="uploadPreview.mapping.student_no !== null">
                      · 学号列索引 {{ uploadPreview.mapping.student_no + 1 }}
                    </template>
                    <template v-if="uploadPreview.mapping.student_name !== null">
                      · 姓名列索引 {{ uploadPreview.mapping.student_name + 1 }}
                    </template>
                    <template v-if="uploadPreview.mapping.score !== null">
                      · 成绩列索引 {{ uploadPreview.mapping.score + 1 }}
                    </template>
                  </p>

                  <p v-if="uploadPreview.issues.length" class="preview-issues">
                    {{ uploadPreview.issues.join('；') }}
                  </p>

                  <div class="score-preview-wrap">
                    <table class="cls-table score-preview-table">
                      <thead>
                        <tr>
                          <th>行</th>
                          <th>学号</th>
                          <th>姓名</th>
                          <th>成绩</th>
                          <th>状态</th>
                          <th>说明</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr
                          v-for="row in uploadPreview.rows"
                          :key="row.row_no"
                          :data-preview-status="row.status"
                        >
                          <td class="num muted">{{ row.row_no }}</td>
                          <td class="num">{{ row.student_no || '—' }}</td>
                          <td>{{ row.student_name || '—' }}</td>
                          <td class="num">{{ previewRowLabel(row) }}</td>
                          <td>
                            <span class="cls-tag" :class="previewStatusClass(row.status)">
                              {{ previewStatusLabel(row.status) }}
                            </span>
                          </td>
                          <td class="preview-message">{{ row.message || '—' }}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>

                  <div class="upload-commit-row">
                    <span class="upload-hint">
                      本次仅提交可导入的 {{ uploadPreview.summary.importable_count }} 行；错误行会跳过并保留提示。
                    </span>
                    <button
                      type="button"
                      class="cls-btn primary commit-scores-btn"
                      :disabled="
                        uploadBusy === 'commit' ||
                        uploadBusy === 'preview' ||
                        uploadPreview.summary.importable_count <= 0
                      "
                      @click="commitScores"
                    >
                      {{ uploadBusy === 'commit' ? '正在导入…' : '确认导入成绩' }}
                    </button>
                  </div>
                </template>

                <div v-if="commitResult" class="commit-result">
                  <strong>{{ commitResult.message }}</strong>
                  <span>
                    新增 {{ commitResult.created_count }} · 更新 {{ commitResult.updated_count }} · 跳过
                    {{ commitResult.skipped_count }} · 失败 {{ commitResult.failed_count }}
                  </span>
                  <p v-if="commitResult.issues.length">{{ commitResult.issues.join('；') }}</p>
                </div>
              </section>

              <div v-if="detail?.scores.length" class="cls-table-wrap score-table-wrap">
                <table class="cls-table score-table">
                  <thead>
                    <tr>
                      <th>学号</th>
                      <th>姓名</th>
                      <th>成绩</th>
                      <th>状态</th>
                      <th>来源</th>
                      <th>操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="row in detail.scores" :key="row.id" class="score-row">
                      <td class="num">{{ row.student_no || '—' }}</td>
                      <td>
                        <strong>{{ row.student_name }}</strong>
                      </td>
                      <td class="num score-value">
                        <span v-if="row.score === null || row.score === undefined" class="cls-tag muted">
                          未录入
                        </span>
                        <strong v-else>{{ row.score }}</strong>
                      </td>
                      <td>
                        <span class="cls-tag" :class="row.status === 'recorded' ? 'primary' : 'muted'">
                          {{ scoreStatusLabel(row.status) }}
                        </span>
                      </td>
                      <td class="muted">{{ scoreSourceLabel(row.source) }}</td>
                      <td>
                        <button
                          type="button"
                          class="cls-action-link edit-score-btn"
                          @click="openScoreModal(row)"
                        >
                          修改
                        </button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div v-else class="cls-empty">
                <strong>还没有成绩记录</strong>
                <p>可上传 xlsx 成绩表，或先导入班级名册再录入成绩。</p>
              </div>
            </template>

            <template v-else-if="detailTab === 'grading'">
              <GradingWorkbenchPanel
                :exam-id="selectedExam.id"
                :exam-name="selectedExam.name"
                :exam-full-score="selectedExam.full_score"
                :class-id="selectedExam.class_id"
                :classes="classes"
                paper-type="exam"
                @changed="handleGradingChanged"
              />
            </template>

            <template v-else-if="detailTab === 'overview'">
              <ExamOverviewPanel :exam-id="selectedExam.id" :refresh-key="overviewRefreshKey" />
            </template>

            <template v-else-if="detailTab === 'attention'">
              <AttentionPanel :exam-id="selectedExam.id" :refresh-key="overviewRefreshKey" />
            </template>

            <template v-else-if="detailTab === 'wrongs'">
              <div class="section-toolbar">
                <div>
                  <h4>错题与薄弱点</h4>
                  <p>按题记录知识点、答错人数与难度，并可关联到对应教案。</p>
                </div>
                <div class="wrong-toolbar-actions">
                  <button
                    type="button"
                    class="cls-btn secondary small ai-lecture-open-btn"
                    @click="openAiLectureModal"
                  >
                    <AppIcon name="knowledge" :size="14" />
                    AI 讲评提纲
                  </button>
                  <button type="button" class="cls-btn primary small add-wrong-btn" @click="openWrongCreate">
                    <AppIcon name="plus" :size="14" />
                    新增错题
                  </button>
                </div>
              </div>

              <div v-if="detail?.wrong_questions.length" class="wrong-question-list">
                <article
                  v-for="item in detail.wrong_questions"
                  :key="item.id"
                  class="wrong-question-card"
                >
                  <header class="wrong-question-head">
                    <div class="wrong-head-left">
                      <span v-if="item.question_no" class="question-no">第 {{ item.question_no }} 题</span>
                      <strong>{{ item.knowledge_point }}</strong>
                    </div>
                    <button
                      type="button"
                      class="cls-action-link edit-wrong-btn"
                      @click="openWrongEdit(item)"
                    >
                      编辑
                    </button>
                  </header>
                  <div class="wrong-tags">
                    <span class="cls-tag">{{ item.question_type }}</span>
                    <span class="cls-tag accent">{{ DIFFICULTY_LABELS[item.difficulty] ?? item.difficulty }}</span>
                    <span class="cls-chip danger">
                      答错 {{ item.wrong_count }} / {{ item.total_count }}（{{ wrongRateLabel(item) }}）
                    </span>
                  </div>
                  <p v-if="item.lesson_plan_title" class="wrong-lesson">
                    关联教案：{{ item.lesson_plan_title }}
                  </p>
                  <p v-if="item.note" class="wrong-note">{{ item.note }}</p>
                </article>
              </div>
              <div v-else class="cls-empty">
                <strong>还没有错题记录</strong>
                <p>新增错题并关联教案后，备课页会同步显示薄弱点。</p>
              </div>
            </template>

            <template v-else-if="detailTab === 'practice'">
              <PracticePanel
                :exam-id="selectedExam.id"
                :exam-name="selectedExam.name"
                @changed="emit('changed')"
                @open-print="handleOpenPracticePrint"
              />
            </template>

            <template v-else-if="detailTab === 'reports'">
              <div class="cls-notice info report-notice">
                <AppIcon name="document" :size="17" />
                <span>学情报告仅作教师内部参考，不会自动发送给学生或家长；数据默认只保存在本机。</span>
              </div>

              <div class="report-toolbar">
                <div class="cls-segmented" role="tablist" aria-label="学情视角">
                  <button
                    type="button"
                    class="report-scope-class"
                    :class="{ active: reportScope === 'class' }"
                    :aria-selected="reportScope === 'class'"
                    @click="setReportScope('class')"
                  >
                    班级学情
                  </button>
                  <button
                    type="button"
                    class="report-scope-student"
                    :class="{ active: reportScope === 'student' }"
                    :aria-selected="reportScope === 'student'"
                    :disabled="!studentChoices.length"
                    @click="setReportScope('student')"
                  >
                    个人学情
                  </button>
                </div>

                <label v-if="reportScope === 'student'" class="student-picker">
                  <span>学生</span>
                  <select v-model="reportStudentId" class="cls-select small report-student-select">
                    <option value="">请选择学生</option>
                    <option v-for="item in studentChoices" :key="item.id" :value="item.id">
                      {{ item.label }}
                    </option>
                  </select>
                </label>

                <div class="report-actions">
                  <button
                    type="button"
                    class="cls-btn secondary small generate-report-btn"
                    :disabled="reportGenerating || (reportScope === 'student' && !reportStudentId)"
                    @click="generateReportDraft"
                  >
                    {{ reportGenerating ? '生成中…' : '生成学情草案' }}
                  </button>
                  <button
                    type="button"
                    class="cls-btn primary small save-report-btn"
                    :disabled="reportSaving"
                    @click="saveReport"
                  >
                    {{ reportSaving ? '保存中…' : '保存报告' }}
                  </button>
                </div>
              </div>

              <p v-if="reportScope === 'student' && !studentChoices.length" class="inline-hint">
                这场考试还没有关联学生名册或已录入学生成绩，暂时无法生成个人学情。
              </p>

              <div class="report-editor">
                <label class="cls-field">
                  <span>报告标题</span>
                  <input
                    v-model="reportTitle"
                    class="cls-input report-title-input"
                    type="text"
                    maxlength="160"
                    placeholder="可点击“生成学情草案”自动填入，也可手动填写"
                  />
                </label>
                <label class="cls-field">
                  <span>学情分析与建议</span>
                  <textarea
                    v-model="reportContent"
                    class="cls-textarea report-content-input"
                    rows="12"
                    placeholder="先基于真实成绩和错题生成草案，再补充课堂观察与改进建议"
                  ></textarea>
                </label>
                <p class="report-saved-meta">
                  {{ reportUpdatedAt ? `上次保存：${formatDateTime(reportUpdatedAt)}` : '当前内容尚未保存' }}
                </p>
              </div>
            </template>
          </template>
        </div>
      </div>
    </div>

    <Teleport to="body">
      <div v-if="examModalOpen" class="cls-modal-layer" role="dialog" aria-modal="true" aria-label="考试信息">
        <div class="cls-modal-backdrop" @click="closeExamModal"></div>
        <form class="cls-modal wide exam-modal" @submit.prevent="saveExam">
          <header class="cls-modal-head">
            <div>
              <h2>{{ examEditingId ? '编辑考试信息' : '新建考试' }}</h2>
              <p>班级和考试信息用于对齐成绩表学生；所有数据默认只保存在本机。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeExamModal">
              <AppIcon name="close" :size="17" />
            </button>
          </header>
          <div class="cls-modal-body">
            <div class="cls-form-grid">
              <label class="cls-field field-span-2">
                <span>考试名称</span>
                <input
                  v-model="examForm.name"
                  class="cls-input exam-name-input"
                  type="text"
                  maxlength="160"
                  placeholder="例如：高二4班 10 月月考数学"
                />
              </label>
              <label class="cls-field">
                <span>班级</span>
                <select v-model="examForm.class_id" class="cls-select exam-class-select">
                  <option value="">暂不关联班级</option>
                  <option v-for="item in classes" :key="item.id" :value="item.id">
                    {{ item.name }}（{{ item.student_count }} 人）
                  </option>
                </select>
              </label>
              <label class="cls-field">
                <span>学科</span>
                <input v-model="examForm.subject_name" class="cls-input exam-subject-input" type="text" maxlength="80" />
              </label>
              <label class="cls-field">
                <span>考试日期</span>
                <input v-model="examForm.exam_date" class="cls-input exam-date-input" type="date" />
              </label>
              <label class="cls-field">
                <span>满分</span>
                <input v-model.number="examForm.full_score" class="cls-input exam-full-input" type="number" min="1" step="0.5" />
              </label>
              <label class="cls-field">
                <span>及格分</span>
                <input v-model.number="examForm.pass_score" class="cls-input exam-pass-input" type="number" min="0" step="0.5" />
              </label>
            </div>
            <label class="cls-field block-field">
              <span>考试说明</span>
              <textarea
                v-model="examForm.description"
                class="cls-textarea exam-desc-input"
                rows="3"
                placeholder="例如：范围、命题特点或考试安排"
              ></textarea>
            </label>
          </div>
          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost" :disabled="examSaving" @click="closeExamModal">取消</button>
            <button type="submit" class="cls-btn primary save-exam-btn" :disabled="examSaving">
              {{ examSaving ? '保存中…' : '保存考试' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>

    <AiDraftModal
      :open="aiLectureModalOpen"
      title="AI 讲评提纲"
      subtitle="依据本次考试正式错题统计生成讲评结构；确认后填入「学情报告」编辑区，不会自动保存。"
      :response="aiLectureResponse"
      :loading="aiLectureLoading"
      :error="aiLectureError"
      generate-label="生成讲评提纲"
      apply-label="填入报告编辑区"
      @close="closeAiLectureModal"
      @generate="handleAiLectureGenerate"
      @parse-paste="handleAiLectureParsePaste"
      @apply="applyAiLectureDraft"
    >
      <template #controls>
        <div class="ai-lecture-controls">
          <label class="cls-field">
            <span>讲评侧重点（选填）</span>
            <input
              v-model="aiLectureFocus"
              class="cls-input"
              type="text"
              maxlength="300"
              placeholder="例如：重点讲第 2 题分问书写，控制在 15 分钟"
            />
          </label>
          <p class="ai-lecture-tip">
            应用会替换「班级学情」编辑区当前内容，保存前请核对；切回个人视角会恢复已保存报告。
          </p>
        </div>
      </template>
      <template #draft>
        <div v-if="aiLectureDraft" class="ai-lecture-preview">
          <div v-if="aiLectureDraft.cautions.length" class="cls-notice warning">
            <ul>
              <li v-for="item in aiLectureDraft.cautions" :key="item">{{ item }}</li>
            </ul>
          </div>
          <section v-if="aiLectureDraft.overview" class="ai-lecture-section">
            <h3>学情概述</h3>
            <p>{{ aiLectureDraft.overview }}</p>
          </section>
          <section v-if="aiLectureDraft.objectives.length" class="ai-lecture-section">
            <h3>讲评目标</h3>
            <ul>
              <li v-for="item in aiLectureDraft.objectives" :key="item">{{ item }}</li>
            </ul>
          </section>
          <section v-if="aiLectureDraft.key_points.length" class="ai-lecture-section">
            <h3>讲评重点</h3>
            <ul>
              <li v-for="item in aiLectureDraft.key_points" :key="item">{{ item }}</li>
            </ul>
          </section>
          <section v-if="aiLectureDraft.common_errors.length" class="ai-lecture-section">
            <h3>典型错因与讲评策略</h3>
            <div
              v-for="(item, index) in aiLectureDraft.common_errors"
              :key="index"
              class="ai-lecture-error"
            >
              <strong>
                {{ item.question_no ? `第 ${item.question_no} 题` : '典型错因' }}
                {{ item.knowledge_points.length ? ` · ${item.knowledge_points.join('、')}` : '' }}
              </strong>
              <p>{{ item.error_pattern || '待补充典型错因' }}</p>
              <small v-if="item.teaching_strategy">讲评策略：{{ item.teaching_strategy }}</small>
            </div>
          </section>
          <section v-if="aiLectureDraft.structure.length" class="ai-lecture-section">
            <h3>课堂流程</h3>
            <div
              v-for="(item, index) in aiLectureDraft.structure"
              :key="index"
              class="ai-lecture-stage"
            >
              <strong>
                {{ index + 1 }}. {{ item.stage }}{{ item.minutes ? `（${item.minutes} 分钟）` : '' }}
              </strong>
              <p v-if="item.content">{{ item.content }}</p>
              <small v-if="item.interaction">互动 / 检测：{{ item.interaction }}</small>
            </div>
          </section>
          <section v-if="aiLectureDraft.board_design" class="ai-lecture-section">
            <h3>板书设计</h3>
            <p class="ai-lecture-pre">{{ aiLectureDraft.board_design }}</p>
          </section>
          <section v-if="aiLectureDraft.homework.length" class="ai-lecture-section">
            <h3>课后作业</h3>
            <ul>
              <li v-for="item in aiLectureDraft.homework" :key="item">{{ item }}</li>
            </ul>
          </section>
          <section v-if="aiLectureDraft.remediation.length" class="ai-lecture-section">
            <h3>个别辅导</h3>
            <ul>
              <li v-for="item in aiLectureDraft.remediation" :key="item">{{ item }}</li>
            </ul>
          </section>
        </div>
      </template>
    </AiDraftModal>

    <Teleport to="body">
      <div v-if="scoreModalOpen && editingScore" class="cls-modal-layer" role="dialog" aria-modal="true" aria-label="修改成绩">
        <div class="cls-modal-backdrop" @click="closeScoreModal"></div>
        <form class="cls-modal narrow score-modal" @submit.prevent="saveScore">
          <header class="cls-modal-head">
            <div>
              <h2>{{ editingScore.student_name }}</h2>
              <p>学号 {{ editingScore.student_no || '未填写' }} · 满分 {{ selectedExam?.full_score ?? 100 }}</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeScoreModal">
              <AppIcon name="close" :size="17" />
            </button>
          </header>
          <div class="cls-modal-body">
            <div class="cls-form-grid">
              <label class="cls-field">
                <span>成绩状态</span>
                <select v-model="scoreForm.status" class="cls-select score-status-select">
                  <option value="recorded">已录入</option>
                  <option value="missing">未录入</option>
                </select>
              </label>
              <label class="cls-field">
                <span>分数</span>
                <input
                  v-model="scoreForm.score"
                  class="cls-input score-value-input"
                  type="number"
                  min="0"
                  :max="selectedExam?.full_score ?? 100"
                  step="0.5"
                  :disabled="scoreForm.status === 'missing'"
                  placeholder="请输入分数"
                />
              </label>
            </div>
            <p class="score-modal-hint">
              “未录入”不会按 0 分统计；0 分需要明确录入为 0。
            </p>
          </div>
          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost" :disabled="scoreSaving" @click="closeScoreModal">取消</button>
            <button type="submit" class="cls-btn primary save-score-btn" :disabled="scoreSaving">
              {{ scoreSaving ? '保存中…' : '保存成绩' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>

    <Teleport to="body">
      <div v-if="wrongModalOpen" class="cls-modal-layer" role="dialog" aria-modal="true" aria-label="错题记录">
        <div class="cls-modal-backdrop" @click="closeWrongModal"></div>
        <form class="cls-modal wide wrong-modal" @submit.prevent="saveWrongQuestion">
          <header class="cls-modal-head">
            <div>
              <h2>{{ wrongEditingId ? '编辑错题记录' : '新增错题记录' }}</h2>
              <p>记录真实答错人数与知识点，可关联教案，供备课和分层作业参考。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeWrongModal">
              <AppIcon name="close" :size="17" />
            </button>
          </header>
          <div class="cls-modal-body">
            <div class="cls-form-grid">
              <label class="cls-field">
                <span>题号</span>
                <input v-model="wrongForm.question_no" class="cls-input wrong-no-input" type="text" maxlength="40" placeholder="例如：18" />
              </label>
              <label class="cls-field">
                <span>知识点</span>
                <input
                  v-model="wrongForm.knowledge_point"
                  class="cls-input wrong-point-input"
                  type="text"
                  maxlength="120"
                  placeholder="例如：函数单调性的定义"
                />
              </label>
              <label class="cls-field">
                <span>题型</span>
                <select v-model="wrongForm.question_type" class="cls-select wrong-type-select">
                  <option v-for="item in WRONG_QUESTION_TYPES" :key="item" :value="item">{{ item }}</option>
                </select>
              </label>
              <label class="cls-field">
                <span>难度</span>
                <select v-model="wrongForm.difficulty" class="cls-select wrong-difficulty-select">
                  <option v-for="item in DIFFICULTY_OPTIONS" :key="item.value" :value="item.value">
                    {{ item.label }}
                  </option>
                </select>
              </label>
              <label class="cls-field">
                <span>答错人数</span>
                <input v-model.number="wrongForm.wrong_count" class="cls-input wrong-count-input" type="number" min="0" />
              </label>
              <label class="cls-field">
                <span>参考人数</span>
                <input v-model.number="wrongForm.total_count" class="cls-input wrong-total-input" type="number" min="0" />
              </label>
              <label class="cls-field field-span-2">
                <span>关联教案</span>
                <select v-model="wrongForm.lesson_plan_id" class="cls-select wrong-lesson-select">
                  <option value="">暂不关联教案</option>
                  <option v-for="item in lessons" :key="item.id" :value="item.id">{{ item.title }}</option>
                </select>
              </label>
            </div>
            <label class="cls-field block-field">
              <span>错因与讲评提示</span>
              <textarea
                v-model="wrongForm.note"
                class="cls-textarea wrong-note-input"
                rows="4"
                placeholder="典型错误、学生卡点与讲评建议"
              ></textarea>
            </label>
          </div>
          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost" :disabled="wrongSaving" @click="closeWrongModal">取消</button>
            <button type="submit" class="cls-btn primary save-wrong-btn" :disabled="wrongSaving">
              {{ wrongSaving ? '保存中…' : '保存错题' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.exams-panel {
  min-width: 0;
}

.toolbar-hint {
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.filter-field {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-muted);
  font-size: 14px;
  font-weight: 600;
}

.filter-field .cls-select {
  width: 150px;
}

.exam-layout {
  display: grid;
  grid-template-columns: minmax(225px, 0.56fr) minmax(0, 1.68fr);
  gap: 14px;
  align-items: start;
  min-width: 0;
}

.exam-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.exam-item {
  padding: 11px 12px;
  border: 1px solid var(--color-line);
  border-radius: 13px;
  background: rgba(255, 253, 248, 0.78);
  cursor: pointer;
  transition:
    border-color var(--motion-fast) var(--ease-out),
    background var(--motion-fast) var(--ease-out),
    box-shadow var(--motion-fast) var(--ease-out);
}

.exam-item:hover {
  border-color: #cbbda5;
  background: rgba(255, 253, 248, 0.96);
}

.exam-item.active {
  border-color: var(--color-primary-2);
  background: linear-gradient(150deg, #fffdf8, var(--color-primary-soft));
  box-shadow: 0 5px 16px rgba(23, 34, 31, 0.07);
}

.exam-item-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 6px;
}

.exam-item-head h3 {
  min-width: 0;
  font-size: 15px;
  line-height: 1.4;
}

.exam-item p {
  margin-top: 4px;
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.45;
}

.exam-item small {
  display: block;
  margin-top: 3px;
  color: var(--color-muted-2);
  font-size: 12.5px;
  line-height: 1.4;
}

.exam-detail {
  padding: 16px;
  min-width: 0;
}

.exam-detail-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.exam-head-copy {
  min-width: 0;
}

.exam-kicker {
  color: var(--color-primary);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.exam-head-copy h3 {
  margin-top: 2px;
  font-family: var(--font-display);
  font-size: 21px;
  line-height: 1.3;
}

.exam-meta {
  margin-top: 3px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.exam-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(105px, 1fr));
  gap: 8px;
  margin-top: 12px;
}

.stat-tile {
  padding: 8px 10px;
  border: 1px solid var(--color-line-soft);
  border-radius: 10px;
  background: rgba(240, 236, 227, 0.55);
}

.stat-tile.warning {
  border-color: #dfc8a1;
  background: #faf1e2;
}

.stat-tile small,
.stat-tile strong {
  display: block;
}

.stat-tile small {
  color: var(--color-muted);
  font-size: 12.5px;
  line-height: 1.35;
}

.stat-tile strong {
  margin-top: 2px;
  color: var(--color-ink);
  font-size: 16px;
  font-variant-numeric: tabular-nums;
  line-height: 1.3;
}

.detail-tab-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 13px;
  padding-top: 12px;
  border-top: 1px solid var(--color-line-soft);
}

.updating-tag {
  color: var(--color-muted);
  font-size: 13px;
}

.score-upload-card {
  margin-top: 12px;
  padding: 12px;
  border: 1px solid #d8c5a2;
  border-radius: 13px;
  background: rgba(247, 237, 219, 0.48);
}

.upload-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.upload-head h4 {
  margin: 0;
  font-size: 15.5px;
  line-height: 1.4;
}

.upload-head p {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.choose-score-file-btn {
  position: relative;
  flex: none;
  overflow: hidden;
}

.choose-score-file-btn input {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  opacity: 0;
  cursor: pointer;
}

.upload-current {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 12px;
  margin-top: 10px;
}

.upload-file-name {
  color: var(--color-ink-2);
  font-size: 14px;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.sheet-picker,
.student-picker {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-muted);
  font-size: 13.5px;
  font-weight: 600;
}

.sheet-picker .cls-select,
.student-picker .cls-select {
  width: auto;
  min-width: 130px;
}

.upload-hint {
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.45;
}

.upload-error {
  margin: 9px 0 0;
}

.score-preview-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.preview-mapping,
.preview-issues {
  margin-top: 7px;
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.45;
}

.preview-issues {
  color: #855d24;
}

.score-preview-wrap {
  max-height: 240px;
  margin-top: 8px;
  overflow: auto;
  border: 1px solid var(--color-line-soft);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.56);
}

.score-preview-table {
  min-width: 700px;
  font-size: 13.5px;
}

.score-preview-table th,
.score-preview-table td {
  padding: 6px 9px;
}

.preview-message {
  color: var(--color-muted);
  font-size: 13px;
}

.upload-commit-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}

.commit-result {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin-top: 10px;
  padding: 8px 10px;
  border: 1px solid #c3d7d0;
  border-radius: 10px;
  background: rgba(231, 243, 238, 0.78);
  color: #23594e;
  font-size: 13.5px;
  line-height: 1.45;
}

.commit-result p {
  color: #6a4e26;
}

.score-table-wrap {
  max-height: 360px;
  margin-top: 12px;
  overflow-y: auto;
}

.score-table {
  min-width: 560px;
}

.score-value strong {
  font-size: 15px;
  font-variant-numeric: tabular-nums;
}

.section-toolbar {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-top: 13px;
  padding-top: 12px;
  border-top: 1px solid var(--color-line-soft);
}

.section-toolbar h4 {
  margin: 0;
  font-size: 15.5px;
}

.section-toolbar p {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.wrong-question-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
  margin-top: 11px;
}

.wrong-question-card {
  padding: 11px 12px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(255, 253, 248, 0.76);
}

.wrong-question-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.wrong-head-left {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px;
}

.question-no {
  color: var(--color-muted);
  font-size: 13px;
  font-weight: 600;
}

.wrong-head-left strong {
  font-size: 15.5px;
}

.wrong-tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 7px;
}

.wrong-lesson,
.wrong-note {
  margin-top: 7px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

.wrong-note {
  color: var(--color-ink-2);
}

.report-notice {
  margin-top: 13px;
  margin-bottom: 10px;
}

.report-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 9px 12px;
}

.report-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-left: auto;
}

.inline-hint {
  margin-top: 8px;
  color: var(--color-muted);
  font-size: 13.5px;
}

.report-editor {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 11px;
}

.report-content-input {
  min-height: 240px;
  line-height: 1.65;
}

.report-saved-meta {
  color: var(--color-muted-2);
  font-size: 13px;
}

.field-span-2 {
  grid-column: span 2;
}

.block-field {
  margin-top: 12px;
}

.score-modal-hint {
  margin-top: 10px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

@media (max-width: 1080px) {
  .exam-layout {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .field-span-2 {
    grid-column: auto;
  }
  .upload-head,
  .exam-detail-head {
    flex-direction: column;
  }
  .report-actions {
    margin-left: 0;
  }
}
.wrong-toolbar-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.ai-lecture-open-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.ai-lecture-controls {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ai-lecture-tip {
  margin: 0;
  padding: 8px 11px;
  border-radius: 10px;
  background: rgba(236, 231, 220, 0.6);
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

.ai-lecture-preview {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-lecture-preview .cls-notice {
  margin: 0;
}

.ai-lecture-preview .cls-notice ul,
.ai-lecture-section ul {
  margin: 0;
  padding-left: 18px;
}

.ai-lecture-section {
  padding: 11px 13px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(255, 253, 248, 0.78);
}

.ai-lecture-section h3 {
  margin: 0 0 6px;
  color: var(--color-ink);
  font-size: 14.5px;
  line-height: 1.4;
}

.ai-lecture-section p,
.ai-lecture-section li {
  color: var(--color-ink-2);
  font-size: 14px;
  line-height: 1.6;
}

.ai-lecture-section p {
  margin: 0;
}

.ai-lecture-pre {
  white-space: pre-wrap;
}

.ai-lecture-error,
.ai-lecture-stage {
  padding: 8px 0;
  border-top: 1px solid var(--color-line-soft);
}

.ai-lecture-error:first-of-type,
.ai-lecture-stage:first-of-type {
  padding-top: 0;
  border-top: 0;
}

.ai-lecture-error strong,
.ai-lecture-stage strong {
  display: block;
  color: var(--color-ink);
  font-size: 14px;
  line-height: 1.5;
}

.ai-lecture-error p,
.ai-lecture-stage p {
  margin: 3px 0 0;
}

.ai-lecture-error small,
.ai-lecture-stage small {
  display: block;
  margin-top: 3px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

</style>
