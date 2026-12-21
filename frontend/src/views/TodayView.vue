<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useMessage } from 'naive-ui'
import { useRouter } from 'vue-router'

import { ApiError } from '../api/client'
import {
  convertInbox,
  createInbox,
  createTodo,
  deleteInbox,
  deleteTodo,
  dismissNotificationToday,
  fetchTodayOverview,
  fetchWeatherLocations,
  fetchWeatherOverview,
  logWater,
  readNotification,
  refreshWeather,
  selectWeatherLocation,
  snoozeNotification,
  takeWellnessBreak,
  updateTodo,
  type InboxItem,
  type NotificationItem,
  type TodayOverview,
  type TodoItem,
  type WeatherLocations,
  type WeatherOverview,
  type WellnessToday,
  type WellnessSettings,
} from '../api/today'
import AppIcon from '../components/AppIcon.vue'
import WeeklyBriefModal from '../components/WeeklyBriefModal.vue'
import WellnessSettingsModal from '../components/WellnessSettingsModal.vue'
import { slotPeriodLabel, shortDate } from './timetable/timetable-utils'

type WeatherTab = 'hourly' | 'daily'
type WellnessAction = 'break' | 'water'
type NoticeAction = 'read' | 'snooze' | 'dismiss'

const router = useRouter()
const message = useMessage()

const overview = ref<TodayOverview | null>(null)
const loading = ref(true)
const loadError = ref('')

const weather = ref<WeatherOverview | null>(null)
const weatherLocations = ref<WeatherLocations | null>(null)
const weatherLoading = ref(true)
const weatherBusy = ref(false)
const weatherError = ref('')
const weatherTab = ref<WeatherTab>('hourly')
const selectedCityCode = ref('')

const todoTitle = ref('')
const todoPriority = ref<'normal' | 'high' | 'low'>('normal')
const todoBusy = ref(false)
const todoItemBusyId = ref<string | null>(null)

const inboxText = ref('')
const inboxBusy = ref(false)
const inboxItemBusyId = ref<string | null>(null)

const wellnessBusy = ref<WellnessAction | null>(null)
const noticeBusyId = ref<string | null>(null)

const settingsOpen = ref(false)
const briefOpen = ref(false)
const pendingDelete = ref('')
const clockTick = ref(Date.now())

let overviewTimer: number | undefined
let clockTimer: number | undefined
let pendingDeleteTimer: number | undefined

const minuteFormatter = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Shanghai',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
})

function resetClockTick(): void {
  clockTick.value = Date.now()
}

function nowShanghaiMinutes(): number {
  const parts = minuteFormatter.formatToParts(new Date())
  const hour = Number(parts.find((part) => part.type === 'hour')?.value ?? 0)
  const minute = Number(parts.find((part) => part.type === 'minute')?.value ?? 0)
  return hour * 60 + minute
}

function hmToMinutes(value: string): number {
  const [hour, minute] = value.split(':').map(Number)
  return (Number.isFinite(hour) ? hour : 0) * 60 + (Number.isFinite(minute) ? minute : 0)
}

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : '操作失败，请稍后重试'
}

function dueLabel(value: string): string {
  if (overview.value && value === overview.value.date) {
    return '今天'
  }
  const parts = value.split('-')
  if (parts.length !== 3) {
    return value
  }
  return `${Number(parts[1])}月${Number(parts[2])}日`
}

function formatMinutes(value: number): string {
  return String(Math.round(value))
}

function formatTemp(value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return '--'
  }
  return `${Math.round(value)}°`
}

function hourLabel(value: string): string {
  const match = value.match(/T(\d{2}:\d{2})/)
  return match ? match[1] : value
}

function weatherTimeLabel(value: string | null): string {
  if (!value) {
    return ''
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return ''
  }
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false })
}

const dateLabel = computed(() =>
  overview.value ? `${shortDate(overview.value.date)} ${overview.value.weekday_label}` : '',
)

const currentMinutes = computed(() => {
  void clockTick.value
  return nowShanghaiMinutes()
})

const timetable = computed(() => overview.value?.timetable ?? null)
const todaySlots = computed(() => timetable.value?.today_slots ?? [])
const currentSlot = computed(() => timetable.value?.current_slot ?? null)
const nextSlot = computed(() => timetable.value?.next_slot ?? null)
const heroSlot = computed(() => currentSlot.value ?? nextSlot.value)
const heroMode = computed<'current' | 'next' | 'empty'>(() => {
  if (currentSlot.value) {
    return 'current'
  }
  if (nextSlot.value) {
    return 'next'
  }
  return 'empty'
})
const heroPeriodLabel = computed(() => (heroSlot.value ? slotPeriodLabel(heroSlot.value) : ''))
const heroRemainingMinutes = computed(() => {
  const slot = currentSlot.value
  if (!slot) {
    return null
  }
  return Math.max(0, hmToMinutes(slot.end_time) - currentMinutes.value)
})
const nextCountdownMinutes = computed(() => {
  const slot = nextSlot.value
  if (!slot) {
    return null
  }
  return Math.max(0, hmToMinutes(slot.start_time) - currentMinutes.value)
})
const heroProgress = computed(() => {
  const slot = currentSlot.value
  if (!slot) {
    return 0
  }
  const total = Math.max(1, hmToMinutes(slot.end_time) - hmToMinutes(slot.start_time))
  const elapsed = Math.max(0, currentMinutes.value - hmToMinutes(slot.start_time))
  return Math.min(100, Math.max(0, Math.round((elapsed / total) * 100)))
})
const heroSubline = computed(() => {
  if (heroMode.value === 'current') {
    const remaining = heroRemainingMinutes.value ?? 0
    return remaining <= 1 ? '即将下课' : `还有 ${remaining} 分钟下课`
  }
  if (heroMode.value === 'next') {
    const countdown = nextCountdownMinutes.value ?? 0
    return countdown <= 0 ? '即将开始' : `还有 ${countdown} 分钟开始`
  }
  return timetable.value?.message ?? '今天没有课表安排'
})

