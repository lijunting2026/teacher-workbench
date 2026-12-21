<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'
import { useRoute, useRouter } from 'vue-router'

import AppIcon from '../../components/AppIcon.vue'
import ClassContextBar from '../../components/ClassContextBar.vue'
import { createClass, fetchClassOverview, type ClassSummary } from '../../api/classroom'
import ClassHome from './ClassHome.vue'
import FamilyContactPanel from './FamilyContactPanel.vue'
import RosterPanel from './RosterPanel.vue'
import SeatingPanel from './SeatingPanel.vue'
import TimelinePanel from './TimelinePanel.vue'
import WeeklyReportPanel from './WeeklyReportPanel.vue'
import { errorMessage } from './class-utils'

type ViewKey = 'home' | 'roster' | 'seating' | 'timeline' | 'weekly' | 'family'
type WorkKey = Exclude<ViewKey, 'home'>

const CLASS_STORAGE_KEY = 'teacherWorkbenchCurrentClass'
const VALID_VIEWS: ViewKey[] = ['home', 'roster', 'seating', 'timeline', 'weekly', 'family']

const route = useRoute()
const router = useRouter()
const message = useMessage()

const classes = ref<ClassSummary[]>([])
const classId = ref(localStorage.getItem(CLASS_STORAGE_KEY) ?? '')
const loading = ref(true)
const loadError = ref('')
const view = ref<ViewKey>(normalizeView(route.query.view))

const createOpen = ref(false)
const newClassName = ref('')
const creating = ref(false)

const currentClass = computed(() => classes.value.find((item) => item.id === classId.value) ?? null)
const effectiveView = computed<ViewKey>(() => (classes.value.length ? view.value : 'home'))

const headerCopy = computed(() => {
  switch (effectiveView.value) {
    case 'roster':
      return {
        eyebrow: 'CLASS · 学生名册',
        title: '学生名册',
        description: 'Excel 导入先预览再确认；删除二次确认后进入回收站，可恢复。',
      }
    case 'seating':
      return {
        eyebrow: 'CLASS · 座位表',
        title: '座位表',
        description: '拖动或点选换座；全部座位单页 A4 打印，支持纵向、横向与课堂投屏。',
      }
    case 'timeline':
      return {
        eyebrow: 'CLASS · 学生时间轴',
        title: '学生时间轴',
        description: '按学生查看成绩、表现、活动、作业与沟通记录，在抽屉内快速补充。',
      }
    case 'weekly':
      return {
        eyebrow: 'CLASS · 班级周报',
        title: '班级周报',
        description: '只汇总本周真实课表与记录，可编辑保存并导出 txt。',
      }
    case 'family':
      return {
        eyebrow: 'CLASS · 家校沟通',
        title: '家校沟通',
        description: '记录沟通事实并生成提醒草稿；不自动发送，不连接家长端。',
      }
    default:
      return {
        eyebrow: 'CLASS · 班级工作台',
        title: currentClass.value?.name || '班级',
        description: '名册、座位表、学生时间轴、班级周报与家校沟通，跟着当前班级走。',
      }
  }
})

function normalizeView(raw: unknown): ViewKey {
  const value = Array.isArray(raw) ? raw[0] : raw
  return typeof value === 'string' && VALID_VIEWS.includes(value as ViewKey)
    ? (value as ViewKey)
    : 'home'
}

