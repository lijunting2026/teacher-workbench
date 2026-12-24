<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import GradingWorkbenchPanel from './GradingWorkbenchPanel.vue'
import {
  createAssignment,
  fetchAssignments,
  fetchTeachingResources,
  fetchWrongQuestions,
  updateAssignment,
  type Assignment,
  type TeachingClass,
  type TeachingResource,
  type WrongQuestion,
} from '../../api/teaching'
import {
  ASSIGNMENT_STATUS_LABELS,
  ASSIGNMENT_STATUS_OPTIONS,
  errorMessage,
  formatDate,
  todayIso,
} from './teaching-utils'

interface AssignmentDraft {
  class_id: string
  resource_id: string
  title: string
  subject_name: string
  description: string
  assigned_on: string
  due_on: string
  status: string
  submitted_count: number
  graded_count: number
  grading_notes: string
  review_points: string
  layered_plan: string
}

const props = defineProps<{
  classes: TeachingClass[]
}>()

const emit = defineEmits<{
  (event: 'changed'): void
}>()

const message = useMessage()
const assignments = ref<Assignment[]>([])
const resources = ref<TeachingResource[]>([])
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const filterStatus = ref('')
const filterClassId = ref('')
const modalOpen = ref(false)
const gradingAssignment = ref<Assignment | null>(null)
const editingId = ref<string | null>(null)
const formWrongs = ref<WrongQuestion[]>([])
const formWrongsLoading = ref(false)
const form = reactive<AssignmentDraft>(emptyDraft())

const totalStudents = computed(
  () => props.classes.find((item) => item.id === form.class_id)?.student_count ?? 0,
)

function emptyDraft(): AssignmentDraft {
  return {
    class_id: '',
    resource_id: '',
    title: '',
    subject_name: '数学',
    description: '',
    assigned_on: todayIso(),
    due_on: '',
    status: 'assigned',
    submitted_count: 0,
    graded_count: 0,
    grading_notes: '',
    review_points: '',
    layered_plan: '',
  }
}

function statusClass(status: string): string {
  if (status === 'reviewed') {
    return 'primary'
  }
  if (status === 'grading') {
    return 'accent'
  }
  if (status === 'collecting') {
    return 'primary'
  }
  return 'muted'
}

function submittedPercent(item: Assignment): number {
  if (item.total_students <= 0) {
    return 0
  }
  return Math.min(100, Math.round((item.submitted_count / item.total_students) * 100))
}

function gradedPercent(item: Assignment): number {
  if (item.total_students <= 0) {
    return 0
  }
  return Math.min(100, Math.round((item.graded_count / item.total_students) * 100))
}

