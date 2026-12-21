<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import { ApiError } from '../../api/client'
import {
  claimTimetableSlot,
  fetchTimetableMeta,
  fetchTimetableToday,
  fetchTimetableWeek,
  releaseTimetableSlot,
  type TimetableMeta,
  type TimetableSlot,
  type TimetableToday,
  type TimetableWeekView,
} from '../../api/timetable'
import TimetableGradeGrid from './TimetableGradeGrid.vue'
import TimetableImportModal from './TimetableImportModal.vue'
import TimetableWeekGrid from './TimetableWeekGrid.vue'
import { addDaysIso, periodShortLabel, shortDate, weekdayLabel } from './timetable-utils'

type Scope = 'personal' | 'class' | 'grade'
type ImportKind = 'grade' | 'teacher'

const emit = defineEmits<{
  (event: 'back'): void
}>()

const message = useMessage()

const scopeTabs: Array<{ value: Scope; label: string }> = [
  { value: 'personal', label: '个人课表' },
  { value: 'class', label: '班级课表' },
  { value: 'grade', label: '年级课表' },
]

const gradeDays = [1, 2, 3, 4, 5, 6, 7]

const meta = ref<TimetableMeta | null>(null)
const today = ref<TimetableToday | null>(null)
const view = ref<TimetableWeekView | null>(null)
const scope = ref<Scope>('personal')
const selectedClassId = ref('')
const selectedGrade = ref('')
const selectedDay = ref(1)
const weekStart = ref<string | null>(null)
const loadingMeta = ref(true)
const loadingView = ref(false)
const refreshing = ref(false)
const metaError = ref('')
const viewError = ref('')
const importOpen = ref(false)
const importInitialKind = ref<ImportKind>('grade')
const dutyBusySlotId = ref<string | null>(null)

const hasData = computed(() => Boolean(meta.value?.has_data))
const showToday = computed(() => Boolean(meta.value?.has_data && today.value))
const showTodayNext = computed(() => {
  const current = today.value
  if (!current?.next_slot) {
    return false
  }
  return !current.message.includes('下一节')
})

const regularCount = computed(
  () => view.value?.slots.filter((slot) => slot.period_type === 'regular').length ?? 0,
)
const morningCount = computed(
  () => view.value?.slots.filter((slot) => slot.period_type === 'morning_test').length ?? 0,
)
const eveningCount = computed(
  () => view.value?.slots.filter((slot) => slot.period_type === 'evening_study').length ?? 0,
)
const myTotalCount = computed(() => {
  const summary = view.value?.summary
  if (!summary) {
    return 0
  }
  return (
    summary.my_regular_count +
    summary.my_morning_test_count +
    summary.my_evening_study_count
  )
})
const mySelectedDayCount = computed(
  () =>
    view.value?.slots.filter((slot) => slot.is_mine && slot.weekday === selectedDay.value)
      .length ?? 0,
)

const summaryItems = computed(() => {
  const current = view.value
  if (!current) {
    return []
  }
  if (scope.value === 'personal') {
    return [
      { label: '我的常规', value: `${current.summary.my_regular_count} 节` },
      { label: '早测', value: `${current.summary.my_morning_test_count} 次` },
      { label: '晚修', value: `${current.summary.my_evening_study_count} 次` },
      { label: '任教班级', value: `${current.summary.class_count} 个` },
    ]
  }
  if (scope.value === 'class') {
    return [
      { label: '常规', value: `${regularCount.value} 节` },
      { label: '早测', value: `${morningCount.value} 次` },
      { label: '晚修', value: `${eveningCount.value} 次` },
      { label: '我的课', value: `${myTotalCount.value} 节` },
    ]
  }
  return [
    { label: '班级', value: `${current.classes.length} 个` },
    { label: '我的课', value: `${myTotalCount.value} 节` },
    { label: '当日我的课', value: `${mySelectedDayCount.value} 节` },
    { label: '早测 / 晚修', value: `${morningCount.value} / ${eveningCount.value} 节` },
  ]
})

