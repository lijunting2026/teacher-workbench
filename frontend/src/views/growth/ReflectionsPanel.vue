<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createReflection,
  deleteReflection,
  fetchReflections,
  updateReflection,
  type AfterClassReflection,
  type AfterClassReflectionPayload,
  type GrowthClass,
} from '../../api/growth'
import { fetchLessonPlans, type LessonPlan } from '../../api/teaching'
import { errorMessage, formatFullDate, todayIso } from './growth-utils'

interface ReflectionForm {
  reflection_date: string
  class_id: string
  lesson_plan_id: string
  lesson_title: string
  smooth: string
  blocker: string
  next_adjustment: string
}

defineProps<{
  classes: GrowthClass[]
}>()

const emit = defineEmits<{
  (event: 'changed'): void
}>()

const message = useMessage()
const reflections = ref<AfterClassReflection[]>([])
const lessonPlans = ref<LessonPlan[]>([])
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const editingId = ref<string | null>(null)
const pendingDeleteId = ref('')
const deletingId = ref('')
const form = reactive<ReflectionForm>(emptyForm())

let deleteTimer: number | undefined

function emptyForm(): ReflectionForm {
  return {
    reflection_date: todayIso(),
    class_id: '',
    lesson_plan_id: '',
    lesson_title: '',
    smooth: '',
    blocker: '',
    next_adjustment: '',
  }
}

