<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createApplicationProject,
  createApplicationSnapshot,
  deleteApplicationProject,
  duplicateApplicationProject,
  exportApplicationProject,
  fetchApplicationPreview,
  updateApplicationProject,
  type ApplicationOverview,
  type ApplicationPreview,
  type ApplicationProject,
  type ApplicationProjectDetail,
} from '../../api/application'
import ApplicationProjectSwitcher from './ApplicationProjectSwitcher.vue'
import {
  PROJECT_TYPE_OPTIONS,
  completenessText,
  cutoffHint,
  errorMessage,
  formatDate,
  type ApplicationViewKey,
} from './application-utils'

const props = defineProps<{
  detail: ApplicationProjectDetail | null
  overview: ApplicationOverview | null
  projects: ApplicationProject[]
  selectedProjectId: string
  loading: boolean
}>()

const emit = defineEmits<{
  (event: 'changed'): void
  (event: 'select-project', id: string): void
  (event: 'created', detail: ApplicationProjectDetail): void
  (event: 'go', key: ApplicationViewKey): void
}>()

const message = useMessage()

const createForm = reactive({
  name: '',
  project_type: 'title',
  cutoff_date: '',
  applicant_name: '',
  notes: '',
})
const editForm = reactive({
  name: '',
  project_type: 'title',
  cutoff_date: '',
  applicant_name: '',
  notes: '',
})

const creating = ref(false)
const saving = ref(false)
const exporting = ref('')
const previewOpen = ref(false)
const previewLoading = ref(false)
const previewError = ref('')
const preview = ref<ApplicationPreview | null>(null)
const snapshotModalOpen = ref(false)
const snapshotLabel = ref('')
const savingSnapshot = ref(false)
const pendingDeleteId = ref('')
let deleteTimer: number | undefined

watch(
  () => props.detail,
  (value) => {
    if (!value) {
      return
    }
    editForm.name = value.name
    editForm.project_type = value.project_type
    editForm.cutoff_date = value.cutoff_date ?? ''
    editForm.applicant_name = value.applicant_name
    editForm.notes = value.notes
  },
  { immediate: true },
)

const quickLinks = computed(() => {
  const data = props.detail
  if (!data) {
    return []
  }
  return [
    {
      key: 'package' as ApplicationViewKey,
      title: '材料包板块',
      meta: `${data.metrics.section_filled_count}/${data.metrics.section_count} 个板块已填写`,
      hint: '封面、目录、清单自动生成；简介与总结可编辑',
    },
    {
      key: 'criteria' as ApplicationViewKey,
      title: '评审标准',
      meta: `${data.metrics.covered_criteria_count}/${data.metrics.criteria_count} 条已覆盖`,
      hint: '逐条录入要求并保留原文出处',
    },
    {
      key: 'gaps' as ApplicationViewKey,
      title: '缺口清单',
      meta: `${data.metrics.open_gap_count} 条待处理`,
      hint:
        data.metrics.blocking_open_gap_count > 0
          ? `含 ${data.metrics.blocking_open_gap_count} 条阻断项`
          : '没有阻断项',
    },
    {
      key: 'history' as ApplicationViewKey,
      title: '快照与历史',
      meta: `${data.snapshot_count} 个快照`,
      hint: '导出自动留痕，可恢复到导出时状态',
    },
  ]
})

async function submitCreate(): Promise<void> {
  if (creating.value) {
    return
  }
  if (!createForm.name.trim()) {
    message.warning('请填写申报项目名称')
    return
  }
  creating.value = true
  try {
    const created = await createApplicationProject({
      name: createForm.name.trim(),
      project_type: createForm.project_type,
      cutoff_date: createForm.cutoff_date || null,
      applicant_name: createForm.applicant_name.trim(),
      notes: createForm.notes.trim(),
    })
    message.success('申报项目已创建，通用材料包骨架已就绪')
    createForm.name = ''
    createForm.cutoff_date = ''
    createForm.applicant_name = ''
    createForm.notes = ''
    emit('created', created)
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    creating.value = false
  }
}