const weekRangeLabel = computed(() =>
  view.value ? `${shortDate(view.value.week_start)}—${shortDate(view.value.week_end)}` : '',
)

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : '操作失败，请稍后重试'
}

async function loadMeta(): Promise<boolean> {
  loadingMeta.value = true
  metaError.value = ''
  try {
    const data = await fetchTimetableMeta()
    meta.value = data
    if (!data.classes.some((item) => item.id === selectedClassId.value)) {
      selectedClassId.value = data.classes[0]?.id ?? ''
    }
    if (!data.grades.includes(selectedGrade.value)) {
      selectedGrade.value = data.grades[0] ?? ''
    }
    return true
  } catch (error) {
    metaError.value = errorMessage(error)
    return false
  } finally {
    loadingMeta.value = false
  }
}

async function loadToday(): Promise<void> {
  try {
    today.value = await fetchTimetableToday()
  } catch {
    // 今日摘要属于辅助信息，失败不阻塞课表主视图
  }
}

async function loadView(targetWeek: string | null = weekStart.value): Promise<void> {
  if (!meta.value?.has_data) {
    view.value = null
    viewError.value = ''
    return
  }
  if (scope.value === 'class' && !selectedClassId.value) {
    return
  }
  if (scope.value === 'grade' && !selectedGrade.value) {
    return
  }
  loadingView.value = true
  viewError.value = ''
  try {
    const data = await fetchTimetableWeek({
      scope: scope.value,
      targetId: scope.value === 'class' ? selectedClassId.value : null,
      target: scope.value === 'grade' ? selectedGrade.value : null,
      weekStart: targetWeek,
      semesterId: meta.value.active_semester?.id ?? null,
    })
    view.value = data
    weekStart.value = data.week_start
  } catch (error) {
    viewError.value = errorMessage(error)
  } finally {
    loadingView.value = false
  }
}

async function refreshAll(): Promise<void> {
  if (refreshing.value) {
    return
  }
  refreshing.value = true
  try {
    const ok = await loadMeta()
    await Promise.all([loadToday(), ok ? loadView(weekStart.value) : Promise.resolve()])
  } finally {
    refreshing.value = false
  }
}

async function initialize(): Promise<void> {
  await refreshAll()
}

function setScope(next: Scope): void {
  if (scope.value === next || loadingView.value) {
    return
  }
  scope.value = next
  view.value = null
  viewError.value = ''
  if (next === 'grade') {
    selectedDay.value = today.value?.weekday ?? 1
  }
  void loadView(weekStart.value)
}

function retryView(): void {
  void loadView(weekStart.value)
}

function shiftWeek(delta: number): void {
  if (!view.value || loadingView.value) {
    return
  }
  const next = addDaysIso(view.value.week_start, delta * 7)
  void loadView(next)
}

function goCurrentWeek(): void {
  if (loadingView.value) {
    return
  }
  void loadView(null)
}

function openImport(kind: ImportKind = 'grade'): void {
  importInitialKind.value = kind
  importOpen.value = true
}

async function handleImported(): Promise<void> {
  await loadMeta()
  await Promise.all([loadToday(), loadView(weekStart.value)])
}

async function switchToFirstClass(): Promise<void> {
  if (!meta.value?.classes.length) {
    return
  }
  scope.value = 'class'
  selectedClassId.value = meta.value.classes[0].id
  view.value = null
  viewError.value = ''
  await loadView(weekStart.value)
}

async function handleClaim(slot: TimetableSlot): Promise<void> {
  if (dutyBusySlotId.value) {
    return
  }
  dutyBusySlotId.value = slot.id
  try {
    await claimTimetableSlot(slot.id)
    message.success(
      `已认领 ${slot.class_name} ${weekdayLabel(slot.weekday)}${periodShortLabel(slot.period_type)}`,
    )
    await Promise.all([loadView(view.value?.week_start ?? null), loadToday()])
  } catch (error) {
    message.error(errorMessage(error))
    await loadView(view.value?.week_start ?? null)
  } finally {
    dutyBusySlotId.value = null
  }
}