const openTodos = computed(() => overview.value?.todos ?? [])
const inboxItems = computed(() => overview.value?.inbox ?? [])
const wellness = computed(() => overview.value?.wellness ?? null)
const sedentaryPct = computed(() => {
  const value = wellness.value
  if (!value) {
    return 0
  }
  return Math.min(
    100,
    Math.max(0, Math.round((value.sedentary.elapsed_minutes / Math.max(1, value.sedentary.target_minutes)) * 100)),
  )
})
const waterPct = computed(() => {
  const value = wellness.value
  if (!value) {
    return 0
  }
  return Math.min(
    100,
    Math.max(0, Math.round((value.water.elapsed_minutes / Math.max(1, value.water.target_minutes)) * 100)),
  )
})
const wellnessStateText = computed(() => {
  const value = wellness.value
  if (!value) {
    return ''
  }
  if (value.suppressed) {
    return value.suppression_reason
  }
  if (!value.is_active) {
    return '当前未检测到活跃使用，操作页面后开始计时'
  }
  if (value.active_minutes >= 1) {
    return `已活跃 ${Math.round(value.active_minutes)} 分钟`
  }
  return '已开始记录今日活跃时长'
})
const primaryNotice = computed<NotificationItem | null>(() => wellness.value?.notices?.[0] ?? null)

const weatherIcon = computed(() => weather.value?.current?.icon ?? 'cloud')
const weatherLocationName = computed(() => {
  if (weather.value?.location?.city_name) {
    return weather.value.location.city_name
  }
  return (
    weatherLocations.value?.cities.find((city) => city.city_code === selectedCityCode.value)?.city_name ??
    '天气'
  )
})
const weatherCityOptions = computed(() => weatherLocations.value?.cities ?? [])
const weatherHourly = computed(() => weather.value?.hourly.slice(0, 4) ?? [])
const weatherDaily = computed(() => weather.value?.daily.slice(0, 4) ?? [])
const weatherAlert = computed(() => weather.value?.alerts?.[0] ?? null)
const weatherSuggestion = computed(() => weather.value?.suggestions?.[0] ?? '')
const weatherSuggestionTitle = computed(() => weather.value?.suggestions?.join('；') ?? '')
const weatherUpdatedLabel = computed(() => {
  const value = weather.value
  if (!value?.fetched_at) {
    return ''
  }
  const time = weatherTimeLabel(value.fetched_at)
  if (!time) {
    return ''
  }
  return value.is_stale ? `缓存 ${time}` : `更新 ${time}`
})

async function loadOverview(silent = false): Promise<void> {
  if (!silent) {
    loading.value = !overview.value
    loadError.value = ''
  }
  try {
    overview.value = await fetchTodayOverview()
    loadError.value = ''
  } catch (error) {
    if (!silent || !overview.value) {
      loadError.value = errorMessage(error)
    }
  } finally {
    loading.value = false
  }
}

async function loadWeather(): Promise<void> {
  weatherLoading.value = !weather.value
  try {
    weather.value = await fetchWeatherOverview()
    weatherError.value = ''
    if (weather.value.location?.city_code) {
      selectedCityCode.value = weather.value.location.city_code
    }
  } catch (error) {
    weatherError.value = errorMessage(error)
  } finally {
    weatherLoading.value = false
  }
}

async function loadWeatherLocations(): Promise<void> {
  try {
    const data = await fetchWeatherLocations()
    weatherLocations.value = data
    if (!selectedCityCode.value) {
      selectedCityCode.value =
        data.locations.find((item) => item.is_default)?.city_code ??
        data.cities[0]?.city_code ??
        ''
    }
  } catch {
    // 城市列表失败时仍可使用默认城市天气
  }
}

async function initialize(): Promise<void> {
  void loadOverview()
  void loadWeather()
  void loadWeatherLocations()
}

function goTimetable(): void {
  void router.push({ name: 'teaching', query: { view: 'timetable' } })
}

function armDelete(key: string): boolean {
  if (pendingDelete.value === key) {
    pendingDelete.value = ''
    if (pendingDeleteTimer !== undefined) {
      window.clearTimeout(pendingDeleteTimer)
      pendingDeleteTimer = undefined
    }
    return true
  }
  pendingDelete.value = key
  if (pendingDeleteTimer !== undefined) {
    window.clearTimeout(pendingDeleteTimer)
  }
  pendingDeleteTimer = window.setTimeout(() => {
    pendingDelete.value = ''
    pendingDeleteTimer = undefined
  }, 3000)
  return false
}

async function handleAddTodo(): Promise<void> {
  const title = todoTitle.value.trim()
  if (!title) {
    message.info('先写下要做的事')
    return
  }
  if (todoBusy.value) {
    return
  }
  todoBusy.value = true
  try {
    await createTodo({ title, priority: todoPriority.value })
    todoTitle.value = ''
    todoPriority.value = 'normal'
    await loadOverview(true)
    message.success('已加入待办')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    todoBusy.value = false
  }
}

async function handleCompleteTodo(item: TodoItem): Promise<void> {
  if (todoItemBusyId.value) {
    return
  }
  todoItemBusyId.value = item.id
  try {
    await updateTodo(item.id, { status: 'done' })
    await loadOverview(true)
    message.success('已完成一项待办')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    todoItemBusyId.value = null
  }
}

async function handleDeleteTodo(item: TodoItem): Promise<void> {
  if (todoItemBusyId.value) {
    return
  }
  if (!armDelete(`todo:${item.id}`)) {
    return
  }
  todoItemBusyId.value = item.id
  try {
    await deleteTodo(item.id)
    await loadOverview(true)
    message.success('已删除待办')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    todoItemBusyId.value = null
  }
}

async function handleAddInbox(): Promise<void> {
  const content = inboxText.value.trim()
  if (!content) {
    message.info('先记下一句话')
    return
  }
  if (inboxBusy.value) {
    return
  }
  inboxBusy.value = true
  try {
    await createInbox(content)
    inboxText.value = ''
    await loadOverview(true)
    message.success('已记入收集箱')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    inboxBusy.value = false
  }
}

async function handleConvertInbox(item: InboxItem): Promise<void> {
  if (inboxItemBusyId.value) {
    return
  }
  inboxItemBusyId.value = item.id
  try {
    await convertInbox(item.id)
    await loadOverview(true)
    message.success('已转为待办')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    inboxItemBusyId.value = null
  }
}

