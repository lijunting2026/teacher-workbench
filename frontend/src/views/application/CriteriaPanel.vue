<script setup lang="ts">
import { onBeforeUnmount, reactive, ref } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createApplicationCriterion,
  deleteApplicationCriterion,
  updateApplicationCriterion,
  type ApplicationCriterion,
  type ApplicationProject,
  type ApplicationProjectDetail,
} from '../../api/application'
import ApplicationProjectSwitcher from './ApplicationProjectSwitcher.vue'
import { errorMessage, type ApplicationViewKey } from './application-utils'

const props = defineProps<{
  detail: ApplicationProjectDetail | null
  projects: ApplicationProject[]
  selectedProjectId: string
}>()

const emit = defineEmits<{
  (event: 'changed'): void
  (event: 'select-project', id: string): void
  (event: 'go', key: ApplicationViewKey): void
}>()

const message = useMessage()

const modalOpen = ref(false)
const editing = ref<ApplicationCriterion | null>(null)
const saving = ref(false)
const pendingDeleteId = ref('')
let deleteTimer: number | undefined

const form = reactive({
  criterion_code: '',
  category: '',
  title: '',
  requirement_text: '',
  hard_requirement: false,
  source_title: '',
  source_locator: '',
})

function clearPendingDelete(): void {
  pendingDeleteId.value = ''
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
    deleteTimer = undefined
  }
}

function resetForm(): void {
  form.criterion_code = ''
  form.category = ''
  form.title = ''
  form.requirement_text = ''
  form.hard_requirement = false
  form.source_title = ''
  form.source_locator = ''
}

function openCreate(): void {
  editing.value = null
  resetForm()
  modalOpen.value = true
}

function openEdit(criterion: ApplicationCriterion): void {
  editing.value = criterion
  form.criterion_code = criterion.criterion_code
  form.category = criterion.category
  form.title = criterion.title
  form.requirement_text = criterion.requirement_text
  form.hard_requirement = criterion.hard_requirement
  form.source_title = criterion.source_title
  form.source_locator = criterion.source_locator
  modalOpen.value = true
}

function closeModal(): void {
  modalOpen.value = false
  editing.value = null
}

