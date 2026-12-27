<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createStudentTarget,
  deleteStudentTarget,
  fetchAttentionView,
  updateAttentionRules,
  updateStudentTarget,
  type AttentionFlag,
  type AttentionRules,
  type AttentionStudent,
  type AttentionView,
  type StudentTarget,
  type StudentTargetPayload,
} from '../../api/teaching'
import { errorMessage, formatDate } from './teaching-utils'

type AttentionFilter = 'all' | 'attention' | 'target' | 'progress'
type RulesForm = Omit<AttentionRules, 'updated_at'>

interface TargetForm {
  category: string
  target_exam_id: string
  target_score: string | number
  target_score_rate: string | number
  focus_subjects: string
  focus_points: string
  follow_up_cycle: string
  next_follow_up_on: string
  owner_name: string
  status: string
  note: string
}

const DEFAULT_RULES: RulesForm = {
  pass_band_percent: 5,
  excellent_band_percent: 5,
  progress_rank_delta: 3,
  regress_rank_delta: 5,
  consecutive_regress_exams: 3,
  consecutive_regress_total: 5,
  multi_fail_window: 3,
  multi_fail_count: 2,
  multi_subject_fail_count: 2,
  subject_bias_percent: 25,
}

const TARGET_CATEGORIES = ['冲刺优秀', '稳定及格', '重点培优', '临界提升', '习惯养成']
const FOLLOW_UP_CYCLES = ['每周跟进', '两周一跟进', '每月跟进', '每次考试后']

const STATUS_LABELS: Record<string, string> = {
  active: '跟进中',
  paused: '已暂停',
  achieved: '已达成',
  archived: '已归档',
}

const props = withDefaults(
  defineProps<{
    examId: string
    refreshKey?: number
  }>(),
  {
    refreshKey: 0,
  },
)

const message = useMessage()
const loading = ref(true)
const error = ref('')
const view = ref<AttentionView | null>(null)
const filter = ref<AttentionFilter>('all')
const search = ref('')

const rulesModalOpen = ref(false)
const rulesSaving = ref(false)
const rulesError = ref('')
const rulesForm = reactive<RulesForm>({ ...DEFAULT_RULES })

const targetModalOpen = ref(false)
const targetSaving = ref(false)
const targetError = ref('')
const pendingDelete = ref(false)
const targetStudent = ref<AttentionStudent | null>(null)
const editingTarget = ref<StudentTarget | null>(null)
const targetForm = reactive<TargetForm>(emptyTargetForm())

let loadRequestId = 0

const exam = computed(() => view.value?.exam ?? null)
const summary = computed(() => view.value?.summary ?? null)
const students = computed(() => view.value?.students ?? [])
const selectedTargetExam = computed(
  () => view.value?.class_exams.find((item) => item.id === targetForm.target_exam_id) ?? null,
)

const filteredStudents = computed(() => {
  const keyword = search.value.trim().toLowerCase()
  return students.value.filter((student) => {
    if (keyword) {
      const nameMatch = student.student_name.toLowerCase().includes(keyword)
      const noMatch = student.student_no.toLowerCase().includes(keyword)
      if (!nameMatch && !noMatch) {
        return false
      }
    }
    if (filter.value === 'attention') {
      return student.needs_attention
    }
    if (filter.value === 'target') {
      return Boolean(student.target)
    }
    if (filter.value === 'progress') {
      return student.flags.some((flag) => flag.code === 'progress')
    }
    return true
  })
})

const rulesSummary = computed(() => {
  const rules = view.value?.rules
  if (!rules) {
    return ''
  }
  return [
    `及格临界 ±${rules.pass_band_percent}%`,
    `优秀临界 ±${rules.excellent_band_percent}%`,
    `进步≥${rules.progress_rank_delta}名`,
    `退步≥${rules.regress_rank_delta}名`,
    `连续${rules.consecutive_regress_exams}次下降且累计≥${rules.consecutive_regress_total}名`,
    `近${rules.multi_fail_window}次≥${rules.multi_fail_count}次不及格`,
    `多科≥${rules.multi_subject_fail_count}科不及格`,
    `偏科低${rules.subject_bias_percent}个百分点`,
  ].join(' · ')
})