async function handleDeleteInbox(item: InboxItem): Promise<void> {
  if (inboxItemBusyId.value) {
    return
  }
  if (!armDelete(`inbox:${item.id}`)) {
    return
  }
  inboxItemBusyId.value = item.id
  try {
    await deleteInbox(item.id)
    await loadOverview(true)
    message.success('已删除收集')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    inboxItemBusyId.value = null
  }
}

async function handleWellnessAction(kind: WellnessAction): Promise<void> {
  if (wellnessBusy.value) {
    return
  }
  wellnessBusy.value = kind
  try {
    const data = kind === 'break' ? await takeWellnessBreak() : await logWater(250)
    if (overview.value) {
      overview.value.wellness = data
    }
    window.dispatchEvent(new CustomEvent('workbench:notifications-refresh'))
    message.success(kind === 'break' ? '已记录起身活动' : '已记录喝一杯水')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    wellnessBusy.value = null
  }
}

async function handleNoticeAction(action: NoticeAction, item: NotificationItem): Promise<void> {
  if (noticeBusyId.value) {
    return
  }
  noticeBusyId.value = item.id
  try {
    if (action === 'read') {
      await readNotification(item.id)
    } else if (action === 'snooze') {
      await snoozeNotification(item.id, 10)
    } else {
      await dismissNotificationToday(item.id)
    }
    await loadOverview(true)
    window.dispatchEvent(new CustomEvent('workbench:notifications-refresh'))
    if (action === 'snooze') {
      message.success('10 分钟后再提醒')
    } else if (action === 'dismiss') {
      message.success('今天不再提醒这一条')
    }
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    noticeBusyId.value = null
  }
}

function handleWellnessSaved(settings: WellnessSettings): void {
  settingsOpen.value = false
  if (overview.value) {
    overview.value.wellness.settings = settings
  }
  message.success('健康提醒设置已保存')
  void loadOverview(true)
}

async function handleWeatherRefresh(): Promise<void> {
  if (weatherBusy.value) {
    return
  }
  weatherBusy.value = true
  try {
    const data = await refreshWeather(weather.value?.location?.id ?? null)
    weather.value = data
    weatherError.value = ''
    if (data.location?.city_code) {
      selectedCityCode.value = data.location.city_code
    }
    if (data.is_stale) {
      message.info('网络不可用，已显示上次缓存')
    } else if (data.available) {
      message.success('天气已更新')
    }
  } catch (error) {
    weatherError.value = errorMessage(error)
    message.error(weatherError.value)
  } finally {
    weatherBusy.value = false
  }
}

async function handleCityChange(): Promise<void> {
  if (!selectedCityCode.value || weatherBusy.value) {
    return
  }
  weatherBusy.value = true
  weatherError.value = ''
  try {
    const location = await selectWeatherLocation(selectedCityCode.value, true)
    const data = await refreshWeather(location.id)
    weather.value = data
    if (data.location?.city_code) {
      selectedCityCode.value = data.location.city_code
    }
    message.success(`已切换到${location.city_name}`)
  } catch (error) {
    weatherError.value = errorMessage(error)
    message.error(weatherError.value)
  } finally {
    weatherBusy.value = false
  }
}

function handleHeartbeat(event: Event): void {
  const detail = (event as CustomEvent<WellnessToday>).detail
  if (detail && overview.value) {
    overview.value.wellness = detail
  }
}

function handleStatusRefresh(): void {
  void loadOverview(true)
}

onMounted(() => {
  window.addEventListener('workbench:heartbeat', handleHeartbeat)
  window.addEventListener('workbench:status-refresh', handleStatusRefresh)
  void initialize()
  overviewTimer = window.setInterval(() => {
    void loadOverview(true)
  }, 30_000)
  clockTimer = window.setInterval(() => {
    resetClockTick()
  }, 15_000)
})

onBeforeUnmount(() => {
  window.removeEventListener('workbench:heartbeat', handleHeartbeat)
  window.removeEventListener('workbench:status-refresh', handleStatusRefresh)
  if (overviewTimer !== undefined) {
    window.clearInterval(overviewTimer)
  }
  if (clockTimer !== undefined) {
    window.clearInterval(clockTimer)
  }
  if (pendingDeleteTimer !== undefined) {
    window.clearTimeout(pendingDeleteTimer)
  }
})
</script>

