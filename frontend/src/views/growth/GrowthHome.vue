<script setup lang="ts">
import { computed } from 'vue'

import AppIcon from '../../components/AppIcon.vue'
import type { GrowthOverview } from '../../api/growth'
import type { GrowthWorkKey } from './growth-utils'

const props = defineProps<{
  overview: GrowthOverview | null
  loading: boolean
}>()

const emit = defineEmits<{
  (event: 'select', key: GrowthWorkKey): void
}>()

const reminderHint = computed(() => {
  const first = props.overview?.reminders[0]
  if (!first) {
    return '暂无近期到期'
  }
  const shortTitle = `${first.title.slice(0, 8)}${first.title.length > 8 ? '…' : ''}`
  return `最近：${shortTitle}`
})

const cards = computed(() => {
  const data = props.overview
  return [
    {
      key: 'records' as GrowthWorkKey,
      title: '成长档案',
      description:
        '证书、荣誉、培训、听课、公开课与课题统一归档，标注核验状态、有效期和佐证说明。',
      icon: 'growth',
      status: data ? `${data.record_count} 条档案` : '档案归档',
      meta: data
        ? data.evidence_gap_count
          ? `证据缺口 ${data.evidence_gap_count} 条`
          : `待核验 ${data.pending_verification_count} 条`
        : '本地保存',
      action: '打开档案',
      emphasized: true,
    },
    {
      key: 'summaries' as GrowthWorkKey,
      title: '工作总结',
      description:
        '月度、季度、年度、学期与自定义区间；事实版 + 可选 AI 润色，保留来源证据并导出 DOCX/PDF。',
      icon: 'document',
      status: data ? `${data.summary_count} 份总结` : '周期总结',
      meta: '可回溯来源',
      action: '生成与编辑',
      emphasized: false,
    },
    {
      key: 'activities' as GrowthWorkKey,
      title: '教育活动',
      description:
        '主题班会、实践活动、志愿服务与讲座等过程记录，支持角色说明和过程图片上传。',
      icon: 'calendar',
      status: data ? `${data.activity_count} 项活动` : '活动与图片',
      meta: '图片仅存本机',
      action: '打开活动',
      emphasized: false,
    },
    {
      key: 'reflection' as GrowthWorkKey,
      title: '课后复盘',
      description:
        '一节课后一句话记下“顺利 / 卡点 / 下次调整”，一项即可保存，不强制填写，可随时跳过。',
      icon: 'edit',
      status: data ? `${data.reflection_count} 条复盘` : '轻量记录',
      meta: '可关联班级与教案',
      action: '记一笔',
      emphasized: false,
    },
    {
      key: 'reminders' as GrowthWorkKey,
      title: '证书与继续教育提醒',
      description:
        '到期前 90 天开始提醒，30 天内与已过期高亮；同步到通知中心，可在档案中关闭单条提醒。',
      icon: 'bell',
      status: data ? `${data.reminders.length} 条提醒` : '到期提醒',
      meta: reminderHint.value,
      action: '查看提醒',
      emphasized: false,
    },
  ]
})
</script>

<template>
  <section class="cls-page growth-home">
    <div class="growth-home-banner cls-card">
      <div class="banner-copy">
        <p class="banner-eyebrow">GROWTH DESK · 成长与总结</p>
        <h2>平时记，月末能出总结</h2>
        <p class="banner-meta">
          证书、培训、教育活动和课后复盘平时归档；总结按周期汇总真实记录，每条都能点回来源。
          数据不足时明确提示，不编造活动、日期或荣誉。
        </p>
      </div>
      <div v-if="overview" class="banner-stats">
        <span class="cls-chip primary">档案 <strong>{{ overview.record_count }}</strong></span>
        <span class="cls-chip accent">活动 <strong>{{ overview.activity_count }}</strong></span>
        <span class="cls-chip">总结 <strong>{{ overview.summary_count }}</strong></span>
        <span class="cls-chip">复盘 <strong>{{ overview.reflection_count }}</strong></span>
        <span class="cls-chip">本地数据</span>
      </div>
    </div>

    <div class="growth-section-head">
      <h2>成长工作项</h2>
      <p>四项日常记录与一项到期提醒，都在当前窗口内切换，不设二级菜单。</p>
    </div>

    <div v-if="loading && !overview" class="cls-loading">正在整理成长记录…</div>

    <div v-else class="work-item-grid">
      <article
        v-for="card in cards"
        :key="card.key"
        class="work-item is-clickable growth-work-card"
        :class="{ 'is-emphasized': card.emphasized, 'tone-reminder': card.key === 'reminders' }"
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
.growth-home {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.growth-home .work-item-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.growth-home-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px 20px;
  padding: 18px 20px;
  background: linear-gradient(145deg, rgba(255, 253, 248, 0.96), rgba(226, 238, 233, 0.9));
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

.growth-section-head {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px 10px;
  margin-top: 2px;
}

.growth-section-head h2 {
  font-size: 18px;
  line-height: 1.35;
}

.growth-section-head p {
  color: var(--color-muted);
  font-size: 14px;
}

.growth-work-card.tone-reminder {
  border-color: #e2d0b1;
  background: linear-gradient(160deg, rgba(255, 253, 248, 0.96), rgba(247, 238, 222, 0.8));
}

.growth-work-card.tone-reminder .work-item-icon {
  background: var(--color-accent-soft);
  color: #8a5b1c;
}

.work-card-meta {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.growth-home .work-item-action {
  flex: none;
  white-space: nowrap;
}

@media (min-width: 1600px) {
  .growth-home .work-item-grid {
    grid-template-columns: repeat(5, minmax(0, 1fr));
  }
}

@media (max-width: 1100px) {
  .growth-home .work-item-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .growth-home .work-item-grid {
    grid-template-columns: 1fr;
  }
}
</style>
