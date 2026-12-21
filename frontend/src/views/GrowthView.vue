<script setup lang="ts">
import WorkbenchPage from '../components/WorkbenchPage.vue'
import type { WorkbenchItem } from '../types/workbench'

const items: WorkbenchItem[] = [
  {
    key: 'overview',
    title: '档案概览',
    description: '证书数量、待核验、证据缺口和最近更新，一屏看清。',
    icon: 'growth',
    emphasized: true,
    status: 'S6',
    meta: '成长档案',
    action: '后续切片接入',
  },
  {
    key: 'certificates',
    title: '证书',
    description: '证书、荣誉与培训记录入库，支持附件、标签与有效期。',
    icon: 'application',
    status: 'S6',
    meta: '档案',
    action: '后续切片接入',
  },
  {
    key: 'activities',
    title: '教育活动',
    description: '活动记录与过程性图片，关联到证书和申报材料。',
    icon: 'today',
    status: 'S6',
    meta: '活动',
    action: '后续切片接入',
  },
  {
    key: 'summaries',
    title: '工作总结',
    description: '月度、季度、年度与学期总结，事实版 + 可选 AI 润色与证据链。',
    icon: 'knowledge',
    status: 'S6',
    meta: '总结',
    action: '后续切片接入',
  },
  {
    key: 'reflection',
    title: '课后复盘',
    description: '一句话记下顺利、卡点与下次调整，可跳过。',
    icon: 'teaching',
    status: 'S6',
    meta: '轻量记录',
    action: '后续切片接入',
  },
]
</script>

<template>
  <WorkbenchPage
    eyebrow="GROWTH · 成长工作台"
    title="成长"
    description="平时记，月末能出总结，申报能取用。"
    notice="工作总结首版先做月度事实版，不依赖 AI，每条内容可追溯来源。"
    :items="items"
  />
</template>
