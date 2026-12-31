<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import AiDraftModal from '../../components/AiDraftModal.vue'
import {
  fetchExamEvaluationOverview,
  createAiStudentComment,
  createAiTutoringPlan,
  fetchStudentEvaluationProfile,
  type AiStudentCommentDraft,
  type AiTutoringPlanDraft,
  type ExamEvaluationOverview,
  type ExamOverviewStudent,
  type StudentProfile,
} from '../../api/teaching'
import { errorMessage, formatDate } from './teaching-utils'
import { copyText, useAiDraft } from './ai-draft'

const QUESTION_TYPE_LABELS: Record<string, string> = {
  choice: '单选',
  multi: '多选',
  judge: '判断',
  blank: '填空',
  solution: '解答',
}

const HOMEWORK_STATUS_LABELS: Record<string, string> = {
  unsubmitted: '未交',
  submitted: '已交',
  graded: '已批改',
  excellent: '优秀',
  needs_correction: '需订正',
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
const overview = ref<ExamEvaluationOverview | null>(null)

const profileOpen = ref(false)
const profileLoading = ref(false)
const profileError = ref('')
const profile = ref<StudentProfile | null>(null)
const profileStudentName = ref('')

const aiCommentModalOpen = ref(false)
const aiCommentTone = ref<'warm' | 'objective' | 'concise'>('warm')
const aiCommentNotes = ref('')
const {
  loading: aiCommentLoading,
  error: aiCommentError,
  response: aiCommentResponse,
  generate: generateAiComment,
  parsePaste: parseAiCommentPaste,
  reset: resetAiComment,
} = useAiDraft<AiStudentCommentDraft>()
const aiCommentDraft = computed(() => aiCommentResponse.value?.draft ?? null)

const aiTutoringModalOpen = ref(false)
const aiTutoringFocus = ref('')
const {
  loading: aiTutoringLoading,
  error: aiTutoringError,
  response: aiTutoringResponse,
  generate: generateAiTutoring,
  parsePaste: parseAiTutoringPaste,
  reset: resetAiTutoring,
} = useAiDraft<AiTutoringPlanDraft>()
const aiTutoringDraft = computed(() => aiTutoringResponse.value?.draft ?? null)

let overviewRequestId = 0
let profileRequestId = 0

const summary = computed(() => overview.value?.summary ?? null)
const classes = computed(() => overview.value?.classes ?? null)
const trends = computed(() => overview.value?.trends ?? null)
const students = computed(() => overview.value?.students ?? [])

const maxBandCount = computed(() => {
  const counts = summary.value?.distribution.map((item) => item.count) ?? []
  return Math.max(1, ...counts)
})

async function loadOverview(): Promise<void> {
  if (!props.examId) {
    return
  }
  const requestId = ++overviewRequestId
  loading.value = !overview.value || overview.value.summary.exam_id !== props.examId
  error.value = ''
  try {
    const data = await fetchExamEvaluationOverview(props.examId)
    if (requestId !== overviewRequestId) {
      return
    }
    overview.value = data
  } catch (caught) {
    if (requestId === overviewRequestId) {
      error.value = errorMessage(caught)
    }
  } finally {
    if (requestId === overviewRequestId) {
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

function bandHeight(count: number): string {
  if (count <= 0) {
    return '3px'
  }
  const ratio = count / maxBandCount.value
  return `${Math.max(8, Math.round(ratio * 100))}%`
}

function bandLabel(label: string): string {
  return label.replace(/^.*[–-]/, '').replace('%', '')
}

function questionTypeLabel(value: string): string {
  return QUESTION_TYPE_LABELS[value] ?? value
}

function homeworkStatusLabel(value: string): string {
  return HOMEWORK_STATUS_LABELS[value] ?? value
}

function changeClass(value: number | null | undefined): string {
  if (value === null || value === undefined || Math.abs(value) < 0.05) {
    return 'overview-change flat'
  }
  return value > 0 ? 'overview-change up' : 'overview-change down'
}

function changeText(value: number | null | undefined, suffix = ''): string {
  if (value === null || value === undefined) {
    return '—'
  }
  if (Math.abs(value) < 0.05) {
    return `持平${suffix}`
  }
  return `${value > 0 ? '+' : ''}${value}${suffix}`
}

function rankChangeText(value: number | null | undefined): string {
  if (value === null || value === undefined || value === 0) {
    return '—'
  }
  return value > 0 ? `↑${value}` : `↓${Math.abs(value)}`
}

async function openProfile(student: ExamOverviewStudent): Promise<void> {
  if (!student.student_id) {
    message.info('该学生尚未关联名册，无法查看画像')
    return
  }
  profileStudentName.value = student.student_name
  profileOpen.value = true
  profile.value = null
  profileError.value = ''
  profileLoading.value = true
  const requestId = ++profileRequestId
  try {
    const data = await fetchStudentEvaluationProfile(
      student.student_id,
      summary.value?.subject_name || undefined,
    )
    if (requestId !== profileRequestId) {
      return
    }
    profile.value = data
  } catch (caught) {
    if (requestId === profileRequestId) {
      profileError.value = errorMessage(caught)
    }
  } finally {
    if (requestId === profileRequestId) {
      profileLoading.value = false
    }
  }
}

function closeProfile(): void {
  profileOpen.value = false
  profileRequestId += 1
  aiCommentModalOpen.value = false
  aiTutoringModalOpen.value = false
  resetAiComment()
  resetAiTutoring()
}

function openAiCommentModal(): void {
  if (!profile.value) {
    return
  }
  resetAiComment()
  aiCommentTone.value = 'warm'
  aiCommentNotes.value = ''
  aiCommentModalOpen.value = true
}

function closeAiCommentModal(): void {
  if (!aiCommentLoading.value) {
    aiCommentModalOpen.value = false
  }
}

async function handleAiCommentGenerate(): Promise<void> {
  if (!profile.value || aiCommentLoading.value) {
    return
  }
  const result = await generateAiComment(createAiStudentComment, {
    student_id: profile.value.student_id,
    subject_name: profile.value.summary.subject_name || summary.value?.subject_name || null,
    tone: aiCommentTone.value,
    extra_notes: aiCommentNotes.value.trim(),
  })
  if (result?.mode === 'prompt') {
    message.info('未配置 DeepSeek API，已切换为提示词复制模式')
  }
}

async function handleAiCommentParsePaste(pasted: string): Promise<void> {
  const result = await parseAiCommentPaste(pasted)
  if (result?.draft) {
    message.success('已解析评语草稿，请核对后复制使用')
  }
}

function aiCommentText(draft: AiStudentCommentDraft): string {
  const lines: string[] = []
  if (draft.comment.trim()) {
    lines.push(draft.comment.trim())
  }
  if (draft.strengths.length) {
    lines.push(`优势：${draft.strengths.join('；')}`)
  }
  if (draft.growth_areas.length) {
    lines.push(`待提升：${draft.growth_areas.join('；')}`)
  }
  if (draft.suggestions.length) {
    lines.push(`建议：${draft.suggestions.join('；')}`)
  }
  if (draft.homework_focus.trim()) {
    lines.push(`作业巩固重点：${draft.homework_focus.trim()}`)
  }
  if (draft.cautions.length) {
    lines.push(`注意事项：${draft.cautions.join('；')}`)
  }
  return lines.join('\n')
}

async function applyAiCommentDraft(): Promise<void> {
  const draft = aiCommentDraft.value
  if (!draft) {
    return
  }
  const copied = await copyText(aiCommentText(draft))
  if (copied) {
    aiCommentModalOpen.value = false
    message.success('评语草稿已复制，可粘贴到成长档案或学情报告中')
  } else {
    message.warning('复制失败，请在草稿中手动选择文本复制')
  }
}

function openAiTutoringModal(): void {
  if (!profile.value) {
    return
  }
  resetAiTutoring()
  aiTutoringFocus.value = ''
  aiTutoringModalOpen.value = true
}

function closeAiTutoringModal(): void {
  if (!aiTutoringLoading.value) {
    aiTutoringModalOpen.value = false
  }
}

async function handleAiTutoringGenerate(): Promise<void> {
  if (!profile.value || aiTutoringLoading.value) {
    return
  }
  const result = await generateAiTutoring(createAiTutoringPlan, {
    student_id: profile.value.student_id,
    exam_id: props.examId,
    subject_name: profile.value.summary.subject_name || summary.value?.subject_name || null,
    focus: aiTutoringFocus.value.trim(),
  })
  if (result?.mode === 'prompt') {
    message.info('未配置 DeepSeek API，已切换为提示词复制模式')
  }
}

async function handleAiTutoringParsePaste(pasted: string): Promise<void> {
  const result = await parseAiTutoringPaste(pasted)
  if (result?.draft) {
    message.success('已解析辅导计划，请核对后复制使用')
  }
}

function aiTutoringText(draft: AiTutoringPlanDraft): string {
  const lines: string[] = []
  if (draft.goal.trim()) {
    lines.push(`阶段目标：${draft.goal.trim()}`)
  }
  if (draft.current_status.trim()) {
    lines.push(`现状判断：${draft.current_status.trim()}`)
  }
  if (draft.strengths.length) {
    lines.push(`优势：${draft.strengths.join('；')}`)
  }
  if (draft.weaknesses.length) {
    lines.push(`薄弱点：${draft.weaknesses.join('；')}`)
  }
  if (draft.weekly_plan.length) {
    lines.push('周计划：')
    draft.weekly_plan.forEach((week, index) => {
      const title = `${index + 1}. ${week.week || `第${index + 1}周`}${week.focus ? ` · ${week.focus}` : ''}`
      lines.push(title)
      if (week.tasks.length) {
        lines.push(`   任务：${week.tasks.join('；')}`)
      }
      if (week.check.trim()) {
        lines.push(`   检查：${week.check.trim()}`)
      }
    })
  }
  if (draft.practice_strategy.length) {
    lines.push(`练习策略：${draft.practice_strategy.join('；')}`)
  }
  if (draft.follow_up.length) {
    lines.push(`跟进与复测：${draft.follow_up.join('；')}`)
  }
  if (draft.cautions.length) {
    lines.push(`注意事项：${draft.cautions.join('；')}`)
  }
  return lines.join('\n')
}

async function applyAiTutoringDraft(): Promise<void> {
  const draft = aiTutoringDraft.value
  if (!draft) {
    return
  }
  const copied = await copyText(aiTutoringText(draft))
  if (copied) {
    aiTutoringModalOpen.value = false
    message.success('辅导计划已复制，可粘贴到目标生记录或成长档案')
  } else {
    message.warning('复制失败，请在草稿中手动选择文本复制')
  }
}

watch(
  () => [props.examId, props.refreshKey],
  () => {
    overview.value = null
    void loadOverview()
  },
)

onMounted(() => {
  void loadOverview()
})
</script>

<template>
  <section class="overview-panel">
    <div class="overview-head">
      <div>
        <h4>成绩汇总与平行班对比</h4>
        <p>统一按得分率比较；未录入与 0 分严格区分，样本较少时只作参考。</p>
      </div>
      <button
        type="button"
        class="cls-btn ghost small overview-refresh-btn"
        :disabled="loading"
        @click="loadOverview"
      >
        <AppIcon name="refresh" :size="14" />
        刷新
      </button>
    </div>

    <div v-if="loading && !overview" class="cls-loading">正在汇总成绩与对比数据…</div>

    <p v-else-if="error" class="cls-error overview-error" role="alert">
      <span>{{ error }}</span>
      <button type="button" class="cls-btn ghost small" @click="loadOverview">重试</button>
    </p>

    <template v-else-if="overview && summary && classes && trends">
      <p v-if="summary.sample_warning" class="overview-warning">
        {{ summary.sample_warning }}
      </p>

      <div class="overview-metrics">
        <div class="overview-metric primary">
          <small>平均分 / 得分率</small>
          <strong>{{ formatMetric(summary.average) }}</strong>
          <span>{{ formatMetric(summary.average_score_rate, '%') }}</span>
        </div>
        <div class="overview-metric">
          <small>最高 / 最低</small>
          <strong>{{ formatMetric(summary.highest) }} / {{ formatMetric(summary.lowest) }}</strong>
          <span>满分 {{ summary.full_score }}</span>
        </div>
        <div class="overview-metric">
          <small>及格率</small>
          <strong>{{ formatMetric(summary.pass_rate, '%') }}</strong>
          <span>及格线 {{ summary.pass_score }}</span>
        </div>
        <div class="overview-metric">
          <small>优秀率</small>
          <strong>{{ formatMetric(summary.excellent_rate, '%') }}</strong>
          <span>≥ {{ summary.excellent_line }}</span>
        </div>
        <div class="overview-metric">
          <small>低分率</small>
          <strong>{{ formatMetric(summary.low_rate, '%') }}</strong>
          <span>&lt; {{ summary.low_score_line }}</span>
        </div>
        <div class="overview-metric">
          <small>标准差</small>
          <strong>{{ formatMetric(summary.std_dev) }}</strong>
          <span>离散程度</span>
        </div>
        <div class="overview-metric">
          <small>已录入 / 未录入</small>
          <strong>{{ summary.recorded_count }} / {{ summary.missing_count }}</strong>
          <span>应考 {{ summary.score_total }} 人</span>
        </div>
      </div>

      <div class="overview-two-col">
        <article class="overview-card">
          <header class="overview-card-head">
            <div>
              <h5>10 段分数分布</h5>
              <p>每段为满分的 10%，横轴为上界（%），最右段包含满分。</p>
            </div>
          </header>
          <div class="overview-distribution">
            <div
              v-for="band in summary.distribution"
              :key="band.label"
              class="overview-band"
              :title="`${band.label}：${band.count} 人（${band.rate}%）`"
            >
              <span class="overview-band-count">{{ band.count }}</span>
              <div class="overview-band-track">
                <div class="overview-band-bar" :style="{ height: bandHeight(band.count) }"></div>
              </div>
              <span class="overview-band-label">{{ bandLabel(band.label) }}</span>
            </div>
          </div>
        </article>

        <article class="overview-card">
          <header class="overview-card-head">
            <div>
              <h5>分项得分率</h5>
              <p v-if="summary.paper_title">{{ summary.paper_title }}</p>
              <p v-else>当前考试尚未关联试卷。</p>
            </div>
          </header>
          <div v-if="summary.item_scores.length" class="overview-item-list">
            <div
              v-for="item in summary.item_scores"
              :key="item.question_id"
              class="overview-item-row"
            >
              <div class="overview-item-head">
                <strong>第 {{ item.question_no }} 题</strong>
                <span class="cls-tag muted">{{ questionTypeLabel(item.question_type) }}</span>
                <span class="overview-item-rate">{{ item.score_rate }}%</span>
              </div>
              <div class="overview-progress">
                <div
                  class="overview-progress-fill"
                  :style="{ width: `${Math.min(100, item.score_rate)}%` }"
                ></div>
              </div>
              <small>
                {{ item.prompt || '未填写题干' }} · 均分 {{ item.average_score }} / {{ item.full_score }} · 错误率 {{ item.wrong_rate }}%
              </small>
            </div>
          </div>
          <div v-else class="cls-empty overview-inline-empty">
            <strong>暂无分项得分数据</strong>
            <p>在“批改台”完成试卷配置和批改后，这里会显示各题得分率。</p>
          </div>
        </article>
      </div>

      <article class="overview-card">
        <header class="overview-card-head">
          <div>
            <h5>平行班对比</h5>
            <p>同次考试按名称、学科和日期归组；先看得分率，班内名次按平均分排序。</p>
          </div>
          <span class="cls-chip">共 {{ classes.class_count }} 个班级</span>
        </header>
        <p v-if="classes.sample_warning" class="overview-inline-warning">
          {{ classes.sample_warning }}
        </p>
        <div class="cls-table-wrap">
          <table class="cls-table overview-class-table">
            <thead>
              <tr>
                <th>名次</th>
                <th>班级</th>
                <th>参考 / 未录入</th>
                <th>得分率</th>
                <th>平均分</th>
                <th>及格率</th>
                <th>优秀率</th>
                <th>低分率</th>
                <th>标准差</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in classes.rows"
                :key="row.exam_id"
                :class="{ 'overview-current-row': row.is_current }"
              >
                <td class="num">
                  <strong>{{ row.rank ?? '—' }}</strong>
                </td>
                <td>
                  <strong>{{ row.class_name }}</strong>
                  <span v-if="row.is_current" class="cls-tag primary overview-current-tag">当前</span>
                </td>
                <td class="num">{{ row.recorded_count }} / {{ row.missing_count }}</td>
                <td class="num">
                  <strong>{{ formatMetric(row.average_score_rate, '%') }}</strong>
                </td>
                <td class="num">{{ formatMetric(row.average) }}</td>
                <td class="num">{{ formatMetric(row.pass_rate, '%') }}</td>
                <td class="num">{{ formatMetric(row.excellent_rate, '%') }}</td>
                <td class="num">{{ formatMetric(row.low_rate, '%') }}</td>
                <td class="num">{{ formatMetric(row.std_dev) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </article>

      <div class="overview-two-col overview-stack">
        <article class="overview-card">
          <header class="overview-card-head">
            <div>
              <h5>历次趋势</h5>
              <p>{{ trends.class_name || '当前班级' }} · {{ trends.subject_name }}，统一按得分率展示。</p>
            </div>
          </header>
          <div v-if="trends.points.length" class="overview-trend-list">
            <div
              v-for="point in trends.points"
              :key="point.exam_id"
              class="overview-trend-row"
              :class="{ current: point.exam_id === props.examId }"
            >
              <div class="overview-trend-info">
                <strong>{{ point.exam_name }}</strong>
                <small>{{ formatDate(point.exam_date) }} · 参考 {{ point.recorded_count }} 人</small>
              </div>
              <div class="overview-trend-bar">
                <div class="overview-progress">
                  <div
                    class="overview-progress-fill"
                    :style="{ width: `${Math.min(100, point.average_score_rate ?? 0)}%` }"
                  ></div>
                </div>
              </div>
              <div class="overview-trend-meta">
                <strong>{{ formatMetric(point.average_score_rate, '%') }}</strong>
                <small v-if="point.class_rank">{{ point.class_rank }} / {{ point.class_count }} 名</small>
              </div>
            </div>
          </div>
          <div v-else class="cls-empty overview-inline-empty">
            <strong>暂无历次考试</strong>
            <p>同一班级、同一学科录入多次考试后，可在这里查看得分率趋势。</p>
          </div>
        </article>

        <article class="overview-card">
          <header class="overview-card-head">
            <div>
              <h5>学生名册与画像</h5>
              <p>点击“查看画像”可查看历次成绩、分项、作业与错题。</p>
            </div>
            <span class="cls-chip">{{ students.length }} 人</span>
          </header>
          <div v-if="students.length" class="cls-table-wrap overview-student-wrap">
            <table class="cls-table overview-student-table">
              <thead>
                <tr>
                  <th>名次</th>
                  <th>学生</th>
                  <th>成绩 / 得分率</th>
                  <th>较上次</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="student in students" :key="`${student.student_no}-${student.student_name}`">
                  <td class="num">{{ student.rank ?? '—' }}</td>
                  <td class="overview-student-cell">
                    <strong>{{ student.student_name }}</strong>
                    <small>{{ student.student_no || '无学号' }}</small>
                  </td>
                  <td class="num overview-score-cell">
                    <span v-if="student.score === null" class="cls-tag muted">未录入</span>
                    <template v-else>
                      <strong>{{ student.score }}</strong>
                      <small>{{ formatMetric(student.score_rate, '%') }}</small>
                    </template>
                  </td>
                  <td class="num">
                    <span :class="changeClass(student.score_rate_change)">
                      {{ changeText(student.score_rate_change) }}
                    </span>
                  </td>
                  <td>
                    <button
                      v-if="student.student_id"
                      type="button"
                      class="cls-action-link overview-profile-btn"
                      @click="openProfile(student)"
                    >
                      查看画像
                    </button>
                    <span v-else class="overview-muted">未关联名册</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="cls-empty overview-inline-empty">
            <strong>暂无学生成绩</strong>
            <p>先导入成绩或从批改台导入，再查看学生名次与画像。</p>
          </div>
        </article>
      </div>
    </template>
  </section>

  <Teleport to="body">
    <div
      v-if="profileOpen"
      class="cls-modal-layer overview-profile-layer"
      role="dialog"
      aria-modal="true"
      aria-label="学生画像"
    >
      <div class="cls-modal-backdrop" @click="closeProfile"></div>
      <div class="cls-modal wide overview-profile-modal">
        <header class="cls-modal-head">
          <div>
            <h2>{{ profile?.student_name || profileStudentName }} · 学生画像</h2>
            <p v-if="profile">
              {{ profile.class_name || '未关联班级' }} · {{ profile.student_no || '无学号' }} · {{ summary?.subject_name || '未填学科' }}
            </p>
            <p v-else>正在读取学生画像…</p>
          </div>
          <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeProfile">
            <AppIcon name="close" :size="17" />
          </button>
        </header>

        <div class="cls-modal-body overview-profile-body">
          <div v-if="profileLoading" class="cls-loading">正在读取学生画像…</div>
          <p v-else-if="profileError" class="cls-error overview-error" role="alert">
            <span>{{ profileError }}</span>
            <button type="button" class="cls-btn ghost small" @click="closeProfile">关闭</button>
          </p>

          <template v-else-if="profile">
            <div class="overview-ai-bar">
              <div>
                <strong>AI 学生分析</strong>
                <span>基于当前画像生成评语草稿或 4 周辅导计划；结果需教师核对后复制使用。</span>
              </div>
              <div class="overview-ai-actions">
                <button
                  type="button"
                  class="cls-btn secondary small ai-student-comment-btn"
                  @click="openAiCommentModal"
                >
                  <AppIcon name="knowledge" :size="14" />
                  AI 评语
                </button>
                <button
                  type="button"
                  class="cls-btn secondary small ai-student-tutoring-btn"
                  @click="openAiTutoringModal"
                >
                  <AppIcon name="knowledge" :size="14" />
                  AI 辅导计划
                </button>
              </div>
            </div>

            <div class="overview-profile-summary">
              <div class="overview-metric primary">
                <small>最新得分率</small>
                <strong>{{ formatMetric(profile.summary.latest_score_rate, '%') }}</strong>
                <span>共 {{ profile.summary.exam_count }} 次考试</span>
              </div>
              <div class="overview-metric">
                <small>最新班内名次</small>
                <strong>
                  {{ profile.summary.latest_class_rank ?? '—' }}
                  <small v-if="profile.summary.latest_class_size"> / {{ profile.summary.latest_class_size }}</small>
                </strong>
                <span>按本次已录入成绩排序</span>
              </div>
              <div class="overview-metric">
                <small>平均得分率</small>
                <strong>{{ formatMetric(profile.summary.average_score_rate, '%') }}</strong>
                <span>历次考试均值</span>
              </div>
              <div class="overview-metric">
                <small>最近趋势</small>
                <strong>{{ profile.summary.trend_label }}</strong>
                <span>{{ changeText(profile.summary.trend_delta, ' 个百分点') }}</span>
              </div>
              <div class="overview-metric">
                <small>作业 / 未交</small>
                <strong>{{ profile.summary.homework_count }} / {{ profile.summary.unsubmitted_count }}</strong>
                <span>已登记提交记录</span>
              </div>
              <div class="overview-metric">
                <small>错题</small>
                <strong>{{ profile.summary.wrong_count }}</strong>
                <span>来自已确认批改</span>
              </div>
            </div>

            <div class="overview-profile-grid">
              <section class="overview-profile-section">
                <h3>历次考试</h3>
                <div v-if="profile.exam_history.length" class="cls-table-wrap">
                  <table class="cls-table overview-history-table">
                    <thead>
                      <tr>
                        <th>日期</th>
                        <th>考试</th>
                        <th>成绩</th>
                        <th>得分率</th>
                        <th>班级均分</th>
                        <th>名次</th>
                        <th>变化</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr v-for="point in profile.exam_history" :key="point.exam_id">
                        <td>{{ formatDate(point.exam_date) }}</td>
                        <td>{{ point.exam_name }}</td>
                        <td class="num">
                          <span v-if="point.score === null" class="cls-tag muted">未录入</span>
                          <strong v-else>{{ point.score }}</strong>
                        </td>
                        <td class="num">{{ formatMetric(point.score_rate, '%') }}</td>
                        <td class="num">{{ formatMetric(point.class_average) }}</td>
                        <td class="num">
                          {{ point.class_rank ?? '—' }}
                          <span v-if="point.class_size" class="overview-muted"> / {{ point.class_size }}</span>
                        </td>
                        <td class="num">
                          <span :class="changeClass(point.score_rate_change)">
                            {{ changeText(point.score_rate_change) }}
                          </span>
                          <small v-if="point.rank_change" class="overview-rank-change">
                            {{ rankChangeText(point.rank_change) }}
                          </small>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <p v-else class="overview-muted">暂无考试记录。</p>
              </section>

              <section class="overview-profile-section">
                <h3>最近作业</h3>
                <div v-if="profile.homework.length" class="overview-homework-list">
                  <div
                    v-for="item in profile.homework"
                    :key="item.assignment_id"
                    class="overview-homework-row"
                  >
                    <div>
                      <strong>{{ item.assignment_title }}</strong>
                      <small>{{ formatDate(item.assigned_on) }} · {{ item.subject_name }}</small>
                    </div>
                    <div class="overview-homework-meta">
                      <span class="cls-tag" :class="item.status === 'excellent' ? 'accent' : item.status === 'unsubmitted' ? 'danger' : 'primary'">
                        {{ homeworkStatusLabel(item.status) }}
                      </span>
                      <strong v-if="item.score !== null">{{ item.score }} 分</strong>
                    </div>
                    <p v-if="item.note" class="overview-homework-note">{{ item.note }}</p>
                  </div>
                </div>
                <p v-else class="overview-muted">暂无作业提交记录。</p>

                <h3 class="overview-section-gap">教师学情报告</h3>
                <div v-if="profile.learning_report" class="overview-report-box">
                  <strong>{{ profile.learning_report.title }}</strong>
                  <p>{{ profile.learning_report.content }}</p>
                </div>
                <p v-else class="overview-muted">暂无已保存的个人学情报告。</p>
              </section>
            </div>

            <section class="overview-profile-section">
              <h3>最近一次考试分项</h3>
              <div v-if="profile.latest_items.length" class="overview-item-list">
                <div
                  v-for="item in profile.latest_items"
                  :key="item.question_id"
                  class="overview-item-row"
                >
                  <div class="overview-item-head">
                    <strong>第 {{ item.question_no }} 题</strong>
                    <span class="cls-tag muted">{{ questionTypeLabel(item.question_type) }}</span>
                    <span class="overview-item-rate">{{ item.score }} / {{ item.full_score }}</span>
                    <span v-if="item.is_wrong" class="cls-tag danger">错题</span>
                    <span v-else-if="item.is_blank" class="cls-tag muted">未作答</span>
                  </div>
                  <div class="overview-progress">
                    <div
                      class="overview-progress-fill"
                      :class="{ danger: item.is_wrong }"
                      :style="{ width: `${Math.min(100, item.score_rate)}%` }"
                    ></div>
                  </div>
                  <small>
                    {{ item.prompt || '未填写题干' }}
                    <template v-if="item.knowledge_points.length">
                      · 知识点：{{ item.knowledge_points.join('、') }}
                    </template>
                  </small>
                </div>
              </div>
              <p v-else class="overview-muted">最近一次考试暂无逐题批改数据。</p>
            </section>

            <section class="overview-profile-section">
              <h3>错题记录</h3>
              <div v-if="profile.wrong_questions.length" class="overview-wrong-list">
                <article
                  v-for="item in profile.wrong_questions"
                  :key="`${item.paper_id}-${item.question_id}`"
                  class="overview-wrong-card"
                >
                  <div class="overview-wrong-head">
                    <strong>{{ item.paper_title }} · 第 {{ item.question_no }} 题</strong>
                    <span class="cls-tag danger">{{ item.score }} / {{ item.full_score }}</span>
                    <small>{{ formatDate(item.paper_date) }}</small>
                  </div>
                  <p>{{ item.prompt || '未填写题干' }}</p>
                  <small v-if="item.knowledge_points.length">
                    知识点：{{ item.knowledge_points.join('、') }}
                  </small>
                </article>
              </div>
              <p v-else class="overview-muted">暂无错题记录。</p>
            </section>
          </template>
        </div>
      </div>
    </div>
  </Teleport>

  <AiDraftModal
    :open="aiCommentModalOpen"
    title="AI 学生评语"
    subtitle="仅依据画像中的成绩、作业、错题和教师补充内容生成；学生姓名默认脱敏，结果需人工核对。"
    :response="aiCommentResponse"
    :loading="aiCommentLoading"
    :error="aiCommentError"
    generate-label="生成评语草稿"
    apply-label="复制完整评语"
    @close="closeAiCommentModal"
    @generate="handleAiCommentGenerate"
    @parse-paste="handleAiCommentParsePaste"
    @apply="applyAiCommentDraft"
  >
    <template #controls>
      <div class="overview-ai-form">
        <div class="overview-ai-grid">
          <label class="cls-field">
            <span>评语语气</span>
            <select v-model="aiCommentTone" class="cls-select">
              <option value="warm">温暖鼓励</option>
              <option value="objective">客观克制</option>
              <option value="concise">精炼简短</option>
            </select>
          </label>
          <label class="cls-field overview-ai-field-span">
            <span>教师补充观察（选填）</span>
            <input
              v-model="aiCommentNotes"
              class="cls-input"
              type="text"
              maxlength="500"
              placeholder="例如：近期主动提问，但证明题书写需加强"
            />
          </label>
        </div>
        <p class="overview-ai-tip">应用方式为复制到剪贴板，不会写入成绩或学生档案。</p>
      </div>
    </template>
    <template #draft>
      <div v-if="aiCommentDraft" class="overview-ai-preview">
        <div v-if="aiCommentDraft.cautions.length" class="cls-notice warning">
          <ul>
            <li v-for="item in aiCommentDraft.cautions" :key="item">{{ item }}</li>
          </ul>
        </div>
        <p class="overview-ai-comment-text">{{ aiCommentDraft.comment }}</p>
        <div v-if="aiCommentDraft.strengths.length" class="overview-ai-list-block">
          <strong>优势</strong>
          <ul>
            <li v-for="item in aiCommentDraft.strengths" :key="item">{{ item }}</li>
          </ul>
        </div>
        <div v-if="aiCommentDraft.growth_areas.length" class="overview-ai-list-block">
          <strong>待提升</strong>
          <ul>
            <li v-for="item in aiCommentDraft.growth_areas" :key="item">{{ item }}</li>
          </ul>
        </div>
        <div v-if="aiCommentDraft.suggestions.length" class="overview-ai-list-block">
          <strong>改进建议</strong>
          <ul>
            <li v-for="item in aiCommentDraft.suggestions" :key="item">{{ item }}</li>
          </ul>
        </div>
        <p v-if="aiCommentDraft.homework_focus" class="overview-ai-note">
          <strong>作业巩固重点：</strong>{{ aiCommentDraft.homework_focus }}
        </p>
      </div>
    </template>
  </AiDraftModal>

  <AiDraftModal
    :open="aiTutoringModalOpen"
    title="AI 辅导计划"
    subtitle="结合历次成绩、错题、作业与当前考试，生成约 4 周的个别化辅导草稿；需教师核对调整。"
    :response="aiTutoringResponse"
    :loading="aiTutoringLoading"
    :error="aiTutoringError"
    generate-label="生成辅导计划"
    apply-label="复制辅导计划"
    @close="closeAiTutoringModal"
    @generate="handleAiTutoringGenerate"
    @parse-paste="handleAiTutoringParsePaste"
    @apply="applyAiTutoringDraft"
  >
    <template #controls>
      <div class="overview-ai-form">
        <label class="cls-field">
          <span>辅导重点（选填）</span>
          <input
            v-model="aiTutoringFocus"
            class="cls-input"
            type="text"
            maxlength="300"
            placeholder="例如：优先补函数单调性定义与证明书写"
          />
        </label>
        <p class="overview-ai-tip">应用方式为复制到剪贴板，不会修改目标生记录或学情报告。</p>
      </div>
    </template>
    <template #draft>
      <div v-if="aiTutoringDraft" class="overview-ai-preview">
        <div v-if="aiTutoringDraft.cautions.length" class="cls-notice warning">
          <ul>
            <li v-for="item in aiTutoringDraft.cautions" :key="item">{{ item }}</li>
          </ul>
        </div>
        <section v-if="aiTutoringDraft.goal" class="overview-ai-section">
          <h3>阶段目标</h3>
          <p>{{ aiTutoringDraft.goal }}</p>
        </section>
        <section v-if="aiTutoringDraft.current_status" class="overview-ai-section">
          <h3>现状判断</h3>
          <p>{{ aiTutoringDraft.current_status }}</p>
        </section>
        <section v-if="aiTutoringDraft.weekly_plan.length" class="overview-ai-section">
          <h3>周计划</h3>
          <div
            v-for="(week, index) in aiTutoringDraft.weekly_plan"
            :key="index"
            class="overview-ai-week"
          >
            <strong>{{ week.week || `第${index + 1}周` }}{{ week.focus ? ` · ${week.focus}` : '' }}</strong>
            <p v-if="week.tasks.length">{{ week.tasks.join('；') }}</p>
            <small v-if="week.check">检查：{{ week.check }}</small>
          </div>
        </section>
        <section v-if="aiTutoringDraft.practice_strategy.length" class="overview-ai-section">
          <h3>练习策略</h3>
          <ul>
            <li v-for="item in aiTutoringDraft.practice_strategy" :key="item">{{ item }}</li>
          </ul>
        </section>
        <section v-if="aiTutoringDraft.follow_up.length" class="overview-ai-section">
          <h3>跟进与复测</h3>
          <ul>
            <li v-for="item in aiTutoringDraft.follow_up" :key="item">{{ item }}</li>
          </ul>
        </section>
      </div>
    </template>
  </AiDraftModal>
</template>

<style scoped>
.overview-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 12px;
}

.overview-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.overview-head h4 {
  font-size: 18px;
  line-height: 1.4;
}

.overview-head p {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.overview-refresh-btn {
  flex: none;
}

.overview-error {
  margin: 0;
}

.overview-warning,
.overview-inline-warning {
  margin: 0;
  padding: 8px 11px;
  border: 1px solid #dfc8a1;
  border-radius: 10px;
  background: #faf1e2;
  color: #72501f;
  font-size: 14px;
  line-height: 1.5;
}

.overview-inline-warning {
  margin: 0 0 9px;
}

.overview-metrics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(132px, 1fr));
  gap: 8px;
}

.overview-metric {
  min-width: 0;
  padding: 9px 11px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(246, 242, 233, 0.7);
}

.overview-metric.primary {
  border-color: rgba(31, 91, 82, 0.28);
  background: linear-gradient(145deg, rgba(220, 235, 229, 0.78), rgba(255, 253, 248, 0.92));
}

.overview-metric small,
.overview-metric span,
.overview-metric strong {
  display: block;
}

.overview-metric > small {
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.4;
}

.overview-metric strong {
  margin-top: 2px;
  color: var(--color-ink);
  font-size: 20px;
  line-height: 1.25;
  font-variant-numeric: tabular-nums;
}

.overview-metric strong small {
  display: inline;
  font-size: 13.5px;
  font-weight: 500;
  color: var(--color-muted);
}

.overview-metric > span {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.4;
}

.overview-two-col {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  align-items: start;
  gap: 12px;
}

.overview-stack {
  grid-template-columns: 1fr;
}

.overview-card {
  min-width: 0;
  padding: 12px 14px 14px;
  border: 1px solid var(--color-line-soft);
  border-radius: 16px;
  background: rgba(255, 253, 248, 0.82);
}

.overview-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.overview-card-head h5 {
  margin: 0;
  font-size: 16px;
  line-height: 1.4;
}

.overview-card-head p {
  margin: 2px 0 0;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.45;
}

.overview-distribution {
  display: grid;
  grid-template-columns: repeat(10, minmax(0, 1fr));
  align-items: end;
  gap: 5px;
  min-height: 176px;
  padding: 8px 2px 0;
}

.overview-band {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  min-width: 0;
}

.overview-band-count {
  color: var(--color-ink-2);
  font-size: 13px;
  font-weight: 700;
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}

.overview-band-track {
  display: flex;
  align-items: flex-end;
  width: 100%;
  height: 118px;
  border-radius: 6px 6px 3px 3px;
  background: linear-gradient(180deg, rgba(236, 231, 220, 0.3), rgba(236, 231, 220, 0.72));
  overflow: hidden;
}

.overview-band-bar {
  width: 100%;
  border-radius: 6px 6px 3px 3px;
  background: linear-gradient(180deg, var(--color-primary-2), var(--color-primary));
  transition: height var(--motion-base) var(--ease-out);
}

.overview-band-label {
  color: var(--color-muted);
  font-size: 12px;
  line-height: 1.2;
  letter-spacing: -0.02em;
  white-space: nowrap;
}

.overview-item-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 320px;
  overflow-y: auto;
  padding-right: 2px;
}

.overview-item-row {
  min-width: 0;
}

.overview-item-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 4px;
  font-size: 14.5px;
  line-height: 1.4;
}

.overview-item-head strong {
  font-size: 15px;
}

.overview-item-rate {
  margin-left: auto;
  color: var(--color-primary);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.overview-item-row small {
  display: block;
  margin-top: 4px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.45;
}

.overview-progress {
  height: 8px;
  border-radius: 999px;
  background: rgba(222, 215, 202, 0.62);
  overflow: hidden;
}

.overview-progress-fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--color-primary), var(--color-primary-2));
  transition: width var(--motion-base) var(--ease-out);
}