async function handleRelease(slot: TimetableSlot): Promise<void> {
  if (dutyBusySlotId.value) {
    return
  }
  dutyBusySlotId.value = slot.id
  try {
    await releaseTimetableSlot(slot.id)
    message.success('已取消认领')
    await Promise.all([loadView(view.value?.week_start ?? null), loadToday()])
  } catch (error) {
    message.error(errorMessage(error))
    await loadView(view.value?.week_start ?? null)
  } finally {
    dutyBusySlotId.value = null
  }
}

watch(selectedClassId, (value, previous) => {
  if (scope.value === 'class' && value && value !== previous) {
    view.value = null
    viewError.value = ''
    void loadView(weekStart.value)
  }
})

watch(selectedGrade, (value, previous) => {
  if (scope.value === 'grade' && value && value !== previous) {
    view.value = null
    viewError.value = ''
    void loadView(weekStart.value)
  }
})

onMounted(() => {
  void initialize()
})
</script>

<template>
  <section class="workbench-page timetable-page">
    <header class="timetable-top">
      <div class="top-left">
        <button type="button" class="back-btn" @click="emit('back')">
          <span aria-hidden="true">←</span> 返回教学
        </button>
        <div class="title-block">
          <p class="eyebrow">TIMETABLE · 一周课表</p>
          <h1>课表</h1>
          <p class="sub">
            个人、授课班级和年级三种视角；含早测 07:10—07:50 与晚修 19:00—20:30。
          </p>
        </div>
      </div>
      <div class="top-actions">
        <button
          type="button"
          class="btn ghost"
          :disabled="refreshing || loadingView"
          @click="refreshAll"
        >
          {{ refreshing ? '刷新中…' : '刷新' }}
        </button>
        <button type="button" class="btn primary" @click="openImport('grade')">导入课表</button>
      </div>
    </header>

    <p v-if="metaError" class="error-banner" role="alert">
      <span>{{ metaError }}</span>
      <button type="button" class="btn ghost" @click="initialize">重试</button>
    </p>

    <div v-if="loadingMeta && !meta" class="loading-card">正在加载课表…</div>

    <div v-else-if="meta && !hasData" class="empty-state">
      <div class="empty-icon" aria-hidden="true">课</div>
      <h2>还没有导入课表</h2>
      <p>
        先导入年级课表建立班级课程，再导入教师课表补全本人课程与任课教师。两份文件都会先解析预览，确认后才写入。
      </p>
      <div class="empty-actions">
        <button type="button" class="btn primary" @click="openImport('grade')">导入年级课表</button>
        <button type="button" class="btn secondary" @click="openImport('teacher')">
          导入教师课表
        </button>
      </div>
      <ul class="rule-list">
        <li>班级早测：周一至周五，07:10—07:50</li>
        <li>班级晚修：周一至周五和周日，19:00—20:30</li>
        <li>教师个人：同一班级每周最多 1 次早测、1 次晚修</li>
      </ul>
    </div>

    <template v-else-if="meta">
      <div v-if="showToday && today" class="today-strip">
        <span class="today-pill">今日</span>
        <span class="today-date">{{ shortDate(today.date) }} {{ weekdayLabel(today.weekday) }}</span>
        <strong>{{ today.message }}</strong>
        <span v-if="showTodayNext && today.next_slot" class="today-next">
          下一节 {{ today.next_slot.start_time }} · {{ today.next_slot.class_name }} ·
          {{ today.next_slot.subject_name }}
        </span>
      </div>

      <section class="timetable-card">
        <div class="toolbar">
          <div class="segmented" role="tablist" aria-label="课表视角">
            <button
              v-for="tab in scopeTabs"
              :key="tab.value"
              type="button"
              role="tab"
              :aria-selected="scope === tab.value"
              :class="{ active: scope === tab.value }"
              :disabled="loadingView"
              @click="setScope(tab.value)"
            >
              {{ tab.label }}
            </button>
          </div>

          <div class="toolbar-right">
            <select
              v-if="scope === 'class'"
              v-model="selectedClassId"
              class="context-select"
              aria-label="选择班级"
              :disabled="loadingView || !meta.classes.length"
            >
              <option v-if="!meta.classes.length" value="">暂无班级</option>
              <option v-for="item in meta.classes" :key="item.id" :value="item.id">
                {{ item.name }}
              </option>
            </select>
            <select
              v-else-if="scope === 'grade'"
              v-model="selectedGrade"
              class="context-select"
              aria-label="选择年级"
              :disabled="loadingView || !meta.grades.length"
            >
              <option v-if="!meta.grades.length" value="">暂无年级</option>
              <option v-for="grade in meta.grades" :key="grade" :value="grade">
                {{ grade }}
              </option>
            </select>
            <span v-else class="personal-tag">{{ meta.my_teacher_name }} 的课表</span>
          </div>
        </div>

        <div class="week-bar">
          <div class="week-nav">
            <button
              type="button"
              class="nav-arrow"
              aria-label="上一周"
              :disabled="loadingView || !view"
              @click="shiftWeek(-1)"
            >
              ‹
            </button>
            <div class="week-label">
              <strong>第 {{ view?.week_number ?? '-' }} 周</strong>
              <span>{{ weekRangeLabel || '正在读取周次…' }}</span>
            </div>
            <button
              type="button"
              class="nav-arrow"
              aria-label="下一周"
              :disabled="loadingView || !view"
              @click="shiftWeek(1)"
            >
              ›
            </button>
            <button
              v-if="view && !view.is_current_week"
              type="button"
              class="today-btn"
              :disabled="loadingView"
              @click="goCurrentWeek"
            >
              回到本周
            </button>
            <span
              v-if="view"
              class="week-state"
              :class="{ current: view.is_current_week }"
            >
              {{ view.is_current_week ? '本周' : '非本周' }}
            </span>
            <span v-if="loadingView" class="updating-tag">更新中</span>
          </div>

          <div v-if="summaryItems.length" class="summary-chips">
            <span v-for="item in summaryItems" :key="item.label" class="summary-chip">
              <small>{{ item.label }}</small>
              <strong>{{ item.value }}</strong>
            </span>
          </div>
        </div>

        <div v-if="scope === 'grade'" class="grade-days" role="tablist" aria-label="按天查看年级课表">
          <span class="day-label">按天查看</span>
          <button
            v-for="day in gradeDays"
            :key="day"
            type="button"
            role="tab"
            class="day-tab"
            :class="{
              active: selectedDay === day,
              today: view?.is_current_week && view?.today_weekday === day,
            }"
            :aria-selected="selectedDay === day"
            @click="selectedDay = day"
          >
            {{ weekdayLabel(day) }}
            <i v-if="view?.is_current_week && view?.today_weekday === day">今天</i>
          </button>
        </div>

        <p v-if="view && !view.in_semester" class="semester-warning">
          当前周（{{ weekRangeLabel }}）不在学期范围
          {{ shortDate(view.semester.start_date) }}—{{ shortDate(view.semester.end_date) }}
          内，课表可能为空，请在设置中调整学期起止日期。
        </p>

        <div v-if="viewError" class="inline-error" role="alert">
          <span>{{ viewError }}</span>
          <button type="button" class="btn ghost" @click="retryView">重试</button>
        </div>

        <div v-else-if="loadingView && !view" class="loading-view">正在加载课表…</div>

        <template v-else-if="view">
          <div v-if="!view.slots.length" class="view-empty">
            <h3>{{ scope === 'personal' ? '个人课表还是空的' : '这个范围暂时没有课程' }}</h3>
            <p v-if="scope === 'personal'">
              可能是还没有导入你的教师课表，或还没有在班级课表中认领早测 / 晚修。
            </p>
            <p v-else>请检查所选范围，或先导入对应课表。</p>
            <div class="empty-actions">
              <button
                v-if="scope === 'personal'"
                type="button"
                class="btn primary"
                @click="openImport('teacher')"
              >
                导入教师课表
              </button>
              <button
                v-if="scope === 'personal' && meta.classes.length"
                type="button"
                class="btn secondary"
                @click="switchToFirstClass"
              >
                查看授课班级
              </button>
              <button
                v-else
                type="button"
                class="btn secondary"
                @click="openImport('grade')"
              >
                导入年级课表
              </button>
            </div>
          </div>

          <TimetableWeekGrid
            v-else-if="scope !== 'grade'"
            :view="view"
            :scope="scope"
            :duty-busy-slot-id="dutyBusySlotId"
            @claim="handleClaim"
            @release="handleRelease"
          />

          <TimetableGradeGrid v-else :view="view" :selected-day="selectedDay" />
        </template>
      </section>
    </template>

    <TimetableImportModal
      v-if="importOpen"
      :meta="meta"
      :initial-kind="importInitialKind"
      @close="importOpen = false"
      @imported="handleImported"
    />
  </section>