<template>
  <section class="workbench-page today-page">
    <header class="workbench-head today-head">
      <div>
        <p class="eyebrow">TODAY · 今日工作台</p>
        <h1>今日</h1>
        <p class="sub">
          {{ overview ? `${overview.greeting}。今天先做什么、有什么要注意，都在这一屏。` : '正在整理今天的安排…' }}
        </p>
      </div>
      <div class="head-side">
        <span class="date-pill">
          <AppIcon name="calendar" :size="15" />
          {{ dateLabel || '今天' }}
        </span>
        <span v-if="overview?.is_friday" class="friday-pill">周五 · 适合回看本周</span>
      </div>
    </header>

    <p v-if="loadError && !overview" class="today-error" role="alert">
      <span>{{ loadError }}</span>
      <button type="button" class="link-btn" @click="loadOverview()">重试</button>
    </p>

    <div v-else-if="loading && !overview" class="loading-today">正在整理今日待办、课表和提醒…</div>

    <div v-else-if="overview" class="today-grid">
      <article class="today-card hero-card" :class="`mode-${heroMode}`">
        <header class="card-head">
          <div class="card-title">
            <span class="card-icon">
              <AppIcon :name="heroMode === 'empty' ? 'calendar' : 'clock'" :size="17" />
            </span>
            <h2>{{ heroMode === 'current' ? '正在上课' : heroMode === 'next' ? '下一节课' : '今日课程' }}</h2>
          </div>
          <span v-if="heroSlot" class="chip accent">{{ heroPeriodLabel }}</span>
          <span v-else class="chip">课表</span>
        </header>

        <template v-if="heroSlot">
          <div class="hero-time">
            {{ heroSlot.start_time }}<span>—</span>{{ heroSlot.end_time }}
          </div>
          <h3 class="hero-lesson">
            {{ heroSlot.class_name }}<span>·</span>{{ heroSlot.subject_name }}
          </h3>
          <p class="hero-sub">
            {{ heroSubline }}
            <template v-if="heroSlot.room"> · {{ heroSlot.room }}</template>
            <template v-if="heroSlot.is_adjusted"> · {{ heroSlot.adjustment_label || '已调整' }}</template>
          </p>
          <div v-if="heroMode === 'current'" class="progress-track hero-progress" aria-label="课堂进度">
            <span :style="{ width: `${heroProgress}%` }"></span>
          </div>
        </template>
        <div v-else class="hero-empty">
          <strong>{{ timetable?.message || '今天没有课表安排' }}</strong>
          <p>可以到课表里查看本周，或导入年级课表与教师课表。</p>
        </div>

        <footer class="card-foot">
          <span class="foot-note">{{ overview.timetable.semester?.name ?? '课表未初始化' }}</span>
          <button type="button" class="link-btn" @click="goTimetable">打开课表 →</button>
        </footer>
      </article>

      <article class="today-card plan-card">
        <header class="card-head">
          <div class="card-title">
            <span class="card-icon"><AppIcon name="calendar" :size="17" /></span>
            <h2>今日实际安排</h2>
          </div>
          <span class="chip">{{ todaySlots.length }} 节</span>
        </header>

        <div v-if="todaySlots.length" class="plan-list">
          <div
            v-for="slot in todaySlots"
            :key="slot.id"
            class="plan-row"
            :class="{ current: currentSlot?.id === slot.id, adjusted: slot.is_adjusted }"
          >
            <span class="plan-time">
              {{ slot.start_time }}
              <small>{{ slot.end_time }}</small>
            </span>
            <span class="period-chip">{{ slotPeriodLabel(slot) }}</span>
            <span class="plan-main">
              <strong>{{ slot.class_name }}</strong>
              <small>
                {{ slot.subject_name }}
                <em v-if="slot.is_adjusted" class="adjust-tag">
                  · {{ slot.adjustment_label || '已调整' }}
                </em>
              </small>
            </span>
            <span v-if="currentSlot?.id === slot.id" class="now-dot">进行中</span>
          </div>
        </div>
        <div v-else class="card-empty">
          <strong>{{ overview.timetable.message }}</strong>
          <p>今天的个人课表为空。</p>
        </div>

        <footer class="card-foot">
          <span class="foot-note">早测 07:10 · 晚修 19:00</span>
          <button type="button" class="link-btn" @click="goTimetable">查看周课表 →</button>
        </footer>
      </article>

      <article class="today-card weather-card">
        <header class="card-head">
          <div class="card-title">
            <span class="card-icon"><AppIcon :name="weatherIcon" :size="17" /></span>
            <h2>天气</h2>
          </div>
          <div class="weather-tools">
            <select
              v-if="weatherCityOptions.length"
              v-model="selectedCityCode"
              class="city-select"
              aria-label="选择城市"
              :disabled="weatherBusy"
              @change="handleCityChange"
            >
              <option v-for="city in weatherCityOptions" :key="city.city_code" :value="city.city_code">
                {{ city.city_name }}
              </option>
            </select>
            <button
              type="button"
              class="icon-btn"
              aria-label="刷新天气"
              title="刷新天气"
              :disabled="weatherBusy || weatherLoading"
              @click="handleWeatherRefresh"
            >
              <AppIcon name="refresh" :size="15" />
            </button>
          </div>
        </header>

        <div v-if="weatherLoading && !weather" class="card-empty compact">正在获取天气…</div>
        <template v-else-if="weather && weather.available && weather.current">
          <div class="weather-now">
            <span class="weather-main-icon"><AppIcon :name="weatherIcon" :size="34" /></span>
            <div class="weather-temp">
              <strong>{{ formatTemp(weather.current.temperature) }}</strong>
              <span>{{ weather.current.weather_label }}</span>
            </div>
            <div class="weather-range">
              <strong>{{ formatTemp(weather.current.high) }}</strong>
              <span>/ {{ formatTemp(weather.current.low) }}</span>
              <small>{{ weatherLocationName }}</small>
            </div>
          </div>

          <p v-if="weatherAlert" class="weather-alert" :class="{ high: weatherAlert.severity === 'high' }">
            <AppIcon name="alert" :size="14" />
            <span>{{ weatherAlert.title }}</span>
          </p>

          <div class="weather-tabs" role="tablist" aria-label="天气预报">
            <button
              type="button"
              role="tab"
              :aria-selected="weatherTab === 'hourly'"
              :class="{ active: weatherTab === 'hourly' }"
              @click="weatherTab = 'hourly'"
            >
              24 小时
            </button>
            <button
              type="button"
              role="tab"
              :aria-selected="weatherTab === 'daily'"
              :class="{ active: weatherTab === 'daily' }"
              @click="weatherTab = 'daily'"
            >
              7 天
            </button>
          </div>

          <div v-if="weatherTab === 'hourly'" class="forecast-row">
            <div v-for="hour in weatherHourly" :key="hour.time" class="forecast-cell">
              <small>{{ hourLabel(hour.time) }}</small>
              <AppIcon :name="hour.icon" :size="17" />
              <strong>{{ formatTemp(hour.temperature) }}</strong>
            </div>
          </div>
          <div v-else class="forecast-row">
            <div v-for="day in weatherDaily" :key="day.date" class="forecast-cell">
              <small>{{ day.weekday }}</small>
              <AppIcon :name="day.icon" :size="17" />
              <strong>{{ formatTemp(day.temp_max) }}/{{ formatTemp(day.temp_min) }}</strong>
            </div>
          </div>

          <div class="weather-foot">
            <span class="weather-tip" :title="weatherSuggestionTitle">
              {{ weatherSuggestion || '天气较平稳' }}
            </span>
            <span class="weather-updated">{{ weatherUpdatedLabel }}</span>
          </div>
          <p v-if="weather.is_stale" class="weather-stale">{{ weather.message }}</p>
        </template>
        <div v-else class="card-empty compact">
          <strong>{{ weather?.message || weatherError || '天气暂时无法获取' }}</strong>
          <button type="button" class="link-btn" @click="handleWeatherRefresh">重试</button>
        </div>
        <p v-if="weatherError && weather" class="weather-stale">{{ weatherError }}</p>
      </article>

      <article class="today-card todo-card">
        <header class="card-head">
          <div class="card-title">
            <span class="card-icon"><AppIcon name="check" :size="17" /></span>
            <h2>待办</h2>
          </div>
          <span class="chip">
            {{ overview.todos_open_count }} 项待办<template v-if="overview.todos_done_count"> · 已完成 {{ overview.todos_done_count }}</template>
          </span>
        </header>

        <form class="quick-form" @submit.prevent="handleAddTodo">
          <input
            v-model="todoTitle"
            type="text"
            maxlength="200"
            placeholder="添加一件今天要完成的事"
            aria-label="新待办"
          />
          <select v-model="todoPriority" aria-label="待办优先级">
            <option value="normal">普通</option>
            <option value="high">重要</option>
            <option value="low">稍后</option>
          </select>
          <button type="submit" class="mini-primary" :disabled="todoBusy">添加</button>
        </form>

        <div v-if="openTodos.length" class="todo-list">
          <div v-for="todo in openTodos" :key="todo.id" class="todo-row">
            <button
              type="button"
              class="check-btn"
              :aria-label="`完成：${todo.title}`"
              :disabled="todoItemBusyId === todo.id"
              @click="handleCompleteTodo(todo)"
            >
              <AppIcon name="check" :size="14" />
            </button>
            <span class="todo-title" :title="todo.title">{{ todo.title }}</span>
            <span v-if="todo.priority === 'high'" class="prio-chip">重要</span>
            <span v-if="todo.due_date" class="due-chip">{{ dueLabel(todo.due_date) }}</span>
            <button
              type="button"
              class="row-action danger"
              :class="{ confirming: pendingDelete === `todo:${todo.id}` }"
              :disabled="todoItemBusyId === todo.id"
              :title="pendingDelete === `todo:${todo.id}` ? '再点一次确认删除' : '删除待办'"
              @click="handleDeleteTodo(todo)"
            >
              <template v-if="pendingDelete === `todo:${todo.id}`">确认</template>
              <AppIcon v-else name="trash" :size="14" />
            </button>
          </div>
        </div>
        <div v-else class="card-empty compact">
          <span>今天还没有待办，想到就写一条。</span>
        </div>

        <footer class="card-foot">
          <span class="foot-note">已勾选会自动归档</span>
        </footer>
      </article>

      <article class="today-card health-card">
        <header class="card-head">
          <div class="card-title">
            <span class="card-icon"><AppIcon name="activity" :size="17" /></span>
            <h2>健康提醒</h2>
          </div>
          <button type="button" class="text-icon-btn" @click="settingsOpen = true">
            <AppIcon name="settings" :size="15" />
            <span>设置</span>
          </button>
        </header>

        <p class="health-status" :class="{ muted: !overview.wellness.is_active || overview.wellness.suppressed }">
          <span class="health-dot"></span>
          {{ wellnessStateText }}
        </p>

        <div class="metric-row">
          <div class="metric-head">
            <span>久坐</span>
            <strong>
              {{ formatMinutes(overview.wellness.sedentary.elapsed_minutes) }} /
              {{ overview.wellness.sedentary.target_minutes }} 分钟
            </strong>
          </div>
          <div class="progress-track">
            <span :style="{ width: `${sedentaryPct}%` }"></span>
          </div>
        </div>

        <div class="metric-row">
          <div class="metric-head">
            <span>喝水</span>
            <strong>
              {{ formatMinutes(overview.wellness.water.elapsed_minutes) }} /
              {{ overview.wellness.water.target_minutes }} 分钟 · {{ overview.wellness.water.count_today }}/{{ overview.wellness.water.max_per_day }} 杯
            </strong>
          </div>
          <div class="progress-track water">
            <span :style="{ width: `${waterPct}%` }"></span>
          </div>
        </div>

        <div class="health-actions">
          <button
            type="button"
            class="soft-btn"
            :disabled="wellnessBusy !== null"
            @click="handleWellnessAction('break')"
          >
            {{ wellnessBusy === 'break' ? '记录中…' : '我起身了' }}
          </button>
          <button
            type="button"
            class="soft-btn water"
            :disabled="wellnessBusy !== null"
            @click="handleWellnessAction('water')"
          >
            {{ wellnessBusy === 'water' ? '记录中…' : '喝一杯' }}
          </button>
          <span v-if="overview.wellness.queued_count > 0" class="queue-chip">
            静默 {{ overview.wellness.queued_count }}
          </span>
        </div>

        <div v-if="primaryNotice" class="wellness-notice">
          <div class="notice-line">
            <AppIcon name="alert" :size="14" />
            <strong>{{ primaryNotice.title }}</strong>
          </div>
          <div class="notice-actions">
            <button
              type="button"
              :disabled="noticeBusyId === primaryNotice.id"
              @click="handleNoticeAction('read', primaryNotice)"
            >
              知道了
            </button>
            <button
              type="button"
              :disabled="noticeBusyId === primaryNotice.id"
              @click="handleNoticeAction('snooze', primaryNotice)"
            >
              稍后 10 分钟
            </button>
            <button
              type="button"
              :disabled="noticeBusyId === primaryNotice.id"
              @click="handleNoticeAction('dismiss', primaryNotice)"
            >
              今天关闭
            </button>
          </div>
        </div>
      </article>

      <div class="side-stack">
        <article class="today-card inbox-card">
          <header class="card-head">
            <div class="card-title">
              <span class="card-icon"><AppIcon name="inbox" :size="17" /></span>
              <h2>收集箱</h2>
            </div>
            <span class="chip">{{ overview.inbox_count }}</span>
          </header>

          <form class="quick-form inbox-form" @submit.prevent="handleAddInbox">
            <input
              v-model="inboxText"
              type="text"
              maxlength="1000"
              placeholder="随手记一句，稍后再整理"
              aria-label="收集箱内容"
            />
            <button type="submit" class="mini-primary" :disabled="inboxBusy">记下</button>
          </form>

          <div v-if="inboxItems.length" class="inbox-list">
            <div v-for="item in inboxItems" :key="item.id" class="inbox-row">
              <span class="inbox-text" :title="item.content">{{ item.content }}</span>
              <button
                type="button"
                class="mini-text"
                :disabled="inboxItemBusyId === item.id"
                @click="handleConvertInbox(item)"
              >
                转待办
              </button>
              <button
                type="button"
                class="row-action danger"
                :class="{ confirming: pendingDelete === `inbox:${item.id}` }"
                :disabled="inboxItemBusyId === item.id"
                :title="pendingDelete === `inbox:${item.id}` ? '再点一次确认删除' : '删除收集'"
                @click="handleDeleteInbox(item)"
              >
                <template v-if="pendingDelete === `inbox:${item.id}`">确认</template>
                <AppIcon v-else name="trash" :size="14" />
              </button>
            </div>
          </div>
          <div v-else class="card-empty compact">
            <span>想到什么先记在这里。</span>
          </div>
        </article>

        <article class="today-card brief-card" :class="{ friday: overview.is_friday }">
          <div class="brief-copy">
            <span class="brief-kicker">
              <AppIcon name="document" :size="15" />
              {{ overview.weekly_brief_label }}
            </span>
            <p>{{ overview.is_friday ? '周五了，汇总本周的 5 件事。' : '随时汇总本周真实记录，作为总结素材。' }}</p>
          </div>
          <button type="button" class="mini-primary brief-btn" @click="briefOpen = true">生成简报</button>
        </article>
      </div>
    </div>

    <WellnessSettingsModal
      v-if="settingsOpen && overview"
      :settings="overview.wellness.settings"
      @close="settingsOpen = false"
      @saved="handleWellnessSaved"
    />
    <WeeklyBriefModal v-if="briefOpen" @close="briefOpen = false" />
  </section>