.overview-progress-fill.danger {
  background: linear-gradient(90deg, var(--color-danger), #c46b5e);
}

.overview-inline-empty {
  margin-top: 0;
  padding: 22px 14px;
}

.overview-class-table th,
.overview-student-table th {
  white-space: nowrap;
}

.overview-class-table {
  min-width: 0;
  font-size: 14px;
}

.overview-class-table th,
.overview-class-table td {
  padding: 8px 7px;
}

.overview-class-table th {
  white-space: normal;
}

.overview-history-table {
  min-width: 0;
  font-size: 14px;
}

.overview-history-table th,
.overview-history-table td {
  padding: 7px 8px;
}

.overview-class-table td,
.overview-student-table td {
  vertical-align: middle;
}

.overview-current-row {
  background: rgba(220, 235, 229, 0.55);
}

.overview-current-tag {
  margin-left: 6px;
}

.overview-trend-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 330px;
  overflow-y: auto;
  padding-right: 2px;
}

.overview-trend-row {
  display: grid;
  grid-template-columns: minmax(120px, 1.15fr) minmax(90px, 1fr) auto;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border: 1px solid var(--color-line-soft);
  border-radius: 11px;
  background: rgba(246, 242, 233, 0.55);
}

.overview-trend-row.current {
  border-color: rgba(31, 91, 82, 0.34);
  background: rgba(220, 235, 229, 0.48);
}