async function loadAssignments(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    assignments.value = await fetchAssignments({
      classId: filterClassId.value || undefined,
      status: filterStatus.value || undefined,
    })
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

async function loadResources(): Promise<void> {
  try {
    resources.value = await fetchTeachingResources()
  } catch {
    resources.value = []
  }
}

async function loadFormWrongs(): Promise<void> {
  if (!form.class_id) {
    formWrongs.value = []
    return
  }
  formWrongsLoading.value = true
  try {
    formWrongs.value = await fetchWrongQuestions({ classId: form.class_id })
  } catch {
    formWrongs.value = []
  } finally {
    formWrongsLoading.value = false
  }
}

function openCreate(): void {
  editingId.value = null
  Object.assign(form, emptyDraft(), {
    class_id: filterClassId.value || props.classes[0]?.id || '',
  })
  modalOpen.value = true
  void loadFormWrongs()
}

function openEdit(item: Assignment): void {
  editingId.value = item.id
  form.class_id = item.class_id ?? ''
  form.resource_id = item.resource_id ?? ''
  form.title = item.title
  form.subject_name = item.subject_name
  form.description = item.description
  form.assigned_on = item.assigned_on
  form.due_on = item.due_on ?? ''
  form.status = item.status
  form.submitted_count = item.submitted_count
  form.graded_count = item.graded_count
  form.grading_notes = item.grading_notes
  form.review_points = item.review_points
  form.layered_plan = item.layered_plan
  modalOpen.value = true
  void loadFormWrongs()
}

function closeModal(): void {
  if (!saving.value) {
    modalOpen.value = false
  }
}

function openGrading(item: Assignment): void {
  gradingAssignment.value = item
}

function closeGrading(): void {
  gradingAssignment.value = null
}

async function handleGradingChanged(): Promise<void> {
  await loadAssignments()
  emit('changed')
}

function generateLayeredPlan(): void {
  const topWrongs = formWrongs.value
    .slice()
    .sort((first, second) => second.wrong_rate - first.wrong_rate)
    .slice(0, 3)
  const points = topWrongs.map((item) => item.knowledge_point)
  const primary = points[0] || form.review_points.trim() || '本单元核心知识'
  const secondary = points[1] || form.grading_notes.trim() || '典型错题'
  const basis = points.length
    ? `依据本班错题统计：${topWrongs
        .map((item) => `${item.knowledge_point}（${item.wrong_count}/${item.total_count}）`)
        .join('、')}`
    : '尚未关联本班错题，以下以当前讲评要点生成通用框架，请按学情调整。'
  form.layered_plan = [
    '分层作业草稿（请核对后使用）',
    basis,
    '',
    '【基础层｜人人过关】',
    `1. 围绕“${primary}”完成教材基础题，要求写出关键步骤。`,
    `2. 订正“${secondary}”相关错题，补充错因和正确思路。`,
    '',
    '【提升层｜变式迁移】',
    `1. 完成两道“${primary}”变式题，改变条件后重新判断与求解。`,
    '2. 对比本节课例题与变式题，写出适用条件与易错点。',
    '',
    '【拓展层｜综合应用】',
    `1. 设计或选做一道以“${primary}”为核心的综合题，说明解题策略。`,
    '2. 用自己的话总结本单元的方法结构，供下节课分享。',
  ].join('\n')
  message.info('已生成分层作业草稿，请根据学生情况继续修改')
}

async function saveAssignment(): Promise<void> {
  if (saving.value) {
    return
  }
  const title = form.title.trim()
  if (!title) {
    message.info('请填写作业标题')
    return
  }
  const submitted = Number(form.submitted_count) || 0
  const graded = Number(form.graded_count) || 0
  if (submitted < 0 || graded < 0) {
    message.info('提交和批改数量不能为负数')
    return
  }
  if (graded > submitted) {
    message.info('已批改数量不能超过已提交数量')
    return
  }
  if (totalStudents.value > 0 && submitted > totalStudents.value) {
    message.info(`已提交数量不能超过班级人数 ${totalStudents.value}`)
    return
  }
  if (form.due_on && form.assigned_on && form.due_on < form.assigned_on) {
    message.info('截止日期不能早于布置日期')
    return
  }

  saving.value = true
  try {
    const payload = {
      class_id: form.class_id || null,
      resource_id: form.resource_id || null,
      title,
      subject_name: form.subject_name.trim() || '数学',
      description: form.description,
      assigned_on: form.assigned_on || null,
      due_on: form.due_on || null,
      status: form.status,
      submitted_count: submitted,
      graded_count: graded,
      grading_notes: form.grading_notes,
      review_points: form.review_points,
      layered_plan: form.layered_plan,
    }
    if (editingId.value) {
      await updateAssignment(editingId.value, payload)
      message.success('作业记录已更新')
    } else {
      await createAssignment(payload)
      message.success('作业记录已创建')
    }
    modalOpen.value = false
    await loadAssignments()
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

watch(
  () => [filterClassId.value, filterStatus.value],
  () => {
    void loadAssignments()
  },
)

watch(
  () => form.class_id,
  () => {
    if (modalOpen.value) {
      void loadFormWrongs()
    }
  },
)

onMounted(() => {
  void Promise.all([loadAssignments(), loadResources()])
})
</script>

<template>
  <section class="cls-page assignments-panel">
    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>作业与分层设计</h2>
          <p>登记布置、提交与批改情况，记录讲评要点；分层作业由本地模板与真实薄弱点生成草稿，不调用 AI。</p>
        </div>
        <button type="button" class="cls-btn primary new-assignment-btn" @click="openCreate">
          <AppIcon name="plus" :size="16" />
          新建作业
        </button>
      </div>

      <div class="cls-toolbar">
        <div class="cls-toolbar-group">
          <label class="filter-field">
            <span>班级</span>
            <select v-model="filterClassId" class="cls-select small assignment-filter-class">
              <option value="">全部班级</option>
              <option v-for="item in classes" :key="item.id" :value="item.id">{{ item.name }}</option>
            </select>
          </label>
          <label class="filter-field">
            <span>状态</span>
            <select v-model="filterStatus" class="cls-select small assignment-filter-status">
              <option value="">全部状态</option>
              <option v-for="item in ASSIGNMENT_STATUS_OPTIONS" :key="item.value" :value="item.value">
                {{ item.label }}
              </option>
            </select>
          </label>
        </div>
        <span class="toolbar-hint">共 {{ assignments.length }} 项作业</span>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadAssignments">重试</button>
      </p>

      <div v-if="loading && !assignments.length" class="cls-loading">正在加载作业记录…</div>

      <div v-else-if="assignments.length" class="assignment-grid">
        <article v-for="item in assignments" :key="item.id" class="assignment-card">
          <header class="assignment-card-head">
            <div class="assignment-head-copy">
              <h3 class="assignment-title">{{ item.title }}</h3>
              <p>
                {{ item.class_name || '未关联班级' }} · {{ formatDate(item.assigned_on) }}
                <template v-if="item.due_on"> 截止 {{ formatDate(item.due_on) }}</template>
              </p>
            </div>
            <span class="cls-tag" :class="statusClass(item.status)">
              {{ ASSIGNMENT_STATUS_LABELS[item.status] ?? item.status }}
            </span>
          </header>

          <p v-if="item.description" class="assignment-desc">{{ item.description }}</p>

          <div class="rate-row">
            <div class="rate-head">
              <span>提交</span>
              <strong>{{ item.submitted_count }} / {{ item.total_students }} 人</strong>
            </div>
            <div class="progress-track">
              <span :style="{ width: `${submittedPercent(item)}%` }"></span>
            </div>
          </div>
          <div class="rate-row">
            <div class="rate-head">
              <span>已批改</span>
              <strong>{{ item.graded_count }} / {{ item.submitted_count }} 份</strong>
            </div>
            <div class="progress-track accent">
              <span :style="{ width: `${gradedPercent(item)}%` }"></span>
            </div>
          </div>

          <div v-if="item.review_points" class="assignment-note">
            <small>讲评要点</small>
            <span>{{ item.review_points }}</span>
          </div>
          <div v-if="item.layered_plan" class="assignment-note">
            <small>分层作业</small>
            <span>{{ item.layered_plan.split('\n').filter(Boolean)[0] }}</span>
          </div>

          <footer class="assignment-card-foot">
            <span class="resource-name">
              {{ item.resource_title ? `资源：${item.resource_title}` : '未关联教学资源' }}
            </span>
            <div class="assignment-card-actions">
              <button
                type="button"
                class="cls-btn secondary small grading-assignment-btn"
                @click="openGrading(item)"
              >
                批改台
              </button>
              <button type="button" class="cls-btn small edit-assignment-btn" @click="openEdit(item)">
                编辑与批改
              </button>
            </div>
          </footer>
        </article>
      </div>

      <div v-else class="cls-empty">
        <strong>还没有作业记录</strong>
        <p>新建作业后，可登记提交和批改人数，并结合错题生成分层作业草稿。</p>
      </div>
    </div>

    <Teleport to="body">
      <div v-if="modalOpen" class="cls-modal-layer" role="dialog" aria-modal="true" aria-label="编辑作业">
        <div class="cls-modal-backdrop" @click="closeModal"></div>
        <form class="cls-modal wide assignment-modal" @submit.prevent="saveAssignment">
          <header class="cls-modal-head">
            <div>
              <h2>{{ editingId ? '编辑作业与批改记录' : '新建作业' }}</h2>
              <p>提交、批改人数不能超过班级人数，已批改不能超过已提交；所有数字需人工核对。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeModal">
              <AppIcon name="close" :size="17" />
            </button>
          </header>

          <div class="cls-modal-body">
            <div class="cls-form-grid">
              <label class="cls-field field-span-2">
                <span>作业标题</span>
                <input
                  v-model="form.title"
                  class="cls-input assignment-title-input"
                  type="text"
                  maxlength="160"
                  placeholder="例如：函数单调性分层练习"
                />
              </label>
              <label class="cls-field">
                <span>班级</span>
                <select v-model="form.class_id" class="cls-select assignment-class-select">
                  <option value="">暂不关联班级</option>
                  <option v-for="item in classes" :key="item.id" :value="item.id">
                    {{ item.name }}（{{ item.student_count }} 人）
                  </option>
                </select>
              </label>
              <label class="cls-field">
                <span>关联教学资源</span>
                <select v-model="form.resource_id" class="cls-select assignment-resource-select">
                  <option value="">不关联资源</option>
                  <option v-for="item in resources" :key="item.id" :value="item.id">{{ item.title }}</option>
                </select>
              </label>
              <label class="cls-field">
                <span>学科</span>
                <input v-model="form.subject_name" class="cls-input" type="text" maxlength="80" />
              </label>
              <label class="cls-field">
                <span>状态</span>
                <select v-model="form.status" class="cls-select assignment-status-select">
                  <option v-for="item in ASSIGNMENT_STATUS_OPTIONS" :key="item.value" :value="item.value">
                    {{ item.label }}
                  </option>
                </select>
              </label>
              <label class="cls-field">
                <span>布置日期</span>
                <input v-model="form.assigned_on" class="cls-input assignment-assigned-input" type="date" />
              </label>
              <label class="cls-field">
                <span>截止日期</span>
                <input v-model="form.due_on" class="cls-input assignment-due-input" type="date" />
              </label>
              <label class="cls-field">
                <span>已提交人数（班级 {{ totalStudents }} 人）</span>
                <input
                  v-model.number="form.submitted_count"
                  class="cls-input assignment-submitted-input"
                  type="number"
                  min="0"
                  :max="totalStudents || undefined"
                />
              </label>
              <label class="cls-field">
                <span>已批改份数</span>
                <input
                  v-model.number="form.graded_count"
                  class="cls-input assignment-graded-input"
                  type="number"
                  min="0"
                  :max="Number(form.submitted_count) || undefined"
                />
              </label>
            </div>

            <label class="cls-field block-field">
              <span>作业内容与要求</span>
              <textarea
                v-model="form.description"
                class="cls-textarea assignment-desc-input"
                rows="3"
                placeholder="布置哪些题、提交方式与格式要求"
              ></textarea>
            </label>

            <div class="two-column-fields">
              <label class="cls-field">
                <span>批改记录</span>
                <textarea
                  v-model="form.grading_notes"
                  class="cls-textarea"
                  rows="4"
                  placeholder="典型错误、书写问题、需要面批的学生"
                ></textarea>
              </label>
              <label class="cls-field">
                <span>讲评要点</span>
                <textarea
                  v-model="form.review_points"
                  class="cls-textarea assignment-review-input"
                  rows="4"
                  placeholder="课上重点讲评哪几题、强调什么方法"
                ></textarea>
              </label>
            </div>

            <section class="layer-section">
              <div class="layer-head">
                <div>
                  <h3>分层作业设计</h3>
                  <p>按“基础—提升—拓展”组织，可结合本班错题自动生成草稿后再修改。</p>
                </div>
                <button
                  type="button"
                  class="cls-btn secondary small generate-layered-btn"
                  :disabled="formWrongsLoading"
                  @click="generateLayeredPlan"
                >
                  {{ formWrongsLoading ? '读取错题…' : '按薄弱点生成草稿' }}
                </button>
              </div>
              <p v-if="formWrongs.length" class="weak-point-line">
                当前班级高频错题：
                <span v-for="item in formWrongs.slice(0, 4)" :key="item.id" class="cls-tag accent">
                  {{ item.knowledge_point }} {{ item.wrong_rate }}%
                </span>
              </p>
              <label class="cls-field">
                <span>分层作业草稿（可编辑）</span>
                <textarea
                  v-model="form.layered_plan"
                  class="cls-textarea layered-plan-input"
                  rows="10"
                  placeholder="基础层 / 提升层 / 拓展层"
                ></textarea>
              </label>
            </section>
          </div>

          <footer class="cls-modal-foot">
            <button type="button" class="cls-btn ghost" :disabled="saving" @click="closeModal">取消</button>
            <button type="submit" class="cls-btn primary save-assignment-btn" :disabled="saving">
              {{ saving ? '保存中…' : '保存作业' }}
            </button>
          </footer>
        </form>
      </div>
    </Teleport>

    <Teleport to="body">
      <div
        v-if="gradingAssignment"
        class="cls-modal-layer assignment-grading-layer"
        role="dialog"
        aria-modal="true"
        :aria-label="`${gradingAssignment.title} 批改台`"
      >
        <div class="cls-modal-backdrop" @click="closeGrading"></div>
        <div class="cls-modal assignment-grading-modal">
          <header class="cls-modal-head">
            <div>
              <h2>作业批改台 · {{ gradingAssignment.title }}</h2>
              <p>逐题录入并确认后，可一键导入作业提交状态与未交名单；AI 结果只保留为草稿。</p>
            </div>
            <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeGrading">
              <AppIcon name="close" :size="17" />
            </button>
          </header>
          <div class="cls-modal-body assignment-grading-body">
            <GradingWorkbenchPanel
              :key="gradingAssignment.id"
              :assignment-id="gradingAssignment.id"
              :assignment-title="gradingAssignment.title"
              :class-id="gradingAssignment.class_id"
              :classes="classes"
              paper-type="homework"
              @changed="handleGradingChanged"
            />
          </div>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.assignments-panel {
  min-width: 0;
}

.toolbar-hint {
  color: var(--color-muted);
  font-size: 14px;
}

.filter-field {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-muted);
  font-size: 14px;
  font-weight: 600;
}

.filter-field .cls-select {
  width: 150px;
}

.assignment-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 13px;
}

.assignment-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding: 14px;
  border: 1px solid var(--color-line);
  border-radius: 15px;
  background: rgba(255, 253, 248, 0.82);
  box-shadow: 0 8px 22px rgba(23, 34, 31, 0.035);
}

