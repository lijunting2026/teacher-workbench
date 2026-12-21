<script setup lang="ts">
import { computed } from 'vue'

import AppIcon from '../../components/AppIcon.vue'
import type { ClassSummary } from '../../api/classroom'

type ViewKey = 'roster' | 'seating' | 'timeline' | 'weekly' | 'family'

const props = defineProps<{
  classes: ClassSummary[]
  classId: string
}>()

const emit = defineEmits<{
  (event: 'select', key: ViewKey): void
  (event: 'create'): void
}>()

const current = computed(() => props.classes.find((item) => item.id === props.classId) ?? null)

const cards = computed(() => {
  const summary = current.value
  return [
    {
      key: 'roster' as ViewKey,
      title: '当前班级',
      description: summary
        ? `${summary.name}：在册 ${summary.student_count} 人，回收站 ${summary.recycle_count} 人。名册、座位与沟通都跟随当前班级。`
        : '先选择或新建一个班级，再管理名册、座位与沟通记录。',
      icon: 'class',
      status: summary ? '当前班级' : '未选择',
      meta: summary ? `${summary.student_count} 人` : '班级上下文',
      action: '查看名册',
      emphasized: true,
    },
    {
      key: 'roster' as ViewKey,
      title: '学生名册',
      description: 'Excel 导入预览、字段映射、重复检测、编辑、二次确认删除与回收站恢复。',
      icon: 'class',
      status: summary ? `${summary.student_count} 人` : '待导入',
      meta: '名册',
      action: '打开名册',
      emphasized: false,
    },
    {
      key: 'seating' as ViewKey,
      title: '座位表',
      description: '拖动或点选换座，A4 纵向/横向单页打印，以及全屏课堂投屏。',
      icon: 'seat',
      status: summary?.has_layout ? '已排座' : '自动排座',
      meta: '座位',
      action: '打开座位表',
      emphasized: false,
    },
    {
      key: 'timeline' as ViewKey,
      title: '学生时间轴',
      description: '按学生聚合成绩、表现、活动、作业与家校沟通，在抽屉里查看与记录。',
      icon: 'growth',
      status: '抽屉档案',
      meta: '学生',
      action: '打开时间轴',
      emphasized: false,
    },
    {
      key: 'weekly' as ViewKey,
      title: '班级周报',
      description: '汇总本周课表、作业考试、活动表现与家校沟通，可编辑保存并导出。',
      icon: 'application',
      status: '真实汇总',
      meta: '周报',
      action: '打开周报',
      emphasized: false,
    },
    {
      key: 'family' as ViewKey,
      title: '家校沟通',
      description: '记录电话、微信、面谈等沟通，生成草稿供核对复制，不自动发送。',
      icon: 'chat',
      status: '不自动发送',
      meta: '沟通',
      action: '打开沟通',
      emphasized: false,
    },
  ]
})
</script>

<template>
  <section class="cls-page class-home">
    <div v-if="!classes.length" class="cls-card cls-card-pad class-onboarding">
      <div class="onboarding-icon" aria-hidden="true">
        <AppIcon name="class" :size="26" />
      </div>
      <h2>还没有可以管理的班级</h2>
      <p>
        新建一个班级后即可导入学生名册、排座位、记录学生时间轴与家校沟通。班级名称使用“高二4班”这样的格式即可自动识别年级和班号。
      </p>
      <button type="button" class="cls-btn primary" @click="emit('create')">
        <AppIcon name="plus" :size="17" />
        新建班级
      </button>
    </div>

    <template v-else>
      <div class="home-banner cls-card">
        <div>
          <p class="banner-eyebrow">CURRENT CLASS · 当前班级</p>
          <h2>{{ current?.name || '请选择班级' }}</h2>
          <p v-if="current" class="banner-meta">
            {{ current.grade_name }} · 在册 {{ current.student_count }} 人 · 回收站
            {{ current.recycle_count }} 人 · 座位表{{ current.has_layout ? '已调整' : '将在首次打开时生成' }}
          </p>
        </div>
        <div v-if="current" class="banner-stats">
          <span class="cls-chip primary">在册 <strong>{{ current.student_count }}</strong></span>
          <span class="cls-chip">回收站 <strong>{{ current.recycle_count }}</strong></span>
          <span class="cls-chip accent">本地数据</span>
        </div>
      </div>

      <div class="home-section-head">
        <h2>班级工作项</h2>
        <p>所有工作项都在当前窗口内切换，不设二级菜单。</p>
      </div>

      <div class="work-item-grid">
        <article
          v-for="card in cards"
          :key="`${card.title}-${card.meta}`"
          class="work-item is-clickable"
          :class="{ 'is-emphasized': card.emphasized }"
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
            <span>{{ card.meta }}</span>
            <span class="work-item-action">{{ card.action }} →</span>
          </div>
        </article>
      </div>
    </template>
  </section>
</template>

<style scoped>
.class-home {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.class-onboarding {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 38px 24px;
  text-align: center;
}

.onboarding-icon {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  border-radius: 17px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
}

.class-onboarding h2 {
  margin-top: 13px;
  font-family: var(--font-display);
  font-size: 25px;
  line-height: 1.3;
}

.class-onboarding p {
  max-width: 620px;
  margin: 8px auto 17px;
  color: var(--color-muted);
  font-size: 15px;
  line-height: 1.65;
}

.home-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px 20px;
  padding: 18px 20px;
  background: linear-gradient(145deg, rgba(255, 253, 248, 0.96), rgba(233, 242, 237, 0.9));
}

.banner-eyebrow {
  color: var(--color-accent);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.1em;
}

.home-banner h2 {
  margin-top: 3px;
  font-family: var(--font-display);
  font-size: 28px;
  line-height: 1.25;
}

.banner-meta {
  margin-top: 5px;
  color: var(--color-muted);
  font-size: 15px;
  line-height: 1.5;
}

.banner-stats {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
}

.home-section-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-top: 2px;
}

.home-section-head h2 {
  font-size: 18px;
  line-height: 1.35;
}

.home-section-head p {
  color: var(--color-muted);
  font-size: 14px;
}
</style>