.overview-trend-info strong,
.overview-trend-info small {
  display: block;
}

.overview-trend-info strong {
  font-size: 14.5px;
  line-height: 1.35;
}

.overview-trend-info small,
.overview-trend-meta small {
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.35;
}

.overview-trend-meta {
  min-width: 74px;
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.overview-trend-meta strong {
  display: block;
  color: var(--color-primary);
  font-size: 15px;
}

.overview-student-wrap {
  max-height: 330px;
  overflow-y: auto;
}

.overview-student-table {
  min-width: 0;
}

.overview-student-table th,
.overview-student-table td {
  padding: 8px 9px;
}

.overview-student-cell strong,
.overview-student-cell small,
.overview-score-cell strong,
.overview-score-cell small {
  display: block;
}

.overview-student-cell small,
.overview-score-cell small {
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.35;
}

.overview-change {
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.overview-change.up {
  color: var(--color-success);
}

.overview-change.down {
  color: var(--color-danger);
}

.overview-change.flat {
  color: var(--color-muted);
}

.overview-profile-btn {
  white-space: nowrap;
}

.overview-muted {
  color: var(--color-muted);
  font-size: 14px;
}

.overview-profile-layer {
  z-index: 160;
}

.overview-profile-modal {
  width: min(1100px, 100%);
}

.overview-profile-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.overview-profile-summary {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 8px;
}

.overview-profile-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
  align-items: start;
  gap: 14px;
}

.overview-profile-section {
  min-width: 0;
  padding: 12px 13px;
  border: 1px solid var(--color-line-soft);
  border-radius: 13px;
  background: rgba(255, 253, 248, 0.76);
}

.overview-profile-section h3 {
  margin: 0 0 9px;
  font-size: 16px;
  line-height: 1.4;
}

.overview-section-gap {
  margin-top: 16px !important;
}

.overview-rank-change {
  display: block;
  color: var(--color-muted);
  font-size: 12.5px;
}

.overview-homework-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 210px;
  overflow-y: auto;
}

