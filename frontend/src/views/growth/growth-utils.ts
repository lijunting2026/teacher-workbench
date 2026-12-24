import { todayIso } from '../class/class-utils'

export { addDaysIso, errorMessage, formatDate, formatDateTime } from '../class/class-utils'
export { todayIso }

export type GrowthViewKey =
  | 'home'
  | 'records'
  | 'activities'
  | 'summaries'
  | 'reflection'

export type GrowthWorkKey = Exclude<GrowthViewKey, 'home'> | 'reminders'

export const GROWTH_VIEWS: GrowthViewKey[] = [
  'home',
  'records',
  'activities',
  'summaries',
  'reflection',
]

export const RECORD_TYPE_OPTIONS = [
  { value: 'certificate', label: '证书' },
  { value: 'honor', label: '荣誉' },
  { value: 'training', label: '培训' },
  { value: 'observation', label: '听课' },
  { value: 'open_class', label: '公开课' },
  { value: 'research', label: '课题' },
]

export const RECORD_TYPE_LABELS: Record<string, string> = Object.fromEntries(
  RECORD_TYPE_OPTIONS.map((item) => [item.value, item.label]),
)

export const VERIFICATION_OPTIONS = [
  { value: 'pending', label: '待核验' },
  { value: 'verified', label: '已核验' },
  { value: 'missing', label: '材料待补' },
]

export const VERIFICATION_LABELS: Record<string, string> = Object.fromEntries(
  VERIFICATION_OPTIONS.map((item) => [item.value, item.label]),
)

export const ACTIVITY_TYPE_OPTIONS = [
  { value: 'theme_class', label: '主题班会' },
  { value: 'class_meeting', label: '班会' },
  { value: 'practice', label: '实践活动' },
  { value: 'volunteer', label: '志愿服务' },
  { value: 'lecture', label: '讲座' },
  { value: 'other', label: '其他' },
]

export const ACTIVITY_TYPE_LABELS: Record<string, string> = Object.fromEntries(
  ACTIVITY_TYPE_OPTIONS.map((item) => [item.value, item.label]),
)

export const PERIOD_TYPE_OPTIONS = [
  { value: 'month', label: '月度' },
  { value: 'quarter', label: '季度' },
  { value: 'year', label: '年度' },
  { value: 'semester', label: '学期' },
  { value: 'custom', label: '自定义' },
]

export const PERIOD_TYPE_LABELS: Record<string, string> = Object.fromEntries(
  PERIOD_TYPE_OPTIONS.map((item) => [item.value, item.label]),
)

export const SUMMARY_STATUS_LABELS: Record<string, string> = {
  draft: '草稿',
  final: '已定稿',
}

export const REMINDER_LEVEL_LABELS: Record<string, string> = {
  expired: '已过期',
  urgent: '30 天内',
  due_soon: '60 天内',
  upcoming: '90 天内',
}

export const RECORD_STATUS_TONES: Record<string, string> = {
  verified: 'primary',
  pending: 'accent',
  missing: 'danger',
}

export function formatFullDate(value: string | null | undefined): string {
  if (!value) {
    return '未填写'
  }
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value)
  if (!match) {
    return value
  }
  return `${match[1]}年${Number(match[2])}月${Number(match[3])}日`
}

export function splitTags(value: string): string[] {
  const seen = new Set<string>()
  const result: string[] = []
  for (const item of value.split(/[,，、;；\n]+/)) {
    const tag = item.trim()
    if (tag && !seen.has(tag)) {
      seen.add(tag)
      result.push(tag)
    }
  }
  return result
}

export function currentMonthValue(): string {
  return todayIso().slice(0, 7)
}

export function reminderTone(level: string): string {
  if (level === 'expired' || level === 'urgent') {
    return 'danger'
  }
  if (level === 'due_soon') {
    return 'accent'
  }
  return 'primary'
}
