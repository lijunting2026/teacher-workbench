<script setup lang="ts">
import WorkbenchPage from '../components/WorkbenchPage.vue'
import type { WorkbenchItem } from '../types/workbench'

const items: WorkbenchItem[] = [
  {
    key: 'search',
    title: '搜索',
    description: '本地全文检索，结果带原文片段与出处。',
    icon: 'knowledge',
    emphasized: true,
    status: 'S8',
    meta: '知识库',
    action: '后续切片接入',
  },
  {
    key: 'resources',
    title: '资源',
    description: '本地文件导入、分类标签与关联到备课、成长和申报。',
    icon: 'application',
    status: 'S8',
    meta: '资料',
    action: '后续切片接入',
  },
  {
    key: 'templates',
    title: '模板',
    description: '教案、通知、总结与材料包模板统一管理。',
    icon: 'teaching',
    status: 'S8',
    meta: '模板',
    action: '后续切片接入',
  },
  {
    key: 'favorites',
    title: '收藏',
    description: '常用资料和模板一键收藏，快速再次打开。',
    icon: 'today',
    status: 'S8',
    meta: '快捷',
    action: '后续切片接入',
  },
  {
    key: 'recent',
    title: '最近',
    description: '最近打开、最近引用和最近导入的资料。',
    icon: 'growth',
    status: 'S8',
    meta: '历史',
    action: '后续切片接入',
  },
]
</script>

<template>
  <WorkbenchPage
    eyebrow="KNOWLEDGE · 知识库"
    title="知识库"
    description="资料找得到，助手能帮上忙，没网也能用。"
    notice="本地知识库为主；DeepSeek 助手默认关闭，无 Key 时仍可使用全文检索和本地命令。"
    :items="items"
  />
</template>