function emptyTargetForm(): TargetForm {
  return {
    category: '重点培优',
    target_exam_id: '',
    target_score: '',
    target_score_rate: '',
    focus_subjects: '',
    focus_points: '',
    follow_up_cycle: '两周一跟进',
    next_follow_up_on: '',
    owner_name: '',
    status: 'active',
    note: '',
  }
}

async function load(force = false): Promise<void> {
  if (!props.examId) {
    return
  }
  const requestId = ++loadRequestId
  loading.value = force || !view.value
  error.value = ''
  try {
    const data = await fetchAttentionView(props.examId)
    if (requestId !== loadRequestId) {
      return
    }
    view.value = data
  } catch (caught) {
    if (requestId === loadRequestId) {
      error.value = errorMessage(caught)
    }
  } finally {
    if (requestId === loadRequestId) {
      loading.value = false
    }
  }
}

function formatMetric(value: number | null | undefined, suffix = ''): string {
  if (value === null || value === undefined) {
    return '—'
  }
  return `${value}${suffix}`
}

function flagClass(flag: AttentionFlag): string {
  if (flag.level === 'danger') {
    return 'danger'
  }
  if (flag.level === 'warning') {
    return 'accent'
  }
  if (flag.level === 'positive') {
    return 'positive'
  }
  if (flag.level === 'info') {
    return 'primary'
  }
  return 'muted'
}

function flagDetailText(student: AttentionStudent): string {
  return student.flags.map((flag) => flag.detail).join('；')
}

function targetStatusLabel(status: string): string {
  return STATUS_LABELS[status] ?? status
}

function rankChangeText(value: number | null | undefined): string {
  if (value === null || value === undefined || value === 0) {
    return '名次不变'
  }
  return value > 0 ? `↑${value} 名` : `↓${Math.abs(value)} 名`
}

function openRulesModal(): void {
  const current = view.value?.rules
  Object.assign(rulesForm, {
    pass_band_percent: current?.pass_band_percent ?? DEFAULT_RULES.pass_band_percent,
    excellent_band_percent:
      current?.excellent_band_percent ?? DEFAULT_RULES.excellent_band_percent,
    progress_rank_delta: current?.progress_rank_delta ?? DEFAULT_RULES.progress_rank_delta,
    regress_rank_delta: current?.regress_rank_delta ?? DEFAULT_RULES.regress_rank_delta,
    consecutive_regress_exams:
      current?.consecutive_regress_exams ?? DEFAULT_RULES.consecutive_regress_exams,
    consecutive_regress_total:
      current?.consecutive_regress_total ?? DEFAULT_RULES.consecutive_regress_total,
    multi_fail_window: current?.multi_fail_window ?? DEFAULT_RULES.multi_fail_window,
    multi_fail_count: current?.multi_fail_count ?? DEFAULT_RULES.multi_fail_count,
    multi_subject_fail_count:
      current?.multi_subject_fail_count ?? DEFAULT_RULES.multi_subject_fail_count,
    subject_bias_percent:
      current?.subject_bias_percent ?? DEFAULT_RULES.subject_bias_percent,
  })
  rulesError.value = ''
  rulesModalOpen.value = true
}

function closeRulesModal(): void {
  if (!rulesSaving.value) {
    rulesModalOpen.value = false
  }
}

function resetRules(): void {
  Object.assign(rulesForm, DEFAULT_RULES)
}

async function saveRules(): Promise<void> {
  if (rulesSaving.value) {
    return
  }
  if (Number(rulesForm.multi_fail_count) > Number(rulesForm.multi_fail_window)) {
    rulesError.value = '“多次不及格次数”不能大于“观察考试次数”'
    return
  }
  rulesSaving.value = true
  rulesError.value = ''
  try {
    await updateAttentionRules({
      ...rulesForm,
      pass_band_percent: Number(rulesForm.pass_band_percent),
      excellent_band_percent: Number(rulesForm.excellent_band_percent),
      progress_rank_delta: Number(rulesForm.progress_rank_delta),
      regress_rank_delta: Number(rulesForm.regress_rank_delta),
      consecutive_regress_exams: Number(rulesForm.consecutive_regress_exams),
      consecutive_regress_total: Number(rulesForm.consecutive_regress_total),
      multi_fail_window: Number(rulesForm.multi_fail_window),
      multi_fail_count: Number(rulesForm.multi_fail_count),
      multi_subject_fail_count: Number(rulesForm.multi_subject_fail_count),
      subject_bias_percent: Number(rulesForm.subject_bias_percent),
    })
    rulesModalOpen.value = false
    message.success('关注规则已更新')
    await load(true)
  } catch (caught) {
    rulesError.value = errorMessage(caught)
  } finally {
    rulesSaving.value = false
  }
}

