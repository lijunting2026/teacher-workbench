<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useMessage } from 'naive-ui'
import { useRouter } from 'vue-router'

import AppIcon from '../../components/AppIcon.vue'
import {
  deleteSummary,
  exportSummary,
  fetchSummaries,
  fetchSummaryDetail,
  generateSummary,
  polishSummary,
  updateSummary,
  type SummaryEvidence,
  type SummaryGeneratePayload,
  type WorkSummary,
  type WorkSummaryDetail,
  type WorkSummarySection,
} from '../../api/growth'
import {
  PERIOD_TYPE_OPTIONS,
  SUMMARY_STATUS_LABELS,
  currentMonthValue,
  errorMessage,
  formatDateTime,
  formatFullDate,
  todayIso,
} from './growth-utils'

const QUARTER_OPTIONS = [
  { value: '1', label: '第 1 季度' },
  { value: '2', label: '第 2 季度' },
  { value: '3', label: '第 3 季度' },
  { value: '4', label: '第 4 季度' },
]

const router = useRouter()
const message = useMessage()
const emit = defineEmits<{
  (event: 'changed'): void
}>()

const summaries = ref<WorkSummary[]>([])
const selectedId = ref('')
const detail = ref<WorkSummaryDetail | null>(null)
const draftTitle = ref('')
const draftStatus = ref<'draft' | 'final'>('draft')
const draftSections = ref<Record<string, string>>({})

const loadingList = ref(true)
const loadingDetail = ref(false)
const listError = ref('')
const generating = ref(false)
const saving = ref(false)
const polishing = ref(false)
const exporting = ref<'docx' | 'pdf' | ''>('')
const pendingDeleteId = ref('')
const deletingId = ref('')

const periodType = ref('month')
const periodMonth = ref(currentMonthValue())
const periodYear = ref(todayIso().slice(0, 4))
const periodQuarter = ref(String(Math.floor((Number(todayIso().slice(5, 7)) - 1) / 3) + 1))
const customStart = ref('')
const customEnd = ref('')
const customTitle = ref('')

let deleteTimer: number | undefined

function applyDetail(data: WorkSummaryDetail): void {
  detail.value = data
  selectedId.value = data.id
  draftTitle.value = data.title
  draftStatus.value = data.status === 'final' ? 'final' : 'draft'
  const next: Record<string, string> = {}
  for (const section of data.sections) {
    next[section.section_key] = section.content
  }
  draftSections.value = next
}

function clearDetail(): void {
  selectedId.value = ''
  detail.value = null
  draftTitle.value = ''
  draftStatus.value = 'draft'
  draftSections.value = {}
}

async function selectSummary(summaryId: string): Promise<void> {
  if (summaryId === selectedId.value && detail.value?.id === summaryId) {
    return
  }
  selectedId.value = summaryId
  loadingDetail.value = true
  try {
    const data = await fetchSummaryDetail(summaryId)
    applyDetail(data)
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    loadingDetail.value = false
  }
}

async function loadList(silent = false, preferredId = ''): Promise<void> {
  if (!silent) {
    loadingList.value = true
  }
  listError.value = ''
  try {
    const data = await fetchSummaries()
    summaries.value = data
    const target =
      preferredId && data.some((item) => item.id === preferredId)
        ? preferredId
        : data.some((item) => item.id === selectedId.value)
          ? selectedId.value
          : data[0]?.id ?? ''
    if (target) {
      if (target !== selectedId.value || !detail.value) {
        await selectSummary(target)
      }
    } else {
      clearDetail()
    }
  } catch (error) {
    listError.value = errorMessage(error)
  } finally {
    loadingList.value = false
  }
}

