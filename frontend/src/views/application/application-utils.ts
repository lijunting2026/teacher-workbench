export { errorMessage, formatDate, formatDateTime, todayIso } from '../class/class-utils'

export type ApplicationViewKey =
  | 'home'
  | 'project'
  | 'package'
  | 'criteria'
  | 'gaps'
  | 'history'

export type ApplicationWorkKey = Exclude<ApplicationViewKey, 'home'>

export const APPLICATION_VIEWS: ApplicationViewKey[] = [
  'home',
  'project',
  'package',
  'criteria',
  'gaps',
  'history',
]

export const PROJECT_TYPE_OPTIONS = [
  { value: 'title', label: '职称申报' },
  { value: 'honor', label: '评优评先' },
  { value: 'recommend', label: '推荐评选' },
  { value: 'custom', label: '自定义' },
]

export const PROJECT_STATUS_OPTIONS = [
  { value: 'draft', label: '草稿' },
  { value: 'ready', label: '已就绪' },
  { value: 'archived', label: '已归档' },
]

export const PROJECT_TYPE_LABELS: Record<string, string> = Object.fromEntries(
  PROJECT_TYPE_OPTIONS.map((item) => [item.value, item.label]),
)

export const PROJECT_STATUS_LABELS: Record<string, string> = Object.fromEntries(
  PROJECT_STATUS_OPTIONS.map((item) => [item.value, item.label]),
)

export const MATERIAL_TYPE_OPTIONS = [
  { value: 'certificate', label: '证书' },
  { value: 'honor', label: '荣誉' },
  { value: 'training', label: '培训' },
  { value: 'lesson', label: '教案/课件' },
  { value: 'paper', label: '论文/课题' },
  { value: 'award', label: '获奖' },
  { value: 'other', label: '其他' },
]

export const MATERIAL_TYPE_LABELS: Record<string, string> = Object.fromEntries(
  MATERIAL_TYPE_OPTIONS.map((item) => [item.value, item.label]),
)

export const SECTION_TYPE_LABELS: Record<string, string> = {
  cover: '封面',
  toc: '目录',
  checklist: '材料清单',
  profile: '个人简介',
  summary: '工作总结',
  appendix: '附件页',
  custom: '自定义板块',
}

export const GAP_TYPE_OPTIONS = [
  { value: 'missing', label: '缺少材料' },
  { value: 'unclear', label: '标准不明确' },
  { value: 'expired', label: '已过期' },
  { value: 'low_evidence', label: '佐证偏弱' },
  { value: 'date_unverified', label: '日期未核验' },
]

export const GAP_SEVERITY_OPTIONS = [
  { value: 'blocking', label: '阻断' },
  { value: 'warning', label: '提醒' },
  { value: 'info', label: '提示' },
]

export const GAP_STATUS_LABELS: Record<string, string> = {
  open: '待处理',
  resolved: '已补齐',
  ignored: '已忽略',
}

export const SNAPSHOT_TRIGGER_LABELS: Record<string, string> = {
  manual: '手动快照',
  export: '导出快照',
}

export function severityTone(severity: string): string {
  if (severity === 'blocking') {
    return 'danger'
  }
  if (severity === 'warning') {
    return 'accent'
  }
  return 'muted'
}

export function gapStatusTone(status: string): string {
  if (status === 'open') {
    return 'accent'
  }
  if (status === 'resolved') {
    return 'primary'
  }
  return 'muted'
}

export function cutoffHint(days: number | null): string {
  if (days === null) {
    return '未设置截止日期'
  }
  if (days < 0) {
    return `已过截止 ${Math.abs(days)} 天`
  }
  if (days === 0) {
    return '今天截止'
  }
  return `距截止 ${days} 天`
}

export function completenessText(value: number | null): string {
  return value === null ? '待录标准' : `${value}%`
}