function openTargetModal(student: AttentionStudent): void {
  if (!student.student_id) {
    message.info('该学生尚未关联名册，无法设置目标')
    return
  }
  targetStudent.value = student
  editingTarget.value = student.target
  pendingDelete.value = false
  targetError.value = ''
  const target = student.target
  const currentExam = view.value?.exam
  Object.assign(targetForm, {
    category: target?.category || '重点培优',
    target_exam_id: target?.target_exam_id ?? currentExam?.id ?? '',
    target_score: target?.target_score !== null && target?.target_score !== undefined
      ? String(target.target_score)
      : '',
    target_score_rate:
      target?.target_score_rate !== null && target?.target_score_rate !== undefined
        ? String(target.target_score_rate)
        : '',
    focus_subjects: target?.focus_subjects.length
      ? target.focus_subjects.join('、')
      : currentExam?.subject_name ?? '',
    focus_points: target?.focus_points ?? '',
    follow_up_cycle: target?.follow_up_cycle || '两周一跟进',
    next_follow_up_on: target?.next_follow_up_on ?? '',
    owner_name: target?.owner_name ?? '',
    status: target?.status || 'active',
    note: target?.note ?? '',
  })
  targetModalOpen.value = true
}

function closeTargetModal(): void {
  if (!targetSaving.value) {
    targetModalOpen.value = false
    pendingDelete.value = false
  }
}

function normalizeRate(value: number): string {
  return String(Math.round(value * 10) / 10)
}

function syncRateFromScore(): void {
  const fullScore = selectedTargetExam.value?.full_score ?? 0
  const raw = String(targetForm.target_score ?? '').trim()
  if (!raw || fullScore <= 0) {
    return
  }
  const score = Number(raw)
  if (Number.isFinite(score)) {
    targetForm.target_score_rate = normalizeRate((score / fullScore) * 100)
  }
}

function syncScoreFromRate(): void {
  const fullScore = selectedTargetExam.value?.full_score ?? 0
  const raw = String(targetForm.target_score_rate ?? '').trim()
  if (!raw || fullScore <= 0) {
    return
  }
  const rate = Number(raw)
  if (Number.isFinite(rate)) {
    targetForm.target_score = normalizeRate((fullScore * rate) / 100)
  }
}

function parseNullableNumber(raw: string | number | null | undefined): number | null {
  const text = String(raw ?? '').trim()
  if (!text) {
    return null
  }
  const value = Number(text)
  return Number.isFinite(value) ? value : null
}

function splitSubjects(raw: string): string[] {
  const result: string[] = []
  const seen = new Set<string>()
  for (const part of raw.split(/[\u3001,，;；\s/]+/)) {
    const text = part.trim()
    const key = text.toLowerCase()
    if (text && !seen.has(key)) {
      seen.add(key)
      result.push(text)
    }
  }
  return result
}