async function saveProject(): Promise<void> {
  const data = props.detail
  if (!data || saving.value) {
    return
  }
  if (!editForm.name.trim()) {
    message.warning('项目名称不能为空')
    return
  }
  saving.value = true
  try {
    await updateApplicationProject(data.id, {
      name: editForm.name.trim(),
      project_type: editForm.project_type,
      cutoff_date: editForm.cutoff_date || null,
      applicant_name: editForm.applicant_name.trim(),
      notes: editForm.notes.trim(),
    })
    message.success('项目信息已保存')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

async function toggleArchive(): Promise<void> {
  const data = props.detail
  if (!data) {
    return
  }
  const nextStatus = data.status === 'archived' ? 'draft' : 'archived'
  try {
    await updateApplicationProject(data.id, { status: nextStatus })
    message.success(nextStatus === 'archived' ? '项目已归档' : '项目已恢复为草稿')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  }
}

async function duplicateProject(): Promise<void> {
  const data = props.detail
  if (!data) {
    return
  }
  try {
    const copy = await duplicateApplicationProject(data.id)
    message.success(`已复制为「${copy.name}」`)
    emit('created', copy)
  } catch (error) {
    message.error(errorMessage(error))
  }
}

function clearPendingDelete(): void {
  pendingDeleteId.value = ''
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
    deleteTimer = undefined
  }
}

function requestDeleteProject(): void {
  const data = props.detail
  if (!data) {
    return
  }
  if (pendingDeleteId.value === data.id) {
    clearPendingDelete()
    void confirmDeleteProject()
    return
  }
  clearPendingDelete()
  pendingDeleteId.value = data.id
  deleteTimer = window.setTimeout(clearPendingDelete, 3000)
}

async function confirmDeleteProject(): Promise<void> {
  const data = props.detail
  if (!data) {
    return
  }
  try {
    await deleteApplicationProject(data.id)
    message.success('申报项目已删除')
    emit('select-project', '')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  }
}

async function openPreview(): Promise<void> {
  const data = props.detail
  if (!data) {
    return
  }
  previewOpen.value = true
  previewLoading.value = true
  previewError.value = ''
  try {
    preview.value = await fetchApplicationPreview(data.id)
  } catch (error) {
    previewError.value = errorMessage(error)
  } finally {
    previewLoading.value = false
  }
}

function closePreview(): void {
  previewOpen.value = false
}

async function exportProject(format: 'docx' | 'pdf'): Promise<void> {
  const data = props.detail
  if (!data || exporting.value) {
    return
  }
  exporting.value = format
  try {
    const filename = await exportApplicationProject(data.id, format)
    message.success(`已导出「${filename}」，并自动保存导出快照`)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    exporting.value = ''
  }
}

function openSnapshotModal(): void {
  snapshotLabel.value = ''
  snapshotModalOpen.value = true
}

function closeSnapshotModal(): void {
  snapshotModalOpen.value = false
}

async function saveSnapshot(): Promise<void> {
  const data = props.detail
  if (!data || savingSnapshot.value) {
    return
  }
  savingSnapshot.value = true
  try {
    const snapshot = await createApplicationSnapshot(data.id, snapshotLabel.value.trim())
    message.success(`快照 v${snapshot.version} 已保存`)
    snapshotModalOpen.value = false
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    savingSnapshot.value = false
  }
}

onBeforeUnmount(() => {
  clearPendingDelete()
})
</script>

<template>
  <section class="application-panel">
    <div v-if="!detail" class="application-create-layout">
      <div class="cls-card cls-card-pad application-create-card">
        <p class="banner-eyebrow">NEW PROJECT · 新建申报项目</p>
        <h2>先建一个申报项目</h2>
        <p class="application-lead">
          创建后自动生成通用材料包骨架：封面、目录、材料清单、个人简介、工作总结、附件页。
          评审标准与材料由你逐条录入；系统只做整理辅助，不自动判定申报资格。
        </p>
        <form class="cls-form-grid" @submit.prevent="submitCreate">
          <label class="cls-field span-2">
            <span>项目名称</span>
            <input
              v-model="createForm.name"
              class="cls-input"
              type="text"
              maxlength="160"
              placeholder="例如：2026年高级教师职称申报"
            />
          </label>
          <label class="cls-field">
            <span>申报类型</span>
            <select v-model="createForm.project_type" class="cls-select">
              <option v-for="option in PROJECT_TYPE_OPTIONS" :key="option.value" :value="option.value">
                {{ option.label }}
              </option>
            </select>
          </label>
          <label class="cls-field">
            <span>申报截止日期（可选）</span>
            <input v-model="createForm.cutoff_date" class="cls-input" type="date" />
          </label>
          <label class="cls-field">
            <span>申报人（可选）</span>
            <input
              v-model="createForm.applicant_name"
              class="cls-input"
              type="text"
              maxlength="80"
              placeholder="姓名"
            />
          </label>
          <label class="cls-field span-2">
            <span>备注（可选）</span>
            <input
              v-model="createForm.notes"
              class="cls-input"
              type="text"
              placeholder="例如：以 2026 年学校正式通知为准"
            />
          </label>
          <div class="application-form-actions span-2">
            <button type="submit" class="cls-btn primary" :disabled="creating">
              {{ creating ? '正在创建…' : '创建项目并生成材料包骨架' }}
            </button>
          </div>
        </form>
      </div>

      <aside class="cls-card cls-card-pad application-create-aside">
        <h3>材料包包含什么</h3>
        <ul class="application-check-list">
          <li><strong>封面</strong><span>自动生成项目名称、申报人、截止日期</span></li>
          <li><strong>目录</strong><span>按启用板块自动生成，页码与正文一致</span></li>
          <li><strong>材料清单</strong><span>按评审标准汇总材料与覆盖情况</span></li>
          <li><strong>个人简介</strong><span>教师填写，自动写入正文</span></li>
          <li><strong>工作总结</strong><span>可粘贴成长模块导出的总结要点</span></li>
          <li><strong>附件页</strong><span>列出全部纳入材料，明确份数与说明</span></li>
        </ul>
        <p class="application-aside-note">原始材料与数据仅保存在本机；是否上传学校审核由你自行决定。</p>
      </aside>
    </div>

    <template v-else>
      <div class="application-toolbar">
        <ApplicationProjectSwitcher
          :projects="projects"
          :model-value="selectedProjectId"
          @update:model-value="emit('select-project', $event)"
        />
        <div class="application-toolbar-actions">
          <button type="button" class="cls-btn small" @click="openPreview">
            <AppIcon name="document" :size="15" /> 预览
          </button>
          <button
            type="button"
            class="cls-btn small primary"
            :disabled="exporting === 'docx'"
            @click="exportProject('docx')"
          >
            <AppIcon name="download" :size="15" />
            {{ exporting === 'docx' ? '导出中…' : '导出 DOCX' }}
          </button>
          <button
            type="button"
            class="cls-btn small"
            :disabled="exporting === 'pdf'"
            @click="exportProject('pdf')"
          >
            <AppIcon name="download" :size="15" />
            {{ exporting === 'pdf' ? '导出中…' : '导出 PDF' }}
          </button>
          <button type="button" class="cls-btn small" @click="openSnapshotModal">
            <AppIcon name="clock" :size="15" /> 保存快照
          </button>
        </div>
      </div>

      <div class="cls-card cls-card-pad application-project-card">
        <header class="application-project-head">
          <div class="application-project-title">
            <div class="application-tag-row">
              <span class="cls-tag primary">{{ detail.project_type_label }}</span>
              <span class="cls-tag" :class="detail.status === 'archived' ? 'muted' : 'accent'">
                {{ detail.status_label }}
              </span>
              <span class="cls-tag" :class="detail.days_to_cutoff !== null && detail.days_to_cutoff <= 14 ? 'danger' : 'muted'">
                {{ cutoffHint(detail.days_to_cutoff) }}
              </span>
            </div>
            <h2>{{ detail.name }}</h2>
            <p>
              申报人：{{ detail.applicant_name || '未填写' }}
              <template v-if="detail.cutoff_date">
                · 截止：{{ formatDate(detail.cutoff_date) }}
              </template>
              · 最近更新：{{ formatDate(detail.updated_at.slice(0, 10)) }}
            </p>
          </div>
          <div class="application-project-actions">
            <button type="button" class="cls-btn small" @click="duplicateProject">复制项目</button>
            <button type="button" class="cls-btn small" @click="toggleArchive">
              {{ detail.status === 'archived' ? '恢复为草稿' : '归档' }}
            </button>
            <button
              type="button"
              class="cls-btn small danger"
              @click="requestDeleteProject"
            >
              {{ pendingDeleteId === detail.id ? '再点一次确认删除' : '删除项目' }}
            </button>
          </div>
        </header>

        <form class="cls-form-grid application-edit-form" @submit.prevent="saveProject">
          <label class="cls-field span-2">
            <span>项目名称</span>
            <input v-model="editForm.name" class="cls-input" type="text" maxlength="160" />
          </label>
          <label class="cls-field">
            <span>申报类型</span>
            <select v-model="editForm.project_type" class="cls-select">
              <option v-for="option in PROJECT_TYPE_OPTIONS" :key="option.value" :value="option.value">
                {{ option.label }}
              </option>
            </select>
          </label>
          <label class="cls-field">
            <span>截止日期</span>
            <input v-model="editForm.cutoff_date" class="cls-input" type="date" />
          </label>
          <label class="cls-field">
            <span>申报人</span>
            <input v-model="editForm.applicant_name" class="cls-input" type="text" maxlength="80" />
          </label>
          <label class="cls-field span-2">
            <span>备注</span>
            <input v-model="editForm.notes" class="cls-input" type="text" placeholder="评审口径、学校通知等备注" />
          </label>
          <div class="application-form-actions span-2">
            <button type="submit" class="cls-btn primary" :disabled="saving">
              {{ saving ? '保存中…' : '保存项目信息' }}
            </button>
          </div>
        </form>
      </div>

      <div class="application-metric-grid">
        <div class="application-metric-tile">
          <p class="metric-label">材料完整度</p>
          <p class="metric-value">{{ completenessText(detail.metrics.completeness_percent) }}</p>
          <p class="metric-hint">
            {{ detail.metrics.covered_criteria_count }}/{{ detail.metrics.criteria_count }} 条标准已关联纳入材料
          </p>
        </div>
        <div class="application-metric-tile">
          <p class="metric-label">材料数量</p>
          <p class="metric-value">{{ detail.metrics.included_material_count }} / {{ detail.metrics.material_count }}</p>
          <p class="metric-hint">已纳入 / 全部材料</p>
        </div>
        <div class="application-metric-tile">
          <p class="metric-label">待处理缺口</p>
          <p class="metric-value">{{ detail.metrics.open_gap_count }}</p>
          <p class="metric-hint">其中阻断项 {{ detail.metrics.blocking_open_gap_count }} 条</p>
        </div>
        <div class="application-metric-tile">
          <p class="metric-label">板块填写</p>
          <p class="metric-value">{{ detail.metrics.section_filled_count }} / {{ detail.metrics.section_count }}</p>
          <p class="metric-hint">简介、总结与自定义板块已填写数</p>
        </div>
      </div>

      <p class="cls-notice info application-metrics-note">
        <AppIcon name="alert" :size="16" />
        <span>{{ detail.metrics.message }}</span>
      </p>

      <div class="application-quick-grid">
        <button
          v-for="item in quickLinks"
          :key="item.key"
          type="button"
          class="application-quick-card"
          @click="emit('go', item.key)"
        >
          <span class="quick-card-title">{{ item.title }} →</span>
          <span class="quick-card-meta">{{ item.meta }}</span>
          <span class="quick-card-hint">{{ item.hint }}</span>
        </button>
      </div>
    </template>

    <div
      v-if="previewOpen"
      class="cls-modal-layer"
      role="dialog"
      aria-modal="true"
      aria-label="材料包预览"
    >
      <div class="cls-modal-backdrop" @click="closePreview"></div>
      <div class="cls-modal wide application-preview-modal">
        <header class="cls-modal-head">
          <div>
            <h2>材料包预览</h2>
            <p>预览与导出的分页一致；目录页码即各板块正文的起始页。</p>
          </div>
          <button type="button" class="cls-modal-close" aria-label="关闭" @click="closePreview">
            <AppIcon name="close" :size="17" />
          </button>
        </header>
        <div class="cls-modal-body">
          <p v-if="previewError" class="cls-error" role="alert">{{ previewError }}</p>
          <div v-else-if="previewLoading" class="cls-loading">正在分页…</div>
          <template v-else-if="preview">
            <div class="application-preview-meta">
              <span class="cls-chip primary">共 {{ preview.page_count }} 页</span>
              <span class="cls-chip">
                完整度 {{ completenessText(preview.completeness_percent) }}
              </span>
              <span class="cls-chip accent">待处理缺口 {{ preview.open_gap_count }}</span>
            </div>
            <div class="application-preview-toc">
              <span
                v-for="item in preview.toc"
                :key="`${item.title}-${item.page_no}`"
                class="cls-tag muted"
              >
                {{ item.title }} · 第 {{ item.page_no }} 页
              </span>
            </div>
            <div class="application-preview-pages">
              <article
                v-for="page in preview.pages"
                :key="page.page_no"
                class="application-preview-page"
              >
                <header>
                  <span>第 {{ page.page_no }} 页</span>
                  <strong>{{ page.title }}</strong>
                </header>
                <p v-for="(line, index) in page.lines" :key="index" class="preview-line">
                  {{ line }}
                </p>
                <p v-if="page.lines.length === 0" class="preview-line muted">（空白页）</p>
              </article>
            </div>
          </template>
        </div>
        <footer class="cls-modal-foot">
          <button type="button" class="cls-btn" @click="closePreview">关闭</button>
          <button type="button" class="cls-btn primary" @click="exportProject('pdf')">
            导出 PDF
          </button>
        </footer>
      </div>
    </div>

    <div
      v-if="snapshotModalOpen"
      class="cls-modal-layer"
      role="dialog"
      aria-modal="true"
      aria-label="保存快照"
    >
      <div class="cls-modal-backdrop" @click="closeSnapshotModal"></div>
      <form class="cls-modal narrow" @submit.prevent="saveSnapshot">
        <header class="cls-modal-head">
          <div>
            <h2>保存项目快照</h2>
            <p>保存当前板块、标准、材料与缺口状态，之后可一键恢复。</p>
          </div>
          <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeSnapshotModal">
            <AppIcon name="close" :size="17" />
          </button>
        </header>
        <div class="cls-modal-body">
          <label class="cls-field">
            <span>快照名称（可选）</span>
            <input
              v-model="snapshotLabel"
              class="cls-input"
              type="text"
              maxlength="120"
              placeholder="例如：提交前定稿"
            />
          </label>
        </div>
        <footer class="cls-modal-foot">
          <button type="button" class="cls-btn" @click="closeSnapshotModal">取消</button>
          <button type="submit" class="cls-btn primary" :disabled="savingSnapshot">
            {{ savingSnapshot ? '保存中…' : '保存快照' }}
          </button>
        </footer>
      </form>
    </div>
  </section>
</template>
