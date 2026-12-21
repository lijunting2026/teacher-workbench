<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createAdjustment,
  fetchAdjustments,
  type TeachingAdjustment,
  type TeachingClass,
} from '../../api/teaching'
import {
  fetchTimetableWeek,
  type TimetableSlot,
  type TimetableWeekView,
} from '../../api/timetable'
import { slotPeriodLabel } from '../timetable/timetable-utils'
import {
  CHANGE_TYPE_LABELS,
  CHANGE_TYPE_OPTIONS,
  errorMessage,
  formatDate,
  formatDateTime,
  todayIso,
  weekStartIso,
  weekdayIso,
} from './teaching-utils'

interface AdjustmentDraft {
  change_date: string
  base_slot_id: string
  change_type: string
  class_id: string
  class_name: string
  subject_name: string
  start_time: string
  end_time: string
  room: string
  reason: string
  confirmed: boolean
}

defineProps<{
  classes: TeachingClass[]
}>()

const emit = defineEmits<{
  (event: 'changed'): void
}>()

const message = useMessage()
const form = reactive<AdjustmentDraft>(emptyDraft(todayIso()))
const weekView = ref<TimetableWeekView | null>(null)
const slotsLoading = ref(false)
const slotsError = ref('')
const saving = ref(false)
const history = ref<TeachingAdjustment[]>([])
const historyLoading = ref(true)
const historyError = ref('')
const historyDate = ref('')

const daySlots = computed<TimetableSlot[]>(() => {
  if (!form.change_date) {
    return []
  }
  const targetDay = weekdayIso(form.change_date)
  return (weekView.value?.slots ?? []).filter((slot) => slot.weekday === targetDay)
})

const selectedBaseSlot = computed(
  () => daySlots.value.find((slot) => slot.id === form.base_slot_id) ?? null,
)

const requiresBase = computed(() => form.change_type === 'swap' || form.change_type === 'cancel')
const isCancel = computed(() => form.change_type === 'cancel')

function emptyDraft(changeDate: string): AdjustmentDraft {
  return {
    change_date: changeDate,
    base_slot_id: '',
    change_type: 'swap',
    class_id: '',
    class_name: '',
    subject_name: '',
    start_time: '',
    end_time: '',
    room: '',
    reason: '',
    confirmed: false,
  }
}

function slotOptionLabel(slot: TimetableSlot): string {
  return `${slot.start_time}—${slot.end_time} ${slot.class_name} ${slot.subject_name}（${slotPeriodLabel(slot)}）`
}

function fillFromSlot(slot: TimetableSlot): void {
  form.class_id = slot.class_id
  form.class_name = slot.class_name
  form.subject_name = slot.subject_name
  form.start_time = slot.start_time
  form.end_time = slot.end_time
  form.room = slot.room ?? ''
}

function handleBaseSlotChange(): void {
  const slot = selectedBaseSlot.value
  if (slot) {
    fillFromSlot(slot)
  }
}

function handleTypeChange(): void {
  if (form.change_type === 'cancel' && selectedBaseSlot.value) {
    fillFromSlot(selectedBaseSlot.value)
  }
}

function handleClassSelect(event: Event): void {
  const target = event.target as HTMLSelectElement
  form.class_id = target.value
  const found = (event.target as HTMLSelectElement).options
  const selected = [...found].find((option) => option.value === target.value)
  form.class_name = target.value ? selected?.textContent?.trim() ?? form.class_name : ''
}

async function loadDaySlots(): Promise<void> {
  if (!form.change_date) {
    weekView.value = null
    slotsError.value = ''
    return
  }
  slotsLoading.value = true
  slotsError.value = ''
  try {
    weekView.value = await fetchTimetableWeek({
      scope: 'personal',
      weekStart: weekStartIso(form.change_date),
    })
  } catch (error) {
    weekView.value = null
    slotsError.value = errorMessage(error)
  } finally {
    slotsLoading.value = false
  }
}

