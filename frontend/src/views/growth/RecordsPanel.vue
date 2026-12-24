<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createGrowthRecord,
  deleteGrowthRecord,
  fetchGrowthRecords,
  fetchGrowthReminders,
  updateGrowthRecord,
  type GrowthRecord,
  type GrowthRecordPayload,
  type GrowthReminder,
} from '../../api/growth'
import {
  RECORD_STATUS_TONES,
  RECORD_TYPE_OPTIONS,
  REMINDER_LEVEL_LABELS,
  VERIFICATION_OPTIONS,
  errorMessage,
  formatFullDate,
  reminderTone,
  splitTags,
  todayIso,
} from './growth-utils'

interface RecordForm {
  record_type: string
  title: string
  issuer: string
  issued_on: string
  expires_on: string
  certificate_no: string
  credit_hours: number
  verification_status: string
  reminder_enabled: boolean
  evidence_summary: string
  description: string
  tagsText: string
  local_path: string
}

const props = withDefaults(
  defineProps<{
    focusReminders?: boolean
  }>(),
  { focusReminders: false },
)

const emit = defineEmits<{
  (event: 'changed'): void
  (event: 'reminders-shown'): void
}>()

const message = useMessage()
const records = ref<GrowthRecord[]>([])
const reminders = ref<GrowthReminder[]>([])
const loading = ref(true)
const loadError = ref('')
const filterType = ref('')
const filterStatus = ref('')
const search = ref('')
const modalOpen = ref(false)
const editingRecord = ref<GrowthRecord | null>(null)
const saving = ref(false)
const pendingDeleteId = ref('')
const deletingId = ref('')
const form = reactive<RecordForm>(emptyForm())

let searchTimer: number | undefined
let deleteTimer: number | undefined

const hasFilters = computed(
  () => Boolean(filterType.value || filterStatus.value || search.value.trim()),
)

function emptyForm(): RecordForm {
  return {
    record_type: 'certificate',
    title: '',
    issuer: '',
    issued_on: todayIso(),
    expires_on: '',
    certificate_no: '',
    credit_hours: 0,
    verification_status: 'pending',
    reminder_enabled: true,
    evidence_summary: '',
    description: '',
    tagsText: '',
    local_path: '',
  }
}

function expiryText(record: GrowthRecord): string {
  if (!record.expires_on) {
    return ''
  }
  if (record.days_to_expiry !== null) {
    if (record.is_expired) {
      return `已过期 ${Math.abs(record.days_to_expiry)} 天`
    }
    return `剩余 ${record.days_to_expiry} 天`
  }
  return `有效期至 ${formatFullDate(record.expires_on)}`
}

function expiryTone(record: GrowthRecord): string {
  if (!record.expires_on) {
    return 'muted'
  }
  if (record.is_expired || (record.days_to_expiry !== null && record.days_to_expiry <= 30)) {
    return 'danger'
  }
  if (record.days_to_expiry !== null && record.days_to_expiry <= 60) {
    return 'accent'
  }
  return 'primary'
}