</template>

<style scoped>
.today-page {
  min-width: 0;
}

.today-head {
  align-items: flex-end;
  margin-bottom: 12px;
}

.today-head .sub {
  margin-top: 6px;
}

.head-side {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
  flex: none;
}

.date-pill,
.friday-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.76);
  color: var(--color-ink-2);
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.45;
  white-space: nowrap;
}

.friday-pill {
  border-color: #dfc8a1;
  background: #f7ecd8;
  color: #7c551f;
}

.today-grid {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 14px;
  align-items: stretch;
}

.today-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 236px;
  padding: 14px 16px 12px;
  border: 1px solid var(--color-line);
  border-radius: 20px;
  background: rgba(255, 253, 248, 0.88);
  box-shadow: 0 12px 32px rgba(23, 34, 31, 0.035);
  overflow: hidden;
}

.hero-card,
.plan-card,
.weather-card,
.todo-card,
.health-card {
  grid-column: span 4;
}

.hero-card {
  border-color: #d8c5a3;
  background: linear-gradient(150deg, rgba(255, 253, 248, 0.98), rgba(246, 235, 216, 0.8));
}

.weather-card {
  border-color: #cbd9e3;
  background: linear-gradient(150deg, rgba(243, 247, 250, 0.97), rgba(224, 233, 239, 0.9));
}