async function loadOverview(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    const data = await fetchClassOverview()
    classes.value = data.classes
    if (!data.classes.some((item) => item.id === classId.value)) {
      classId.value = data.classes[0]?.id ?? ''
      persistClassId()
    }
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

function persistClassId(): void {
  if (classId.value) {
    localStorage.setItem(CLASS_STORAGE_KEY, classId.value)
  } else {
    localStorage.removeItem(CLASS_STORAGE_KEY)
  }
}

function handleClassChange(nextClassId: string): void {
  classId.value = nextClassId
  persistClassId()
}

function selectView(key: WorkKey | 'home'): void {
  const next = classes.value.length ? key : 'home'
  if (view.value !== next) {
    view.value = next
  }
  const query = next === 'home' ? {} : { view: next }
  void router.replace({ name: 'class', query })
  window.scrollTo(0, 0)
}

function goHome(): void {
  selectView('home')
}

function openCreate(): void {
  newClassName.value = ''
  createOpen.value = true
}

function closeCreate(): void {
  if (creating.value) {
    return
  }
  createOpen.value = false
}

async function submitCreate(): Promise<void> {
  if (creating.value) {
    return
  }
  const name = newClassName.value.trim()
  if (!name) {
    message.info('请填写班级名称，例如“高二4班”')
    return
  }
  creating.value = true
  try {
    const created = await createClass({ name })
    await loadOverview()
    classId.value = created.id
    persistClassId()
    createOpen.value = false
    message.success(`已创建 ${created.name}`)
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    creating.value = false
  }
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

watch(classId, persistClassId)

onMounted(() => {
  void loadOverview()
})
</script>

<template>
  <section class="class-workbench">
    <ClassContextBar
      :eyebrow="headerCopy.eyebrow"
      :title="headerCopy.title"
      :description="headerCopy.description"
      :classes="classes"
      :class-id="classId"
      :show-back="effectiveView !== 'home'"
      @back="goHome"
      @update:class-id="handleClassChange"
    >
      <template v-if="effectiveView === 'home'" #actions>
        <button type="button" class="cls-btn primary" @click="openCreate">
          <AppIcon name="plus" :size="16" />
          新建班级
        </button>
      </template>
    </ClassContextBar>

    <div v-if="loadError" class="cls-error" role="alert">
      <span>{{ loadError }}</span>
      <button type="button" class="cls-btn ghost small" @click="loadOverview">重试</button>
    </div>

    <div v-if="loading && !classes.length" class="cls-loading">正在加载班级信息…</div>

    <template v-else>
      <ClassHome
        v-if="effectiveView === 'home'"
        :classes="classes"
        :class-id="classId"
        @select="selectView"
        @create="openCreate"
      />
      <template v-else-if="classId">
        <RosterPanel
          v-if="effectiveView === 'roster'"
          :class-id="classId"
          @changed="loadOverview"
        />
        <SeatingPanel
          v-else-if="effectiveView === 'seating'"
          :class-id="classId"
          @go-roster="selectView('roster')"
          @changed="loadOverview"
        />
        <TimelinePanel
          v-else-if="effectiveView === 'timeline'"
          :class-id="classId"
          @go-roster="selectView('roster')"
        />
        <WeeklyReportPanel
          v-else-if="effectiveView === 'weekly'"
          :class-id="classId"
        />
        <FamilyContactPanel
          v-else-if="effectiveView === 'family'"
          :class-id="classId"
          @go-roster="selectView('roster')"
        />
      </template>
    </template>

    <Teleport to="body">
      <div v-if="createOpen" class="cls-modal-layer" role="dialog" aria-modal="true" aria-label="新建班级">
        <div class="cls-modal-backdrop" @click="closeCreate"></div>
        <form class="cls-modal narrow" @submit.prevent="submitCreate">
          <header class="cls-modal-head">
            <div>
              <h2>新建班级</h2>
              <p>输入“高二4班”这样的名称，系统会自动识别年级和班号。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeCreate">
              <AppIcon name="close" :size="17" />
            </button>
          </header>
          <div class="cls-modal-body">
            <label class="cls-field">
              <span>班级名称</span>
              <input
                v-model="newClassName"
                class="cls-input"
                type="text"
                maxlength="80"
                placeholder="例如：高二4班"
                autofocus
              />
              <small>如果同年级同班号已存在，系统会提示已存在，不会重复创建。</small>
            </label>
          </div>
          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost" :disabled="creating" @click="closeCreate">
              取消
            </button>
            <button type="submit" class="cls-btn primary" :disabled="creating">
              {{ creating ? '创建中…' : '创建班级' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.class-workbench {
  min-width: 0;
}
</style>