async function saveTarget(): Promise<void> {
  if (targetSaving.value || !targetStudent.value?.student_id || !view.value) {
    return
  }
  const category = targetForm.category.trim()
  if (!category) {
    targetError.value = '请填写目标类别'
    return
  }
  const targetScore = parseNullableNumber(targetForm.target_score)
  const targetRate = parseNullableNumber(targetForm.target_score_rate)
  const fullScore = selectedTargetExam.value?.full_score ?? 0
  if (targetScore !== null && targetScore < 0) {
    targetError.value = '目标分数不能小于 0'
    return
  }
  if (targetScore !== null && fullScore > 0 && targetScore > fullScore) {
    targetError.value = `目标分数不能超过考试满分 ${fullScore}`
    return
  }
  if (targetRate !== null && (targetRate < 0 || targetRate > 100)) {
    targetError.value = '目标得分率需在 0—100 之间'
    return
  }

  const payload: StudentTargetPayload = {
    category,
    target_exam_id: targetForm.target_exam_id || null,
    target_score: targetScore,
    target_score_rate: targetRate,
    focus_subjects: splitSubjects(targetForm.focus_subjects),
    focus_points: targetForm.focus_points.trim(),
    follow_up_cycle: targetForm.follow_up_cycle.trim() || '两周一跟进',
    next_follow_up_on: targetForm.next_follow_up_on || null,
    owner_name: targetForm.owner_name.trim(),
    status: targetForm.status,
    note: targetForm.note.trim(),
  }

  targetSaving.value = true
  targetError.value = ''
  try {
    if (editingTarget.value) {
      await updateStudentTarget(editingTarget.value.id, payload)
    } else {
      const currentExam = view.value.exam
      await createStudentTarget({
        ...payload,
        student_id: targetStudent.value.student_id,
        class_id: currentExam.class_id,
        subject_name: currentExam.subject_name,
      })
    }
    targetModalOpen.value = false
    pendingDelete.value = false
    message.success(editingTarget.value ? '目标生已更新' : '目标生已设置')
    await load(true)
  } catch (caught) {
    targetError.value = errorMessage(caught)
  } finally {
    targetSaving.value = false
  }
}

async function deleteCurrentTarget(): Promise<void> {
  if (!editingTarget.value || targetSaving.value) {
    return
  }
  if (!pendingDelete.value) {
    pendingDelete.value = true
    return
  }
  targetSaving.value = true
  targetError.value = ''
  try {
    await deleteStudentTarget(editingTarget.value.id)
    targetModalOpen.value = false
    pendingDelete.value = false
    message.success('目标生已删除')
    await load(true)
  } catch (caught) {
    targetError.value = errorMessage(caught)
  } finally {
    targetSaving.value = false
  }
}

watch(
  () => [props.examId, props.refreshKey],
  () => {
    view.value = null
    filter.value = 'all'
    search.value = ''
    void load(false)
  },
)

onMounted(() => {
  void load(false)
})
</script>