.weather-card .card-icon {
  background: rgba(62, 99, 125, 0.13);
  color: var(--color-weather-ink);
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.card-title h2 {
  color: var(--color-ink);
  font-size: 16.5px;
  line-height: 1.35;
  font-weight: 700;
  letter-spacing: -0.01em;
  white-space: nowrap;
}

.card-icon {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 9px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  flex: none;
}

.chip,
.period-chip,
.prio-chip,
.due-chip,
.queue-chip {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.45;
  white-space: nowrap;
}

.chip {
  background: #ece6da;
  color: #6c6457;
}

.chip.accent {
  background: var(--color-accent-soft);
  color: #7c551f;
}

.hero-time {
  display: flex;
  align-items: baseline;
  gap: 7px;
  color: var(--color-ink);
  font-size: 29px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.03em;
  line-height: 1.12;
}

.hero-time span {
  color: var(--color-muted-2);
  font-size: 20px;
  font-weight: 500;
}

.hero-lesson {
  margin-top: 7px;
  color: var(--color-ink);
  font-size: 20px;
  font-weight: 700;
  line-height: 1.32;
  letter-spacing: -0.01em;
}

.hero-lesson span {
  margin: 0 5px;
  color: var(--color-muted-2);
  font-weight: 400;
}

.hero-sub {
  margin-top: 5px;
  color: var(--color-muted);
  font-size: 14.5px;
  line-height: 1.5;
}

.hero-progress {
  margin-top: auto;
}

.hero-empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 4px;
}

.hero-empty strong {
  font-size: 18px;
  line-height: 1.4;
}

.hero-empty p {
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.55;
}

.progress-track {
  height: 7px;
  border-radius: 999px;
  background: #e7e0d4;
  overflow: hidden;
}

.progress-track span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--color-primary), var(--color-primary-2));
  transition: width 400ms var(--ease-out);
}

.progress-track.water {
  background: #dce7ee;
}

.progress-track.water span {
  background: linear-gradient(90deg, #4d7f9f, #75a4bf);
}

.card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: auto;
  padding-top: 9px;
  border-top: 1px solid var(--color-line-soft);
}

.foot-note {
  min-width: 0;
  overflow: hidden;
  color: var(--color-muted-2);
  font-size: 12.5px;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.link-btn {
  padding: 3px 2px;
  border: 0;
  background: transparent;
  color: var(--color-primary);
  font-size: 13.5px;
  font-weight: 700;
  line-height: 1.4;
  white-space: nowrap;
  flex: none;
}

.link-btn:hover {
  color: var(--color-primary-2);
}

.plan-list,
.todo-list,
.inbox-list {
  overflow-y: auto;
  scrollbar-width: thin;
}

.plan-list {
  max-height: 142px;
  margin-right: -3px;
  padding-right: 3px;
}

.plan-row {
  display: grid;
  grid-template-columns: 52px auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 7px;
  padding: 5px 4px;
  border-radius: 9px;
}

.plan-row.current {
  background: rgba(31, 91, 82, 0.08);
}

.plan-row.adjusted {
  background: rgba(185, 122, 46, 0.09);
}

.plan-row.current.adjusted {
  background: linear-gradient(90deg, rgba(31, 91, 82, 0.1), rgba(185, 122, 46, 0.12));
}

.plan-time {
  display: flex;
  flex-direction: column;
  color: var(--color-ink-2);
  font-size: 13.5px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  line-height: 1.3;
}

.plan-time small {
  color: var(--color-muted-2);
  font-size: 11.5px;
  font-weight: 500;
}

.period-chip {
  padding: 1px 6px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-size: 11.5px;
}

.plan-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.35;
}

