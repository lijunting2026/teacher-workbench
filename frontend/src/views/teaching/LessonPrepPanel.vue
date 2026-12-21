<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createLessonPlan,
  createTermPlanItem,
  fetchLessonPlanDetail,
  fetchLessonPlans,
  fetchTeachingResources,
  fetchTermPlan,
  updateLessonPlan,
  updateTermPlanItem,
  type LessonPlan,
  type LessonPlanDetail,
  type TeachingClass,
  type TeachingResource,
  type TermPlanItem,
} from '../../api/teaching'
import {
  DIFFICULTY_LABELS,
  LESSON_STATUS_LABELS,
  LESSON_STATUS_OPTIONS,
  RESOURCE_TYPE_LABELS,
  TERM_STATUS_LABELS,
  TERM_STATUS_OPTIONS,
  errorMessage,
  formatDate,
  todayIso,
} from './teaching-utils'

interface LessonDraft {
  title: string
  subject_name: string
  class_id: string
  lesson_date: string
  status: string
  objectives: string
  key_points: string
  difficulties: string
  procedure: string
  board_design: string
  homework: string
  reflection: string
  weak_points: string
  resource_ids: string[]
}

interface TermDraft {
  semester_label: string
  subject_name: string
  week_no: number | null
  title: string
  focus: string
  status: string
  start_date: string
  end_date: string
}

defineProps<{
  classes: TeachingClass[]
}>()

const emit = defineEmits<{
  (event: 'changed'): void
}>()

const message = useMessage()
const activeTab = ref<'lessons' | 'term'>('lessons')
const lessonPlans = ref<LessonPlan[]>([])
const resources = ref<TeachingResource[]>([])
const termItems = ref<TermPlanItem[]>([])
const loading = ref(true)
const detailLoading = ref(false)
const saving = ref(false)
const loadError = ref('')
const search = ref('')
const selectedId = ref<string | null>(null)
const editingId = ref<string | null>(null)
const detail = ref<LessonPlanDetail | null>(null)

const lessonForm = reactive<LessonDraft>(emptyLessonDraft())

const termModalOpen = ref(false)
const termEditingId = ref<string | null>(null)
const termSaving = ref(false)
const termForm = reactive<TermDraft>(emptyTermDraft())

function defaultSemesterLabel(): string {
  const iso = todayIso()
  const year = Number(iso.slice(0, 4))
  const month = Number(iso.slice(5, 7))
  return month >= 8 ? `${year}年秋季学期` : `${year}年春季学期`
}

function emptyLessonDraft(): LessonDraft {
  return {
    title: '',
    subject_name: '数学',
    class_id: '',
    lesson_date: '',
    status: 'draft',
    objectives: '',
    key_points: '',
    difficulties: '',
    procedure: '',
    board_design: '',
    homework: '',
    reflection: '',
    weak_points: '',
    resource_ids: [],
  }
}

function emptyTermDraft(): TermDraft {
  return {
    semester_label: defaultSemesterLabel(),
    subject_name: '数学',
    week_no: null,
    title: '',
    focus: '',
    status: 'planned',
    start_date: '',
    end_date: '',
  }
}

function lessonStatusClass(status: string): string {
  if (status === 'ready') {
    return 'primary'
  }
  if (status === 'archived') {
    return 'muted'
  }
  return 'accent'
}

function termStatusClass(status: string): string {
  if (status === 'done') {
    return 'primary'
  }
  if (status === 'in_progress') {
    return 'accent'
  }
  return 'muted'
}

function fillLessonForm(data: LessonPlan): void {
  lessonForm.title = data.title
  lessonForm.subject_name = data.subject_name
  lessonForm.class_id = data.class_id ?? ''
  lessonForm.lesson_date = data.lesson_date ?? ''
  lessonForm.status = data.status
  lessonForm.objectives = data.objectives
  lessonForm.key_points = data.key_points
  lessonForm.difficulties = data.difficulties
  lessonForm.procedure = data.procedure
  lessonForm.board_design = data.board_design
  lessonForm.homework = data.homework
  lessonForm.reflection = data.reflection
  lessonForm.weak_points = data.weak_points
  lessonForm.resource_ids = [...data.resource_ids]
}

function startNewLesson(): void {
  editingId.value = null
  selectedId.value = null
  detail.value = null
  Object.assign(lessonForm, emptyLessonDraft())
}

