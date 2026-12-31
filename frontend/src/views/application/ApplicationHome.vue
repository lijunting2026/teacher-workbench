<script setup lang="ts">
import { computed } from 'vue'

import AppIcon from '../../components/AppIcon.vue'
import type { ApplicationOverview } from '../../api/application'
import { completenessText, cutoffHint, type ApplicationWorkKey } from './application-utils'

const props = defineProps<{
  overview: ApplicationOverview | null
  loading: boolean
}>()

const emit = defineEmits<{
  (event: 'select', key: ApplicationWorkKey): void
}>()

const current = computed(() => props.overview?.current_project ?? null)

const cards = computed(() => {
  const data = props.overview
  const active = current.value
  const blocking = data?.blocking_gap_count ?? 0
  return [
    {
      key: 'project' as ApplicationWorkKey,
      title: '当前项目',
      description:
        '申报类型、截止时间、材料完整度、缺口数量与下一步动作集中在这里；完整度仅作辅助参考。',
      icon: 'application',
      status: active ? active.name : '尚未创建',
      meta: active
        ? `${completenessText(active.completeness_percent)}完整度 · ${cutoffHint(active.days_to_cutoff)}`
        : '先建一个申报项目',
      action: active ? '查看项目' : '新建项目',
      emphasized: true,
    },
    {
      key: 'package' as ApplicationWorkKey,
      title: '材料包',
      description:
        '通用骨架：封面、目录、材料清单、个人简介、工作总结与附件页；可增删板块、关联材料并导出。',
      icon: 'document',
      status: active ? `${active.material_count} 份材料` : '通用骨架',
      meta: '封面与目录自动生成',
      action: '整理材料',
      emphasized: false,
    },
    {
      key: 'criteria' as ApplicationWorkKey,
      title: '评审标准',
      description:
        '逐条录入评审标准与原文出处，关联佐证材料；不自动判定申报资格，标准口径由教师确认。',
      icon: 'check',
      status: active ? `${active.criteria_count} 条标准` : '标准条目',
      meta: '保留原文出处',
      action: '管理标准',
      emphasized: false,
    },
    {
      key: 'gaps' as ApplicationWorkKey,
      title: '缺口清单',
      description:
        '缺什么、去哪里补、何时截止；标准未覆盖自动生成缺口，材料补齐后自动关闭，也可手动添加。',
      icon: 'alert',
      status: active ? `${active.open_gap_count} 条待处理` : '缺口跟踪',
      meta: blocking > 0 ? `其中阻断 ${blocking} 条` : '自动生成 + 手动补充',
      action: '查看缺口',
      emphasized: false,
    },
    {
      key: 'history' as ApplicationWorkKey,
      title: '历史项目与快照',
      description:
        '复制、归档与快照恢复；导出时自动保留一份快照，可随时恢复到导出时的状态。',
      icon: 'clock',
      status: data ? `${data.project_count} 个项目` : '项目留痕',
      meta: data
        ? `已归档 ${data.archived_project_count} 个 · 待处理缺口 ${data.open_gap_count} 条`
        : '导出可回溯',
      action: '查看记录',
      emphasized: false,
    },
  ]
})
</script>

<template>
  <section class="cls-page application-home">
    <div class="application-home-banner cls-card">
      <div class="banner-copy">
        <p class="banner-eyebrow">APPLICATION DESK · 申报材料包</p>
        <h2>按清单收材料，缺口一目了然</h2>
        <p class="banner-meta">
          职称、评优与推荐材料先用通用骨架整理：录入评审标准并保留原文出处，把真实材料关联到标准，
          自动汇总缺口；完整度仅作辅助参考，不自动判定申报资格。数据默认只存本地。
        </p>
      </div>
      <div v-if="overview" class="banner-stats">
        <span class="cls-chip primary">项目 <strong>{{ overview.project_count }}</strong></span>
        <span class="cls-chip accent">待处理缺口 <strong>{{ overview.open_gap_count }}</strong></span>
        <span class="cls-chip" :class="{ danger: overview.blocking_gap_count > 0 }">
          阻断 <strong>{{ overview.blocking_gap_count }}</strong>
        </span>
        <span class="cls-chip">材料 <strong>{{ overview.material_count }}</strong></span>
        <span class="cls-chip">仅存本地</span>
      </div>
    </div>

    <div class="application-section-head">
      <h2>申报工作项</h2>
      <p>5 个工作项都在当前窗口内切换，不设二级菜单。</p>
    </div>

    <div v-if="loading && !overview" class="cls-loading">正在整理申报项目…</div>

    <div v-else class="work-item-grid">
      <article
        v-for="card in cards"
        :key="card.key"
        class="work-item is-clickable application-work-card"
        :class="{ 'is-emphasized': card.emphasized }"
        :data-work-key="card.key"
        role="button"
        tabindex="0"
        @click="emit('select', card.key)"
        @keydown.enter="emit('select', card.key)"
        @keydown.space.prevent="emit('select', card.key)"
      >
        <div class="work-item-head">
          <span class="work-item-icon"><AppIcon :name="card.icon" :size="19" /></span>
          <span class="work-item-status">{{ card.status }}</span>
        </div>
        <h2>{{ card.title }}</h2>
        <p>{{ card.description }}</p>
        <div class="work-item-foot">
          <span class="work-card-meta">{{ card.meta }}</span>
          <span class="work-item-action">{{ card.action }} →</span>
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.application-home {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.application-home .work-item-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.application-home-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px 20px;
  padding: 18px 20px;
  background: linear-gradient(145deg, rgba(255, 253, 248, 0.96), rgba(238, 232, 220, 0.92));
}

.banner-eyebrow {
  color: var(--color-accent);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.1em;
}

.banner-copy h2 {
  margin-top: 3px;
  font-family: var(--font-display);
  font-size: 27px;
  line-height: 1.25;
}

.banner-meta {
  max-width: 800px;
  margin-top: 5px;
  color: var(--color-muted);
  font-size: 15px;
  line-height: 1.55;
}

.banner-stats {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
}

.application-section-head {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px 10px;
  margin-top: 2px;
}

.application-section-head h2 {
  font-size: 18px;
  line-height: 1.35;
}

.application-section-head p {
  color: var(--color-muted);
  font-size: 14px;
}

.work-card-meta {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.application-home .work-item-action {
  flex: none;
  white-space: nowrap;
}

@media (min-width: 1600px) {
  .application-home .work-item-grid {
    grid-template-columns: repeat(5, minmax(0, 1fr));
  }
}

@media (max-width: 1100px) {
  .application-home .work-item-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .application-home .work-item-grid {
    grid-template-columns: 1fr;
  }
}
</style>
