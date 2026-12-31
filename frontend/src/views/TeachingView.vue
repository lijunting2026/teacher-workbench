<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchTeachingOverview, type TeachingOverview } from '../api/teaching'
import TeachingContextBar from '../components/TeachingContextBar.vue'
import AdjustmentsPanel from './teaching/AdjustmentsPanel.vue'
import AssignmentsPanel from './teaching/AssignmentsPanel.vue'
import ExamsPanel from './teaching/ExamsPanel.vue'
import LessonPrepPanel from './teaching/LessonPrepPanel.vue'
import LessonRoomPanel from './teaching/LessonRoomPanel.vue'
import PrintPanel from './teaching/PrintPanel.vue'
import ResourcesPanel from './teaching/ResourcesPanel.vue'
import TeachingHome from './teaching/TeachingHome.vue'
import {
  TEACHING_VIEWS,
  errorMessage,
  type TeachingViewKey,
} from './teaching/teaching-utils'
import TimetableWorkbench from './timetable/TimetableWorkbench.vue'

const route = useRoute()
const router = useRouter()

const view = ref<TeachingViewKey>(normalizeView(route.query.view))
const overview = ref<TeachingOverview | null>(null)
const loading = ref(true)
const loadError = ref('')

const printDocumentId = computed<string | null>(() => {
  const raw = route.query.documentId
  const value = Array.isArray(raw) ? raw[0] : raw
  return typeof value === 'string' && value ? value : null
})

const headerCopy = computed(() => {
  switch (view.value) {
    case 'lesson-room':
      return {
        eyebrow: 'TEACHING · 课时作战室',
        title: '课时作战室',
        description: '多学科通用：按学科、教材册与课时一屏看全课标、外部资源、本地资源、教案与作业考试概况。',
      }
    case 'lesson-prep':
      return {
        eyebrow: 'TEACHING · 备课',
        title: '备课',
        description: '结构化教案与学期计划，可关联教学资源和学生错题薄弱点。',
      }
    case 'assignments':
      return {
        eyebrow: 'TEACHING · 作业',
        title: '作业',
        description: '登记布置、提交与批改情况；结合班级薄弱点生成分层作业草稿后再人工调整。',
      }
    case 'exams':
      return {
        eyebrow: 'TEACHING · 考试与学情',
        title: '考试与学情',
        description: '成绩导入先预览后提交，区分未录入与 0 分；错题关联教案，学情报告仅作教师内部参考。',
      }
    case 'print':
      return {
        eyebrow: 'TEACHING · 试卷打印',
        title: '试卷打印',
        description: 'A4 纵向或横向、多页输出，支持页眉页脚、学生答题卡与独立答案页。',
      }
    case 'adjustments':
      return {
        eyebrow: 'TEACHING · 调代课',
        title: '调代课',
        description: '人工确认后只影响当天实际安排，不覆盖学校正式周课表。',
      }
    case 'resources':
      return {
        eyebrow: 'TEACHING · 教学资源',
        title: '教学资源',
        description: '整理课件、学案、视频与链接，可收藏、统计使用次数、被备课引用并课堂演示。',
      }
    default:
      return {
        eyebrow: 'TEACHING · 教学工作台',
        title: '教学',
        description: '课表、备课、作业、考试、打印、调代课与资源都在当前窗口内完成。',
      }
  }
})

function normalizeView(raw: unknown): TeachingViewKey {
  const value = Array.isArray(raw) ? raw[0] : raw
  return typeof value === 'string' && TEACHING_VIEWS.includes(value as TeachingViewKey)
    ? (value as TeachingViewKey)
    : 'home'
}

async function loadOverview(silent = false): Promise<void> {
  if (!silent) {
    loading.value = true
  }
  try {
    overview.value = await fetchTeachingOverview()
    loadError.value = ''
  } catch (error) {
    if (!silent || !overview.value) {
      loadError.value = errorMessage(error)
    }
  } finally {
    loading.value = false
  }
}

function selectView(key: TeachingViewKey): void {
  if (view.value !== key) {
    view.value = key
  }
  const query = key === 'home' ? {} : { view: key }
  void router.replace({ name: 'teaching', query })
  window.scrollTo(0, 0)
}

function goHome(): void {
  selectView('home')
}

function handleOpenPrint(documentId: string): void {
  view.value = 'print'
  void router.push({ name: 'teaching', query: { view: 'print', documentId } })
  window.scrollTo(0, 0)
}

function handleChanged(): void {
  void loadOverview(true)
}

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

onMounted(() => {
  void loadOverview()
})
</script>

<template>
  <section class="teaching-workbench">
    <p v-if="loadError" class="cls-error teaching-load-error" role="alert">
      <span>{{ loadError }}</span>
      <button type="button" class="cls-btn ghost small" @click="loadOverview()">重试</button>
    </p>

    <TimetableWorkbench v-if="view === 'timetable'" @back="goHome" />

    <TeachingHome
      v-else-if="view === 'home'"
      :overview="overview"
      :loading="loading"
      @select="selectView"
    />

    <template v-else>
      <TeachingContextBar
        :eyebrow="headerCopy.eyebrow"
        :title="headerCopy.title"
        :description="headerCopy.description"
        @back="goHome"
      />

      <LessonRoomPanel
        v-if="view === 'lesson-room'"
        @select="selectView"
      />
      <LessonPrepPanel
        v-else-if="view === 'lesson-prep'"
        :classes="overview?.classes ?? []"
        @changed="handleChanged"
      />
      <AssignmentsPanel
        v-else-if="view === 'assignments'"
        :classes="overview?.classes ?? []"
        @changed="handleChanged"
      />
      <ExamsPanel
        v-else-if="view === 'exams'"
        :classes="overview?.classes ?? []"
        @changed="handleChanged"
        @open-print="handleOpenPrint"
      />
      <PrintPanel
        v-else-if="view === 'print'"
        :classes="overview?.classes ?? []"
        :initial-document-id="printDocumentId"
        @changed="handleChanged"
      />
      <AdjustmentsPanel
        v-else-if="view === 'adjustments'"
        :classes="overview?.classes ?? []"
        @changed="handleChanged"
      />
      <ResourcesPanel
        v-else-if="view === 'resources'"
        @changed="handleChanged"
      />
    </template>
  </section>
</template>

<style scoped>
.teaching-workbench {
  min-width: 0;
}

.teaching-load-error {
  margin-bottom: 12px;
}
</style>