async function submit(): Promise<void> {
  const data = props.detail
  if (!data || saving.value) {
    return
  }
  if (!form.title.trim()) {
    message.warning('请填写标准标题')
    return
  }
  saving.value = true
  const payload = {
    criterion_code: form.criterion_code.trim(),
    category: form.category.trim(),
    title: form.title.trim(),
    requirement_text: form.requirement_text.trim(),
    hard_requirement: form.hard_requirement,
    source_title: form.source_title.trim(),
    source_locator: form.source_locator.trim(),
  }
  try {
    if (editing.value) {
      await updateApplicationCriterion(editing.value.id, payload)
      message.success('评审标准已更新')
    } else {
      await createApplicationCriterion(data.id, payload)
      message.success('评审标准已添加，缺口清单已同步')
    }
    closeModal()
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

async function confirmDelete(criterion: ApplicationCriterion): Promise<void> {
  try {
    await deleteApplicationCriterion(criterion.id)
    message.success('评审标准已删除')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  }
}

function requestDelete(criterion: ApplicationCriterion): void {
  if (pendingDeleteId.value === criterion.id) {
    clearPendingDelete()
    void confirmDelete(criterion)
    return
  }
  clearPendingDelete()
  pendingDeleteId.value = criterion.id
  deleteTimer = window.setTimeout(clearPendingDelete, 3000)
}

onBeforeUnmount(() => {
  clearPendingDelete()
})
</script>

<template>
  <section class="application-panel">
    <div v-if="!detail" class="cls-empty application-empty">
      <strong>还没有申报项目</strong>
      <p>评审标准归属于具体申报项目；先创建项目，再逐条录入标准与原文出处。</p>
      <button type="button" class="cls-btn primary" @click="emit('go', 'project')">
        去新建项目
      </button>
    </div>

    <template v-else>
      <div class="application-toolbar">
        <ApplicationProjectSwitcher
          :projects="projects"
          :model-value="selectedProjectId"
          @update:model-value="emit('select-project', $event)"
        />
        <div class="application-toolbar-actions">
          <button type="button" class="cls-btn small primary" @click="openCreate">
            <AppIcon name="plus" :size="15" /> 新增评审标准
          </button>
        </div>
      </div>

      <p class="cls-notice info application-metrics-note">
        <AppIcon name="alert" :size="16" />
        <span>
          评审标准由教师摘录原文录入，保留文件名称与页码/条款位置；当前
          {{ detail.criteria.length }} 条标准，{{ detail.metrics.covered_criteria_count }} 条已有关联材料。
          本工具只做整理与核对辅助，不自动判定申报资格。
        </span>
      </p>

      <div v-if="detail.criteria.length === 0" class="cls-empty application-empty">
        <strong>尚未录入评审标准</strong>
        <p>
          按评审文件逐条录入标准条目，标注硬性/参考，并填写原文出处；
          未覆盖的标准会自动进入缺口清单。
        </p>
        <button type="button" class="cls-btn primary" @click="openCreate">
          录入第一条标准
        </button>
      </div>

      <div v-else class="application-criteria-list">
        <article
          v-for="criterion in detail.criteria"
          :key="criterion.id"
          class="application-criterion-card"
        >
          <header class="application-criterion-head">
            <div class="application-tag-row">
              <span v-if="criterion.criterion_code" class="cls-tag muted">
                {{ criterion.criterion_code }}
              </span>
              <span v-if="criterion.category" class="cls-tag primary">
                {{ criterion.category }}
              </span>
              <span class="cls-tag" :class="criterion.hard_requirement ? 'danger' : 'muted'">
                {{ criterion.hard_requirement ? '硬性条件' : '参考条件' }}
              </span>
              <span class="cls-tag" :class="criterion.covered ? 'primary' : 'accent'">
                {{
                  criterion.covered
                    ? `已覆盖 ${criterion.included_material_count} 份`
                    : '待补材料'
                }}
              </span>
            </div>
            <div class="application-criterion-actions">
              <button type="button" class="cls-btn small" @click="openEdit(criterion)">
                编辑
              </button>
              <button type="button" class="cls-btn small danger" @click="requestDelete(criterion)">
                {{ pendingDeleteId === criterion.id ? '确认删除？' : '删除' }}
              </button>
            </div>
          </header>
          <h3>{{ criterion.title }}</h3>
          <p v-if="criterion.requirement_text" class="application-criterion-text">
            {{ criterion.requirement_text }}
          </p>
          <div class="application-criterion-source">
            <template v-if="criterion.source_title || criterion.source_locator">
              <span class="source-label">原文出处</span>
              <span>
                {{ criterion.source_title || '未填写文件名称' }}
                <template v-if="criterion.source_locator"> · {{ criterion.source_locator }}</template>
              </span>
            </template>
            <template v-else>
              <span class="cls-tag accent">未填写原文出处</span>
              <span class="application-muted-note">建议补充评审文件名与页码/条款位置，便于复核。</span>
            </template>
          </div>
        </article>
      </div>
    </template>

    <div
      v-if="modalOpen"
      class="cls-modal-layer"
      role="dialog"
      aria-modal="true"
      :aria-label="editing ? '编辑评审标准' : '新增评审标准'"
    >
      <div class="cls-modal-backdrop" @click="closeModal"></div>
      <form class="cls-modal wide" @submit.prevent="submit">
        <header class="cls-modal-head">
          <div>
            <h2>{{ editing ? '编辑评审标准' : '新增评审标准' }}</h2>
            <p>按原文如实摘录，不添加原文没有的要求；硬性条件仅作标记，不代表系统判定。</p>
          </div>
          <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeModal">
            <AppIcon name="close" :size="17" />
          </button>
        </header>
        <div class="cls-modal-body">
          <div class="cls-form-grid">
            <label class="cls-field">
              <span>标准编号（可选）</span>
              <input
                v-model="form.criterion_code"
                class="cls-input"
                type="text"
                maxlength="40"
                placeholder="例如：C1 或 第五条"
              />
            </label>
            <label class="cls-field">
              <span>类别（可选）</span>
              <input
                v-model="form.category"
                class="cls-input"
                type="text"
                maxlength="60"
                placeholder="例如：教学工作量 / 班主任年限 / 继续教育"
              />
            </label>
            <label class="cls-field span-2">
              <span>标准标题</span>
              <input
                v-model="form.title"
                class="cls-input"
                type="text"
                maxlength="160"
                placeholder="例如：近五年年均教学工作量达到规定要求"
              />
            </label>
            <label class="cls-field span-2">
              <span>要求原文 / 要点</span>
              <textarea
                v-model="form.requirement_text"
                class="cls-textarea"
                rows="4"
                placeholder="摘录评审文件原文或要点；不要自行扩写"
              ></textarea>
            </label>
            <label class="cls-field">
              <span>原文出处（文件名称）</span>
              <input
                v-model="form.source_title"
                class="cls-input"
                type="text"
                maxlength="160"
                placeholder="例如：桂人社规〔2025〕2号"
              />
            </label>
            <label class="cls-field">
              <span>出处位置（页码 / 条款）</span>
              <input
                v-model="form.source_locator"
                class="cls-input"
                type="text"
                maxlength="200"
                placeholder="例如：附件 1 第 3 页 / 第三章第 5 条"
              />
            </label>
            <label class="application-check-field span-2">
              <input v-model="form.hard_requirement" type="checkbox" />
              <span>
                <strong>标记为硬性条件</strong>
                <small>仅用于提醒和缺口优先级；未覆盖时会以「阻断」级别出现在缺口清单。</small>
              </span>
            </label>
          </div>
        </div>
        <footer class="cls-modal-foot">
          <button type="button" class="cls-btn" @click="closeModal">取消</button>
          <button type="submit" class="cls-btn primary" :disabled="saving">
            {{ saving ? '保存中…' : '保存标准' }}
          </button>
        </footer>
      </form>
    </div>
  </section>
</template>
