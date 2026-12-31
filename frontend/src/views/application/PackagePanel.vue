<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createApplicationMaterial,
  createApplicationSection,
  deleteApplicationMaterial,
  deleteApplicationSection,
  reorderApplicationSections,
  updateApplicationMaterial,
  updateApplicationSection,
  type ApplicationMaterial,
  type ApplicationProject,
  type ApplicationProjectDetail,
  type ApplicationSection,
} from '../../api/application'
import ApplicationProjectSwitcher from './ApplicationProjectSwitcher.vue'
import {
  MATERIAL_TYPE_OPTIONS,
  errorMessage,
  formatDate,
  type ApplicationViewKey,
} from './application-utils'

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

const drafts = reactive<Record<string, { title: string; content: string }>>({})
const newSectionTitle = ref('')
const addingSection = ref(false)
const savingSectionId = ref('')
const reordering = ref(false)
const pendingDeleteId = ref('')
let deleteTimer: number | undefined

const materialModalOpen = ref(false)
const editingMaterial = ref<ApplicationMaterial | null>(null)
const savingMaterial = ref(false)
const materialForm = reactive({
  title: '',
  material_type: 'certificate',
  criterion_id: '',
  section_id: '',
  evidence_date: '',
  source_note: '',
  description: '',
  included: true,
})

const editableTypes = new Set(['profile', 'summary', 'custom'])

const materials = computed(() => props.detail?.materials ?? [])

watch(
  () => props.detail,
  (value) => {
    if (!value) {
      return
    }
    const liveKeys = new Set(value.sections.map((item) => item.id))
    for (const key of Object.keys(drafts)) {
      if (!liveKeys.has(key)) {
        delete drafts[key]
      }
    }
    for (const section of value.sections) {
      drafts[section.id] = { title: section.title, content: section.content }
    }
  },
  { immediate: true },
)

function isEditable(section: ApplicationSection): boolean {
  return editableTypes.has(section.section_type)
}

function sectionHint(section: ApplicationSection): string {
  switch (section.section_type) {
    case 'cover':
      return '自动生成：项目名称、申报类型、申报人、截止日期与备注。'
    case 'toc':
      return '自动生成：按启用板块与顺序列出目录，页码与正文起始页一致。'
    case 'checklist':
      return '自动生成：按评审标准汇总材料覆盖情况与材料明细。'
    case 'appendix':
      return '自动生成：列出所有纳入材料包的附件与说明。'
    default:
      return ''
  }
}

function clearPendingDelete(): void {
  pendingDeleteId.value = ''
  if (deleteTimer !== undefined) {
    window.clearTimeout(deleteTimer)
    deleteTimer = undefined
  }
}

function requestDelete(kind: string, id: string, action: () => Promise<void>): void {
  const key = `${kind}:${id}`
  if (pendingDeleteId.value === key) {
    clearPendingDelete()
    void action()
    return
  }
  clearPendingDelete()
  pendingDeleteId.value = key
  deleteTimer = window.setTimeout(clearPendingDelete, 3000)
}

async function saveSection(section: ApplicationSection): Promise<void> {
  const draft = drafts[section.id]
  if (!draft || savingSectionId.value) {
    return
  }
  if (!draft.title.trim()) {
    message.warning('板块标题不能为空')
    return
  }
  savingSectionId.value = section.id
  try {
    await updateApplicationSection(section.id, {
      title: draft.title.trim(),
      content: draft.content,
    })
    message.success('板块已保存')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    savingSectionId.value = ''
  }
}

async function toggleSection(section: ApplicationSection): Promise<void> {
  try {
    await updateApplicationSection(section.id, { enabled: !section.enabled })
    message.success(section.enabled ? '已停用该板块，导出时跳过' : '已启用该板块')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  }
}

async function moveSection(index: number, direction: -1 | 1): Promise<void> {
  const data = props.detail
  if (!data || reordering.value) {
    return
  }
  const target = index + direction
  if (target < 0 || target >= data.sections.length) {
    return
  }
  const ids = data.sections.map((item) => item.id)
  const temp = ids[index]
  ids[index] = ids[target]
  ids[target] = temp
  reordering.value = true
  try {
    await reorderApplicationSections(data.id, ids)
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    reordering.value = false
  }
}

