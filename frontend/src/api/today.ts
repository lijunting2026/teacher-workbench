import { apiRequest } from './client'
import type { TimetableToday } from './timetable'

export interface StatusOption {
  code: string
  name: string
  group: string
  default_minutes: number | null
  silent: boolean
  pause_sedentary: boolean
  pause_all: boolean
  description: string
}

export interface StatusGroup {
  name: string
  options: StatusOption[]
}

export interface StatusCatalog {
  groups: StatusGroup[]
  auto_inference_note: string
}

export interface StatusCurrent {
  code: string
  name: string
  group: string
  source: 'auto' | 'manual' | string
  start_at: string
  end_at: string | null
  remaining_seconds: number | null
  linked_class_id: string | null
  linked_slot_id: string | null
  note: string
  suppress_reminders: boolean
  pause_sedentary: boolean
  silent: boolean
  pause_all: boolean
  message: string
  auto_code: string | null
  manual_active: boolean
}

export interface StatusSwitchPayload {
  status_type: string
  duration_minutes?: number | null
  note?: string | null
  linked_class_id?: string | null
}

export interface WellnessSettings {
  work_start: string
  work_end: string
  quiet_ranges: string[][]
  sedentary_minutes: number
  water_minutes: number
  max_water_per_day: number
  late_night_time: string
  late_night_hard_time: string
  weekend_mode: boolean
  sound_enabled: boolean
  updated_at?: string | null
}

export type WellnessSettingsUpdate = Partial<
  Pick<
    WellnessSettings,
    | 'work_start'
    | 'work_end'
    | 'quiet_ranges'
    | 'sedentary_minutes'
    | 'water_minutes'
    | 'max_water_per_day'
    | 'late_night_time'
    | 'late_night_hard_time'
    | 'weekend_mode'
    | 'sound_enabled'
  >
>

export interface WellnessProgress {
  elapsed_minutes: number
  target_minutes: number
  remaining_minutes: number
  due: boolean
  paused: boolean
  snoozed_until: string | null
  muted_today: boolean
}

export interface WaterProgress extends WellnessProgress {
  count_today: number
  max_per_day: number
}

export interface LateNightProgress {
  threshold: string
  hard_threshold: string
  due: boolean
  hard_due: boolean
  muted_today: boolean
  snoozed_until: string | null
}

export interface NotificationItem {
  id: string
  notify_type: string
  title: string
  body: string
  priority: 'high' | 'normal' | 'low' | string
  source: string
  status: 'unread' | 'read' | 'snoozed' | 'queued' | 'dismissed_today' | 'done' | string
  payload: Record<string, unknown>
  created_at: string
  snooze_until: string | null
  read_at: string | null
}

export interface NotificationList {
  items: NotificationItem[]
  unread_count: number
  queued_count: number
}

export interface WellnessToday {
  date: string
  now: string
  active_seconds: number
  active_minutes: number
  is_active: boolean
  sedentary: WellnessProgress
  water: WaterProgress
  late_night: LateNightProgress
  settings: WellnessSettings
  suppressed: boolean
  suppression_reason: string
  queued_count: number
  notices: NotificationItem[]
}

export interface WeatherLocation {
  id: string | null
  city_code: string
  city_name: string
  province: string
  latitude: number
  longitude: number
  is_default: boolean
  is_user_location?: boolean
}

export interface WeatherLocations {
  locations: WeatherLocation[]
  cities: WeatherLocation[]
}

export interface WeatherCurrent {
  temperature: number | null
  apparent_temperature: number | null
  humidity: number | null
  precipitation: number
  weather_code: number | null
  weather_label: string
  icon: string
  wind_speed: number | null
  is_day: boolean
  high: number | null
  low: number | null
}

export interface WeatherHour {
  time: string
  temperature: number | null
  precipitation_probability: number | null
  precipitation: number | null
  uv_index: number | null
  weather_code: number | null
  weather_label: string
  icon: string
}

export interface WeatherDay {
  date: string
  weekday: string
  weather_code: number | null
  weather_label: string
  icon: string
  temp_max: number | null
  temp_min: number | null
  precipitation_probability: number | null
  precipitation_sum: number | null
  uv_index_max: number | null
  sunrise: string | null
  sunset: string | null
  wind_speed_max: number | null
}

