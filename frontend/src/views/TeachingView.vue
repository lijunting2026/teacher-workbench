<script setup lang="ts">
import { ref, watch } from 'vue'
import { useMessage } from 'naive-ui'
import { useRoute } from 'vue-router'

import WorkbenchPage from '../components/WorkbenchPage.vue'
import type { WorkbenchItem } from '../types/workbench'
import TimetableWorkbench from './timetable/TimetableWorkbench.vue'

const message = useMessage()
const route = useRoute()
const activeView = ref<'overview' | 'timetable'>(route.query.view === 'timetable' ? 'timetable' : 'overview')

watch(
  () => route.query.view,
  (view) => {
    if (view === 'timetable') {
      activeView.value = 'timetable'
    }
  },
)

const items: WorkbenchItem[] = [
  {
    key: 'timetable',
    title: '本周课表',
    description: '个人、班级、年级三种视角，含早测 07:10—07:50 与晚修 19:00—20:30。',
    icon: 'teaching',
    emphasized: true,
    status: '已接入',
    meta: '课表',
    action: '打开课表',
    clickable: true,
  },
  {
    key: 'lesson-prep',
    title: '备课',
    description: '结构化教案、学科模板、版本历史，以及关联资源与学生薄弱点。',
    icon: 'knowledge',
    status: 'S5',
    meta: '教学',
    action: '后续切片接入',
  },
  {
    key: 'assignments',
    title: '作业',
    description: '布置、提交情况、批改记录与讲评要点，支持分层作业。',
    icon: 'application',
    status: 'S5',
    meta: '教学',
    action: '后续切片接入',
  },
  {
    key: 'exams',
    title: '考试与学情',
    description: '成绩导入、错题统计、知识点分析与学情概览。',
    icon: 'growth',
    status: 'S5',
    meta: '教学',
    action: '后续切片接入',
  },
  {
    key: 'print',
    title: '试卷打印',
    description: 'A4 纵向或横向、页眉页脚、答题空间、答案页与打印预览。',
    icon: 'teaching',
    status: 'S5',
    meta: '打印',
    action: '后续切片接入',
  },
  {
    key: 'adjustments',
    title: '调代课',
    description: '人工确认并保留变更记录，不自动覆盖学校正式课表。',
    icon: 'today',
    status: 'S5',
    meta: '安排',
    action: '后续切片接入',
  },
  {
    key: 'resources',
    title: '教学资源',
    description: '课件、教案与资源标签，支持课堂演示与备课引用。',
    icon: 'knowledge',
    status: 'S5',
    meta: '资源',
    action: '后续切片接入',
  },
]

function handleSelect(key: string): void {
  if (key === 'timetable') {
    activeView.value = 'timetable'
    window.scrollTo(0, 0)
    return
  }
  const item = items.find((entry) => entry.key === key)
  message.info(`${item?.title ?? '该功能'}将在后续切片接入`)
}

function backToOverview(): void {
  activeView.value = 'overview'
  window.scrollTo(0, 0)
}
</script>

<template>
  <TimetableWorkbench v-if="activeView === 'timetable'" @back="backToOverview" />
  <WorkbenchPage
    v-else
    eyebrow="TEACHING · 教学工作台"
    title="教学"
    description="本周教学全貌：课表、备课、作业、考试、试卷打印、调代课与资源。"
    notice="本周课表已接入：支持导入年级课表与教师课表，查看个人、班级、年级视角并认领早测晚修。"
    :items="items"
    @select="handleSelect"
  />
</template>