async function loadData(silent = false): Promise<void> {
  if (!silent) {
    loading.value = true
  }
  loadError.value = ''
  try {
    const [recordData, reminderData] = await Promise.all([
      fetchGrowthRecords({
        recordType: filterType.value || undefined,
        verificationStatus: filterStatus.value || undefined,
        search: search.value,
      }),
      fetchGrowthReminders(),
    ])
    records.value = recordData
    reminders.value = reminderData
    if (props.focusReminders) {
      void scrollToReminders()
    }
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

async function scrollToReminders(): Promise<void> {
  if (!props.focusReminders) {
    return
  }
  await nextTick()
  window.setTimeout(() => {
    const element = document.querySelector('.growth-reminders')
    if (element) {
      element.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
    emit('reminders-shown')
  }, 100)
}

function openCreate(): void {
  editingRecord.value = null
  Object.assign(form, emptyForm())
  modalOpen.value = true
}

function openEdit(record: GrowthRecord): void {
  editingRecord.value = record
  form.record_type = record.record_type
  form.title = record.title
  form.issuer = record.issuer
  form.issued_on = record.issued_on ?? ''
  form.expires_on = record.expires_on ?? ''
  form.certificate_no = record.certificate_no
  form.credit_hours = record.credit_hours
  form.verification_status = record.verification_status
  form.reminder_enabled = record.reminder_enabled
  form.evidence_summary = record.evidence_summary
  form.description = record.description
  form.tagsText = record.tags.join('，')
  form.local_path = record.local_path ?? ''
  modalOpen.value = true
}

function closeModal(): void {
  if (saving.value) {
    return
  }
  modalOpen.value = false
  editingRecord.value = null
}

async function submitForm(): Promise<void> {
  if (saving.value) {
    return
  }
  const title = form.title.trim()
  if (!title) {
    message.info('请填写档案标题')
    return
  }
  if (form.issued_on && form.expires_on && form.expires_on < form.issued_on) {
    message.info('到期日期不能早于取得日期')
    return
  }
  const creditHours = Number(form.credit_hours) || 0
  if (creditHours < 0) {
    message.info('学时不能为负数')
    return
  }

  const payload: GrowthRecordPayload = {
    record_type: form.record_type,
    title,
    issuer: form.issuer.trim(),
    issued_on: form.issued_on || null,
    expires_on: form.expires_on || null,
    certificate_no: form.certificate_no.trim(),
    credit_hours: creditHours,
    verification_status: form.verification_status,
    reminder_enabled: form.reminder_enabled,
    evidence_summary: form.evidence_summary.trim(),
    description: form.description.trim(),
    tags: splitTags(form.tagsText),
    local_path: form.local_path.trim() || null,
  }

  saving.value = true
  try {
    if (editingRecord.value) {
      await updateGrowthRecord(editingRecord.value.id, payload)
      message.success('成长档案已更新')
    } else {
      await createGrowthRecord(payload)
      message.success('成长档案已保存')
    }
    modalOpen.value = false
    editingRecord.value = null
    await loadData(true)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

function clearPendingDelete(): void {
  pendingDeleteId.value = ''
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
    deleteTimer = undefined
  }
}

function requestDelete(record: GrowthRecord): void {
  if (deletingId.value) {
    return
  }
  if (pendingDeleteId.value === record.id) {
    clearPendingDelete()
    void confirmDelete(record)
    return
  }
  clearPendingDelete()
  pendingDeleteId.value = record.id
  deleteTimer = window.setTimeout(clearPendingDelete, 3000)
}

async function confirmDelete(record: GrowthRecord): Promise<void> {
  deletingId.value = record.id
  try {
    await deleteGrowthRecord(record.id)
    message.success('成长档案已删除')
    await loadData(true)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    deletingId.value = ''
  }
}

watch(search, () => {
  if (searchTimer !== undefined) {
    window.clearTimeout(searchTimer)
  }
  searchTimer = window.setTimeout(() => {
    void loadData(true)
  }, 250)
})

watch([filterType, filterStatus], () => {
  void loadData(true)
})

watch(
  () => props.focusReminders,
  (value) => {
    if (value) {
      void scrollToReminders()
    }
  },
)

onMounted(() => {
  void loadData()
})

onBeforeUnmount(() => {
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
  }
  if (searchTimer !== undefined) {
    window.clearTimeout(searchTimer)
  }
})
</script>

<template>
  <section class="cls-page growth-panel records-panel">
    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>成长档案</h2>
          <p>
            证书、荣誉、培训、听课、公开课与课题统一归档；标注核验状态、有效期与佐证材料，到期前 90 天开始提醒。
          </p>
        </div>
        <button type="button" class="cls-btn primary new-record-btn" @click="openCreate">
          <AppIcon name="plus" :size="16" />
          新增档案
        </button>
      </div>

      <section v-if="reminders.length" class="growth-reminders" aria-label="成长档案到期提醒">
        <div class="growth-reminders-head">
          <h3><AppIcon name="bell" :size="17" /> 证书与继续教育提醒</h3>
          <span>90 天内到期或已过期，共 {{ reminders.length }} 条</span>
        </div>
        <div class="growth-reminder-list">
          <article
            v-for="reminder in reminders"
            :key="`${reminder.record_id}-${reminder.kind}`"
            class="growth-reminder-item"
            :class="`level-${reminder.level}`"
          >
            <div class="growth-reminder-main">
              <strong>{{ reminder.title }}</strong>
              <p>{{ reminder.message }} · 到期日 {{ formatFullDate(reminder.expires_on) }}</p>
            </div>
            <div class="growth-reminder-side">
              <span class="cls-tag" :class="reminderTone(reminder.level)">
                {{ REMINDER_LEVEL_LABELS[reminder.level] ?? reminder.level }}
              </span>
              <span class="cls-tag">{{ reminder.kind_label }}</span>
            </div>
          </article>
        </div>
      </section>

      <div class="cls-toolbar">
        <div class="cls-toolbar-group">
          <label class="growth-filter-field">
            <span>类型</span>
            <select v-model="filterType" class="cls-select" aria-label="按档案类型筛选">
              <option value="">全部类型</option>
              <option
                v-for="option in RECORD_TYPE_OPTIONS"
                :key="option.value"
                :value="option.value"
              >
                {{ option.label }}
              </option>
            </select>
          </label>
          <label class="growth-filter-field">
            <span>核验</span>
            <select v-model="filterStatus" class="cls-select" aria-label="按核验状态筛选">
              <option value="">全部状态</option>
              <option
                v-for="option in VERIFICATION_OPTIONS"
                :key="option.value"
                :value="option.value"
              >
                {{ option.label }}
              </option>
            </select>
          </label>
          <input
            v-model="search"
            class="cls-input growth-search-input"
            type="search"
            maxlength="80"
            placeholder="搜索标题、机构或标签"
            aria-label="搜索成长档案"
          />
        </div>
        <span class="growth-toolbar-hint">共 {{ records.length }} 条档案</span>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadData()">重试</button>
      </p>

      <div v-if="loading && !records.length" class="cls-loading">正在读取成长档案…</div>

      <div v-else-if="!records.length && !hasFilters" class="cls-empty">
        <strong>还没有成长档案</strong>
        <p>把证书、荣誉、培训、听课、公开课和课题记到这里，总结与申报时可随时取用。</p>
        <button type="button" class="cls-btn primary growth-empty-action new-record-btn" @click="openCreate">
          <AppIcon name="plus" :size="16" />
          新增第一条档案
        </button>
      </div>

      <div v-else-if="!records.length" class="cls-empty">
        <strong>没有符合筛选条件的成长档案</strong>
        <p>可以切换类型、核验状态，或清空搜索关键词后再试。</p>
      </div>

      <div v-else class="growth-grid">
        <article
          v-for="record in records"
          :key="record.id"
          class="growth-item-card growth-record-card"
          :data-record-id="record.id"
        >
          <header class="growth-card-head">
            <div class="growth-card-copy">
              <h3 class="growth-card-title">{{ record.title }}</h3>
              <div class="growth-card-meta">
                <span class="cls-tag primary">{{ record.record_type_label }}</span>
                <span class="cls-tag" :class="RECORD_STATUS_TONES[record.verification_status] ?? ''">
                  {{ record.verification_status_label }}
                </span>
                <span v-if="record.issuer">{{ record.issuer }}</span>
              </div>
            </div>
            <div class="cls-row-actions">
              <button type="button" class="cls-action-link edit-record-btn" @click="openEdit(record)">
                编辑
              </button>
              <button
                type="button"
                class="cls-action-link danger record-delete-btn"
                :class="{ confirming: pendingDeleteId === record.id }"
                :disabled="deletingId === record.id"
                @click="requestDelete(record)"
              >
                {{
                  deletingId === record.id
                    ? '删除中…'
                    : pendingDeleteId === record.id
                      ? '确认删除'
                      : '删除'
                }}
              </button>
            </div>
          </header>

          <div class="growth-card-meta">
            <span v-if="record.issued_on">取得 {{ formatFullDate(record.issued_on) }}</span>
            <span v-if="record.expires_on">到期 {{ formatFullDate(record.expires_on) }}</span>
            <span v-if="record.expires_on" class="cls-tag" :class="expiryTone(record)">
              {{ expiryText(record) }}
            </span>
            <span v-if="record.credit_hours > 0">{{ record.credit_hours }} 学时</span>
            <span v-if="record.certificate_no">编号 {{ record.certificate_no }}</span>
          </div>

          <p v-if="record.evidence_summary" class="growth-evidence-line">
            佐证：{{ record.evidence_summary }}
          </p>
          <p v-if="record.description" class="growth-card-text">{{ record.description }}</p>

          <div v-if="record.tags.length" class="growth-tag-row">
            <span v-for="tag in record.tags" :key="tag" class="cls-tag">{{ tag }}</span>
          </div>

          <p v-if="record.local_path" class="growth-card-meta">本地路径：{{ record.local_path }}</p>

          <footer class="growth-card-actions">
            <span v-if="!record.reminder_enabled" class="cls-tag muted">到期提醒已关闭</span>
            <span v-else-if="record.expires_on" class="cls-tag accent">到期提醒已开启</span>
            <span v-else class="cls-tag muted">未设置有效期</span>
          </footer>
        </article>
      </div>

      <p class="growth-inline-hint" style="display: block; margin-top: 12px">
        成长档案只保存在本机；到期提醒会同步到通知中心，可在单条档案中关闭。
      </p>
    </div>

    <Teleport to="body">
      <div
        v-if="modalOpen"
        class="cls-modal-layer"
        role="dialog"
        aria-modal="true"
        :aria-label="editingRecord ? '编辑成长档案' : '新增成长档案'"
      >
        <div class="cls-modal-backdrop" @click="closeModal"></div>
        <form class="cls-modal wide" @submit.prevent="submitForm">
          <header class="cls-modal-head">
            <div>
              <h2>{{ editingRecord ? '编辑成长档案' : '新增成长档案' }}</h2>
              <p>记录真实取得的证书、荣誉、培训或课题；未核验的材料可标记为待核验或材料待补。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeModal">
              <AppIcon name="close" :size="17" />
            </button>
          </header>

          <div class="cls-modal-body">
            <div class="cls-form-grid">
              <label class="cls-field">
                <span>档案类型</span>
                <select v-model="form.record_type" class="cls-select record-type-select">
                  <option
                    v-for="option in RECORD_TYPE_OPTIONS"
                    :key="option.value"
                    :value="option.value"
                  >
                    {{ option.label }}
                  </option>
                </select>
              </label>
              <label class="cls-field field-span-2">
                <span>标题</span>
                <input
                  v-model="form.title"
                  class="cls-input record-title-input"
                  type="text"
                  maxlength="160"
                  placeholder="例如：高中数学教师资格证 / 市级优质课一等奖"
                />
              </label>
              <label class="cls-field">
                <span>颁发 / 签发机构</span>
                <input
                  v-model="form.issuer"
                  class="cls-input"
                  type="text"
                  maxlength="160"
                  placeholder="例如：自治区教育厅"
                />
              </label>
              <label class="cls-field">
                <span>证书编号</span>
                <input
                  v-model="form.certificate_no"
                  class="cls-input"
                  type="text"
                  maxlength="120"
                  placeholder="可选"
                />
              </label>
              <label class="cls-field">
                <span>取得日期</span>
                <input v-model="form.issued_on" class="cls-input" type="date" />
              </label>
              <label class="cls-field">
                <span>到期日期（可选）</span>
                <input v-model="form.expires_on" class="cls-input" type="date" />
              </label>
              <label class="cls-field">
                <span>学时（继续教育等）</span>
                <input
                  v-model.number="form.credit_hours"
                  class="cls-input"
                  type="number"
                  min="0"
                  max="10000"
                  step="0.5"
                />
              </label>
              <label class="cls-field">
                <span>核验状态</span>
                <select v-model="form.verification_status" class="cls-select">
                  <option
                    v-for="option in VERIFICATION_OPTIONS"
                    :key="option.value"
                    :value="option.value"
                  >
                    {{ option.label }}
                  </option>
                </select>
              </label>
              <label class="cls-field field-span-2">
                <span>本地佐证材料路径（可选）</span>
                <input
                  v-model="form.local_path"
                  class="cls-input"
                  type="text"
                  maxlength="500"
                  placeholder="例如：D:\教师档案\证书\教师资格证.pdf"
                />
              </label>
              <label class="growth-check-field field-span-2">
                <input v-model="form.reminder_enabled" type="checkbox" />
                <span>
                  <strong>开启到期提醒</strong>
                  <small>到期前 90 天开始提示，30 天内高亮，并同步到通知中心；关闭后仅保留有效期信息。</small>
                </span>
              </label>
            </div>

            <label class="cls-field" style="margin-top: 12px">
              <span>佐证说明</span>
              <textarea
                v-model="form.evidence_summary"
                class="cls-textarea"
                rows="2"
                placeholder="例如：原件在教师档案盒第 3 格；扫描件已保存到本地。"
              ></textarea>
            </label>

            <label class="cls-field" style="margin-top: 12px">
              <span>备注与描述</span>
              <textarea
                v-model="form.description"
                class="cls-textarea"
                rows="3"
                placeholder="记录使用范围、复审要求或补充说明。"
              ></textarea>
            </label>

            <label class="cls-field" style="margin-top: 12px">
              <span>标签</span>
              <input
                v-model="form.tagsText"
                class="cls-input"
                type="text"
                maxlength="200"
                placeholder="用逗号分隔，例如：资格证，数学，2026"
              />
            </label>
          </div>

          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost" :disabled="saving" @click="closeModal">
              取消
            </button>
            <button type="submit" class="cls-btn primary save-record-btn" :disabled="saving">
              {{ saving ? '保存中…' : editingRecord ? '保存修改' : '保存档案' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.records-panel {
  min-width: 0;
}
</style>