export interface WeatherAlert {
  alert_type: string
  severity: string
  title: string
  detail: string
  suggestion: string
}

export interface WeatherOverview {
  available: boolean
  message: string
  location: WeatherLocation | null
  provider: string
  fetched_at: string | null
  expires_at: string | null
  is_stale: boolean
  cache_available: boolean
  current: WeatherCurrent | null
  hourly: WeatherHour[]
  daily: WeatherDay[]
  alerts: WeatherAlert[]
  suggestions: string[]
  error: string | null
}

export interface TodoItem {
  id: string
  title: string
  note: string
  due_date: string | null
  priority: 'high' | 'normal' | 'low' | string
  status: 'open' | 'done' | string
  source: string
  completed_at: string | null
  created_at: string
  updated_at: string
}

export interface TodoList {
  items: TodoItem[]
  open_count: number
  done_count: number
}

export interface InboxItem {
  id: string
  content: string
  status: string
  created_at: string
  updated_at: string
}

export interface InboxList {
  items: InboxItem[]
  count: number
}

export interface InboxConvertResult {
  inbox_item: InboxItem
  todo: TodoItem
}

export interface TodayNotificationsSummary {
  unread_count: number
  queued_count: number
  items: NotificationItem[]
}

export interface TodayOverview {
  date: string
  weekday: number
  weekday_label: string
  now: string
  greeting: string
  timetable: TimetableToday
  status: StatusCurrent
  wellness: WellnessToday
  todos: TodoItem[]
  todos_open_count: number
  todos_done_count: number
  inbox: InboxItem[]
  inbox_count: number
  notifications: TodayNotificationsSummary
  is_friday: boolean
  weekly_brief_label: string
}

export interface WeeklyBriefSection {
  key: string
  title: string
  summary: string
  items: string[]
  count: number
}

export interface WeeklyBrief {
  week_start: string
  week_end: string
  week_number: number
  generated_at: string
  is_friday: boolean
  is_sufficient: boolean
  message: string
  sections: WeeklyBriefSection[]
  total_slots: number
  record_count: number
  summary_text: string
}

export function fetchStatusOptions(): Promise<StatusCatalog> {
  return apiRequest<StatusCatalog>('/status/options')
}

export function fetchCurrentStatus(): Promise<StatusCurrent> {
  return apiRequest<StatusCurrent>('/status/current')
}

