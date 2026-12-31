<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  fetchApplicationOverview,
  fetchApplicationProject,
  type ApplicationOverview,
  type ApplicationProjectDetail,
} from '../api/application'
import ApplicationContextBar from './application/ApplicationContextBar.vue'
import ApplicationHome from './application/ApplicationHome.vue'
import CriteriaPanel from './application/CriteriaPanel.vue'
import GapsPanel from './application/GapsPanel.vue'
import HistoryPanel from './application/HistoryPanel.vue'
import PackagePanel from './application/PackagePanel.vue'
import ProjectPanel from './application/ProjectPanel.vue'
import {
  APPLICATION_VIEWS,
  errorMessage,
  type ApplicationViewKey,
  type ApplicationWorkKey,
} from './application/application-utils'

const route = useRoute()
const router = useRouter()

const view = ref<ApplicationViewKey>(normalizeView(route.query.view))
const overview = ref<ApplicationOverview | null>(null)
const activeProjectId = ref(normalizeProjectId(route.query.project))
const detail = ref<ApplicationProjectDetail | null>(null)
const loading = ref(true)
const detailLoading = ref(false)
const loadError = ref('')
const detailError = ref('')

const projects = computed(() => overview.value?.projects ?? [])

const headerCopy = computed(() => {
  switch (view.value) {
    case 'project':
      return {
        eyebrow: 'APPLICATION · 当前项目',
        title: '当前项目',
        description:
          '查看申报类型、截止时间、材料完整度与缺口，预览或导出材料包；完整度仅作辅助参考。',
      }
    case 'package':
      return {
        eyebrow: 'APPLICATION · 材料包',
        title: '材料包',
        description:
          '通用骨架：封面、目录、材料清单、个人简介、工作总结、附件页；材料可关联标准并纳入或排除。',
      }
    case 'criteria':
      return {
        eyebrow: 'APPLICATION · 评审标准',
        title: '评审标准',
        description:
          '逐条录入评审标准并保留原文出处；标准与真实材料关联后，缺口清单自动更新。',
      }
    case 'gaps':
      return {
        eyebrow: 'APPLICATION · 缺口清单',
        title: '缺口清单',
        description:
          '缺什么、去哪里补、何时截止；自动缺口随材料补齐关闭，也可手动补充与忽略。',
      }
    case 'history':
      return {
        eyebrow: 'APPLICATION · 历史项目与快照',
        title: '历史项目与快照',
        description: '复制、归档项目；导出时自动留痕，可随时恢复到导出时的状态。',
      }
    default:
      return {
        eyebrow: 'APPLICATION · 申报工作台',
        title: '申报',
        description: '按清单收材料，缺口一目了然；不自动判定申报资格。',
      }
  }
})

function normalizeView(raw: unknown): ApplicationViewKey {
  const value = Array.isArray(raw) ? raw[0] : raw
  return typeof value === 'string' && APPLICATION_VIEWS.includes(value as ApplicationViewKey)
    ? (value as ApplicationViewKey)
    : 'home'
}

function normalizeProjectId(raw: unknown): string {
  const value = Array.isArray(raw) ? raw[0] : raw
  return typeof value === 'string' ? value : ''
}

function syncQuery(): void {
  const query: Record<string, string> = {}
  if (view.value !== 'home') {
    query.view = view.value
  }
  if (activeProjectId.value) {
    query.project = activeProjectId.value
  }
  void router.replace({ name: 'application', query })
}

function ensureProject(): void {
  if (
    activeProjectId.value &&
    overview.value?.projects.some((item) => item.id === activeProjectId.value)
  ) {
    return
  }
  activeProjectId.value =
    overview.value?.current_project?.id ?? overview.value?.projects[0]?.id ?? ''
}

async function loadOverview(silent = false): Promise<void> {
  if (!silent) {
    loading.value = true
  }
  try {
    overview.value = await fetchApplicationOverview()
    loadError.value = ''
    ensureProject()
  } catch (error) {
    if (!silent || !overview.value) {
      loadError.value = errorMessage(error)
    }
  } finally {
    loading.value = false
  }
}

async function loadDetail(silent = false): Promise<void> {
  if (!activeProjectId.value) {
    detail.value = null
    detailError.value = ''
    return
  }
  if (!silent) {
    detailLoading.value = true
  }
  try {
    detail.value = await fetchApplicationProject(activeProjectId.value)
    detailError.value = ''
  } catch (error) {
    detail.value = null
    detailError.value = errorMessage(error)
  } finally {
    detailLoading.value = false
  }
}