async function addSection(): Promise<void> {
  const data = props.detail
  if (!data || addingSection.value) {
    return
  }
  const title = newSectionTitle.value.trim()
  if (!title) {
    message.warning('请填写板块标题')
    return
  }
  addingSection.value = true
  try {
    await createApplicationSection(data.id, {
      section_type: 'custom',
      title,
      content: '',
    })
    newSectionTitle.value = ''
    message.success('板块已添加')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    addingSection.value = false
  }
}

async function deleteSection(section: ApplicationSection): Promise<void> {
  try {
    await deleteApplicationSection(section.id)
    message.success('板块已删除，关联材料仍保留')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  }
}

function resetMaterialForm(): void {
  materialForm.title = ''
  materialForm.material_type = 'certificate'
  materialForm.criterion_id = ''
  materialForm.section_id = ''
  materialForm.evidence_date = ''
  materialForm.source_note = ''
  materialForm.description = ''
  materialForm.included = true
}

function openCreateMaterial(): void {
  editingMaterial.value = null
  resetMaterialForm()
  materialModalOpen.value = true
}

function openEditMaterial(material: ApplicationMaterial): void {
  editingMaterial.value = material
  materialForm.title = material.title
  materialForm.material_type = material.material_type
  materialForm.criterion_id = material.criterion_id ?? ''
  materialForm.section_id = material.section_id ?? ''
  materialForm.evidence_date = material.evidence_date ?? ''
  materialForm.source_note = material.source_note
  materialForm.description = material.description
  materialForm.included = material.included
  materialModalOpen.value = true
}

function closeMaterialModal(): void {
  materialModalOpen.value = false
}

async function submitMaterial(): Promise<void> {
  const data = props.detail
  if (!data || savingMaterial.value) {
    return
  }
  if (!materialForm.title.trim()) {
    message.warning('请填写材料标题')
    return
  }
  savingMaterial.value = true
  const payload = {
    title: materialForm.title.trim(),
    material_type: materialForm.material_type,
    criterion_id: materialForm.criterion_id || null,
    section_id: materialForm.section_id || null,
    evidence_date: materialForm.evidence_date || null,
    source_note: materialForm.source_note.trim(),
    description: materialForm.description.trim(),
    included: materialForm.included,
  }
  try {
    if (editingMaterial.value) {
      await updateApplicationMaterial(editingMaterial.value.id, payload)
      message.success('材料已更新')
    } else {
      await createApplicationMaterial(data.id, payload)
      message.success('材料已添加')
    }
    materialModalOpen.value = false
    editingMaterial.value = null
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    savingMaterial.value = false
  }
}

async function toggleIncluded(material: ApplicationMaterial): Promise<void> {
  try {
    await updateApplicationMaterial(material.id, { included: !material.included })
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  }
}

async function deleteMaterial(material: ApplicationMaterial): Promise<void> {
  try {
    await deleteApplicationMaterial(material.id)
    message.success('材料已删除')
    emit('changed')
  } catch (error) {
    message.error(errorMessage(error))
  }
}

onBeforeUnmount(() => {
  clearPendingDelete()
})
</script>