.plan-main strong,
.plan-main small {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.plan-main strong {
  font-size: 14px;
}

.plan-main small {
  color: var(--color-muted);
  font-size: 12.5px;
}

.adjust-tag {
  color: #8a5a1f;
  font-style: normal;
  font-weight: 700;
}

.now-dot {
  color: var(--color-primary);
  font-size: 11.5px;
  font-weight: 700;
  white-space: nowrap;
}

.card-empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 4px;
  padding: 8px 2px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.55;
}

.card-empty strong {
  color: var(--color-ink-2);
  font-size: 15px;
}

.card-empty.compact {
  padding: 10px 2px;
  font-size: 13.5px;
}

.weather-tools {
  display: flex;
  align-items: center;
  gap: 4px;
}

.city-select {
  max-width: 78px;
  min-height: 28px;
  padding: 3px 5px;
  border: 1px solid #bccdd9;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.72);
  color: var(--color-weather-ink);
  font-size: 12.5px;
  font-weight: 600;
}

.icon-btn {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  padding: 0;
  border: 1px solid #bccdd9;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.62);
  color: var(--color-weather-ink);
}

.icon-btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.92);
}

.icon-btn:disabled {
  opacity: 0.55;
  cursor: wait;
}

.weather-now {
  display: flex;
  align-items: center;
  gap: 9px;
}

.weather-main-icon {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  border-radius: 14px;
  background: rgba(62, 99, 125, 0.13);
  color: var(--color-weather-ink);
  flex: none;
}

.weather-temp {
  display: flex;
  align-items: baseline;
  gap: 5px;
  min-width: 0;
}

.weather-temp strong {
  color: #294b62;
  font-size: 32px;
  font-weight: 700;
  letter-spacing: -0.04em;
  line-height: 1;
}

.weather-temp span {
  color: #446a84;
  font-size: 14px;
  font-weight: 600;
}

.weather-range {
  margin-left: auto;
  line-height: 1.35;
  text-align: right;
  flex: none;
}

.weather-range strong {
  color: #294b62;
  font-size: 15px;
}

.weather-range span {
  color: #638095;
  font-size: 13px;
}

.weather-range small {
  display: block;
  color: #678396;
  font-size: 12px;
}

.weather-alert {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-top: 7px;
  padding: 4px 7px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.64);
  color: #556d7e;
  font-size: 12.5px;
  line-height: 1.4;
}

.weather-alert span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.weather-alert.high {
  background: rgba(249, 229, 224, 0.8);
  color: #8d4035;
}

.weather-tabs {
  display: flex;
  gap: 3px;
  width: fit-content;
  margin-top: 7px;
  padding: 2px;
  border-radius: 9px;
  background: rgba(203, 217, 227, 0.48);
}

.weather-tabs button {
  min-height: 25px;
  padding: 2px 9px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: #557489;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.4;
}

.weather-tabs button.active {
  background: rgba(255, 255, 255, 0.9);
  color: #2d526a;
  box-shadow: 0 1px 4px rgba(40, 70, 90, 0.12);
}

.forecast-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 5px;
  margin-top: 6px;
}

.forecast-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 4px 2px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.52);
  color: #31566e;
}

.forecast-cell small {
  color: #648095;
  font-size: 11.5px;
}

.forecast-cell strong {
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
}

.weather-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-top: auto;
  padding-top: 7px;
  border-top: 1px solid rgba(188, 205, 217, 0.6);
}

.weather-tip {
  min-width: 0;
  overflow: hidden;
  color: #385c73;
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.weather-updated {
  color: #7791a2;
  font-size: 11.5px;
  white-space: nowrap;
  flex: none;
}

.weather-stale {
  margin-top: 4px;
  color: #8c5a2f;
  font-size: 11.5px;
  line-height: 1.4;
}

.quick-form {
  display: flex;
  align-items: center;
  gap: 6px;
}

.quick-form input {
  flex: 1;
  min-width: 0;
  min-height: 34px;
  padding: 6px 10px;
  border: 1px solid #d5cab8;
  border-radius: 9px;
  background: #fffdf8;
  color: var(--color-ink);
  font-size: 14px;
}

.quick-form input::placeholder {
  color: var(--color-muted-2);
}

.quick-form select {
  min-height: 34px;
  padding: 4px 5px;
  border: 1px solid #d5cab8;
  border-radius: 9px;
  background: #fffdf8;
  color: var(--color-ink-2);
  font-size: 13px;
}

.mini-primary {
  min-height: 34px;
  padding: 6px 10px;
  border: 1px solid var(--color-primary);
  border-radius: 9px;
  background: var(--color-primary);
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  line-height: 1.35;
  white-space: nowrap;
  flex: none;
}

.mini-primary:hover:not(:disabled) {
  border-color: var(--color-primary-2);
  background: var(--color-primary-2);
}

.mini-primary:disabled {
  opacity: 0.55;
  cursor: wait;
}

.todo-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 112px;
  margin-top: 7px;
  margin-right: -3px;
  padding-right: 3px;
}

.todo-row {
  display: flex;
  align-items: center;
  gap: 6px;
  min-height: 30px;
  padding: 2px 2px;
  border-bottom: 1px solid rgba(222, 215, 202, 0.55);
}

.todo-row:last-child {
  border-bottom: 0;
}

.check-btn {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  padding: 0;
  border: 1.5px solid #b9c9c2;
  border-radius: 7px;
  background: #fffdf8;
  color: transparent;
  flex: none;
  transition:
    background var(--motion-fast) var(--ease-out),
    border-color var(--motion-fast) var(--ease-out),
    color var(--motion-fast) var(--ease-out);
}

