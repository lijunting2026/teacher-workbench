<script setup lang="ts">
import { computed } from 'vue'

import AppIcon from '../../components/AppIcon.vue'
import type { TeachingOverview } from '../../api/teaching'
import type { TeachingWorkKey } from './teaching-utils'

interface WorkCard {
  key: TeachingWorkKey
  title: string
  description: string
  icon: string
  status: string
  meta: string
  action: string
  emphasized: boolean
}

interface WorkGroup {
  key: string
  title: string
  description: string
  cards: WorkCard[]
}

const props = defineProps<{
  overview: TeachingOverview | null
  loading: boolean
}>()

const emit = defineEmits<{
  (event: 'select', key: TeachingWorkKey): void
}>()

const groups = computed<WorkGroup[]>(() => {
  const data = props.overview
  const prepCards: WorkCard[] = [
    {
      key: 'lesson-room',
      title: '课时作战室',
      description: '按学科、教材册与课时一屏看全课标、外部资源、本地资源、教案及作业考试概况。',
      icon: 'knowledge',
      status: '多学科通用',
      meta: '自建 / 导入 / 外链直达',
      action: '进入作战室',
      emphasized: false,
    },
    {
      key: 'lesson-prep',
      title: '备课',
      description: '结构化教案、学期计划，关联教学资源与学生薄弱点。',
      icon: 'document',
      status: data ? `${data.lesson_plan_count} 份教案` : '教案与计划',
      meta: data ? `${data.term_plan_open_count} 项学期计划未完成` : '校内备课',
      action: '进入备课',
      emphasized: false,
    },
    {
      key: 'resources',
      title: '教学资源',
      description: '整理课件、学案、视频与链接，收藏、引用并一键进入课堂演示。',
      icon: 'inbox',
      status: data ? `${data.resource_count} 个资源` : '本地资源',
      meta: '可被备课引用',
      action: '打开资源',
      emphasized: false,
    },
  ]

  const implementCards: WorkCard[] = [
    {
      key: 'timetable',
      title: '本周课表',
      description: '个人、授课班级和年级三种视角；含早测 07:10—07:50 与晚修 19:00—20:30。',
      icon: 'teaching',
      status: data ? `${data.classes.length} 个班级` : '查看课表',
      meta: '个人 / 班级 / 年级',
      action: '打开课表',
      emphasized: true,
    },
    {
      key: 'assignments',
      title: '作业',
      description: '布置、提交与批改记录、讲评要点，并可按薄弱点生成分层作业草稿。',
      icon: 'application',
      status: data ? `${data.assignment_open_count} 项待批` : '布置与批改',
      meta: data ? `累计 ${data.assignment_count} 项` : '分层作业',
      action: '打开作业',
      emphasized: false,
    },
    {
      key: 'exams',
      title: '考试与学情',
      description: '成绩表导入与预览、统计、错题关联教案，以及班级和个人学情报告。',
      icon: 'growth',
      status: data ? `${data.exam_count} 场考试` : '成绩与学情',
      meta: '未录入与 0 分分开统计',
      action: '打开考试',
      emphasized: false,
    },
    {
      key: 'print',
      title: '试卷打印',
      description: 'A4 纵向或横向、页眉页脚、答题空间、学生答题卡与独立答案页。',
      icon: 'print',
      status: data ? `${data.print_document_count} 份文档` : '多页打印',
      meta: '答题卡默认包含',
      action: '进入打印',
      emphasized: false,
    },
    {
      key: 'adjustments',
      title: '调代课',
      description: '记录调课、代课、停课与临时增加，人工确认后只影响当天实际安排。',
      icon: 'today',
      status: data ? `今日 ${data.today_adjustment_count} 条` : '当天实际安排',
      meta: '不覆盖正式课表',
      action: '记录调整',
      emphasized: false,
    },
  ]

  return [
    {
      key: 'prep',
      title: '备课与教研',
      description: '先定课时，再找课标、资源与教案；多学科统一骨架。',
      cards: prepCards,
    },
    {
      key: 'implement',
      title: '教学实施',
      description: '课表、作业、考试、打印与临时调整，都在当前窗口完成。',
      cards: implementCards,
    },
  ]
})
</script>

<template>
  <section class="cls-page teaching-home">
    <div class="home-banner cls-card">
      <div>
        <p class="banner-eyebrow">TEACHING DESK · 教学工作台</p>
        <h2>今天教什么、批什么、还差什么</h2>
        <p class="banner-meta">
          课时作战室、备课、资源、课表、作业、考试、打印与调代课分两组呈现；成绩、错题与作业数据默认只保存在本机。
        </p>
      </div>
      <div v-if="overview" class="banner-stats">
        <span class="cls-chip primary">教案 <strong>{{ overview.lesson_plan_count }}</strong></span>
        <span class="cls-chip accent">待批作业 <strong>{{ overview.assignment_open_count }}</strong></span>
        <span class="cls-chip">考试 <strong>{{ overview.exam_count }}</strong></span>
        <span class="cls-chip">本地数据</span>
      </div>
    </div>

    <div class="home-section-head">
      <h2>教学工作项</h2>
      <p>按「备课与教研」与「教学实施」分组，进入后仍在当前窗口内切换。</p>
    </div>

    <div v-if="loading && !overview" class="cls-loading">正在整理教学数据…</div>

    <div v-else class="work-groups">
      <section v-for="group in groups" :key="group.key" class="work-group" :data-work-group="group.key">
        <header class="work-group-head">
          <div>
            <h3>{{ group.title }}</h3>
            <p>{{ group.description }}</p>
          </div>
          <span class="work-group-count">{{ group.cards.length }} 项</span>
        </header>

        <div class="work-item-grid">
          <article
            v-for="card in group.cards"
            :key="card.key"
            class="work-item is-clickable"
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
              <span>{{ card.meta }}</span>
              <span class="work-item-action">{{ card.action }} →</span>
            </div>
          </article>
        </div>
      </section>
    </div>
  </section>
</template>

<style scoped>
.teaching-home {
  display: flex;
  flex-direction: column;
  gap: 16px;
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
  font-size: 27px;
  line-height: 1.25;
}

.banner-meta {
  max-width: 760px;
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

.work-groups {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.work-group {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.work-group-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  padding: 0 2px 8px;
  border-bottom: 1px solid var(--color-line-soft);
}

.work-group-head h3 {
  font-family: var(--font-display);
  font-size: 17px;
  line-height: 1.3;
}

.work-group-head p {
  margin-top: 3px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.work-group-count {
  flex: none;
  padding: 2px 10px;
  border: 1px solid var(--color-line-soft);
  border-radius: 999px;
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.6;
}
</style>