<template>
  <section class="application-panel">
    <div v-if="!detail" class="cls-empty application-empty">
      <strong>还没有申报项目</strong>
      <p>材料包依附于申报项目；先创建项目，系统会自动生成通用板块骨架。</p>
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
          <button type="button" class="cls-btn small primary" @click="openCreateMaterial">
            <AppIcon name="plus" :size="15" /> 新增材料
          </button>
        </div>
      </div>

      <p class="cls-notice info application-metrics-note">
        <AppIcon name="alert" :size="16" />
        <span>
          封面、目录、材料清单与附件页由系统按当前数据自动生成；个人简介与工作总结由你填写。
          导出的目录页码与正文起始页一致。
        </span>
      </p>

      <section class="application-block">
        <header class="application-block-head">
          <div>
            <h2>板块与正文</h2>
            <p>可调整顺序、启用或停用板块；停用的板块不会出现在导出文件中。</p>
          </div>
          <form class="application-inline-form" @submit.prevent="addSection">
            <input
              v-model="newSectionTitle"
              class="cls-input"
              type="text"
              maxlength="80"
              placeholder="新增自定义板块，例如：教研成果"
            />
            <button type="submit" class="cls-btn small" :disabled="addingSection">
              {{ addingSection ? '添加中…' : '添加板块' }}
            </button>
          </form>
        </header>

        <div class="application-section-list">
          <article
            v-for="(section, index) in detail.sections"
            :key="section.id"
            class="application-section-card"
            :class="{ 'is-disabled': !section.enabled }"
          >
            <header class="application-section-head">
              <div class="application-section-title-row">
                <span class="application-order">{{ index + 1 }}</span>
                <span class="cls-tag primary">{{ section.section_type_label }}</span>
                <input
                  v-model="drafts[section.id].title"
                  class="cls-input application-section-title-input"
                  type="text"
                  maxlength="80"
                  aria-label="板块标题"
                />
              </div>
              <div class="application-section-tools">
                <label class="application-enable-toggle">
                  <input
                    type="checkbox"
                    :checked="section.enabled"
                    @change="toggleSection(section)"
                  />
                  <span>{{ section.enabled ? '启用' : '已停用' }}</span>
                </label>
                <button
                  type="button"
                  class="cls-btn small ghost"
                  :disabled="index === 0 || reordering"
                  aria-label="上移板块"
                  @click="moveSection(index, -1)"
                >
                  ↑
                </button>
                <button
                  type="button"
                  class="cls-btn small ghost"
                  :disabled="index === detail.sections.length - 1 || reordering"
                  aria-label="下移板块"
                  @click="moveSection(index, 1)"
                >
                  ↓
                </button>
                <button
                  type="button"
                  class="cls-btn small danger"
                  @click="requestDelete('section', section.id, () => deleteSection(section))"
                >
                  {{
                    pendingDeleteId === `section:${section.id}`
                      ? '确认删除？'
                      : '删除'
                  }}
                </button>
              </div>
            </header>

            <template v-if="isEditable(section)">
              <textarea
                v-model="drafts[section.id].content"
                class="cls-textarea application-section-textarea"
                rows="5"
                :placeholder="
                  section.section_type === 'profile'
                    ? '填写个人简介：任教经历、教学主张、主要成绩等（导出时原样写入）'
                    : section.section_type === 'summary'
                      ? '填写工作总结：可粘贴成长模块总结要点，每行一条或用 - 开头'
                      : '填写本板块正文'
                "
              ></textarea>
              <footer class="application-section-foot">
                <span class="application-muted-note">
                  {{ section.content.trim().length }} 字
                </span>
                <button
                  type="button"
                  class="cls-btn small primary"
                  :disabled="savingSectionId === section.id"
                  @click="saveSection(section)"
                >
                  {{ savingSectionId === section.id ? '保存中…' : '保存板块' }}
                </button>
              </footer>
            </template>
            <p v-else class="application-section-auto">{{ sectionHint(section) }}</p>
          </article>
        </div>
      </section>

      <section class="application-block">
        <header class="application-block-head">
          <div>
            <h2>材料与附件（{{ materials.length }}）</h2>
            <p>
              真实材料可关联评审标准与板块；取消「纳入」后不计入完整度，也不会出现在导出附件页。
            </p>
          </div>
          <button type="button" class="cls-btn small primary" @click="openCreateMaterial">
            <AppIcon name="plus" :size="15" /> 新增材料
          </button>
        </header>

        <div v-if="materials.length === 0" class="cls-empty application-empty">
          <strong>还没有材料</strong>
          <p>添加证书、荣誉、培训、教案、论文等材料，并关联到对应的评审标准。</p>
          <button type="button" class="cls-btn primary" @click="openCreateMaterial">
            新增第一份材料
          </button>
        </div>

        <div v-else class="application-material-list">
          <article
            v-for="material in materials"
            :key="material.id"
            class="application-material-card"
            :class="{ 'is-excluded': !material.included }"
          >
            <div class="application-material-main">
              <label class="application-enable-toggle">
                <input
                  type="checkbox"
                  :checked="material.included"
                  @change="toggleIncluded(material)"
                />
                <span>{{ material.included ? '纳入' : '未纳入' }}</span>
              </label>
              <div class="application-material-copy">
                <h3>{{ material.title }}</h3>
                <div class="application-tag-row">
                  <span class="cls-tag primary">{{ material.material_type_label }}</span>
                  <span class="cls-tag" :class="material.criterion_id ? 'accent' : 'muted'">
                    {{ material.criterion_title || '未关联标准' }}
                  </span>
                  <span v-if="material.section_title" class="cls-tag muted">
                    板块：{{ material.section_title }}
                  </span>
                  <span class="cls-tag" :class="material.evidence_date ? 'muted' : 'danger'">
                    {{ material.evidence_date ? formatDate(material.evidence_date) : '未填日期' }}
                  </span>
                </div>
                <p v-if="material.description" class="application-material-desc">
                  {{ material.description }}
                </p>
                <p v-if="material.source_note" class="application-material-source">
                  来源 / 存放：{{ material.source_note }}
                </p>
              </div>
            </div>
            <div class="application-material-actions">
              <button type="button" class="cls-btn small" @click="openEditMaterial(material)">
                编辑
              </button>
              <button
                type="button"
                class="cls-btn small danger"
                @click="requestDelete('material', material.id, () => deleteMaterial(material))"
              >
                {{
                  pendingDeleteId === `material:${material.id}`
                    ? '确认删除？'
                    : '删除'
                }}
              </button>
            </div>
          </article>
        </div>
      </section>
    </template>

    <div
      v-if="materialModalOpen"
      class="cls-modal-layer"
      role="dialog"
      aria-modal="true"
      :aria-label="editingMaterial ? '编辑材料' : '新增材料'"
    >
      <div class="cls-modal-backdrop" @click="closeMaterialModal"></div>
      <form class="cls-modal wide" @submit.prevent="submitMaterial">
        <header class="cls-modal-head">
          <div>
            <h2>{{ editingMaterial ? '编辑材料' : '新增材料' }}</h2>
            <p>只登记真实材料；关联评审标准后会自动更新完整度与缺口。</p>
          </div>
          <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeMaterialModal">
            <AppIcon name="close" :size="17" />
          </button>
        </header>
        <div class="cls-modal-body">
          <div class="cls-form-grid">
            <label class="cls-field span-2">
              <span>材料标题</span>
              <input
                v-model="materialForm.title"
                class="cls-input"
                type="text"
                maxlength="160"
                placeholder="例如：近五年教学工作量证明"
              />
            </label>
            <label class="cls-field">
              <span>材料类型</span>
              <select v-model="materialForm.material_type" class="cls-select">
                <option v-for="option in MATERIAL_TYPE_OPTIONS" :key="option.value" :value="option.value">
                  {{ option.label }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>落款 / 取得日期</span>
              <input v-model="materialForm.evidence_date" class="cls-input" type="date" />
            </label>
            <label class="cls-field">
              <span>对应评审标准</span>
              <select v-model="materialForm.criterion_id" class="cls-select">
                <option value="">暂不关联标准</option>
                <option v-for="item in detail?.criteria ?? []" :key="item.id" :value="item.id">
                  {{ item.criterion_code ? `${item.criterion_code} · ` : '' }}{{ item.title }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>归入板块</span>
              <select v-model="materialForm.section_id" class="cls-select">
                <option value="">不指定板块</option>
                <option v-for="item in detail?.sections ?? []" :key="item.id" :value="item.id">
                  {{ item.title }}
                </option>
              </select>
            </label>
            <label class="cls-field span-2">
              <span>来源 / 存放位置（可选）</span>
              <input
                v-model="materialForm.source_note"
                class="cls-input"
                type="text"
                maxlength="240"
                placeholder="例如：教务处档案室 / 个人档案盒第 2 格"
              />
            </label>
            <label class="cls-field span-2">
              <span>说明（可选）</span>
              <textarea
                v-model="materialForm.description"
                class="cls-textarea"
                rows="3"
                placeholder="补充材料内容、盖章单位或核验说明"
              ></textarea>
            </label>
            <label class="application-check-field span-2">
              <input v-model="materialForm.included" type="checkbox" />
              <span>
                <strong>纳入材料包</strong>
                <small>取消勾选后仍保留记录，但不计入完整度，也不出现在导出附件页。</small>
              </span>
            </label>
          </div>
        </div>
        <footer class="cls-modal-foot">
          <button type="button" class="cls-btn" @click="closeMaterialModal">取消</button>
          <button type="submit" class="cls-btn primary" :disabled="savingMaterial">
            {{ savingMaterial ? '保存中…' : '保存材料' }}
          </button>
        </footer>
      </form>
    </div>
  </section>
</template>
