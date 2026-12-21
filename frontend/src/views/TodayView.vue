<script setup lang="ts">
import WorkbenchPage from '../components/WorkbenchPage.vue'
import type { WorkbenchItem } from '../types/workbench'

const items: WorkbenchItem[] = [
  {
    key: 'next-lesson',
    title: '下一节课',
    description: '显示下一节课的时间、班级和课题，并能直接打开备课。',
    icon: 'today',
    emphasized: true,
    status: 'S2 / S3',
    meta: '今日首屏',
    action: '依赖课表数据',
  },
  {
    key: 'today-plan',
    title: '今日实际安排',
    description: '合并模板课表、临时调课、监考、值班、会议与晚修。',
    icon: 'teaching',
    status: 'S2',
    meta: '日程',
    action: '后续切片接入',
  },
  {
    key: 'todos',
    title: '待办',
    description: '今天必须完成和待处理事项，支持勾选与到期提醒。',
    icon: 'application',
    status: 'S2',
    meta: '行动',
    action: '后续切片接入',
  },
  {
    key: 'inbox',
    title: '收集箱',
    description: '随手记下，稍后再分类为待办、日程、记录或资料。',
    icon: 'knowledge',
    status: 'S2',
    meta: '快速收集',
    action: '后续切片接入',
  },
  {
    key: 'health-weather',
    title: '天气与健康',
    description: '当前天气、降温降雨提醒，以及久坐、喝水和深夜提醒。',
    icon: 'today',
    status: 'S2',
    meta: '贴心提醒',
    action: '后续切片接入',
    tone: 'weather',
  },
  {
    key: 'weekly-brief',
    title: '本周简报',
    description: '周五汇总本周 5 件事，支持复制和导出，作为总结素材。',
    icon: 'growth',
    status: 'S2',
    meta: '周工作简报',
    action: '后续切片接入',
  },
]
</script>

<template>
  <WorkbenchPage
    eyebrow="TODAY · 今日工作台"
    title="今日"
    description="今天先做什么、还有什么没做完、身体和天气要注意什么，都在这一屏。"
    notice="S1 骨架已就绪；课表、今日安排、提醒与周简报将在后续切片逐步接入。"
    :items="items"
  />
</template>