</template>

<style scoped>
.timetable-page {
  min-width: 0;
}

.timetable-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 14px;
}

.top-left {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  min-width: 0;
}

.back-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 36px;
  padding: 6px 11px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.76);
  color: var(--color-ink-2);
  font-size: 14px;
  font-weight: 600;
  white-space: nowrap;
  flex: none;
  transition:
    background var(--motion-fast) var(--ease-out),
    border-color var(--motion-fast) var(--ease-out);
}

.back-btn:hover {
  border-color: #c9bda9;
  background: var(--color-card);
}

.title-block {
  min-width: 0;
}

.title-block h1 {
  font-family: var(--font-display);
  font-size: clamp(28px, 3vw, 36px);
  line-height: 1.15;
  letter-spacing: -0.03em;
}

.title-block .sub {
  max-width: 720px;
  margin-top: 5px;
  color: var(--color-muted);
  font-size: 15px;
  line-height: 1.55;
}

.top-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: none;
}

.btn {
  min-height: 38px;
  padding: 7px 14px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.9);
  color: var(--color-ink-2);
  font-size: 14.5px;
  font-weight: 600;
  line-height: 1.4;
  white-space: nowrap;
  transition:
    background var(--motion-fast) var(--ease-out),
    border-color var(--motion-fast) var(--ease-out),
    color var(--motion-fast) var(--ease-out);
}