async function loadHistory(): Promise<void> {
  historyLoading.value = true
  historyError.value = ''
  try {
    history.value = await fetchAdjustments(historyDate.value || undefined)
  } catch (error) {
    historyError.value = errorMessage(error)
  } finally {
    historyLoading.value = false
  }
}

function resetAfterSave(): void {
  const keepDate = form.change_date
  Object.assign(form, emptyDraft(keepDate))
}

async function submitAdjustment(): Promise<void> {
  if (saving.value) {
    return
  }
  if (!form.change_date) {
    message.info('请选择调代课日期')
    return
  }
  if (requiresBase.value && !form.base_slot_id) {
    message.info(form.change_type === 'cancel' ? '停课记录请先选择原课表课程' : '调课记录请先选择原课表课程')
    return
  }
  if (!isCancel.value) {
    if (!form.class_id && !form.class_name.trim()) {
      message.info('请选择或填写班级')
      return
    }
    if (!form.subject_name.trim()) {
      message.info('请填写学科')
      return
    }
    if (!form.start_time || !form.end_time) {
      message.info('请填写开始和结束时间')
      return
    }
    if (form.start_time >= form.end_time) {
      message.info('结束时间必须晚于开始时间')
      return
    }
  }
  if (!form.confirmed) {
    message.info('请先勾选“已人工确认”')
    return
  }

  saving.value = true
  try {
    await createAdjustment({
      base_slot_id: form.base_slot_id || null,
      change_date: form.change_date,
      change_type: form.change_type,
      class_id: form.class_id || null,
      class_name: form.class_name.trim(),
      subject_name: form.subject_name.trim(),
      start_time: form.start_time,
      end_time: form.end_time,
      room: form.room.trim() || null,
      reason: form.reason.trim(),
      confirmed: form.confirmed,
    })
    message.success('调代课记录已保存，今日实际安排已同步')
    resetAfterSave()
    await Promise.all([loadDaySlots(), loadHistory()])
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

watch(
  () => form.change_date,
  (next, previous) => {
    if (next !== previous) {
      form.base_slot_id = ''
      form.class_id = ''
      form.class_name = ''
      form.subject_name = ''
      form.start_time = ''
      form.end_time = ''
      form.room = ''
      form.confirmed = false
      void loadDaySlots()
    }
  },
)

onMounted(() => {
  void Promise.all([loadDaySlots(), loadHistory()])
})
</script>

<template>
  <section class="cls-page adjustments-panel">
    <div class="cls-notice info">
      <AppIcon name="calendar" :size="17" />
      <span>
        这里只记录当天实际安排，不修改学校正式周课表。保存后“今日工作台”和当天实际安排会同步显示调整标签。
      </span>
    </div>

    <div class="adjustment-layout">
      <div class="cls-card cls-card-pad adjustment-form-card">
        <div class="cls-panel-head">
          <div>
            <h2>记录调代课</h2>
            <p>选择日期和原课表课程，核对调整后的班级、时间与地点，再勾选确认保存。</p>
          </div>
          <span class="cls-chip accent">{{ CHANGE_TYPE_LABELS[form.change_type] }}</span>
        </div>

        <form class="adjustment-form" @submit.prevent="submitAdjustment">
          <div class="cls-form-grid">
            <label class="cls-field">
              <span>调整日期</span>
              <input v-model="form.change_date" class="cls-input adjustment-date-input" type="date" />
            </label>
            <label class="cls-field">
              <span>调整类型</span>
              <select
                v-model="form.change_type"
                class="cls-select adjustment-type-select"
                @change="handleTypeChange"
              >
                <option v-for="item in CHANGE_TYPE_OPTIONS" :key="item.value" :value="item.value">
                  {{ item.label }}
                </option>
              </select>
            </label>
            <label class="cls-field field-span-2">
              <span>
                原课表课程
                <template v-if="requiresBase">（必选）</template>
                <template v-else>（选填）</template>
              </span>
              <select
                v-model="form.base_slot_id"
                class="cls-select adjustment-base-select"
                :disabled="slotsLoading"
                @change="handleBaseSlotChange"
              >
                <option value="">
                  {{
                    requiresBase
                      ? '请选择当天个人课表中的课程'
                      : '不关联原课表课程（临时安排）'
                  }}
                </option>
                <option v-for="slot in daySlots" :key="slot.id" :value="slot.id">
                  {{ slotOptionLabel(slot) }}
                </option>
              </select>
              <small v-if="selectedBaseSlot">
                原安排：{{ selectedBaseSlot.room || '未填写地点' }} · {{ selectedBaseSlot.subject_name }}
              </small>
            </label>
          </div>

          <p v-if="slotsLoading" class="slot-hint">正在读取当天个人课表…</p>
          <p v-else-if="slotsError" class="slot-hint error-text">{{ slotsError }}</p>
          <p v-else-if="form.change_date && !daySlots.length" class="slot-hint">
            当天个人课表为空；可记录“临时增加”或“代课”，调课与停课需要先有原课表课程。
          </p>

          <template v-if="!isCancel">
            <div class="form-divider"></div>
            <h3 class="form-subtitle">调整后安排</h3>
            <div class="cls-form-grid">
              <label class="cls-field">
                <span>班级</span>
                <select
                  v-model="form.class_id"
                  class="cls-select adjustment-class-select"
                  @change="handleClassSelect"
                >
                  <option value="">手动填写班级名称</option>
                  <option v-for="item in classes" :key="item.id" :value="item.id">
                    {{ item.name }}
                  </option>
                </select>
              </label>
              <label v-if="!form.class_id" class="cls-field">
                <span>班级名称</span>
                <input
                  v-model="form.class_name"
                  class="cls-input adjustment-class-name-input"
                  type="text"
                  maxlength="80"
                  placeholder="例如：高二4班"
                />
              </label>
              <label v-else class="cls-field">
                <span>班级名称</span>
                <input
                  :value="form.class_name"
                  class="cls-input"
                  type="text"
                  readonly
                />
              </label>
              <label class="cls-field">
                <span>学科</span>
                <input
                  v-model="form.subject_name"
                  class="cls-input adjustment-subject-input"
                  type="text"
                  maxlength="80"
                />
              </label>
              <label class="cls-field">
                <span>开始时间</span>
                <input v-model="form.start_time" class="cls-input adjustment-start-input" type="time" />
              </label>
              <label class="cls-field">
                <span>结束时间</span>
                <input v-model="form.end_time" class="cls-input adjustment-end-input" type="time" />
              </label>
              <label class="cls-field">
                <span>地点 / 教室</span>
                <input
                  v-model="form.room"
                  class="cls-input adjustment-room-input"
                  type="text"
                  maxlength="160"
                  placeholder="选填"
                />
              </label>
            </div>
          </template>

          <div v-else class="cancel-preview">
            <strong>停课安排</strong>
            <p v-if="selectedBaseSlot">
              {{ selectedBaseSlot.start_time }}—{{ selectedBaseSlot.end_time }} ·
              {{ selectedBaseSlot.class_name }} · {{ selectedBaseSlot.subject_name }} 将停止，
              仅从当天实际安排中移除。
            </p>
            <p v-else>请先选择要停课的原课表课程。</p>
          </div>

          <label class="cls-field reason-field">
            <span>调整原因</span>
            <textarea
              v-model="form.reason"
              class="cls-textarea adjustment-reason-input"
              rows="3"
              maxlength="240"
              placeholder="例如：外出教研，与周三第 3 节数学课对调"
            ></textarea>
          </label>

          <label class="confirm-check">
            <input v-model="form.confirmed" class="adjust-confirm-check" type="checkbox" />
            <span>
              <strong>已人工确认</strong>
              <small>我核对了原安排和调整后信息；保存后不会自动修改正式周课表。</small>
            </span>
          </label>

          <footer class="adjustment-form-foot">
            <span class="foot-hint">仅影响所选日期；“今日工作台”会显示调整标记。</span>
            <button
              type="submit"
              class="cls-btn primary save-adjustment-btn"
              :disabled="saving || !form.confirmed"
            >
              {{ saving ? '保存中…' : '保存调整记录' }}
            </button>
          </footer>
        </form>
      </div>

      <aside class="cls-card cls-card-pad day-slots-card">
        <div class="cls-panel-head">
          <div>
            <h2>当天个人课表</h2>
            <p>{{ formatDate(form.change_date) }} · 点击课程可带出原安排。</p>
          </div>
          <span class="cls-chip primary">{{ daySlots.length }} 节</span>
        </div>

        <div v-if="slotsLoading" class="cls-loading">正在读取课表…</div>
        <div v-else-if="slotsError" class="cls-error">
          <span>{{ slotsError }}</span>
          <button type="button" class="cls-btn ghost small" @click="loadDaySlots">重试</button>
        </div>
        <div v-else-if="daySlots.length" class="day-slot-list">
          <button
            v-for="slot in daySlots"
            :key="slot.id"
            type="button"
            class="day-slot-item"
            :class="{ active: form.base_slot_id === slot.id }"
            @click="form.base_slot_id = slot.id; handleBaseSlotChange()"
          >
            <span class="slot-time">{{ slot.start_time }}—{{ slot.end_time }}</span>
            <span class="cls-tag">{{ slotPeriodLabel(slot) }}</span>
            <strong>{{ slot.class_name }}</strong>
            <small>{{ slot.subject_name }}<template v-if="slot.room"> · {{ slot.room }}</template></small>
          </button>
        </div>
        <div v-else class="cls-empty">
          <strong>当天没有个人课程</strong>
          <p>可记录临时增加、代课，或切换其他日期。</p>
        </div>
      </aside>
    </div>

    <div class="cls-card cls-card-pad history-card">
      <div class="cls-panel-head">
        <div>
          <h2>调代课记录</h2>
          <p>所有记录均需人工确认，保留原安排、调整后安排、原因与确认时间。</p>
        </div>
        <div class="history-filters">
          <label class="cls-field compact-date-field">
            <span>筛选日期</span>
            <div class="history-date-row">
              <input
                v-model="historyDate"
                class="cls-input small adjustment-history-date"
                type="date"
                @change="loadHistory"
              />
              <button
                v-if="historyDate"
                type="button"
                class="cls-btn ghost small clear-history-date"
                @click="historyDate = ''; loadHistory()"
              >
                全部
              </button>
            </div>
          </label>
        </div>
      </div>

      <p v-if="historyError" class="cls-error" role="alert">
        <span>{{ historyError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadHistory">重试</button>
      </p>

      <div v-if="historyLoading && !history.length" class="cls-loading">正在加载调代课记录…</div>

      <div v-else-if="history.length" class="adjustment-history-list">
        <article v-for="item in history" :key="item.id" class="adjustment-item">
          <header class="adjustment-item-head">
            <div class="adjustment-date-wrap">
              <strong>{{ formatDate(item.change_date) }}</strong>
              <span class="cls-tag accent">{{ item.change_type_label }}</span>
            </div>
            <span class="confirmed-time">
              确认于 {{ item.confirmed_at ? formatDateTime(item.confirmed_at) : '—' }}
            </span>
          </header>
          <div class="adjustment-compare">
            <p><small>原安排</small><span>{{ item.original_text }}</span></p>
            <p><small>调整后</small><strong>{{ item.after_text }}</strong></p>
            <p v-if="item.reason"><small>原因</small><span>{{ item.reason }}</span></p>
          </div>
        </article>
      </div>

      <div v-else class="cls-empty">
        <strong>还没有调代课记录</strong>
        <p>完成一次调课、代课、停课或临时增加后会显示在这里。</p>
      </div>
    </div>
  </section>
</template>

<style scoped>
.adjustments-panel {
  min-width: 0;
}

.adjustment-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(280px, 0.75fr);
  gap: 14px;
  align-items: start;
}

.adjustment-form-card,
.day-slots-card,
.history-card {
  min-width: 0;
}

.field-span-2 {
  grid-column: span 2;
}

.form-divider {
  margin: 15px 0 12px;
  border-top: 1px solid var(--color-line-soft);
}

.form-subtitle {
  margin-bottom: 10px;
  font-size: 16px;
  line-height: 1.4;
}

.slot-hint {
  margin-top: 8px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.slot-hint.error-text {
  color: #853f35;
}

.cancel-preview {
  margin-top: 14px;
  padding: 11px 12px;
  border: 1px solid #e5cfae;
  border-radius: 11px;
  background: #fbf3e4;
}

.cancel-preview strong {
  font-size: 15px;
}

.cancel-preview p {
  margin-top: 4px;
  color: #775622;
  font-size: 14px;
  line-height: 1.55;
}

.reason-field {
  margin-top: 13px;
}

.confirm-check {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin-top: 13px;
  padding: 10px 12px;
  border: 1px solid #d8c4a0;
  border-radius: 11px;
  background: rgba(247, 236, 218, 0.62);
  cursor: pointer;
}

.confirm-check input {
  width: 18px;
  height: 18px;
  margin-top: 2px;
  accent-color: var(--color-primary);
  flex: none;
}

.confirm-check strong,
.confirm-check small {
  display: block;
}

.confirm-check strong {
  font-size: 15px;
}

.confirm-check small {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.adjustment-form-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 15px;
  padding-top: 13px;
  border-top: 1px solid var(--color-line-soft);
}

.foot-hint {
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.day-slot-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.day-slot-item {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px 8px;
  width: 100%;
  padding: 10px 11px;
  border: 1px solid var(--color-line-soft);
  border-radius: 11px;
  background: rgba(255, 253, 248, 0.72);
  color: var(--color-ink);
  text-align: left;
  transition:
    border-color var(--motion-fast) var(--ease-out),
    background var(--motion-fast) var(--ease-out);
}

.day-slot-item:hover {
  border-color: #cbbda5;
  background: #fffdf8;
}

.day-slot-item.active {
  border-color: var(--color-primary-2);
  background: var(--color-primary-soft);
}

.day-slot-item .slot-time {
  color: var(--color-ink-2);
  font-size: 14.5px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.day-slot-item strong {
  font-size: 15.5px;
}

.day-slot-item small {
  flex: 1;
  min-width: 80px;
  color: var(--color-muted);
  font-size: 13.5px;
  text-align: right;
}

.history-card {
  margin-top: 14px;
}

.history-filters {
  display: flex;
  align-items: flex-end;
}

.compact-date-field {
  gap: 4px;
}

.history-date-row {
  display: flex;
  align-items: center;
  gap: 6px;
}

.adjustment-history-date {
  width: 150px;
}

.adjustment-history-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.adjustment-item {
  padding: 12px 13px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(255, 253, 248, 0.72);
}

.adjustment-item-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 7px;
}

.adjustment-date-wrap {
  display: flex;
  align-items: center;
  gap: 7px;
}

.adjustment-date-wrap strong {
  font-size: 15.5px;
}

.confirmed-time {
  color: var(--color-muted-2);
  font-size: 13px;
}

.adjustment-compare {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px 14px;
  margin-top: 9px;
}

.adjustment-compare p {
  min-width: 0;
}

.adjustment-compare small {
  display: block;
  color: var(--color-muted);
  font-size: 13px;
  font-weight: 700;
}

.adjustment-compare span,
.adjustment-compare strong {
  display: block;
  margin-top: 2px;
  font-size: 14.5px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.adjustment-compare strong {
  color: var(--color-primary);
}

@media (max-width: 980px) {
  .adjustment-layout {
    grid-template-columns: 1fr;
  }
  .adjustment-compare {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 680px) {
  .field-span-2 {
    grid-column: auto;
  }
}
</style>