.overview-homework-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 4px 10px;
  padding: 8px 10px;
  border: 1px solid var(--color-line-soft);
  border-radius: 10px;
  background: rgba(246, 242, 233, 0.55);
}

.overview-homework-row strong,
.overview-homework-row small {
  display: block;
}

.overview-homework-row small {
  color: var(--color-muted);
  font-size: 13px;
}

.overview-homework-meta {
  display: flex;
  align-items: center;
  gap: 7px;
  white-space: nowrap;
}

.overview-homework-note {
  grid-column: 1 / -1;
  margin: 0;
  color: var(--color-muted);
  font-size: 13.5px;
}

.overview-report-box {
  padding: 10px 12px;
  border: 1px solid var(--color-line-soft);
  border-radius: 11px;
  background: rgba(241, 236, 226, 0.6);
}

.overview-report-box p {
  margin-top: 5px;
  color: var(--color-ink-2);
  font-size: 14px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.overview-wrong-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 260px;
  overflow-y: auto;
}

.overview-wrong-card {
  padding: 9px 11px;
  border: 1px solid var(--color-line-soft);
  border-radius: 10px;
  background: rgba(246, 242, 233, 0.55);
}

.overview-wrong-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 14.5px;
}

.overview-wrong-head small {
  margin-left: auto;
  color: var(--color-muted);
  font-size: 13px;
}

