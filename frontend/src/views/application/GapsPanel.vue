<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createApplicationGap,
  deleteApplicationGap,
  refreshApplicationGaps,
  updateApplicationGap,
  type ApplicationGap,
  type ApplicationProject,
  type ApplicationProjectDetail,
} from '../../api/application'
import ApplicationProjectSwitcher from './ApplicationProjectSwitcher.vue'
import {
  GAP_SEVERITY_OPTIONS,
  GAP_TYPE_OPTIONS,
  errorMessage,
  formatDate,
  gapStatusTone,
  severityTone,
  type ApplicationViewKey,
} from './application-utils'

const props = defineProps<{
  detail: ApplicationProjectDetail | null
  projects: ApplicationProject[]
  selectedProjectId: string
}>()

const emit = defineEmits<{
  (event: 'changed'): void
  (event: 'select-project', id: string): void
  (event: 'go', key: ApplicationViewKey): void
}>()

const message = useMessage()

const filter = ref<'open' | 'all' | 'resolved' | 'ignored'>('open')
const refreshing = ref(false)
const modalOpen = ref(false)
const saving = ref(false)
const pendingDeleteId = ref('')
let deleteTimer: number | undefined

const form = reactive({
  criterion_id: '',
  gap_type: 'missing',
  severity: 'warning',
  title: '',
  detail: '',
  suggested_action: '',
  due_date: '',
})

const counts = computed(() => {
  const gaps = props.detail?.gaps ?? []
  return {
    open: gaps.filter((item) => item.status === 'open').length,
    resolved: gaps.filter((item) => item.status === 'resolved').length,
    ignored: gaps.filter((item) => item.status === 'ignored').length,
    all: gaps.length,
  }
})

const filterOptions = computed(() => [
  { value: 'open' as const, label: `待处理 ${counts.value.open}` },
  { value: 'all' as const, label: `全部 ${counts.value.all}` },
  { value: 'resolved' as const, label: `已补齐 ${counts.value.resolved}` },
  { value: 'ignored' as const, label: `已忽略 ${counts.value.ignored}` },
])

const visibleGaps = computed(() => {
  const gaps = props.detail?.gaps ?? []
  if (filter.value === 'all') {
    return gaps
  }
  return gaps.filter((item) => item.status === filter.value)
})

function clearPendingDelete(): void {
  pendingDeleteId.value = ''
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
    deleteTimer = undefined
  }
}

async function refreshAuto(): Promise<void> {
  const data = props.detail
  if (!data || refreshing.value) {
    return
  }
  refreshing.value = true
  try {
    await refreshApplicationGaps(data.id)
    message.success('已按最新标准与材料重新计算自动缺口')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    refreshing.value = false
  }
}

function openCreate(): void {
  form.criterion_id = ''
  form.gap_type = 'missing'
  form.severity = 'warning'
  form.title = ''
  form.detail = ''
  form.suggested_action = ''
  form.due_date = ''
  modalOpen.value = true
}

function closeModal(): void {
  modalOpen.value = false
}