.assignment-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 9px;
}

.assignment-head-copy {
  min-width: 0;
}

.assignment-title {
  font-size: 17px;
  line-height: 1.35;
}

.assignment-head-copy p {
  margin-top: 3px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.assignment-desc {
  display: -webkit-box;
  margin-top: 9px;
  overflow: hidden;
  color: var(--color-ink-2);
  font-size: 14px;
  line-height: 1.55;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.rate-row {
  margin-top: 11px;
}

.rate-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 4px;
  font-size: 13.5px;
  line-height: 1.4;
}

.rate-head span {
  color: var(--color-muted);
  font-weight: 600;
}

.rate-head strong {
  color: var(--color-ink-2);
  font-variant-numeric: tabular-nums;
}

.progress-track {
  height: 7px;
  border-radius: 999px;
  background: #e9e2d6;
  overflow: hidden;
}

.progress-track span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--color-primary), var(--color-primary-2));
}

.progress-track.accent span {
  background: linear-gradient(90deg, #b97a2e, #d8b26e);
}

.assignment-note {
  display: flex;
  align-items: baseline;
  gap: 7px;
  margin-top: 9px;
  padding: 7px 9px;
  border-radius: 9px;
  background: rgba(238, 233, 223, 0.55);
  font-size: 13.5px;
  line-height: 1.45;
}

.assignment-note small {
  color: var(--color-muted);
  font-weight: 700;
  white-space: nowrap;
}

.assignment-note span {
  min-width: 0;
  overflow: hidden;
  color: var(--color-ink-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.assignment-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 9px;
  margin-top: auto;
  padding-top: 12px;
}

.assignment-card-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 6px;
  flex: none;
}

.assignment-grading-modal {
  width: min(1180px, 100%);
  max-height: min(92vh, 960px);
}

.assignment-grading-body {
  padding: 12px 18px 18px;
}

.assignment-grading-body :deep(.grading-workbench) {
  margin-top: 0;
}

.resource-name {
  min-width: 0;
  overflow: hidden;
  color: var(--color-muted-2);
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.field-span-2 {
  grid-column: span 2;
}

.block-field {
  margin-top: 12px;
}

.two-column-fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-top: 12px;
}

.layer-section {
  margin-top: 15px;
  padding: 13px;
  border: 1px solid #dac5a2;
  border-radius: 13px;
  background: rgba(246, 236, 218, 0.48);
}

.layer-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.layer-head h3 {
  font-size: 16px;
}

.layer-head p {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.weak-point-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 9px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

.layered-plan-input {
  min-height: 230px;
  font-size: 14.5px;
  line-height: 1.65;
}

@media (max-width: 720px) {
  .field-span-2 {
    grid-column: auto;
  }
  .two-column-fields {
    grid-template-columns: 1fr;
  }
  .layer-head {
    flex-direction: column;
  }
}
</style>