async function loadData(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    const [reflectionData, planData] = await Promise.all([
      fetchReflections(),
      fetchLessonPlans().catch(() => []),
    ])
    reflections.value = reflectionData
    lessonPlans.value = planData
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

function handleLessonChange(): void {
  if (!form.lesson_plan_id) {
    return
  }
  const plan = lessonPlans.value.find((item) => item.id === form.lesson_plan_id)
  if (!plan) {
    return
  }
  form.lesson_title = plan.title
  if (plan.class_id && !form.class_id) {
    form.class_id = plan.class_id
  }
}

function resetForm(): void {
  editingId.value = null
  Object.assign(form, emptyForm())
}

function startEdit(item: AfterClassReflection): void {
  editingId.value = item.id
  form.reflection_date = item.reflection_date
  form.class_id = item.class_id ?? ''
  form.lesson_plan_id = item.lesson_plan_id ?? ''
  form.lesson_title = item.lesson_title
  form.smooth = item.smooth
  form.blocker = item.blocker
  form.next_adjustment = item.next_adjustment
  const target = document.querySelector('.growth-reflection-form')
  target?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

async function submitForm(): Promise<void> {
  if (saving.value) {
    return
  }
  const smooth = form.smooth.trim()
  const blocker = form.blocker.trim()
  const nextAdjustment = form.next_adjustment.trim()
  if (!smooth && !blocker && !nextAdjustment) {
    message.info('至少填写“顺利、卡点、下次调整”中的一项')
    return
  }
  const payload: AfterClassReflectionPayload = {
    class_id: form.class_id || null,
    lesson_plan_id: form.lesson_plan_id || null,
    lesson_title: form.lesson_title.trim(),
    reflection_date: form.reflection_date || todayIso(),
    smooth,
    blocker,
    next_adjustment: nextAdjustment,
  }

  saving.value = true
  try {
    if (editingId.value) {
      await updateReflection(editingId.value, payload)
      message.success('课后复盘已更新')
    } else {
      await createReflection(payload)
      message.success('课后复盘已记下')
    }
    resetForm()
    await loadData()
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

function clearPendingDelete(): void {
  pendingDeleteId.value = ''
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
    deleteTimer = undefined
  }
}

function requestDelete(item: AfterClassReflection): void {
  if (deletingId.value) {
    return
  }
  if (pendingDeleteId.value === item.id) {
    clearPendingDelete()
    void confirmDelete(item)
    return
  }
  clearPendingDelete()
  pendingDeleteId.value = item.id
  deleteTimer = window.setTimeout(clearPendingDelete, 3000)
}

async function confirmDelete(item: AfterClassReflection): Promise<void> {
  deletingId.value = item.id
  try {
    await deleteReflection(item.id)
    message.success('课后复盘已删除')
    if (editingId.value === item.id) {
      resetForm()
    }
    await loadData()
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    deletingId.value = ''
  }
}

onMounted(() => {
  void loadData()
})

onBeforeUnmount(() => {
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
  }
})
</script>

<template>
  <section class="cls-page growth-panel reflections-panel">
    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>课后复盘</h2>
          <p>
            不用写长文：顺利、卡点、下次调整，任填一项即可保存；不强制填写，随时可以跳过。可关联班级和教案。
          </p>
        </div>
        <span v-if="editingId" class="cls-tag accent">正在编辑一条复盘</span>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadData">重试</button>
      </p>

      <form class="growth-reflection-form" @submit.prevent="submitForm">
        <div class="cls-form-grid">
          <label class="cls-field">
            <span>日期</span>
            <input v-model="form.reflection_date" class="cls-input" type="date" />
          </label>
          <label class="cls-field">
            <span>班级（可选）</span>
            <select v-model="form.class_id" class="cls-select">
              <option value="">暂不关联班级</option>
              <option v-for="item in classes" :key="item.id" :value="item.id">
                {{ item.name }}
              </option>
            </select>
          </label>
          <label class="cls-field">
            <span>关联教案（可选）</span>
            <select
              v-model="form.lesson_plan_id"
              class="cls-select"
              @change="handleLessonChange"
            >
              <option value="">不关联教案</option>
              <option v-for="plan in lessonPlans" :key="plan.id" :value="plan.id">
                {{ plan.title }}{{ plan.class_name ? `（${plan.class_name}）` : '' }}
              </option>
            </select>
          </label>
          <label class="cls-field">
            <span>课题 / 课堂标题（可选）</span>
            <input
              v-model="form.lesson_title"
              class="cls-input"
              type="text"
              maxlength="160"
              placeholder="例如：函数的单调性"
            />
          </label>
        </div>

        <div class="growth-reflection-grid">
          <label class="cls-field">
            <span>顺利的地方</span>
            <textarea
              v-model="form.smooth"
              class="cls-textarea reflection-smooth-input"
              rows="3"
              placeholder="例如：图像引入后学生能主动说出单调区间。"
            ></textarea>
          </label>
          <label class="cls-field">
            <span>卡点 / 问题</span>
            <textarea
              v-model="form.blocker"
              class="cls-textarea reflection-blocker-input"
              rows="3"
              placeholder="例如：作差变形仍有个别学生卡住。"
            ></textarea>
          </label>
          <label class="cls-field">
            <span>下次怎么调整</span>
            <textarea
              v-model="form.next_adjustment"
              class="cls-textarea reflection-next-input"
              rows="3"
              placeholder="例如：下节课先安排 5 分钟作差变形小练。"
            ></textarea>
          </label>
        </div>

        <div class="reflection-form-actions">
          <button
            v-if="editingId"
            type="button"
            class="cls-btn ghost"
            :disabled="saving"
            @click="resetForm"
          >
            取消修改
          </button>
          <button type="submit" class="cls-btn primary save-reflection-btn" :disabled="saving">
            {{ saving ? '保存中…' : editingId ? '保存修改' : '记一笔' }}
          </button>
          <span class="growth-inline-hint">任填一项即可保存，不会强制补全。</span>
        </div>
      </form>
    </div>

    <div class="cls-card cls-card-pad" style="margin-top: 14px">
      <div class="cls-panel-head">
        <div>
          <h2>已记下的复盘</h2>
          <p>按最近记录排列；复盘会进入成长概览与工作总结的来源证据。</p>
        </div>
        <span class="cls-chip primary">共 <strong>{{ reflections.length }}</strong> 条</span>
      </div>

      <div v-if="loading && !reflections.length" class="cls-loading">正在读取课后复盘…</div>

      <div v-else-if="!reflections.length" class="cls-empty">
        <strong>还没有课后复盘</strong>
        <p>上完一节课后，用一句话记下顺利、卡点或下次调整，慢慢积累成自己的教学经验。</p>
      </div>

      <div v-else class="growth-grid">
        <article
          v-for="item in reflections"
          :key="item.id"
          class="growth-item-card growth-reflection-card"
          :data-reflection-id="item.id"
        >
          <header class="growth-card-head">
            <div class="growth-card-copy">
              <h3 class="growth-card-title">{{ formatFullDate(item.reflection_date) }}</h3>
              <div class="growth-card-meta">
                <span v-if="item.class_name" class="cls-tag primary">{{ item.class_name }}</span>
                <span v-if="item.lesson_title">{{ item.lesson_title }}</span>
                <span v-if="!item.class_name && !item.lesson_title">未关联班级或课题</span>
              </div>
            </div>
            <div class="cls-row-actions">
              <button
                type="button"
                class="cls-action-link edit-reflection-btn"
                @click="startEdit(item)"
              >
                编辑
              </button>
              <button
                type="button"
                class="cls-action-link danger reflection-delete-btn"
                :class="{ confirming: pendingDeleteId === item.id }"
                :disabled="deletingId === item.id"
                @click="requestDelete(item)"
              >
                {{
                  deletingId === item.id
                    ? '删除中…'
                    : pendingDeleteId === item.id
                      ? '确认删除'
                      : '删除'
                }}
              </button>
            </div>
          </header>

          <div v-if="item.smooth" class="growth-reflection-line">
            <strong>顺利</strong>
            <span>{{ item.smooth }}</span>
          </div>
          <div v-if="item.blocker" class="growth-reflection-line">
            <strong>卡点</strong>
            <span>{{ item.blocker }}</span>
          </div>
          <div v-if="item.next_adjustment" class="growth-reflection-line">
            <strong>下次调整</strong>
            <span>{{ item.next_adjustment }}</span>
          </div>
        </article>
      </div>
    </div>
  </section>
</template>

<style scoped>
.reflections-panel {
  min-width: 0;
}

.reflection-form-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 9px 12px;
}
</style>