.check-btn:hover:not(:disabled) {
  border-color: var(--color-primary-2);
  background: var(--color-primary-soft);
  color: var(--color-primary);
}

.check-btn:disabled {
  opacity: 0.55;
  cursor: wait;
}

.todo-title {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  color: var(--color-ink);
  font-size: 14px;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prio-chip {
  background: var(--color-danger-soft);
  color: #8b3e33;
}

.due-chip {
  background: #ece6da;
  color: #6c6457;
}

.row-action {
  display: grid;
  place-items: center;
  min-width: 24px;
  height: 24px;
  padding: 0 4px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--color-muted-2);
  font-size: 11.5px;
  font-weight: 700;
  flex: none;
}

.row-action.danger:hover:not(:disabled) {
  background: #f4e6e1;
  color: #8b3e33;
}

.row-action.confirming {
  width: auto;
  padding: 0 6px;
  background: var(--color-danger-soft);
  color: #8b3e33;
}

.row-action:disabled {
  opacity: 0.5;
  cursor: wait;
}

.text-icon-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 7px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--color-muted);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.4;
}

.text-icon-btn:hover {
  background: #ece6da;
  color: var(--color-ink-2);
}

.health-status {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
  color: var(--color-primary);
  font-size: 13.5px;
  line-height: 1.4;
}

.health-status.muted {
  color: var(--color-muted);
}

.health-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
  flex: none;
}

.metric-row + .metric-row {
  margin-top: 8px;
}

.metric-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 4px;
  font-size: 13px;
  line-height: 1.4;
}

.metric-head span {
  color: var(--color-muted);
  font-weight: 600;
  flex: none;
}

.metric-head strong {
  min-width: 0;
  overflow: hidden;
  color: var(--color-ink-2);
  font-size: 12.5px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.health-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
}

.soft-btn {
  flex: 1;
  min-height: 33px;
  padding: 5px 6px;
  border: 1px solid #c7d9d2;
  border-radius: 9px;
  background: #eef5f2;
  color: var(--color-primary);
  font-size: 13.5px;
  font-weight: 700;
  line-height: 1.35;
  white-space: nowrap;
}

.soft-btn.water {
  border-color: #c6d9e4;
  background: #edf4f8;
  color: #3e637d;
}

.soft-btn:hover:not(:disabled) {
  filter: brightness(0.985);
}

.soft-btn:disabled {
  opacity: 0.55;
  cursor: wait;
}

.health-actions .queue-chip {
  background: var(--color-accent-soft);
  color: #7c551f;
}

.wellness-notice {
  margin-top: 8px;
  padding: 7px 9px;
  border: 1px solid #e5cfae;
  border-radius: 9px;
  background: #fbf3e4;
}

.notice-line {
  display: flex;
  align-items: center;
  gap: 5px;
  color: #7d571f;
  font-size: 12.5px;
  line-height: 1.4;
}

.notice-line strong {
  overflow: hidden;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.notice-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 5px;
}

.notice-actions button {
  min-height: 25px;
  padding: 2px 7px;
  border: 1px solid #dec7a3;
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.68);
  color: #78531e;
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.4;
  white-space: nowrap;
}

.notice-actions button:hover:not(:disabled) {
  background: #fff;
}

.notice-actions button:disabled {
  opacity: 0.5;
  cursor: wait;
}

.side-stack {
  grid-column: span 4;
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
  min-height: 236px;
}

.inbox-card {
  flex: 1;
  min-height: 0;
}

.inbox-form {
  gap: 5px;
}

.inbox-list {
  margin-top: 6px;
  max-height: 68px;
  margin-right: -3px;
  padding-right: 3px;
}

.inbox-row {
  display: flex;
  align-items: center;
  gap: 5px;
  min-height: 30px;
  padding: 2px 0;
}

.inbox-text {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  color: var(--color-ink-2);
  font-size: 13.5px;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mini-text {
  min-height: 26px;
  padding: 2px 6px;
  border: 1px solid var(--color-line);
  border-radius: 7px;
  background: #fffdf8;
  color: var(--color-primary);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.4;
  white-space: nowrap;
  flex: none;
}

.mini-text:hover:not(:disabled) {
  border-color: #c5b9a5;
  background: #fff;
}

.mini-text:disabled {
  opacity: 0.5;
  cursor: wait;
}

.brief-card {
  flex: none;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-height: 0;
  padding: 11px 14px;
}

.brief-card.friday {
  border-color: #dbc39a;
  background: linear-gradient(150deg, rgba(255, 250, 240, 0.98), rgba(244, 229, 203, 0.86));
}

.brief-copy {
  min-width: 0;
}

.brief-kicker {
  display: flex;
  align-items: center;
  gap: 5px;
  color: #7c551f;
  font-size: 12.5px;
  font-weight: 700;
  line-height: 1.4;
}

.brief-copy p {
  margin-top: 3px;
  color: var(--color-muted);
  font-size: 12.5px;
  line-height: 1.45;
}

.brief-btn {
  min-height: 32px;
  padding: 5px 9px;
  font-size: 12.5px;
}

.loading-today,
.today-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 240px;
  padding: 20px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-lg);
  background: rgba(255, 253, 248, 0.8);
  color: var(--color-muted);
  font-size: 15px;
  text-align: center;
}

.today-error {
  min-height: 0;
  border-color: #e5c4bd;
  background: var(--color-danger-soft);
  color: #813c31;
  text-align: left;
}

@media (max-width: 1180px) {
  .today-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .hero-card {
    grid-column: span 2;
  }
  .hero-card,
  .plan-card,
  .weather-card,
  .todo-card,
  .health-card,
  .side-stack {
    grid-column: span 1;
  }
  .hero-card {
    grid-column: span 2;
  }
}

@media (max-width: 760px) {
  .today-head {
    align-items: flex-start;
    flex-direction: column;
    gap: 10px;
  }
  .head-side {
    justify-content: flex-start;
  }
  .today-grid {
    grid-template-columns: 1fr;
  }
  .hero-card,
  .plan-card,
  .weather-card,
  .todo-card,
  .health-card,
  .side-stack {
    grid-column: span 1;
  }
  .today-card {
    min-height: 0;
  }
  .side-stack {
    min-height: 0;
  }
}
</style>