function buildGeneratePayload(): SummaryGeneratePayload | null {
  const type = periodType.value
  if (type === 'month') {
    if (!periodMonth.value) {
      message.info('请选择要汇总的月份')
      return null
    }
    return { period_type: 'month', period_start: `${periodMonth.value}-01` }
  }
  if (type === 'quarter') {
    const year = Number(periodYear.value)
    if (!Number.isInteger(year) || year < 2000 || year > 2100) {
      message.info('请填写有效年份')
      return null
    }
    const quarter = Number(periodQuarter.value)
    const startMonth = String((quarter - 1) * 3 + 1).padStart(2, '0')
    return { period_type: 'quarter', period_start: `${year}-${startMonth}-01` }
  }
  if (type === 'year') {
    const year = Number(periodYear.value)
    if (!Number.isInteger(year) || year < 2000 || year > 2100) {
      message.info('请填写有效年份')
      return null
    }
    return { period_type: 'year', period_start: `${year}-01-01` }
  }
  if (type === 'semester') {
    return { period_type: 'semester' }
  }
  if (!customStart.value || !customEnd.value) {
    message.info('请选择自定义开始和结束日期')
    return null
  }
  if (customStart.value > customEnd.value) {
    message.info('开始日期不能晚于结束日期')
    return null
  }
  return {
    period_type: 'custom',
    period_start: customStart.value,
    period_end: customEnd.value,
  }
}

async function handleGenerate(): Promise<void> {
  if (generating.value) {
    return
  }
  const payload = buildGeneratePayload()
  if (!payload) {
    return
  }
  if (customTitle.value.trim()) {
    payload.title = customTitle.value.trim()
  }
  generating.value = true
  try {
    const data = await generateSummary(payload)
    applyDetail(data)
    customTitle.value = ''
    try {
      summaries.value = await fetchSummaries()
    } catch {
      summaries.value = [data, ...summaries.value]
    }
    message.success('已按真实记录生成事实版总结')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    generating.value = false
  }
}

async function handleSave(forcedStatus?: 'draft' | 'final'): Promise<void> {
  if (!detail.value || saving.value) {
    return
  }
  const title = draftTitle.value.trim()
  if (!title) {
    message.info('请填写总结标题')
    return
  }
  const status = forcedStatus ?? draftStatus.value
  const sections = detail.value.sections.map((section) => ({
    section_key: section.section_key,
    content: draftSections.value[section.section_key] ?? section.content,
  }))
  const contentChanged = detail.value.sections.some(
    (section) => (draftSections.value[section.section_key] ?? section.content) !== section.content,
  )
  if (
    title === detail.value.title &&
    status === detail.value.status &&
    !contentChanged
  ) {
    message.info('当前内容没有变化')
    return
  }

  saving.value = true
  try {
    const data = await updateSummary(detail.value.id, {
      title,
      status,
      version_note: status === 'final' ? '教师审定定稿' : '教师保存修改',
      sections,
    })
    applyDetail(data)
    try {
      summaries.value = await fetchSummaries()
    } catch {
      // 列表刷新失败时保留当前详情
    }
    message.success(status === 'final' ? '总结已定稿' : '总结修改已保存')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

async function handlePolish(): Promise<void> {
  if (!detail.value || polishing.value) {
    return
  }
  polishing.value = true
  try {
    const result = await polishSummary(detail.value.id)
    applyDetail(result.detail)
    try {
      summaries.value = await fetchSummaries()
    } catch {
      // 忽略列表刷新失败，详情已更新
    }
    message.success(result.message)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    polishing.value = false
  }
}

async function handleExport(format: 'docx' | 'pdf'): Promise<void> {
  if (!detail.value || exporting.value) {
    return
  }
  exporting.value = format
  try {
    const filename = await exportSummary(detail.value.id, format)
    message.success(`已导出 ${filename}`)
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    exporting.value = ''
  }
}

function clearPendingDelete(): void {
  pendingDeleteId.value = ''
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
    deleteTimer = undefined
  }
}

function requestDelete(item: WorkSummary): void {
  if (deletingId.value) {
    return
  }
  if (pendingDeleteId.value === item.id) {
    clearPendingDelete()
    void confirmDelete(item)
    return
  }
  clearPendingDelete()
  pendingDeleteId.value = item.id
  deleteTimer = window.setTimeout(clearPendingDelete, 3000)
}

async function confirmDelete(item: WorkSummary): Promise<void> {
  deletingId.value = item.id
  try {
    await deleteSummary(item.id)
    message.success('工作总结已删除')
    if (selectedId.value === item.id) {
      clearDetail()
    }
    await loadList(true)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    deletingId.value = ''
  }
}

function sectionSourceLabel(section: WorkSummarySection): string {
  if (section.ai_draft || section.source_kind === 'ai') {
    return 'AI 润色'
  }
  if (section.source_kind === 'manual') {
    return '人工修改'
  }
  return '规则汇总'
}

function sectionSourceTone(section: WorkSummarySection): string {
  if (section.ai_draft || section.source_kind === 'ai') {
    return 'accent'
  }
  if (section.source_kind === 'manual') {
    return 'primary'
  }
  return 'muted'
}

function goEvidence(item: SummaryEvidence): void {
  if (!item.route) {
    return
  }
  void router.push(item.route)
}

onMounted(() => {
  void loadList()
})

onBeforeUnmount(() => {
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
  }
})
</script>

