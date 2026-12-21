<script setup lang="ts">
import WorkbenchPage from '../components/WorkbenchPage.vue'
import type { WorkbenchItem } from '../types/workbench'

const items: WorkbenchItem[] = [
  {
    key: 'current-project',
    title: '当前项目',
    description: '显示申报类型、截止时间、材料完整度与缺口数量。',
    icon: 'application',
    emphasized: true,
    status: 'S7',
    meta: '申报',
    action: '后续切片接入',
  },
  {
    key: 'package',
    title: '材料包',
    description: '先做通用骨架：封面、目录、清单、简介、总结与附件页。',
    icon: 'application',
    status: 'S7',
    meta: '材料包',
    action: '后续切片接入',
  },
  {
    key: 'criteria',
    title: '评审标准',
    description: '录入标准条目并保留原文出处，不作为自动资格判定。',
    icon: 'knowledge',
    status: 'S7',
    meta: '标准',
    action: '后续切片接入',
  },
  {
    key: 'gaps',
    title: '缺口清单',
    description: '列出缺什么、去哪里补、截止时间与建议补证动作。',
    icon: 'today',
    status: 'S7',
    meta: '缺口',
    action: '后续切片接入',
  },
  {
    key: 'history',
    title: '历史项目',
    description: '复制、归档与快照恢复，保留每次导出的版本。',
    icon: 'class',
    status: 'S7',
    meta: '项目',
    action: '后续切片接入',
  },
]
</script>

<template>
  <WorkbenchPage
    eyebrow="APPLICATION · 申报工作台"
    title="申报"
    description="职称、评优与推荐材料的通用整理骨架；教师自主决定是否上传审核。"
    notice="M4 先做通用骨架，不写死具体学科或地区模板，不自动判定申报资格。"
    :items="items"
  />
</template>