function selectView(key: ApplicationViewKey): void {
  if (view.value !== key) {
    view.value = key
  }
  if (key !== 'home' && key !== 'history' && !activeProjectId.value) {
    view.value = 'project'
    syncQuery()
    window.scrollTo(0, 0)
    return
  }
  syncQuery()
  window.scrollTo(0, 0)
}

function selectWork(key: ApplicationWorkKey): void {
  selectView(key)
}

function selectProject(id: string): void {
  if (activeProjectId.value === id) {
    return
  }
  activeProjectId.value = id
  if (!id) {
    void (async () => {
      await loadOverview(true)
      if (activeProjectId.value) {
        await loadDetail()
      } else {
        detail.value = null
      }
    })()
  }
}

function handleCreated(created: ApplicationProjectDetail): void {
  activeProjectId.value = created.id
  detail.value = created
  detailError.value = ''
  syncQuery()
  void loadOverview(true)
}

function handleChanged(): void {
  void (async () => {
    await loadOverview(true)
    if (activeProjectId.value) {
      await loadDetail(true)
    } else {
      detail.value = null
    }
  })()
}

function handleOpenProject(id: string): void {
  activeProjectId.value = id
  view.value = 'project'
  syncQuery()
  window.scrollTo(0, 0)
}

function goHome(): void {
  selectView('home')
}

watch(activeProjectId, (id) => {
  if (normalizeProjectId(route.query.project) !== id) {
    syncQuery()
  }
  void loadDetail()
})

watch(
  () => route.query.view,
  (raw) => {
    const next = normalizeView(raw)
    if (next !== view.value) {
      view.value = next
      window.scrollTo(0, 0)
    }
  },
)

watch(
  () => route.query.project,
  (raw) => {
    const next = normalizeProjectId(raw)
    if (next !== activeProjectId.value) {
      activeProjectId.value = next
    }
  },
)

onMounted(() => {
  void (async () => {
    await loadOverview()
    ensureProject()
    if (activeProjectId.value) {
      await loadDetail()
    }
  })()
})
</script>

<template>
  <section class="application-workbench">
    <p v-if="loadError" class="cls-error application-load-error" role="alert">
      <span>{{ loadError }}</span>
      <button type="button" class="cls-btn ghost small" @click="loadOverview()">重试</button>
    </p>

    <ApplicationHome
      v-if="view === 'home'"
      :overview="overview"
      :loading="loading"
      @select="selectWork"
    />

    <template v-else>
      <ApplicationContextBar
        :eyebrow="headerCopy.eyebrow"
        :title="headerCopy.title"
        :description="headerCopy.description"
        @back="goHome"
      />

      <p v-if="detailError" class="cls-error application-load-error" role="alert">
        <span>{{ detailError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadDetail()">重试</button>
      </p>

      <div v-if="detailLoading && !detail" class="cls-loading">正在加载申报项目…</div>

      <template v-else>
        <ProjectPanel
          v-if="view === 'project'"
          :detail="detail"
          :overview="overview"
          :projects="projects"
          :selected-project-id="activeProjectId"
          :loading="loading"
          @changed="handleChanged"
          @select-project="selectProject"
          @created="handleCreated"
          @go="selectView"
        />
        <PackagePanel
          v-else-if="view === 'package'"
          :detail="detail"
          :projects="projects"
          :selected-project-id="activeProjectId"
          @changed="handleChanged"
          @select-project="selectProject"
          @go="selectView"
        />
        <CriteriaPanel
          v-else-if="view === 'criteria'"
          :detail="detail"
          :projects="projects"
          :selected-project-id="activeProjectId"
          @changed="handleChanged"
          @select-project="selectProject"
          @go="selectView"
        />
        <GapsPanel
          v-else-if="view === 'gaps'"
          :detail="detail"
          :projects="projects"
          :selected-project-id="activeProjectId"
          @changed="handleChanged"
          @select-project="selectProject"
          @go="selectView"
        />
        <HistoryPanel
          v-else-if="view === 'history'"
          :detail="detail"
          :overview="overview"
          :projects="projects"
          :selected-project-id="activeProjectId"
          @changed="handleChanged"
          @select-project="selectProject"
          @created="handleCreated"
          @open-project="handleOpenProject"
        />
      </template>
    </template>
  </section>
</template>

<style scoped>
.application-workbench {
  min-width: 0;
}

.application-load-error {
  margin-bottom: 12px;
}
</style>
