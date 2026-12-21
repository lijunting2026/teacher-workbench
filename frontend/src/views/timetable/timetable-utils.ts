import type { TimetablePeriod, TimetableSlot } from '../../api/timetable'

const WEEKDAY_LABELS = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日']

export function weekdayLabel(weekday: number): string {
  return WEEKDAY_LABELS[weekday] ?? `周${weekday}`
}

export function periodShortLabel(periodType: string): string {
  if (periodType === 'morning_test') {
    return '早测'
  }
  if (periodType === 'evening_study') {
    return '晚修'
  }
  return '常规课'
}

export function weekPatternLabel(pattern: string): string {
  if (pattern === 'odd') {
    return '单周'
  }
  if (pattern === 'even') {
    return '双周'
  }
  return ''
}

export function addDaysIso(isoDate: string, days: number): string {
  const date = new Date(`${isoDate}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + days)
  return date.toISOString().slice(0, 10)
}

export function shortDate(isoDate: string): string {
  const parts = isoDate.split('-')
  if (parts.length !== 3) {
    return isoDate
  }
  return `${Number(parts[1])}月${Number(parts[2])}日`
}

export function monthDay(isoDate: string): string {
  const parts = isoDate.split('-')
  if (parts.length !== 3) {
    return isoDate
  }
  return `${parts[1]}-${parts[2]}`
}

export function periodTimeLabel(period: TimetablePeriod, slots: TimetableSlot[]): string {
  if (period.start_time && period.end_time) {
    return `${period.start_time}—${period.end_time}`
  }
  const slot = slots.find((item) => item.period_key === period.key)
  if (slot) {
    return `${slot.start_time}—${slot.end_time}`
  }
  return ''
}

export function slotPeriodLabel(slot: TimetableSlot): string {
  if (slot.period_type === 'morning_test') {
    return '早测'
  }
  if (slot.period_type === 'evening_study') {
    return '晚修'
  }
  return `第${slot.period_no ?? '-'}节`
}