.btn:hover:not(:disabled) {
  border-color: #c5b9a5;
  background: #fff;
}

.btn.primary {
  border-color: var(--color-primary);
  background: var(--color-primary);
  color: #fff;
}

.btn.primary:hover:not(:disabled) {
  border-color: var(--color-primary-2);
  background: var(--color-primary-2);
}

.btn.secondary {
  border-color: #cbb58b;
  background: #f7ecd8;
  color: #79531e;
}

.btn.secondary:hover:not(:disabled) {
  background: #f0dfc0;
}

.btn.ghost {
  background: transparent;
}

.btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.error-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
  padding: 9px 12px;
  border: 1px solid #e5c4bd;
  border-radius: 10px;
  background: var(--color-danger-soft);
  color: #7f3a31;
  font-size: 14px;
  line-height: 1.5;
}

.inline-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 18px 16px;
  border: 1px solid #e5c4bd;
  border-radius: var(--radius-md);
  background: var(--color-danger-soft);
  color: #7f3a31;
  font-size: 14.5px;
}

.loading-card,
.loading-view {
  padding: 36px 20px;
  border: 1px dashed var(--color-line);
  border-radius: var(--radius-md);
  color: var(--color-muted);
  font-size: 15px;
  text-align: center;
}

.empty-state {
  padding: 32px 24px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-lg);
  background: rgba(255, 253, 248, 0.86);
  box-shadow: 0 12px 32px rgba(23, 34, 31, 0.035);
  text-align: center;
}