export function switchStatus(payload: StatusSwitchPayload): Promise<StatusCurrent> {
  return apiRequest<StatusCurrent>('/status/switch', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function extendStatus(minutes = 10): Promise<StatusCurrent> {
  return apiRequest<StatusCurrent>('/status/extend', {
    method: 'POST',
    body: JSON.stringify({ minutes }),
  })
}

export function endStatus(): Promise<StatusCurrent> {
  return apiRequest<StatusCurrent>('/status/end', { method: 'POST' })
}

export function fetchWellnessToday(): Promise<WellnessToday> {
  return apiRequest<WellnessToday>('/wellness/today')
}

export function fetchWellnessSettings(): Promise<WellnessSettings> {
  return apiRequest<WellnessSettings>('/wellness/settings')
}

export function updateWellnessSettings(payload: WellnessSettingsUpdate): Promise<WellnessSettings> {
  return apiRequest<WellnessSettings>('/wellness/settings', {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function sendWellnessHeartbeat(active: boolean): Promise<WellnessToday> {
  return apiRequest<WellnessToday>('/wellness/heartbeat', {
    method: 'POST',
    body: JSON.stringify({ active }),
  })
}

export function takeWellnessBreak(): Promise<WellnessToday> {
  return apiRequest<WellnessToday>('/wellness/break', { method: 'POST' })
}

export function logWater(amount_ml = 250): Promise<WellnessToday> {
  return apiRequest<WellnessToday>('/wellness/log-water', {
    method: 'POST',
    body: JSON.stringify({ amount_ml }),
  })
}

export function snoozeWellness(reminder_type: string, minutes = 10): Promise<WellnessToday> {
  return apiRequest<WellnessToday>('/wellness/snooze', {
    method: 'POST',
    body: JSON.stringify({ reminder_type, minutes }),
  })
}

export function dismissWellnessToday(reminder_type: string): Promise<WellnessToday> {
  return apiRequest<WellnessToday>('/wellness/dismiss-today', {
    method: 'POST',
    body: JSON.stringify({ reminder_type }),
  })
}

export function fetchWeatherLocations(): Promise<WeatherLocations> {
  return apiRequest<WeatherLocations>('/weather/locations')
}

export function selectWeatherLocation(
  city_code: string,
  set_default = true,
): Promise<WeatherLocation> {
  return apiRequest<WeatherLocation>('/weather/locations', {
    method: 'POST',
    body: JSON.stringify({ city_code, set_default }),
  })
}

export function deleteWeatherLocation(locationId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/weather/locations/${encodeURIComponent(locationId)}`, {
    method: 'DELETE',
  })
}

export function fetchWeatherOverview(locationId?: string | null): Promise<WeatherOverview> {
  const query = locationId ? `?location_id=${encodeURIComponent(locationId)}` : ''
  return apiRequest<WeatherOverview>(`/weather/overview${query}`)
}

export function refreshWeather(locationId?: string | null): Promise<WeatherOverview> {
  const query = locationId ? `?location_id=${encodeURIComponent(locationId)}` : ''
  return apiRequest<WeatherOverview>(`/weather/refresh${query}`, { method: 'POST' })
}

export function fetchNotifications(): Promise<NotificationList> {
  return apiRequest<NotificationList>('/notifications')
}

export function readNotification(notificationId: string): Promise<NotificationItem> {
  return apiRequest<NotificationItem>(
    `/notifications/${encodeURIComponent(notificationId)}/read`,
    { method: 'POST' },
  )
}

export function readAllNotifications(): Promise<{ updated: number }> {
  return apiRequest<{ updated: number }>('/notifications/read-all', { method: 'POST' })
}

export function snoozeNotification(
  notificationId: string,
  minutes = 10,
): Promise<NotificationItem> {
  return apiRequest<NotificationItem>(
    `/notifications/${encodeURIComponent(notificationId)}/snooze`,
    {
      method: 'POST',
      body: JSON.stringify({ minutes }),
    },
  )
}

export function dismissNotificationToday(notificationId: string): Promise<NotificationItem> {
  return apiRequest<NotificationItem>(
    `/notifications/${encodeURIComponent(notificationId)}/dismiss-today`,
    { method: 'POST' },
  )
}

export function fetchTodayOverview(): Promise<TodayOverview> {
  return apiRequest<TodayOverview>('/today/overview')
}

export function fetchTodos(includeDone = false): Promise<TodoList> {
  return apiRequest<TodoList>(`/today/todos?include_done=${includeDone ? 'true' : 'false'}`)
}

export function createTodo(payload: {
  title: string
  note?: string | null
  due_date?: string | null
  priority?: string
}): Promise<TodoItem> {
  return apiRequest<TodoItem>('/today/todos', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateTodo(
  todoId: string,
  payload: Partial<Pick<TodoItem, 'title' | 'note' | 'due_date' | 'priority' | 'status'>>,
): Promise<TodoItem> {
  return apiRequest<TodoItem>(`/today/todos/${encodeURIComponent(todoId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteTodo(todoId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/today/todos/${encodeURIComponent(todoId)}`, {
    method: 'DELETE',
  })
}

export function fetchInbox(): Promise<InboxList> {
  return apiRequest<InboxList>('/today/inbox')
}

export function createInbox(content: string): Promise<InboxItem> {
  return apiRequest<InboxItem>('/today/inbox', {
    method: 'POST',
    body: JSON.stringify({ content }),
  })
}

export function convertInbox(inboxId: string): Promise<InboxConvertResult> {
  return apiRequest<InboxConvertResult>(
    `/today/inbox/${encodeURIComponent(inboxId)}/convert`,
    { method: 'POST' },
  )
}

export function deleteInbox(inboxId: string): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/today/inbox/${encodeURIComponent(inboxId)}`, {
    method: 'DELETE',
  })
}

export function fetchWeeklyBrief(weekStart?: string | null): Promise<WeeklyBrief> {
  const query = weekStart ? `?week_start=${encodeURIComponent(weekStart)}` : ''
  return apiRequest<WeeklyBrief>(`/today/weekly-brief${query}`)
}
