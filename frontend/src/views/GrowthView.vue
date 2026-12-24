<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchGrowthOverview, type GrowthOverview } from '../api/growth'
import GrowthContextBar from '../components/GrowthContextBar.vue'
import ActivitiesPanel from './growth/ActivitiesPanel.vue'
import GrowthHome from './growth/GrowthHome.vue'
import RecordsPanel from './growth/RecordsPanel.vue'
import ReflectionsPanel from './growth/ReflectionsPanel.vue'
import SummariesPanel from './growth/SummariesPanel.vue'
import {
  GROWTH_VIEWS,
  errorMessage,
  type GrowthViewKey,
  type GrowthWorkKey,
} from './growth/growth-utils'

const route = useRoute()
const router = useRouter()

const view = ref<GrowthViewKey>(normalizeView(route.query.view))
const overview = ref<GrowthOverview | null>(null)
const loading = ref(true)
const loadError = ref('')
const focusReminders = ref(false)

const headerCopy = computed(() => {
  switch (view.value) {
    case 'records':
      return {
        eyebrow: 'GROWTH · 成长档案',
        title: '成长档案',
        description:
          '证书、荣誉、培训、听课、公开课与课题；到期前 90 天开始提醒，核验状态与佐证材料一目了然。',
      }
    case 'activities':
      return {
        eyebrow: 'GROWTH · 教育活动',
        title: '教育活动',
        description:
          '记录主题班会、实践活动、志愿服务与讲座，说明本人角色，并保存过程图片作为佐证。',
      }
    case 'summaries':
      return {
        eyebrow: 'GROWTH · 工作总结',
        title: '工作总结',
        description:
          '按月度、季度、年度、学期或自定义区间汇总真实记录，每条可回溯来源；事实版不依赖 AI，可导出 DOCX / PDF。',
      }
    case 'reflection':
      return {
        eyebrow: 'GROWTH · 课后复盘',
        title: '课后复盘',
        description:
          '一节课后用一句话记下顺利、卡点、下次调整；任填一项即可，不强制，随时可以跳过。',
      }
    default:
      return {
        eyebrow: 'GROWTH · 成长工作台',
        title: '成长',
        description: '平时记，月末能出总结，申报能取用。',
      }
  }
})

function normalizeView(raw: unknown): GrowthViewKey {
  const value = Array.isArray(raw) ? raw[0] : raw
  return typeof value === 'string' && GROWTH_VIEWS.includes(value as GrowthViewKey)
    ? (value as GrowthViewKey)
    : 'home'
}

async function loadOverview(silent = false): Promise<void> {
  if (!silent) {
    loading.value = true
  }
  try {
    overview.value = await fetchGrowthOverview()
    loadError.value = ''
  } catch (error) {
    if (!silent || !overview.value) {
      loadError.value = errorMessage(error)
    }
  } finally {
    loading.value = false
  }
}

function selectView(key: GrowthViewKey): void {
  if (view.value !== key) {
    view.value = key
  }
  const query = key === 'home' ? {} : { view: key }
  void router.replace({ name: 'growth', query })
  window.scrollTo(0, 0)
}

function selectWork(key: GrowthWorkKey): void {
  if (key === 'reminders') {
    focusReminders.value = true
    selectView('records')
    return
  }
  selectView(key)
}

function goHome(): void {
  focusReminders.value = false
  selectView('home')
}

function handleRemindersShown(): void {
  focusReminders.value = false
}

function handleChanged(): void {
  void loadOverview(true)
}

watch(
  () => route.query.view,
  (raw) => {
    const next = normalizeView(raw)
    if (next !== view.value) {
      focusReminders.value = false
      view.value = next
      window.scrollTo(0, 0)
    }
  },
)

onMounted(() => {
  void loadOverview()
})
</script>

<template>
  <section class="growth-workbench">
    <p v-if="loadError" class="cls-error growth-load-error" role="alert">
      <span>{{ loadError }}</span>
      <button type="button" class="cls-btn ghost small" @click="loadOverview()">重试</button>
    </p>

    <GrowthHome
      v-if="view === 'home'"
      :overview="overview"
      :loading="loading"
      @select="selectWork"
    />

    <template v-else>
      <GrowthContextBar
        :eyebrow="headerCopy.eyebrow"
        :title="headerCopy.title"
        :description="headerCopy.description"
        @back="goHome"
      />

      <RecordsPanel
        v-if="view === 'records'"
        :focus-reminders="focusReminders"
        @changed="handleChanged"
        @reminders-shown="handleRemindersShown"
      />
      <ActivitiesPanel
        v-else-if="view === 'activities'"
        @changed="handleChanged"
      />
      <SummariesPanel
        v-else-if="view === 'summaries'"
        @changed="handleChanged"
      />
      <ReflectionsPanel
        v-else-if="view === 'reflection'"
        :classes="overview?.classes ?? []"
        @changed="handleChanged"
      />
    </template>
  </section>
</template>

<style scoped>
.growth-workbench {
  min-width: 0;
}

.growth-load-error {
  margin-bottom: 12px;
}
</style>