.empty-icon {
  display: grid;
  place-items: center;
  width: 50px;
  height: 50px;
  margin: 0 auto 12px;
  border-radius: 15px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-family: var(--font-display);
  font-size: 22px;
  font-weight: 700;
}

.empty-state h2 {
  font-family: var(--font-display);
  font-size: 24px;
  line-height: 1.3;
}

.empty-state > p {
  max-width: 620px;
  margin: 9px auto 0;
  color: var(--color-muted);
  font-size: 15px;
  line-height: 1.65;
}

.empty-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 9px;
  margin-top: 16px;
}

.rule-list {
  display: inline-block;
  margin: 20px auto 0;
  padding-left: 19px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.75;
  text-align: left;
}

.today-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  margin-bottom: 12px;
  padding: 8px 12px;
  border: 1px solid var(--color-line);
  border-radius: 12px;
  background: rgba(255, 253, 248, 0.72);
  color: var(--color-ink-2);
  font-size: 14.5px;
  line-height: 1.5;
}

.today-pill {
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--color-primary);
  color: #fff;
  font-size: 12.5px;
  font-weight: 700;
}

.today-date {
  color: var(--color-muted);
  font-size: 13.5px;
}

.today-strip strong {
  font-size: 14.5px;
  font-weight: 700;
}

.today-next {
  margin-left: auto;
  color: var(--color-muted);
  font-size: 13.5px;
}

.timetable-card {
  padding: 16px 18px 18px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-lg);
  background: rgba(255, 253, 248, 0.86);
  box-shadow: 0 12px 32px rgba(23, 34, 31, 0.035);
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 11px;
}

.segmented {
  display: inline-flex;
  gap: 2px;
  padding: 3px;
  border: 1px solid var(--color-line);
  border-radius: 12px;
  background: rgba(236, 231, 220, 0.72);
}

.segmented button {
  min-height: 34px;
  padding: 6px 13px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: var(--color-muted);
  font-size: 14.5px;
  font-weight: 600;
  line-height: 1.4;
  transition:
    background var(--motion-fast) var(--ease-out),
    color var(--motion-fast) var(--ease-out),
    box-shadow var(--motion-fast) var(--ease-out);
}

.segmented button:hover:not(:disabled) {
  color: var(--color-ink);
}

.segmented button.active {
  background: var(--color-card);
  color: var(--color-primary);
  box-shadow: 0 2px 8px rgba(23, 34, 31, 0.08);
}

.segmented button:disabled {
  opacity: 0.6;
  cursor: wait;
}

.toolbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.context-select {
  width: min(220px, 100%);
  min-height: 38px;
  padding: 6px 10px;
  border: 1px solid #cfc4b0;
  border-radius: 10px;
  background: #fffdf8;
  color: var(--color-ink);
  font-size: 15px;
}

.personal-tag {
  display: inline-flex;
  align-items: center;
  padding: 6px 10px;
  border-radius: 10px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-size: 14px;
  font-weight: 600;
  line-height: 1.4;
  white-space: nowrap;
}

.week-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px 14px;
  flex-wrap: wrap;
  padding: 10px 0 12px;
  border-top: 1px solid var(--color-line-soft);
  border-bottom: 1px solid var(--color-line-soft);
  margin-bottom: 12px;
}

.week-nav {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.nav-arrow {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  padding: 0;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.9);
  color: var(--color-ink-2);
  font-size: 21px;
  line-height: 1;
}

.nav-arrow:hover:not(:disabled) {
  border-color: #c5b9a5;
  background: #fff;
}

.nav-arrow:disabled {
  opacity: 0.48;
  cursor: not-allowed;
}

.week-label {
  min-width: 112px;
  padding: 0 2px;
}

.week-label strong {
  display: block;
  font-size: 16px;
  line-height: 1.3;
}