async function submitGap(): Promise<void> {
  const data = props.detail
  if (!data || saving.value) {
    return
  }
  if (!form.title.trim()) {
    message.warning('请填写缺口标题')
    return
  }
  saving.value = true
  try {
    await createApplicationGap(data.id, {
      criterion_id: form.criterion_id || null,
      gap_type: form.gap_type,
      severity: form.severity,
      title: form.title.trim(),
      detail: form.detail.trim(),
      suggested_action: form.suggested_action.trim(),
      due_date: form.due_date || null,
    })
    message.success('缺口已添加')
    modalOpen.value = false
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

async function setStatus(gap: ApplicationGap, status: 'open' | 'resolved' | 'ignored'): Promise<void> {
  try {
    await updateApplicationGap(gap.id, { status })
    const label = status === 'resolved' ? '已标记为补齐' : status === 'ignored' ? '已忽略' : '已重新打开'
    message.success(`${label}：${gap.title}`)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  }
}

async function confirmDelete(gap: ApplicationGap): Promise<void> {
  try {
    await deleteApplicationGap(gap.id)
    message.success('缺口已删除')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  }
}

function requestDelete(gap: ApplicationGap): void {
  if (pendingDeleteId.value === gap.id) {
    clearPendingDelete()
    void confirmDelete(gap)
    return
  }
  clearPendingDelete()
  pendingDeleteId.value = gap.id
  deleteTimer = window.setTimeout(clearPendingDelete, 3000)
}

onBeforeUnmount(() => {
  clearPendingDelete()
})
</script>

<template>
  <section class="application-panel">
    <div v-if="!detail" class="cls-empty application-empty">
      <strong>还没有申报项目</strong>
      <p>缺口清单跟随申报项目生成；先创建项目并录入评审标准。</p>
      <button type="button" class="cls-btn primary" @click="emit('go', 'project')">
        去新建项目
      </button>
    </div>

    <template v-else>
      <div class="application-toolbar">
        <ApplicationProjectSwitcher
          :projects="projects"
          :model-value="selectedProjectId"
          @update:model-value="emit('select-project', $event)"
        />
        <div class="application-toolbar-actions">
          <button type="button" class="cls-btn small" :disabled="refreshing" @click="refreshAuto">
            <AppIcon name="refresh" :size="15" />
            {{ refreshing ? '计算中…' : '重新计算自动缺口' }}
          </button>
          <button type="button" class="cls-btn small primary" @click="openCreate">
            <AppIcon name="plus" :size="15" /> 手动添加缺口
          </button>
        </div>
      </div>

      <p class="cls-notice info application-metrics-note">
        <AppIcon name="alert" :size="16" />
        <span>
          自动规则：评审标准未关联已纳入材料 → 生成「缺少材料」缺口（硬性条件为阻断级）；
          已关联材料但都没填日期 → 提示「日期待核验」。材料补齐后对应自动缺口自动关闭。
          当前 {{ counts.open }} 条待处理，其中阻断
          {{ detail.metrics.blocking_open_gap_count }} 条。
        </span>
      </p>

      <div class="application-filter-row">
        <div class="cls-segmented">
          <button
            v-for="option in filterOptions"
            :key="option.value"
            type="button"
            :class="{ active: filter === option.value }"
            @click="filter = option.value"
          >
            {{ option.label }}
          </button>
        </div>
        <span class="application-muted-note">
          已补齐 {{ counts.resolved }} · 已忽略 {{ counts.ignored }}
        </span>
      </div>

      <div v-if="visibleGaps.length === 0" class="cls-empty application-empty">
        <strong>{{ filter === 'open' ? '没有待处理缺口' : '当前筛选下没有记录' }}</strong>
        <p>
          {{
            filter === 'open'
              ? '已录入的标准均有纳入材料；仍需人工核对材料真实性与时间口径。'
              : '切换上方筛选查看其他状态的缺口。'
          }}
        </p>
      </div>

      <div v-else class="application-gap-list">
        <article
          v-for="gap in visibleGaps"
          :key="gap.id"
          class="application-gap-card"
          :class="[`severity-${gap.severity}`, { 'is-closed': gap.status !== 'open' }]"
        >
          <header class="application-gap-head">
            <div class="application-tag-row">
              <span class="cls-tag" :class="severityTone(gap.severity)">{{ gap.severity_label }}</span>
              <span class="cls-tag muted">{{ gap.gap_type_label }}</span>
              <span class="cls-tag" :class="gap.source === 'auto' ? 'primary' : 'muted'">
                {{ gap.source_label }}
              </span>
              <span class="cls-tag" :class="gapStatusTone(gap.status)">{{ gap.status_label }}</span>
            </div>
            <div class="application-gap-actions">
              <template v-if="gap.status === 'open'">
                <button
                  type="button"
                  class="cls-btn small primary"
                  @click="setStatus(gap, 'resolved')"
                >
                  标记已补齐
                </button>
                <button
                  type="button"
                  class="cls-btn small"
                  @click="setStatus(gap, 'ignored')"
                >
                  忽略
                </button>
              </template>
              <button
                v-else
                type="button"
                class="cls-btn small"
                @click="setStatus(gap, 'open')"
              >
                重新打开
              </button>
              <button type="button" class="cls-btn small danger" @click="requestDelete(gap)">
                {{ pendingDeleteId === gap.id ? '确认删除？' : '删除' }}
              </button>
            </div>
          </header>
          <h3>{{ gap.title }}</h3>
          <p v-if="gap.criterion_title" class="application-gap-criterion">
            对应标准：{{ gap.criterion_title }}
          </p>
          <p v-if="gap.detail" class="application-gap-detail">{{ gap.detail }}</p>
          <div v-if="gap.suggested_action || gap.due_date" class="application-gap-foot">
            <p v-if="gap.suggested_action">
              <span class="gap-foot-label">建议动作</span>{{ gap.suggested_action }}
            </p>
            <p v-if="gap.due_date">
              <span class="gap-foot-label">截止时间</span>{{ formatDate(gap.due_date) }}
            </p>
          </div>
        </article>
      </div>
    </template>

    <div
      v-if="modalOpen"
      class="cls-modal-layer"
      role="dialog"
      aria-modal="true"
      aria-label="手动添加缺口"
    >
      <div class="cls-modal-backdrop" @click="closeModal"></div>
      <form class="cls-modal wide" @submit.prevent="submitGap">
        <header class="cls-modal-head">
          <div>
            <h2>手动添加缺口</h2>
            <p>用于自动规则覆盖不到的情况，例如标准口径待确认、证明材料偏弱等。</p>
          </div>
          <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeModal">
            <AppIcon name="close" :size="17" />
          </button>
        </header>
        <div class="cls-modal-body">
          <div class="cls-form-grid">
            <label class="cls-field span-2">
              <span>缺口标题</span>
              <input
                v-model="form.title"
                class="cls-input"
                type="text"
                maxlength="160"
                placeholder="例如：继续教育学时证明待补"
              />
            </label>
            <label class="cls-field">
              <span>缺口类型</span>
              <select v-model="form.gap_type" class="cls-select">
                <option v-for="option in GAP_TYPE_OPTIONS" :key="option.value" :value="option.value">
                  {{ option.label }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>严重程度</span>
              <select v-model="form.severity" class="cls-select">
                <option v-for="option in GAP_SEVERITY_OPTIONS" :key="option.value" :value="option.value">
                  {{ option.label }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>关联评审标准（可选）</span>
              <select v-model="form.criterion_id" class="cls-select">
                <option value="">不关联标准</option>
                <option v-for="item in detail?.criteria ?? []" :key="item.id" :value="item.id">
                  {{ item.criterion_code ? `${item.criterion_code} · ` : '' }}{{ item.title }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>截止时间（可选）</span>
              <input v-model="form.due_date" class="cls-input" type="date" />
            </label>
            <label class="cls-field span-2">
              <span>缺口说明</span>
              <textarea
                v-model="form.detail"
                class="cls-textarea"
                rows="3"
                placeholder="缺什么、目前卡在哪里"
              ></textarea>
            </label>
            <label class="cls-field span-2">
              <span>建议动作 / 去哪里补</span>
              <textarea
                v-model="form.suggested_action"
                class="cls-textarea"
                rows="3"
                placeholder="例如：联系教务处开具近五年课时证明"
              ></textarea>
            </label>
          </div>
        </div>
        <footer class="cls-modal-foot">
          <button type="button" class="cls-btn" @click="closeModal">取消</button>
          <button type="submit" class="cls-btn primary" :disabled="saving">
            {{ saving ? '保存中…' : '保存缺口' }}
          </button>
        </footer>
      </form>
    </div>
  </section>
</template>
