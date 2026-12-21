export interface WorkbenchItem {
  key: string
  title: string
  description: string
  icon?: string
  status?: string
  meta?: string
  action?: string
  emphasized?: boolean
  tone?: 'default' | 'weather'
  clickable?: boolean
}