.week-label span {
  display: block;
  margin-top: 1px;
  color: var(--color-muted);
  font-size: 12.5px;
  line-height: 1.3;
  white-space: nowrap;
}

.today-btn {
  min-height: 32px;
  padding: 4px 10px;
  border: 1px solid var(--color-line);
  border-radius: 9px;
  background: rgba(255, 253, 248, 0.9);
  color: var(--color-ink-2);
  font-size: 13.5px;
  font-weight: 600;
}

.today-btn:hover:not(:disabled) {
  background: #fff;
}

.week-state,
.updating-tag {
  padding: 3px 8px;
  border-radius: 999px;
  background: #ece5d8;
  color: #6e6558;
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.45;
  white-space: nowrap;
}

.week-state.current {
  background: var(--color-primary-soft);
  color: var(--color-primary);
}

.updating-tag {
  background: var(--color-accent-soft);
  color: #7f561e;
}

.summary-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.summary-chip {
  display: inline-flex;
  align-items: baseline;
  gap: 5px;
  padding: 4px 9px;
  border-radius: 999px;
  background: rgba(239, 234, 224, 0.78);
  line-height: 1.45;
  white-space: nowrap;
}

.summary-chip small {
  color: var(--color-muted);
  font-size: 12.5px;
}

.summary-chip strong {
  color: var(--color-ink);
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}

.grade-days {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  margin-bottom: 12px;
  padding: 7px 10px;
  border-radius: 12px;
  background: rgba(240, 235, 225, 0.58);
}

.day-label {
  margin-right: 3px;
  color: var(--color-muted);
  font-size: 13.5px;
  font-weight: 600;
}

.day-tab {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 30px;
  padding: 4px 11px;
  border: 1px solid transparent;
  border-radius: 9px;
  background: transparent;
  color: var(--color-muted);
  font-size: 14px;
  font-weight: 600;
  line-height: 1.4;
}

.day-tab:hover {
  background: rgba(255, 253, 248, 0.72);
  color: var(--color-ink);
}

.day-tab.active {
  border-color: var(--color-primary);
  background: var(--color-primary);
  color: #fff;
}

.day-tab i {
  padding: 1px 5px;
  border-radius: 999px;
  background: var(--color-accent-soft);
  color: #7f561e;
  font-size: 11px;
  font-style: normal;
  line-height: 1.4;
}

.day-tab.active i {
  background: rgba(255, 255, 255, 0.18);
  color: #fff;
}

.semester-warning {
  margin-bottom: 12px;
  padding: 8px 11px;
  border: 1px solid #e6d3b3;
  border-radius: 10px;
  background: #fcf4e5;
  color: #835b22;
  font-size: 13.5px;
  line-height: 1.5;
}

.view-empty {
  padding: 30px 18px;
  border: 1px dashed var(--color-line);
  border-radius: var(--radius-md);
  text-align: center;
}

.view-empty h3 {
  font-family: var(--font-display);
  font-size: 20px;
  line-height: 1.35;
}

.view-empty p {
  max-width: 560px;
  margin: 7px auto 0;
  color: var(--color-muted);
  font-size: 14.5px;
  line-height: 1.6;
}

@media (max-width: 900px) {
  .timetable-top {
    flex-direction: column;
    gap: 12px;
  }
  .top-actions {
    width: 100%;
    justify-content: flex-end;
  }
  .today-next {
    margin-left: 0;
  }
}

@media (max-width: 720px) {
  .top-left {
    flex-direction: column;
    gap: 10px;
  }
  .timetable-card {
    padding: 14px 12px 14px;
  }
  .week-bar {
    align-items: stretch;
    flex-direction: column;
  }
  .summary-chips {
    justify-content: flex-start;
  }
  .segmented {
    width: 100%;
  }
  .segmented button {
    flex: 1;
    padding-left: 6px;
    padding-right: 6px;
  }
  .toolbar-right {
    width: 100%;
  }
  .context-select,
  .personal-tag {
    width: 100%;
  }
}
</style>