<template>
  <section class="cls-page growth-panel summaries-panel">
    <div class="growth-summary-layout">
      <aside class="growth-summary-side">
        <div class="cls-card growth-summary-generator">
          <h2>生成工作总结</h2>
          <p class="growth-inline-hint" style="margin-top: 4px">
            按周期汇总平时的真实记录，生成 8 段事实版总结；每条内容保留来源，不编造活动、日期或荣誉。
          </p>

          <form class="growth-summary-form" @submit.prevent="handleGenerate">
            <label class="cls-field">
              <span>周期类型</span>
              <select v-model="periodType" class="cls-select summary-period-select">
                <option
                  v-for="option in PERIOD_TYPE_OPTIONS"
                  :key="option.value"
                  :value="option.value"
                >
                  {{ option.label }}
                </option>
              </select>
            </label>

            <label v-if="periodType === 'month'" class="cls-field">
              <span>月份</span>
              <input v-model="periodMonth" class="cls-input" type="month" />
            </label>

            <template v-else-if="periodType === 'quarter'">
              <label class="cls-field">
                <span>年份</span>
                <input
                  v-model="periodYear"
                  class="cls-input"
                  type="number"
                  min="2000"
                  max="2100"
                />
              </label>
              <label class="cls-field">
                <span>季度</span>
                <select v-model="periodQuarter" class="cls-select">
                  <option
                    v-for="option in QUARTER_OPTIONS"
                    :key="option.value"
                    :value="option.value"
                  >
                    {{ option.label }}
                  </option>
                </select>
              </label>
            </template>

            <label v-else-if="periodType === 'year'" class="cls-field">
              <span>年份</span>
              <input
                v-model="periodYear"
                class="cls-input"
                type="number"
                min="2000"
                max="2100"
              />
            </label>

            <p v-else-if="periodType === 'semester'" class="growth-inline-hint">
              按当前启用学期汇总；若尚未启用学期，则按常规春季或秋季学期区间计算。
            </p>

            <template v-else>
              <label class="cls-field">
                <span>开始日期</span>
                <input v-model="customStart" class="cls-input" type="date" />
              </label>
              <label class="cls-field">
                <span>结束日期</span>
                <input v-model="customEnd" class="cls-input" type="date" />
              </label>
            </template>

            <label class="cls-field">
              <span>总结标题（可选）</span>
              <input
                v-model="customTitle"
                class="cls-input"
                type="text"
                maxlength="160"
                placeholder="留空则按周期自动命名"
              />
            </label>

            <button
              type="submit"
              class="cls-btn primary growth-summary-generate-btn"
              :disabled="generating"
            >
              {{ generating ? '正在汇总…' : '汇总本期记录' }}
            </button>
          </form>
        </div>

        <div class="cls-card growth-summary-list-card">
          <h2>已有总结</h2>
          <p class="growth-inline-hint" style="margin-top: 4px">
            共 {{ summaries.length }} 份，点击切换查看、编辑与导出。
          </p>

          <p v-if="listError" class="cls-error" style="margin-top: 10px" role="alert">
            <span>{{ listError }}</span>
            <button type="button" class="cls-btn ghost small" @click="loadList()">重试</button>
          </p>

          <div v-if="loadingList && !summaries.length" class="cls-loading" style="margin-top: 10px">
            正在读取工作总结…
          </div>

          <div v-else-if="!summaries.length" class="cls-empty" style="margin-top: 10px">
            <strong>还没有工作总结</strong>
            <p>选择一个周期并点击“汇总本期记录”，系统会从已有记录中整理事实版总结。</p>
          </div>

          <div v-else class="growth-summary-list">
            <div
              v-for="item in summaries"
              :key="item.id"
              class="growth-summary-item summary-list-item"
              :class="{ active: item.id === selectedId }"
              role="button"
              tabindex="0"
              @click="selectSummary(item.id)"
              @keydown.enter="selectSummary(item.id)"
              @keydown.space.prevent="selectSummary(item.id)"
            >
              <span class="growth-summary-item-title">{{ item.title }}</span>
              <span class="growth-summary-item-meta">
                <span class="cls-tag primary">{{ item.period_type_label }}</span>
                <span>{{ item.period_label }}</span>
                <span>{{ item.source_count }} 条来源</span>
                <span class="cls-tag" :class="item.status === 'final' ? 'primary' : 'accent'">
                  {{ item.status_label || SUMMARY_STATUS_LABELS[item.status] || item.status }}
                </span>
              </span>
              <div class="growth-summary-item-actions" @click.stop>
                <button
                  type="button"
                  class="cls-action-link danger summary-delete-btn"
                  :class="{ confirming: pendingDeleteId === item.id }"
                  :disabled="deletingId === item.id"
                  @click="requestDelete(item)"
                >
                  {{
                    deletingId === item.id
                      ? '删除中…'
                      : pendingDeleteId === item.id
                        ? '确认删除'
                        : '删除'
                  }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </aside>

      <div class="growth-summary-main">
        <div v-if="loadingDetail && !detail" class="cls-loading">正在读取总结详情…</div>

        <div v-else-if="!detail" class="cls-card cls-empty summary-empty-state">
          <strong>选择或生成一份工作总结</strong>
          <p>
            左侧可以先按月度、季度、年度、学期或自定义区间汇总真实记录；生成后在这里逐段审定、补充和导出。
          </p>
        </div>

        <template v-else>
          <div class="cls-card growth-summary-head-card">
            <div class="growth-summary-head-row">
              <div class="summary-title-block">
                <label class="summary-title-label" for="growth-summary-title">总结标题</label>
                <input
                  id="growth-summary-title"
                  v-model="draftTitle"
                  class="cls-input growth-summary-title-input"
                  type="text"
                  maxlength="160"
                  aria-label="总结标题"
                />
              </div>
              <div class="growth-summary-actions">
                <select
                  v-model="draftStatus"
                  class="cls-select small summary-status-select"
                  aria-label="总结状态"
                >
                  <option value="draft">草稿</option>
                  <option value="final">已定稿</option>
                </select>
                <button
                  type="button"
                  class="cls-btn primary save-summary-btn"
                  :disabled="saving"
                  @click="handleSave()"
                >
                  {{ saving ? '保存中…' : '保存修改' }}
                </button>
                <button
                  v-if="draftStatus === 'draft'"
                  type="button"
                  class="cls-btn secondary finalize-summary-btn"
                  :disabled="saving"
                  @click="handleSave('final')"
                >
                  保存并定稿
                </button>
                <button
                  type="button"
                  class="cls-btn ghost ai-polish-btn"
                  :disabled="polishing || !detail.ai_available"
                  :title="
                    detail.ai_available
                      ? '仅润色已有事实，不新增内容；生成草稿后请逐段审定'
                      : '未配置 DeepSeek API Key；事实版总结仍可完整使用'
                  "
                  @click="handlePolish"
                >
                  {{ polishing ? '润色中…' : 'AI 润色' }}
                </button>
                <button
                  type="button"
                  class="cls-btn ghost export-docx-btn"
                  :disabled="Boolean(exporting)"
                  @click="handleExport('docx')"
                >
                  {{ exporting === 'docx' ? '导出中…' : '导出 DOCX' }}
                </button>
                <button
                  type="button"
                  class="cls-btn ghost export-pdf-btn"
                  :disabled="Boolean(exporting)"
                  @click="handleExport('pdf')"
                >
                  {{ exporting === 'pdf' ? '导出中…' : '导出 PDF' }}
                </button>
              </div>
            </div>

            <div class="growth-summary-stats">
              <span class="cls-chip primary">{{ detail.period_type_label }}</span>
              <span class="cls-chip">{{ detail.period_label }}</span>
              <span class="cls-chip">{{ detail.source_count }} 条真实记录</span>
              <span class="cls-chip">v{{ detail.version_no }}</span>
              <span class="cls-chip" :class="detail.status === 'final' ? 'primary' : 'accent'">
                {{ detail.status_label || SUMMARY_STATUS_LABELS[detail.status] || detail.status }}
              </span>
              <span v-if="detail.ai_polished" class="cls-chip accent">含 AI 润色草稿</span>
              <span v-else-if="!detail.ai_available" class="cls-chip">未配置 DeepSeek</span>
            </div>

            <div class="growth-notice-stack" style="margin-top: 11px; margin-bottom: 0">
              <p v-if="!detail.is_sufficient" class="cls-notice">
                {{ detail.message }}
              </p>
              <p v-else class="cls-notice info">
                {{ detail.message }}
              </p>
              <p v-if="detail.ai_polished" class="cls-notice">
                当前内容包含 AI 润色草稿，请逐段核对事实、数字与日期后再定稿。
              </p>
              <p v-else-if="!detail.ai_available" class="cls-notice info">
                未配置 DeepSeek API Key：事实版总结可完整使用、编辑与导出；配置后才可使用 AI 润色。
              </p>
            </div>
          </div>

          <div class="growth-summary-detail">
            <section
              v-for="section in detail.sections"
              :key="section.id"
              class="growth-summary-section"
              :data-section-key="section.section_key"
            >
              <header class="growth-summary-section-head">
                <h3>{{ section.title }}</h3>
                <div class="growth-summary-section-tags">
                  <span class="cls-tag" :class="sectionSourceTone(section)">
                    {{ sectionSourceLabel(section) }}
                  </span>
                  <span v-if="section.ai_draft" class="cls-tag accent">AI 草稿，需教师审定</span>
                  <span class="cls-tag">来源 {{ section.evidence.length }} 条</span>
                </div>
              </header>

              <textarea
                v-model="draftSections[section.section_key]"
                class="cls-textarea growth-summary-textarea"
                rows="5"
                :aria-label="`${section.title}正文`"
              ></textarea>

              <details class="growth-summary-evidence">
                <summary>来源与证据（{{ section.evidence.length }} 条）</summary>
                <div v-if="section.evidence.length" class="growth-evidence-list">
                  <button
                    v-for="item in section.evidence"
                    :key="item.id"
                    type="button"
                    class="growth-evidence-item"
                    @click="goEvidence(item)"
                  >
                    <span class="growth-evidence-copy">
                      <strong>{{ item.source_type_label }} · {{ item.title }}</strong>
                      <span>
                        {{ item.occurred_on ? `${formatFullDate(item.occurred_on)} · ` : '' }}{{
                          item.excerpt || '点击查看原始记录'
                        }}
                      </span>
                    </span>
                    <span class="growth-evidence-go">查看来源 →</span>
                  </button>
                </div>
                <p v-else class="growth-inline-hint" style="margin-top: 7px">
                  本段暂无来源证据。
                </p>
              </details>
            </section>

            <div class="cls-card summary-versions-card">
              <div class="summary-versions-head">
                <h3>版本记录</h3>
                <span>保存或 AI 润色后都会保留历史版本</span>
              </div>
              <div class="growth-version-list">
                <div
                  v-for="version in detail.versions"
                  :key="version.id"
                  class="growth-version-item"
                >
                  <strong>v{{ version.version_no }} · {{ version.note || '保存版本' }}</strong>
                  <span>{{ formatDateTime(version.created_at) }}</span>
                </div>
              </div>
            </div>
          </div>
        </template>
      </div>
    </div>

    <p class="growth-inline-hint" style="display: block; margin-top: 12px">
      总结与证据默认只保存在本机；AI 润色为可选功能，未配置时事实版仍可完整使用。
    </p>
  </section>
</template>

<style scoped>
.summaries-panel {
  min-width: 0;
}

.summary-title-block {
  min-width: min(460px, 100%);
  flex: 1 1 360px;
}

.summary-title-label {
  display: block;
  margin-bottom: 5px;
  color: var(--color-muted);
  font-size: 14px;
  font-weight: 600;
}

.growth-summary-title-input {
  width: 100%;
}

.summary-status-select {
  min-width: 92px;
}

.summary-empty-state {
  min-height: 210px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.summary-versions-card {
  padding: 14px 15px;
}

.summary-versions-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 10px;
}

.summary-versions-head h3 {
  font-size: 16px;
  line-height: 1.35;
}

.summary-versions-head span {
  color: var(--color-muted);
  font-size: 13.5px;
}

.summary-list-item {
  cursor: pointer;
}

@media (max-width: 760px) {
  .summary-title-block {
    min-width: 0;
  }
}
</style>