<template>
  <section class="attention-panel">
    <div class="attention-head">
      <div>
        <h4>关注与目标生</h4>
        <p>自动识别临界、进退步、多次/多科不及格与偏科；目标生只由教师手动设置，不自动贴标签。</p>
      </div>
      <div class="attention-head-actions">
        <button type="button" class="cls-btn ghost small attention-rules-btn" @click="openRulesModal">
          规则设置
        </button>
        <button
          type="button"
          class="cls-btn ghost small"
          :disabled="loading"
          @click="load(true)"
        >
          <AppIcon name="refresh" :size="14" />
          刷新
        </button>
      </div>
    </div>

    <div v-if="loading && !view" class="cls-loading">正在分析关注名单…</div>

    <p v-else-if="error" class="cls-error attention-error" role="alert">
      <span>{{ error }}</span>
      <button type="button" class="cls-btn ghost small" @click="load(true)">重试</button>
    </p>

    <template v-else-if="view && exam && summary">
      <div class="attention-metrics">
        <div class="attention-metric primary">
          <small>需关注 / 学生</small>
          <strong>{{ summary.attention_count }} / {{ summary.student_count }}</strong>
          <span>已录入 {{ exam.recorded_count }} · 未录入 {{ exam.missing_count }}</span>
        </div>
        <div class="attention-metric">
          <small>目标生</small>
          <strong>{{ summary.target_count }}</strong>
          <span>跟进中 {{ summary.active_target_count }} 人</span>
        </div>
        <div class="attention-metric">
          <small>明显进步</small>
          <strong>{{ summary.progress_count }}</strong>
          <span>较上次名次上升</span>
        </div>
        <div class="attention-metric">
          <small>分数线</small>
          <strong>及格 {{ exam.pass_score }}</strong>
          <span>优秀 {{ exam.excellent_line }} · 低分 {{ exam.low_score_line }}</span>
        </div>
      </div>

      <p class="attention-rule-line">
        <strong>当前规则：</strong>{{ rulesSummary }}
      </p>

      <div class="attention-toolbar">
        <div class="cls-segmented" role="tablist" aria-label="关注名单筛选">
          <button
            type="button"
            class="attention-filter-all"
            :class="{ active: filter === 'all' }"
            @click="filter = 'all'"
          >
            全部 {{ summary.student_count }}
          </button>
          <button
            type="button"
            class="attention-filter-attention"
            :class="{ active: filter === 'attention' }"
            @click="filter = 'attention'"
          >
            需关注 {{ summary.attention_count }}
          </button>
          <button
            type="button"
            class="attention-filter-target"
            :class="{ active: filter === 'target' }"
            @click="filter = 'target'"
          >
            目标生 {{ summary.target_count }}
          </button>
          <button
            type="button"
            class="attention-filter-progress"
            :class="{ active: filter === 'progress' }"
            @click="filter = 'progress'"
          >
            进步 {{ summary.progress_count }}
          </button>
        </div>
        <input
          v-model="search"
          class="cls-input small attention-search-input"
          type="search"
          placeholder="搜索姓名或学号"
        />
      </div>

      <div v-if="filteredStudents.length" class="cls-table-wrap attention-table-wrap">
        <table class="cls-table attention-student-table">
          <thead>
            <tr>
              <th>学生</th>
              <th>当前成绩</th>
              <th>名次</th>
              <th>自动标记</th>
              <th>目标生</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="student in filteredStudents"
              :key="student.student_id || `${student.student_no}-${student.student_name}`"
              class="attention-student-row"
            >
              <td class="attention-student-cell">
                <strong>{{ student.student_name }}</strong>
                <small>{{ student.student_no || '无学号' }}</small>
              </td>
              <td class="num attention-score-cell">
                <span v-if="student.score === null" class="cls-tag muted">未录入</span>
                <template v-else>
                  <strong>{{ student.score }}</strong>
                  <small>{{ formatMetric(student.score_rate, '%') }}</small>
                </template>
              </td>
              <td class="num attention-rank-cell">
                <template v-if="student.rank !== null">
                  <strong>{{ student.rank }} / {{ student.class_size }}</strong>
                  <small :class="{ improved: (student.rank_change ?? 0) > 0, worsened: (student.rank_change ?? 0) < 0 }">
                    {{ rankChangeText(student.rank_change) }}
                  </small>
                </template>
                <span v-else class="attention-muted">—</span>
              </td>
              <td class="attention-flag-cell">
                <template v-if="student.flags.length">
                  <div class="attention-flag-tags">
                    <span
                      v-for="flag in student.flags"
                      :key="flag.code"
                      class="cls-tag attention-flag-tag"
                      :class="flagClass(flag)"
                      :title="flag.detail"
                    >
                      {{ flag.label }}
                    </span>
                  </div>
                  <small class="attention-flag-reason" :title="flagDetailText(student)">
                    {{ flagDetailText(student) }}
                  </small>
                </template>
                <span v-else-if="student.status === 'missing'" class="cls-tag muted">未录入</span>
                <span v-else class="attention-muted">无自动标记</span>
              </td>
              <td class="attention-target-cell">
                <template v-if="student.target">
                  <span class="cls-tag accent">{{ student.target.category }}</span>
                  <small>
                    {{ targetStatusLabel(student.target.status) }} · {{ student.target.target_exam_name || '未设目标考试' }}
                  </small>
                </template>
                <span v-else class="attention-muted">未设目标</span>
              </td>
              <td class="attention-action-cell">
                <button
                  type="button"
                  class="cls-action-link attention-target-btn"
                  :disabled="!student.student_id"
                  @click="openTargetModal(student)"
                >
                  {{ student.target ? '编辑目标' : '设置目标' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else class="cls-empty">
        <strong>当前筛选条件下没有学生</strong>
        <p>可切换筛选或清空搜索关键词。</p>
      </div>

      <ul class="attention-notes">
        <li v-for="note in view.notes" :key="note">{{ note }}</li>
      </ul>
    </template>

    <Teleport to="body">
      <div
        v-if="rulesModalOpen"
        class="cls-modal-layer attention-modal-layer"
        role="dialog"
        aria-modal="true"
        aria-label="关注规则设置"
      >
        <div class="cls-modal-backdrop" @click="closeRulesModal"></div>
        <form class="cls-modal attention-rules-modal" @submit.prevent="saveRules">
          <header class="cls-modal-head">
            <div>
              <h2>关注规则设置</h2>
              <p>阈值由教师自主配置；修改后只影响当前教师的关注名单计算。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeRulesModal">
              <AppIcon name="close" :size="17" />
            </button>
          </header>
          <div class="cls-modal-body">
            <div class="attention-form-grid">
              <label class="cls-field">
                <span>及格临界带宽（满分 %）</span>
                <input
                  v-model.number="rulesForm.pass_band_percent"
                  class="cls-input attention-rules-pass-band-input"
                  type="number"
                  min="0"
                  max="50"
                  step="0.5"
                />
                <small>低于及格线且距离不超过该带宽时标记。</small>
              </label>
              <label class="cls-field">
                <span>优秀临界带宽（满分 %）</span>
                <input
                  v-model.number="rulesForm.excellent_band_percent"
                  class="cls-input attention-rules-excellent-band-input"
                  type="number"
                  min="0"
                  max="50"
                  step="0.5"
                />
                <small>优秀线按满分 85% 计算。</small>
              </label>
              <label class="cls-field">
                <span>进步明显（名次上升 ≥）</span>
                <input v-model.number="rulesForm.progress_rank_delta" class="cls-input" type="number" min="1" max="100" />
              </label>
              <label class="cls-field">
                <span>退步明显（名次下降 ≥）</span>
                <input v-model.number="rulesForm.regress_rank_delta" class="cls-input" type="number" min="1" max="100" />
              </label>
              <label class="cls-field">
                <span>连续退步观察次数</span>
                <input v-model.number="rulesForm.consecutive_regress_exams" class="cls-input" type="number" min="2" max="10" />
              </label>
              <label class="cls-field">
                <span>连续退步累计名次 ≥</span>
                <input v-model.number="rulesForm.consecutive_regress_total" class="cls-input" type="number" min="1" max="100" />
              </label>
              <label class="cls-field">
                <span>多次不及格观察次数</span>
                <input v-model.number="rulesForm.multi_fail_window" class="cls-input attention-rules-window-input" type="number" min="2" max="10" />
              </label>
              <label class="cls-field">
                <span>多次不及格次数 ≥</span>
                <input v-model.number="rulesForm.multi_fail_count" class="cls-input attention-rules-count-input" type="number" min="1" max="10" />
              </label>
              <label class="cls-field">
                <span>多科不及格（科目数 ≥）</span>
                <input v-model.number="rulesForm.multi_subject_fail_count" class="cls-input" type="number" min="1" max="10" />
              </label>
              <label class="cls-field">
                <span>偏科低差（百分点 ≥）</span>
                <input v-model.number="rulesForm.subject_bias_percent" class="cls-input" type="number" min="5" max="60" step="1" />
                <small>至少 3 科成绩时，当前学科低于个人各科平均。</small>
              </label>
            </div>
            <p v-if="rulesError" class="cls-error attention-modal-error" role="alert">{{ rulesError }}</p>
          </div>
          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost small attention-reset-btn" :disabled="rulesSaving" @click="resetRules">
              恢复默认值
            </button>
            <button type="button" class="cls-btn ghost" :disabled="rulesSaving" @click="closeRulesModal">取消</button>
            <button type="submit" class="cls-btn primary attention-rules-save-btn" :disabled="rulesSaving">
              {{ rulesSaving ? '保存中…' : '保存规则' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>

    <Teleport to="body">
      <div
        v-if="targetModalOpen && targetStudent"
        class="cls-modal-layer attention-modal-layer"
        role="dialog"
        aria-modal="true"
        aria-label="目标生设置"
      >
        <div class="cls-modal-backdrop" @click="closeTargetModal"></div>
        <form class="cls-modal wide attention-target-modal" @submit.prevent="saveTarget">
          <header class="cls-modal-head">
            <div>
              <h2>{{ editingTarget ? '编辑目标生' : '设置目标生' }} · {{ targetStudent.student_name }}</h2>
              <p>
                {{ view?.exam.class_name || '未关联班级' }} · {{ targetStudent.student_no || '无学号' }} · {{ view?.exam.subject_name }}
              </p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeTargetModal">
              <AppIcon name="close" :size="17" />
            </button>
          </header>
          <div class="cls-modal-body">
            <div class="attention-form-grid">
              <label class="cls-field">
                <span>目标类别</span>
                <input
                  v-model="targetForm.category"
                  class="cls-input attention-target-category-input"
                  type="text"
                  list="attention-category-options"
                  maxlength="40"
                  placeholder="如：冲刺优秀、稳定及格"
                />
              </label>
              <label class="cls-field">
                <span>跟进状态</span>
                <select v-model="targetForm.status" class="cls-select attention-target-status-select">
                  <option value="active">跟进中</option>
                  <option value="paused">已暂停</option>
                  <option value="achieved">已达成</option>
                  <option value="archived">已归档</option>
                </select>
              </label>
              <label class="cls-field">
                <span>目标考试</span>
                <select v-model="targetForm.target_exam_id" class="cls-select attention-target-exam-select">
                  <option value="">暂不指定考试</option>
                  <option v-for="item in view?.class_exams ?? []" :key="item.id" :value="item.id">
                    {{ item.name }} · {{ item.subject_name }} · {{ formatDate(item.exam_date) }}
                  </option>
                </select>
                <small v-if="selectedTargetExam">
                  满分 {{ selectedTargetExam.full_score }} · 及格 {{ selectedTargetExam.pass_score }}
                </small>
              </label>
              <label class="cls-field">
                <span>关注学科</span>
                <input
                  v-model="targetForm.focus_subjects"
                  class="cls-input attention-target-subjects-input"
                  type="text"
                  placeholder="如：数学、物理（用顿号或逗号分隔）"
                />
              </label>
              <label class="cls-field">
                <span>目标分数</span>
                <input
                  v-model="targetForm.target_score"
                  class="cls-input attention-target-score-input"
                  type="number"
                  min="0"
                  :max="selectedTargetExam?.full_score"
                  step="0.5"
                  @input="syncRateFromScore"
                />
              </label>
              <label class="cls-field">
                <span>目标得分率（%）</span>
                <input
                  v-model="targetForm.target_score_rate"
                  class="cls-input attention-target-rate-input"
                  type="number"
                  min="0"
                  max="100"
                  step="0.1"
                  @input="syncScoreFromRate"
                />
              </label>
              <label class="cls-field">
                <span>跟进周期</span>
                <input
                  v-model="targetForm.follow_up_cycle"
                  class="cls-input"
                  type="text"
                  list="attention-followup-options"
                  maxlength="40"
                />
              </label>
              <label class="cls-field">
                <span>下次跟进日期</span>
                <input v-model="targetForm.next_follow_up_on" class="cls-input" type="date" />
              </label>
              <label class="cls-field">
                <span>负责人</span>
                <input v-model="targetForm.owner_name" class="cls-input" type="text" maxlength="80" placeholder="如：班主任、数学老师" />
              </label>
              <label class="cls-field attention-field-span-2">
                <span>关注知识点 / 能力项</span>
                <textarea
                  v-model="targetForm.focus_points"
                  class="cls-textarea attention-target-points-input"
                  rows="2"
                  placeholder="如：函数单调性证明、审题与步骤书写"
                ></textarea>
              </label>
              <label class="cls-field attention-field-span-2">
                <span>备注与跟进记录</span>
                <textarea
                  v-model="targetForm.note"
                  class="cls-textarea attention-target-note-input"
                  rows="2"
                  placeholder="记录教师观察、谈话要点和下一步安排"
                ></textarea>
              </label>
            </div>
            <p v-if="targetError" class="cls-error attention-modal-error" role="alert">{{ targetError }}</p>
          </div>
          <footer class="cls-modal-foot">
            <button
              v-if="editingTarget"
              type="button"
              class="cls-btn danger small attention-target-delete-btn"
              :disabled="targetSaving"
              @click="deleteCurrentTarget"
            >
              {{ pendingDelete ? '再次点击确认删除' : '删除目标' }}
            </button>
            <button type="button" class="cls-btn ghost" :disabled="targetSaving" @click="closeTargetModal">取消</button>
            <button type="submit" class="cls-btn primary attention-target-save-btn" :disabled="targetSaving">
              {{ targetSaving ? '保存中…' : '保存目标' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>

    <datalist id="attention-category-options">
      <option v-for="item in TARGET_CATEGORIES" :key="item" :value="item"></option>
    </datalist>
    <datalist id="attention-followup-options">
      <option v-for="item in FOLLOW_UP_CYCLES" :key="item" :value="item"></option>
    </datalist>
  </section>
</template>

<style scoped>
.attention-panel {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 12px;
}

.attention-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.attention-head h4 {
  margin: 0;
  font-size: 18px;
  line-height: 1.4;
}

.attention-head p {
  margin: 2px 0 0;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.attention-head-actions {
  display: flex;
  align-items: center;
  flex: none;
  gap: 6px;
}

.attention-error {
  margin: 0;
}

.attention-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.attention-metric {
  min-width: 0;
  padding: 9px 11px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(246, 242, 233, 0.7);
}

.attention-metric.primary {
  border-color: rgba(31, 91, 82, 0.28);
  background: linear-gradient(145deg, rgba(220, 235, 229, 0.78), rgba(255, 253, 248, 0.92));
}

.attention-metric small,
.attention-metric strong,
.attention-metric span {
  display: block;
}

.attention-metric > small {
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.4;
}

.attention-metric strong {
  margin-top: 2px;
  color: var(--color-ink);
  font-size: 19px;
  line-height: 1.25;
  font-variant-numeric: tabular-nums;
}

.attention-metric > span {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.4;
}

.attention-rule-line {
  margin: 0;
  padding: 7px 10px;
  border: 1px solid var(--color-line-soft);
  border-radius: 10px;
  background: rgba(247, 243, 234, 0.7);
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.5;
}

.attention-rule-line strong {
  color: var(--color-ink-2);
}

.attention-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.attention-search-input {
  width: min(220px, 100%);
}

.attention-table-wrap {
  overflow-x: auto;
}

.attention-student-table {
  min-width: 0;
  font-size: 14px;
}

.attention-student-table th,
.attention-student-table td {
  padding: 8px 8px;
  vertical-align: middle;
}

.attention-student-table th {
  white-space: nowrap;
}

.attention-student-cell strong,
.attention-student-cell small,
.attention-score-cell strong,
.attention-score-cell small,
.attention-rank-cell strong,
.attention-rank-cell small,
.attention-target-cell small {
  display: block;
}

.attention-student-cell small,
.attention-score-cell small,
.attention-rank-cell small,
.attention-target-cell small {
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.35;
}

.attention-rank-cell small.improved {
  color: var(--color-success);
  font-weight: 700;
}

.attention-rank-cell small.worsened {
  color: var(--color-danger);
  font-weight: 700;
}

.attention-flag-cell {
  min-width: 0;
  max-width: 300px;
}

.attention-flag-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.attention-flag-tag.positive {
  background: var(--color-primary-soft);
  color: var(--color-primary);
}

.attention-flag-reason {
  display: block;
  max-width: 100%;
  margin-top: 3px;
  overflow: hidden;
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.35;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attention-target-cell {
  min-width: 126px;
}

.attention-target-cell .cls-tag {
  margin-bottom: 3px;
}

.attention-action-cell {
  white-space: nowrap;
}

.attention-action-cell button:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.attention-muted {
  color: var(--color-muted);
  font-size: 13.5px;
}

.attention-notes {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin: 0;
  padding-left: 18px;
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.45;
}

.attention-modal-layer {
  z-index: 165;
}

.attention-rules-modal {
  width: min(820px, 100%);
}

.attention-form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 12px;
}

.attention-field-span-2 {
  grid-column: 1 / -1;
}

.attention-modal-error {
  margin: 10px 0 0;
}

.attention-reset-btn,
.attention-target-delete-btn {
  margin-right: auto;
}

@media (max-width: 900px) {
  .attention-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .attention-toolbar {
    align-items: stretch;
    flex-direction: column;
  }

  .attention-search-input {
    width: 100%;
  }

  .attention-form-grid {
    grid-template-columns: 1fr;
  }
}
</style>