.overview-wrong-card p {
  margin: 5px 0 3px;
  color: var(--color-ink-2);
  font-size: 14px;
  line-height: 1.5;
}

.overview-wrong-card > small {
  color: var(--color-muted);
  font-size: 13px;
}

@media (max-width: 1040px) {
  .overview-two-col,
  .overview-profile-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .overview-head {
    flex-direction: column;
  }
  .overview-band-label {
    font-size: 11px;
  }
}
.overview-ai-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
  padding: 10px 12px;
  border: 1px solid rgba(31, 91, 82, 0.2);
  border-radius: 12px;
  background: linear-gradient(135deg, rgba(220, 235, 229, 0.6), rgba(255, 253, 248, 0.9));
}

.overview-ai-bar strong {
  display: block;
  color: var(--color-ink);
  font-size: 14.5px;
}

.overview-ai-bar span {
  display: block;
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.overview-ai-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.overview-ai-actions button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.overview-ai-form {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.overview-ai-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.overview-ai-field-span {
  grid-column: 1 / -1;
}

.overview-ai-tip {
  margin: 0;
  padding: 8px 11px;
  border-radius: 10px;
  background: rgba(236, 231, 220, 0.6);
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

.overview-ai-preview {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.overview-ai-preview .cls-notice {
  margin: 0;
}

.overview-ai-preview .cls-notice ul,
.overview-ai-list-block ul,
.overview-ai-section ul {
  margin: 0;
  padding-left: 18px;
}

.overview-ai-comment-text {
  margin: 0;
  padding: 11px 13px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(255, 253, 248, 0.78);
  color: var(--color-ink);
  font-size: 14.5px;
  line-height: 1.65;
  white-space: pre-wrap;
}

.overview-ai-list-block,
.overview-ai-section {
  padding: 10px 12px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(255, 253, 248, 0.78);
}

.overview-ai-list-block strong,
.overview-ai-section h3 {
  display: block;
  margin: 0 0 5px;
  color: var(--color-ink);
  font-size: 14.5px;
  line-height: 1.4;
}

.overview-ai-list-block li,
.overview-ai-section p,
.overview-ai-section li {
  color: var(--color-ink-2);
  font-size: 14px;
  line-height: 1.6;
}

.overview-ai-section p {
  margin: 0;
}

.overview-ai-note {
  margin: 0;
  padding: 9px 11px;
  border-radius: 10px;
  background: rgba(246, 242, 233, 0.65);
  color: var(--color-ink-2);
  font-size: 14px;
  line-height: 1.55;
}

.overview-ai-week {
  padding: 8px 0;
  border-top: 1px solid var(--color-line-soft);
}

.overview-ai-week:first-of-type {
  padding-top: 0;
  border-top: 0;
}

.overview-ai-week strong {
  display: block;
  color: var(--color-ink);
  font-size: 14px;
  line-height: 1.5;
}

.overview-ai-week p {
  margin: 3px 0 0;
}

.overview-ai-week small {
  display: block;
  margin-top: 3px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

@media (max-width: 720px) {
  .overview-ai-grid {
    grid-template-columns: 1fr;
  }
}

</style>
