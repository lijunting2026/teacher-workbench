<script setup lang="ts">
import WorkbenchPage from '../components/WorkbenchPage.vue'
import type { WorkbenchItem } from '../types/workbench'

const items: WorkbenchItem[] = [
  {
    key: 'class-context',
    title: '当前班级',
    description: '先选班级，名册、座位、学生动态与沟通记录都跟随当前班级。',
    icon: 'class',
    emphasized: true,
    status: 'S4',
    meta: '班级上下文',
    action: '下一批接入',
  },
  {
    key: 'roster',
    title: '学生名册',
    description: 'Excel 导入、字段映射、重复检测、回收站与软删除。',
    icon: 'class',
    status: 'S4',
    meta: '名册',
    action: '后续切片接入',
  },
  {
    key: 'seats',
    title: '座位表',
    description: '拖动换座、整表一页 A4 纵向或横向打印，以及课堂全屏投屏。',
    icon: 'teaching',
    status: 'S4',
    meta: '座位表',
    action: '后续切片接入',
  },
  {
    key: 'student-timeline',
    title: '学生时间轴',
    description: '成绩、表现、沟通与活动按时间聚合，用抽屉查看详情。',
    icon: 'growth',
    status: 'S4',
    meta: '学生',
    action: '后续切片接入',
  },
  {
    key: 'class-weekly',
    title: '班级周报',
    description: '汇总本周课程、作业、考试、活动与提醒，可编辑导出。',
    icon: 'application',
    status: 'S4',
    meta: '周报',
    action: '后续切片接入',
  },
  {
    key: 'family-contact',
    title: '家校沟通',
    description: '只记录沟通内容并生成草稿，不自动发送消息。',
    icon: 'knowledge',
    status: 'S4',
    meta: '沟通',
    action: '后续切片接入',
  },
]
</script>

<template>
  <WorkbenchPage
    eyebrow="CLASS · 班级工作台"
    title="班级"
    description="名册、座位表、学生时间轴、班级周报与家校沟通，跟着当前班级走。"
    notice="S4 将先做名册导入和座位表；座位表打印保证全部座位在一页内。"
    :items="items"
  />
</template>