async function refreshList(preferId?: string | null): Promise<void> {
  lessonPlans.value = await fetchLessonPlans({ search: search.value })
  const targetId =
    preferId ??
    (selectedId.value && lessonPlans.value.some((item) => item.id === selectedId.value)
      ? selectedId.value
      : lessonPlans.value[0]?.id ?? null)
  if (targetId) {
    await openLesson(targetId)
  } else {
    startNewLesson()
  }
}

async function loadAll(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    const [plans, resourceRows, terms] = await Promise.all([
      fetchLessonPlans({ search: search.value }),
      fetchTeachingResources(),
      fetchTermPlan(),
    ])
    lessonPlans.value = plans
    resources.value = resourceRows
    termItems.value = terms
    if (plans.length) {
      await openLesson(plans[0].id)
    } else {
      startNewLesson()
    }
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

async function loadLessonList(): Promise<void> {
  try {
    lessonPlans.value = await fetchLessonPlans({ search: search.value })
  } catch (error) {
    message.error(errorMessage(error))
  }
}

async function openLesson(lessonId: string): Promise<void> {
  selectedId.value = lessonId
  editingId.value = lessonId
  detailLoading.value = true
  try {
    const data = await fetchLessonPlanDetail(lessonId)
    detail.value = data
    fillLessonForm(data)
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    detailLoading.value = false
  }
}

async function saveLesson(): Promise<void> {
  if (saving.value) {
    return
  }
  const title = lessonForm.title.trim()
  if (!title) {
    message.info('请填写教案标题')
    return
  }
  saving.value = true
  try {
    const payload = {
      title,
      subject_name: lessonForm.subject_name.trim() || '数学',
      class_id: lessonForm.class_id || null,
      lesson_date: lessonForm.lesson_date || null,
      status: lessonForm.status,
      objectives: lessonForm.objectives,
      key_points: lessonForm.key_points,
      difficulties: lessonForm.difficulties,
      procedure: lessonForm.procedure,
      board_design: lessonForm.board_design,
      homework: lessonForm.homework,
      reflection: lessonForm.reflection,
      weak_points: lessonForm.weak_points,
      resource_ids: [...lessonForm.resource_ids],
    }
    const saved = editingId.value
      ? await updateLessonPlan(editingId.value, payload)
      : await createLessonPlan(payload)
    await refreshList(saved.id)
    message.success(editingId.value ? '教案已更新' : '教案已保存')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

function openTermCreate(): void {
  termEditingId.value = null
  Object.assign(termForm, emptyTermDraft())
  termModalOpen.value = true
}

function openTermEdit(item: TermPlanItem): void {
  termEditingId.value = item.id
  termForm.semester_label = item.semester_label
  termForm.subject_name = item.subject_name
  termForm.week_no = item.week_no
  termForm.title = item.title
  termForm.focus = item.focus
  termForm.status = item.status
  termForm.start_date = item.start_date ?? ''
  termForm.end_date = item.end_date ?? ''
  termModalOpen.value = true
}

async function saveTerm(): Promise<void> {
  if (termSaving.value) {
    return
  }
  const title = termForm.title.trim()
  if (!title) {
    message.info('请填写学期计划标题')
    return
  }
  if (termForm.start_date && termForm.end_date && termForm.start_date > termForm.end_date) {
    message.info('开始日期不能晚于结束日期')
    return
  }
  termSaving.value = true
  try {
    const payload = {
      semester_label: termForm.semester_label.trim(),
      subject_name: termForm.subject_name.trim() || '数学',
      week_no: termForm.week_no ? Number(termForm.week_no) : null,
      title,
      focus: termForm.focus,
      status: termForm.status,
      start_date: termForm.start_date || null,
      end_date: termForm.end_date || null,
    }
    if (termEditingId.value) {
      await updateTermPlanItem(termEditingId.value, payload)
      message.success('学期计划已更新')
    } else {
      await createTermPlanItem(payload)
      message.success('学期计划已添加')
    }
    termItems.value = await fetchTermPlan()
    termModalOpen.value = false
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    termSaving.value = false
  }
}

onMounted(() => {
  void loadAll()
})
</script>

<template>
  <section class="cls-page lesson-prep-panel">
    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>备课与学期计划</h2>
          <p>教案可关联教学资源和错题薄弱点；学期计划按周次整理教学重点，不自动生成虚构内容。</p>
        </div>
        <div class="cls-segmented" role="tablist" aria-label="备课视图">
          <button
            type="button"
            class="lesson-tab-btn"
            :class="{ active: activeTab === 'lessons' }"
            :aria-selected="activeTab === 'lessons'"
            @click="activeTab = 'lessons'"
          >
            教案
          </button>
          <button
            type="button"
            class="term-tab-btn"
            :class="{ active: activeTab === 'term' }"
            :aria-selected="activeTab === 'term'"
            @click="activeTab = 'term'"
          >
            学期计划
          </button>
        </div>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadAll">重试</button>
      </p>

      <div v-if="loading" class="cls-loading">正在加载备课数据…</div>

      <template v-else>
        <template v-if="activeTab === 'lessons'">
          <div class="cls-toolbar">
            <form class="cls-toolbar-group lesson-search" @submit.prevent="loadLessonList">
              <input
                v-model="search"
                class="cls-input small lesson-search-input"
                type="search"
                placeholder="搜索教案标题、目标或重难点"
              />
              <button type="submit" class="cls-btn small lesson-search-btn">搜索</button>
            </form>
            <div class="cls-toolbar-group">
              <span class="toolbar-hint">共 {{ lessonPlans.length }} 份教案</span>
              <button type="button" class="cls-btn primary small new-lesson-btn" @click="startNewLesson">
                <AppIcon name="plus" :size="15" />
                新建教案
              </button>
            </div>
          </div>

          <div class="lesson-layout">
            <aside class="lesson-list" aria-label="教案列表">
              <article
                v-for="plan in lessonPlans"
                :key="plan.id"
                class="lesson-list-item"
                :class="{ active: selectedId === plan.id }"
                role="button"
                tabindex="0"
                @click="openLesson(plan.id)"
                @keydown.enter="openLesson(plan.id)"
              >
                <div class="lesson-item-head">
                  <h3 class="lesson-title">{{ plan.title }}</h3>
                  <span class="cls-tag" :class="lessonStatusClass(plan.status)">
                    {{ LESSON_STATUS_LABELS[plan.status] ?? plan.status }}
                  </span>
                </div>
                <p class="lesson-item-meta">
                  {{ plan.class_name || '未关联班级' }}
                  <template v-if="plan.lesson_date"> · {{ formatDate(plan.lesson_date) }}</template>
                </p>
                <p class="lesson-item-foot">
                  关联资源 {{ plan.resource_count }} 个
                  <span>{{ plan.subject_name }}</span>
                </p>
              </article>
              <div v-if="!lessonPlans.length" class="cls-empty">
                <strong>还没有教案</strong>
                <p>点击“新建教案”，先写出目标、重难点和教学过程。</p>
              </div>
            </aside>

            <div class="lesson-editor cls-card">
              <div v-if="detailLoading" class="cls-loading">正在读取教案详情…</div>
              <form v-else class="lesson-form" @submit.prevent="saveLesson">
                <div class="editor-head">
                  <div>
                    <h3>{{ editingId ? '编辑教案' : '新建教案' }}</h3>
                    <p>{{ editingId ? '保存后会保留当前关联资源' : '填写完成后保存为草稿或已就绪。' }}</p>
                  </div>
                  <span v-if="editingId" class="cls-chip primary">{{ editingId ? '已有教案' : '新教案' }}</span>
                  <span v-else class="cls-chip accent">新教案</span>
                </div>

                <div class="cls-form-grid">
                  <label class="cls-field field-span-2">
                    <span>教案标题</span>
                    <input
                      v-model="lessonForm.title"
                      class="cls-input lesson-title-input"
                      type="text"
                      maxlength="160"
                      placeholder="例如：函数的单调性"
                    />
                  </label>
                  <label class="cls-field">
                    <span>班级</span>
                    <select v-model="lessonForm.class_id" class="cls-select lesson-class-select">
                      <option value="">暂不关联班级</option>
                      <option v-for="item in classes" :key="item.id" :value="item.id">
                        {{ item.name }}（{{ item.student_count }} 人）
                      </option>
                    </select>
                  </label>
                  <label class="cls-field">
                    <span>学科</span>
                    <input v-model="lessonForm.subject_name" class="cls-input" type="text" maxlength="80" />
                  </label>
                  <label class="cls-field">
                    <span>授课日期</span>
                    <input v-model="lessonForm.lesson_date" class="cls-input lesson-date-input" type="date" />
                  </label>
                  <label class="cls-field">
                    <span>状态</span>
                    <select v-model="lessonForm.status" class="cls-select lesson-status-select">
                      <option v-for="item in LESSON_STATUS_OPTIONS" :key="item.value" :value="item.value">
                        {{ item.label }}
                      </option>
                    </select>
                  </label>
                </div>

                <div class="form-section">
                  <h4>教学设计与过程</h4>
                  <div class="form-grid-2">
                    <label class="cls-field">
                      <span>教学目标</span>
                      <textarea
                        v-model="lessonForm.objectives"
                        class="cls-textarea lesson-objectives-input"
                        rows="3"
                        placeholder="学生能理解什么、会做什么"
                      ></textarea>
                    </label>
                    <label class="cls-field">
                      <span>教学重点</span>
                      <textarea
                        v-model="lessonForm.key_points"
                        class="cls-textarea lesson-key-input"
                        rows="3"
                        placeholder="本节课需要落实的核心内容"
                      ></textarea>
                    </label>
                    <label class="cls-field">
                      <span>教学难点</span>
                      <textarea
                        v-model="lessonForm.difficulties"
                        class="cls-textarea lesson-difficulty-input"
                        rows="3"
                        placeholder="学生容易卡住的地方"
                      ></textarea>
                    </label>
                    <label class="cls-field">
                      <span>教学过程</span>
                      <textarea
                        v-model="lessonForm.procedure"
                        class="cls-textarea lesson-procedure-input"
                        rows="5"
                        placeholder="导入—探究—例题—变式—小结"
                      ></textarea>
                    </label>
                    <label class="cls-field">
                      <span>板书设计</span>
                      <textarea
                        v-model="lessonForm.board_design"
                        class="cls-textarea"
                        rows="3"
                        placeholder="主板书、例题区与易错点"
                      ></textarea>
                    </label>
                    <label class="cls-field">
                      <span>课后作业</span>
                      <textarea
                        v-model="lessonForm.homework"
                        class="cls-textarea"
                        rows="3"
                        placeholder="教材页码、题号或分层作业"
                      ></textarea>
                    </label>
                  </div>
                </div>

                <div class="form-section">
                  <h4>复盘与薄弱点</h4>
                  <div class="form-grid-2">
                    <label class="cls-field">
                      <span>课后反思</span>
                      <textarea
                        v-model="lessonForm.reflection"
                        class="cls-textarea"
                        rows="3"
                        placeholder="课堂反馈、时间分配与改进点"
                      ></textarea>
                    </label>
                    <label class="cls-field">
                      <span>学生薄弱点</span>
                      <textarea
                        v-model="lessonForm.weak_points"
                        class="cls-textarea lesson-weak-input"
                        rows="3"
                        placeholder="可据此设计分层作业"
                      ></textarea>
                    </label>
                  </div>
                </div>

                <div class="form-section">
                  <div class="resource-link-head">
                    <div>
                      <h4>关联教学资源</h4>
                      <p>从“教学资源”中选择要配合本节课使用的课件、学案或链接。</p>
                    </div>
                    <span class="cls-chip">已选 {{ lessonForm.resource_ids.length }} 个</span>
                  </div>
                  <div v-if="resources.length" class="resource-pick-list">
                    <label v-for="resource in resources" :key="resource.id" class="resource-pick">
                      <input
                        v-model="lessonForm.resource_ids"
                        class="lesson-resource-check"
                        type="checkbox"
                        :value="resource.id"
                        :data-resource-title="resource.title"
                      />
                      <span class="resource-pick-copy">
                        <strong>{{ resource.title }}</strong>
                        <small>{{ RESOURCE_TYPE_LABELS[resource.resource_type] ?? resource.resource_type }}</small>
                      </span>
                    </label>
                  </div>
                  <p v-else class="inline-empty">还没有教学资源，可先到“教学资源”中新建。</p>
                </div>

                <div v-if="detail?.wrong_questions.length" class="form-section">
                  <div class="resource-link-head">
                    <div>
                      <h4>关联错题薄弱点</h4>
                      <p>来自“考试与学情”中已关联本教案的错题记录。</p>
                    </div>
                    <span class="cls-chip accent">{{ detail.wrong_questions.length }} 项</span>
                  </div>
                  <div class="wrong-link-list">
                    <div v-for="item in detail.wrong_questions" :key="item.id" class="wrong-link-item">
                      <span class="cls-tag">{{ DIFFICULTY_LABELS[item.difficulty] ?? item.difficulty }}</span>
                      <strong>{{ item.knowledge_point }}</strong>
                      <span v-if="item.question_no">第 {{ item.question_no }} 题</span>
                      <span>{{ item.wrong_count }} / {{ item.total_count }} 人答错</span>
                    </div>
                  </div>
                </div>

                <footer class="editor-foot">
                  <span class="editor-hint">教案默认只保存在本机；资源关联可随时调整。</span>
                  <button type="submit" class="cls-btn primary save-lesson-btn" :disabled="saving">
                    {{ saving ? '保存中…' : editingId ? '保存教案' : '保存新教案' }}
                  </button>
                </footer>
              </form>
            </div>
          </div>
        </template>

        <template v-else>
          <div class="cls-toolbar">
            <div class="cls-toolbar-group">
              <span class="toolbar-hint">共 {{ termItems.length }} 项学期计划</span>
            </div>
            <div class="cls-toolbar-group">
              <button type="button" class="cls-btn primary small new-term-btn" @click="openTermCreate">
                <AppIcon name="plus" :size="15" />
                新建学期计划
              </button>
            </div>
          </div>

          <div v-if="termItems.length" class="cls-table-wrap">
            <table class="cls-table term-table">
              <thead>
                <tr>
                  <th>周次</th>
                  <th>计划标题与重点</th>
                  <th>学期 / 学科</th>
                  <th>日期范围</th>
                  <th>状态</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in termItems" :key="item.id" class="term-item">
                  <td class="num">
                    <span v-if="item.week_no" class="week-badge">第 {{ item.week_no }} 周</span>
                    <span v-else class="muted">未定周次</span>
                  </td>
                  <td>
                    <strong class="term-item-title">{{ item.title }}</strong>
                    <p v-if="item.focus" class="term-focus">{{ item.focus }}</p>
                  </td>
                  <td>
                    <span class="term-meta">{{ item.semester_label || '未填写学期' }}</span>
                    <small class="term-meta-sub">{{ item.subject_name }}</small>
                  </td>
                  <td class="num muted">
                    {{ item.start_date ? formatDate(item.start_date) : '—' }}
                    <template v-if="item.end_date"> — {{ formatDate(item.end_date) }}</template>
                  </td>
                  <td>
                    <span class="cls-tag" :class="termStatusClass(item.status)">
                      {{ TERM_STATUS_LABELS[item.status] ?? item.status }}
                    </span>
                  </td>
                  <td>
                    <button type="button" class="cls-action-link term-edit-btn" @click="openTermEdit(item)">
                      编辑
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="cls-empty">
            <strong>还没有学期计划</strong>
            <p>按周次记录教学重点，方便和教案、作业互相参照。</p>
          </div>
        </template>
      </template>
    </div>

    <Teleport to="body">
      <div v-if="termModalOpen" class="cls-modal-layer" role="dialog" aria-modal="true" aria-label="学期计划">
        <div class="cls-modal-backdrop" @click="termModalOpen = false"></div>
        <form class="cls-modal" @submit.prevent="saveTerm">
          <header class="cls-modal-head">
            <div>
              <h2>{{ termEditingId ? '编辑学期计划' : '新建学期计划' }}</h2>
              <p>周次可留空；起止日期用于辅助查看，不会自动改动课表。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="termModalOpen = false">
              <AppIcon name="close" :size="17" />
            </button>
          </header>
          <div class="cls-modal-body">
            <div class="cls-form-grid">
              <label class="cls-field field-span-2">
                <span>计划标题</span>
                <input
                  v-model="termForm.title"
                  class="cls-input term-title-input"
                  type="text"
                  maxlength="160"
                  placeholder="例如：函数与导数"
                />
              </label>
              <label class="cls-field">
                <span>学期</span>
                <input
                  v-model="termForm.semester_label"
                  class="cls-input term-semester-input"
                  type="text"
                  maxlength="80"
                  placeholder="例如：2026年秋季学期"
                />
              </label>
              <label class="cls-field">
                <span>学科</span>
                <input v-model="termForm.subject_name" class="cls-input" type="text" maxlength="80" />
              </label>
              <label class="cls-field">
                <span>周次</span>
                <input
                  v-model.number="termForm.week_no"
                  class="cls-input term-week-input"
                  type="number"
                  min="1"
                  max="30"
                  placeholder="选填"
                />
              </label>
              <label class="cls-field">
                <span>状态</span>
                <select v-model="termForm.status" class="cls-select term-status-select">
                  <option v-for="item in TERM_STATUS_OPTIONS" :key="item.value" :value="item.value">
                    {{ item.label }}
                  </option>
                </select>
              </label>
              <label class="cls-field">
                <span>开始日期</span>
                <input v-model="termForm.start_date" class="cls-input" type="date" />
              </label>
              <label class="cls-field">
                <span>结束日期</span>
                <input v-model="termForm.end_date" class="cls-input" type="date" />
              </label>
            </div>
            <label class="cls-field term-focus-field">
              <span>教学重点</span>
              <textarea
                v-model="termForm.focus"
                class="cls-textarea term-focus-input"
                rows="4"
                placeholder="本阶段要完成的知识点、题型与评价安排"
              ></textarea>
            </label>
          </div>
          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost" :disabled="termSaving" @click="termModalOpen = false">
              取消
            </button>
            <button type="submit" class="cls-btn primary save-term-btn" :disabled="termSaving">
              {{ termSaving ? '保存中…' : '保存计划' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.lesson-prep-panel {
  min-width: 0;
}

.toolbar-hint {
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.lesson-search {
  flex: 1 1 320px;
}

.lesson-search-input {
  max-width: 360px;
}

.lesson-layout {
  display: grid;
  grid-template-columns: minmax(250px, 0.72fr) minmax(0, 1.55fr);
  gap: 14px;
  align-items: start;
}

.lesson-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.lesson-list-item {
  padding: 12px 13px;
  border: 1px solid var(--color-line);
  border-radius: 13px;
  background: rgba(255, 253, 248, 0.78);
  cursor: pointer;
  transition:
    border-color var(--motion-fast) var(--ease-out),
    background var(--motion-fast) var(--ease-out),
    box-shadow var(--motion-fast) var(--ease-out);
}

.lesson-list-item:hover {
  border-color: #cbbda5;
  background: rgba(255, 253, 248, 0.96);
}

.lesson-list-item.active {
  border-color: var(--color-primary-2);
  background: linear-gradient(150deg, #fffdf8, var(--color-primary-soft));
  box-shadow: 0 5px 16px rgba(23, 34, 31, 0.07);
}

.lesson-item-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.lesson-title {
  min-width: 0;
  font-size: 15.5px;
  line-height: 1.4;
}

.lesson-item-meta,
.lesson-item-foot {
  margin-top: 5px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.lesson-item-foot {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  color: var(--color-muted-2);
}

.lesson-editor {
  padding: 16px;
  min-width: 0;
}

.editor-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 13px;
}

.editor-head h3 {
  font-size: 18px;
  line-height: 1.35;
}

.editor-head p {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.45;
}

.field-span-2 {
  grid-column: span 2;
}

.form-section {
  margin-top: 15px;
  padding-top: 14px;
  border-top: 1px solid var(--color-line-soft);
}

.form-section h4 {
  margin: 0 0 9px;
  font-size: 15.5px;
  line-height: 1.4;
}

.form-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 11px;
}

.resource-link-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 9px;
}

.resource-link-head p {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.resource-pick-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 7px;
}

.resource-pick {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border: 1px solid var(--color-line-soft);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.7);
  cursor: pointer;
}

.resource-pick input {
  width: 16px;
  height: 16px;
  accent-color: var(--color-primary);
  flex: none;
}

.resource-pick-copy {
  min-width: 0;
}

.resource-pick-copy strong,
.resource-pick-copy small {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.resource-pick-copy strong {
  font-size: 14px;
  line-height: 1.4;
}

.resource-pick-copy small {
  color: var(--color-muted);
  font-size: 12.5px;
}

.inline-empty {
  color: var(--color-muted);
  font-size: 14px;
}

.wrong-link-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.wrong-link-item {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  padding: 7px 10px;
  border-radius: 9px;
  background: rgba(241, 224, 197, 0.42);
  font-size: 14px;
  line-height: 1.45;
}

.wrong-link-item span:not(.cls-tag) {
  color: var(--color-muted);
}

.editor-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 16px;
  padding-top: 13px;
  border-top: 1px solid var(--color-line-soft);
}

.editor-hint {
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.term-table {
  min-width: 860px;
}

.week-badge {
  display: inline-flex;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
}

.term-item-title {
  font-size: 15px;
  line-height: 1.4;
}

.term-focus {
  margin-top: 3px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.term-meta,
.term-meta-sub {
  display: block;
}

.term-meta {
  font-size: 14px;
}

.term-meta-sub {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13px;
}

.term-focus-field {
  margin-top: 12px;
}

@media (max-width: 980px) {
  .lesson-layout {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 680px) {
  .form-grid-2 {
    grid-template-columns: 1fr;
  }
  .field-span-2 {
    grid-column: auto;
  }
}
</style>
