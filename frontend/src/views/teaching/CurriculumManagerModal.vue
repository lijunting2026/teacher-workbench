<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import {
  commitCurriculumImport,
  createLink,
  createNode,
  createStandard,
  createVolume,
  deleteLink,
  deleteNode,
  deleteStandard,
  deleteVolume,
  fetchImportSample,
  fetchLinks,
  fetchNodes,
  fetchStandards,
  fetchVolumes,
  previewCurriculumImport,
  type CurriculumImportResult,
  type CurriculumStandard,
  type ExternalResourceLink,
  type TextbookNode,
  type TextbookVolume,
} from '../../api/curriculum'
import { errorMessage } from './teaching-utils'

type ManagerTab = 'import' | 'volume' | 'node' | 'standard' | 'link'

const props = defineProps<{
  open: boolean
  initialTab?: ManagerTab
  subjectName: string
  volumeId: string
}>()

const emit = defineEmits<{
  (event: 'update:open', value: boolean): void
  (event: 'changed'): void
}>()

const message = useMessage()

const managerTabs: { key: ManagerTab; label: string }[] = [
  { key: 'import', label: '导入 JSON' },
  { key: 'volume', label: '教材册' },
  { key: 'node', label: '课时节点' },
  { key: 'standard', label: '课标节点' },
  { key: 'link', label: '外部链接' },
]

const nodeTypeOptions = [
  { value: 'unit', label: '单元' },
  { value: 'chapter', label: '章' },
  { value: 'section', label: '节' },
  { value: 'lesson', label: '课时' },
]

const providerOptions = [
  { value: 'custom', label: '自定义' },
  { value: 'smartedu', label: '智慧教育平台' },
  { value: 'ima', label: 'IMA 知识库' },
  { value: 'geogebra', label: 'GeoGebra' },
  { value: 'netboard', label: '网络画板' },
  { value: 'bilibili', label: 'B 站' },
]

const scopeOptions = [
  { value: 'global', label: '学科全局' },
  { value: 'volume', label: '教材册级' },
  { value: 'node', label: '课时节点级' },
]

const managerTab = ref<ManagerTab>('import')
const listLoading = ref(false)
const saving = ref(false)
const formError = ref('')

const volumes = ref<TextbookVolume[]>([])
const nodes = ref<TextbookNode[]>([])
const standards = ref<CurriculumStandard[]>([])
const links = ref<ExternalResourceLink[]>([])
const nodeVolumeId = ref('')
const linkNodes = ref<TextbookNode[]>([])

const importText = ref('')
const importResult = ref<CurriculumImportResult | null>(null)
const importError = ref('')
const importBusy = ref(false)

const armedDelete = ref('')
let armedTimer: number | undefined

const volumeForm = reactive({
  subject_name: '',
  edition: '',
  grade_name: '',
  name: '',
  code: '',
  sort_order: 0,
  note: '',
})

const nodeForm = reactive({
  parent_id: '',
  node_type: 'section',
  code: '',
  title: '',
  keywords: '',
  standard_code: '',
  sort_order: 0,
  note: '',
})

const standardForm = reactive({
  subject_name: '',
  edition: '',
  code: '',
  title: '',
  content: '',
  level: '',
  sort_order: 0,
  note: '',
})

const linkForm = reactive({
  subject_name: '',
  provider: 'custom',
  title: '',
  url: '',
  scope: 'global',
  volume_id: '',
  node_id: '',
  keywords: '',
  offline_hint: '',
  sort_order: 0,
})

const importCountRows = computed(() => {
  const result = importResult.value
  if (!result) {
    return []
  }
  return [
    { label: '教材册', ...result.volumes },
    { label: '课时节点', ...result.nodes },
    { label: '课标节点', ...result.standards },
    { label: '外部链接', ...result.links },
  ]
})

const nodeParentOptions = computed(() => flattenNodes(nodes.value))

const nodeRows = computed(() =>
  flattenNodes(nodes.value)
    .map((item) => {
      const node = nodes.value.find((entry) => entry.id === item.id)
      return node ? { id: item.id, label: item.label, node } : null
    })
    .filter((item): item is { id: string; label: string; node: TextbookNode } => item !== null),
)

const linkNodeOptions = computed(() => flattenNodes(linkNodes.value))

function flattenNodes(items: TextbookNode[]): { id: string; label: string }[] {
  const byParent = new Map<string | null, TextbookNode[]>()
  for (const item of items) {
    const key = item.parent_id ?? null
    const bucket = byParent.get(key) ?? []
    bucket.push(item)
    byParent.set(key, bucket)
  }
  const result: { id: string; label: string }[] = []
  const walk = (parentId: string | null, depth: number, seen: Set<string>) => {
    for (const item of byParent.get(parentId) ?? []) {
      if (seen.has(item.id)) {
        continue
      }
      seen.add(item.id)
      result.push({
        id: item.id,
        label: `${'　'.repeat(depth)}${item.code ? `${item.code} ` : ''}${item.title}`,
      })
      walk(item.id, depth + 1, seen)
    }
  }
  walk(null, 0, new Set<string>())
  return result
}

function actionLabel(action: string): string {
  return action === 'create' ? '新增' : action === 'update' ? '更新' : '跳过'
}

function kindLabel(kind: string): string {
  switch (kind) {
    case 'volume':
      return '教材册'
    case 'node':
      return '节点'
    case 'standard':
      return '课标'
    case 'link':
      return '外链'
    default:
      return kind
  }
}

function nodeTypeLabel(value: string): string {
  return nodeTypeOptions.find((item) => item.value === value)?.label ?? value
}

function scopeLabel(value: string): string {
  return scopeOptions.find((item) => item.value === value)?.label ?? value
}

function providerLabel(value: string): string {
  return providerOptions.find((item) => item.value === value)?.label ?? value
}

function close(): void {
  emit('update:open', false)
}

function resetMessages(): void {
  formError.value = ''
  importError.value = ''
}

function armOrConfirm(key: string): boolean {
  if (armedDelete.value !== key) {
    armedDelete.value = key
    if (armedTimer !== undefined) {
      window.clearTimeout(armedTimer)
    }
    armedTimer = window.setTimeout(() => {
      armedDelete.value = ''
      armedTimer = undefined
    }, 3000)
    return false
  }
  if (armedTimer !== undefined) {
    window.clearTimeout(armedTimer)
    armedTimer = undefined
  }
  armedDelete.value = ''
  return true
}

async function loadLists(): Promise<void> {
  listLoading.value = true
  try {
    const [volumeList, standardList, linkList] = await Promise.all([
      fetchVolumes(),
      fetchStandards(),
      fetchLinks(),
    ])
    volumes.value = volumeList
    standards.value = standardList
    links.value = linkList
    if (
      !nodeVolumeId.value ||
      !volumes.value.some((item) => item.id === nodeVolumeId.value)
    ) {
      nodeVolumeId.value =
        props.volumeId && volumes.value.some((item) => item.id === props.volumeId)
          ? props.volumeId
          : (volumes.value[0]?.id ?? '')
    }
    nodes.value = nodeVolumeId.value ? await fetchNodes(nodeVolumeId.value) : []
  } catch (error) {
    formError.value = errorMessage(error)
  } finally {
    listLoading.value = false
  }
}

async function refreshNodes(): Promise<void> {
  if (!nodeVolumeId.value) {
    nodes.value = []
    return
  }
  try {
    nodes.value = await fetchNodes(nodeVolumeId.value)
  } catch (error) {
    formError.value = errorMessage(error)
  }
}

async function fillSample(): Promise<void> {
  try {
    const sample = await fetchImportSample()
    importText.value = JSON.stringify(sample, null, 2)
    importError.value = ''
    importResult.value = null
  } catch (error) {
    importError.value = errorMessage(error)
  }
}

function formatJson(): void {
  try {
    const parsed = JSON.parse(importText.value) as unknown
    importText.value = JSON.stringify(parsed, null, 2)
    importError.value = ''
  } catch {
    importError.value = 'JSON 格式有误，请检查逗号、引号和括号是否配对'
  }
}

function parseImportText(): Record<string, unknown> | null {
  try {
    const parsed = JSON.parse(importText.value) as unknown
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      importError.value = '导入内容需要是一个 JSON 对象（以 { 开头）'
      return null
    }
    importError.value = ''
    return parsed as Record<string, unknown>
  } catch {
    importError.value = 'JSON 格式有误，请检查逗号、引号和括号是否配对'
    return null
  }
}

async function doPreview(): Promise<void> {
  const payload = parseImportText()
  if (!payload) {
    return
  }
  importBusy.value = true
  try {
    importResult.value = await previewCurriculumImport(payload)
    if (importResult.value.errors.length) {
      importError.value = '预览发现需要修正的问题，请查看下方列表'
    }
  } catch (error) {
    importError.value = errorMessage(error)
    importResult.value = null
  } finally {
    importBusy.value = false
  }
}

async function doCommit(): Promise<void> {
  const payload = parseImportText()
  if (!payload) {
    return
  }
  importBusy.value = true
  try {
    const result = await commitCurriculumImport(payload)
    importResult.value = result
    if (result.errors.length) {
      importError.value = '导入未完成，请修正后重试'
      return
    }
    const created =
      result.volumes.create + result.nodes.create + result.standards.create + result.links.create
    const updated =
      result.volumes.update + result.nodes.update + result.standards.update + result.links.update
    message.success(`导入完成：新增 ${created} 项，更新 ${updated} 项`)
    await loadLists()
    emit('changed')
  } catch (error) {
    importError.value = errorMessage(error)
  } finally {
    importBusy.value = false
  }
}

async function submitVolume(): Promise<void> {
  formError.value = ''
  if (!volumeForm.subject_name.trim() || !volumeForm.name.trim()) {
    formError.value = '请填写学科名称和教材册名称'
    return
  }
  saving.value = true
  try {
    const created = await createVolume({
      subject_name: volumeForm.subject_name.trim(),
      edition: volumeForm.edition.trim(),
      grade_name: volumeForm.grade_name.trim(),
      name: volumeForm.name.trim(),
      code: volumeForm.code.trim(),
      sort_order: Number(volumeForm.sort_order) || 0,
      note: volumeForm.note.trim(),
    })
    message.success(`已新增教材册「${created.name}」`)
    volumeForm.name = ''
    volumeForm.code = ''
    nodeVolumeId.value = created.id
    await loadLists()
    emit('changed')
  } catch (error) {
    formError.value = errorMessage(error)
  } finally {
    saving.value = false
  }
}

async function removeVolume(item: TextbookVolume): Promise<void> {
  if (!armOrConfirm(`volume:${item.id}`)) {
    return
  }
  formError.value = ''
  try {
    await deleteVolume(item.id)
    message.success(`已删除教材册「${item.name}」`)
    await loadLists()
    emit('changed')
  } catch (error) {
    formError.value = errorMessage(error)
  }
}

async function submitNode(): Promise<void> {
  formError.value = ''
  if (!nodeVolumeId.value) {
    formError.value = '请先选择或新建一个教材册'
    return
  }
  if (!nodeForm.title.trim()) {
    formError.value = '请填写节点标题'
    return
  }
  saving.value = true
  try {
    const created = await createNode({
      volume_id: nodeVolumeId.value,
      parent_id: nodeForm.parent_id || null,
      node_type: nodeForm.node_type,
      code: nodeForm.code.trim(),
      title: nodeForm.title.trim(),
      keywords: nodeForm.keywords.trim(),
      standard_code: nodeForm.standard_code.trim(),
      sort_order: Number(nodeForm.sort_order) || 0,
      note: nodeForm.note.trim(),
    })
    message.success(`已新增节点「${created.title}」`)
    nodeForm.title = ''
    nodeForm.code = ''
    await refreshNodes()
    emit('changed')
  } catch (error) {
    formError.value = errorMessage(error)
  } finally {
    saving.value = false
  }
}

async function removeNode(item: TextbookNode): Promise<void> {
  if (!armOrConfirm(`node:${item.id}`)) {
    return
  }
  formError.value = ''
  try {
    await deleteNode(item.id)
    message.success(`已删除节点「${item.title}」`)
    await refreshNodes()
    emit('changed')
  } catch (error) {
    formError.value = errorMessage(error)
  }
}

async function submitStandard(): Promise<void> {
  formError.value = ''
  if (!standardForm.subject_name.trim() || !standardForm.title.trim()) {
    formError.value = '请填写学科名称和课标条目标题'
    return
  }
  saving.value = true
  try {
    const created = await createStandard({
      subject_name: standardForm.subject_name.trim(),
      edition: standardForm.edition.trim(),
      code: standardForm.code.trim(),
      title: standardForm.title.trim(),
      content: standardForm.content.trim(),
      level: standardForm.level.trim(),
      sort_order: Number(standardForm.sort_order) || 0,
      note: standardForm.note.trim(),
    })
    message.success(`已新增课标节点「${created.title}」`)
    standardForm.code = ''
    standardForm.title = ''
    standardForm.content = ''
    standards.value = await fetchStandards()
    emit('changed')
  } catch (error) {
    formError.value = errorMessage(error)
  } finally {
    saving.value = false
  }
}

async function removeStandard(item: CurriculumStandard): Promise<void> {
  if (!armOrConfirm(`standard:${item.id}`)) {
    return
  }
  formError.value = ''
  try {
    await deleteStandard(item.id)
    message.success(`已删除课标节点「${item.title}」`)
    standards.value = await fetchStandards()
    emit('changed')
  } catch (error) {
    formError.value = errorMessage(error)
  }
}

async function submitLink(): Promise<void> {
  formError.value = ''
  if (!linkForm.subject_name.trim() || !linkForm.title.trim() || !linkForm.url.trim()) {
    formError.value = '请填写学科名称、链接标题和地址'
    return
  }
  if (linkForm.scope !== 'global' && !linkForm.volume_id) {
    formError.value = '册级或节点级链接需要先选择教材册'
    return
  }
  if (linkForm.scope === 'node' && !linkForm.node_id) {
    formError.value = '节点级链接需要选择具体课时节点'
    return
  }
  saving.value = true
  try {
    const created = await createLink({
      subject_name: linkForm.subject_name.trim(),
      provider: linkForm.provider,
      title: linkForm.title.trim(),
      url: linkForm.url.trim(),
      scope: linkForm.scope,
      volume_id: linkForm.scope === 'global' ? null : linkForm.volume_id || null,
      node_id: linkForm.scope === 'node' ? linkForm.node_id || null : null,
      keywords: linkForm.keywords.trim(),
      offline_hint: linkForm.offline_hint.trim(),
      sort_order: Number(linkForm.sort_order) || 0,
    })
    message.success(`已新增外部链接「${created.title}」`)
    linkForm.title = ''
    linkForm.url = ''
    linkForm.keywords = ''
    linkForm.offline_hint = ''
    links.value = await fetchLinks()
    emit('changed')
  } catch (error) {
    formError.value = errorMessage(error)
  } finally {
    saving.value = false
  }
}

async function removeLink(item: ExternalResourceLink): Promise<void> {
  if (!armOrConfirm(`link:${item.id}`)) {
    return
  }
  formError.value = ''
  try {
    await deleteLink(item.id)
    message.success(`已删除外部链接「${item.title}」`)
    links.value = await fetchLinks()
    emit('changed')
  } catch (error) {
    formError.value = errorMessage(error)
  }
}

watch(
  () => props.open,
  (value) => {
    if (!value) {
      return
    }
    managerTab.value = props.initialTab ?? 'import'
    resetMessages()
    volumeForm.subject_name = props.subjectName || volumeForm.subject_name
    standardForm.subject_name = props.subjectName || standardForm.subject_name
    linkForm.subject_name = props.subjectName || linkForm.subject_name
    nodeVolumeId.value = props.volumeId || nodeVolumeId.value
    void loadLists()
  },
)

watch(nodeVolumeId, (value, oldValue) => {
  if (props.open && value && value !== oldValue) {
    nodeForm.parent_id = ''
    void refreshNodes()
  }
})

watch(
  () => linkForm.volume_id,
  async (value) => {
    linkForm.node_id = ''
    if (!value) {
      linkNodes.value = []
      return
    }
    try {
      linkNodes.value = await fetchNodes(value)
    } catch {
      linkNodes.value = []
    }
  },
)

watch(
  () => props.volumeId,
  (value) => {
    if (props.open && value) {
      nodeVolumeId.value = value
      linkForm.volume_id = value
    }
  },
)

onBeforeUnmount(() => {
  if (armedTimer !== undefined) {
    window.clearTimeout(armedTimer)
  }
})
</script>

<template>
  <div v-if="open" class="cls-modal-layer" role="dialog" aria-modal="true">
    <div class="cls-modal-backdrop" @click="close"></div>
    <div class="cls-modal wide room-manager">
      <header class="cls-modal-head">
        <div>
          <h2>教学底座 · 导入与自建</h2>
          <p>所有内容只保存在本机；导入先预览，确认后再写入，重复导入自动跳过未变化项。</p>
        </div>
        <button type="button" class="cls-modal-close" aria-label="关闭" @click="close">×</button>
      </header>

      <div class="manager-tabs">
        <button
          v-for="tab in managerTabs"
          :key="tab.key"
          type="button"
          class="manager-tab"
          :class="{ active: managerTab === tab.key }"
          @click="managerTab = tab.key; resetMessages()"
        >
          {{ tab.label }}
        </button>
      </div>

      <div class="cls-modal-body manager-body">
        <!-- 导入 -->
        <template v-if="managerTab === 'import'">
          <div class="import-tools">
            <button type="button" class="cls-btn ghost small" @click="fillSample">
              填入结构示例
            </button>
            <button type="button" class="cls-btn ghost small" @click="formatJson">
              整理 JSON 格式
            </button>
            <span class="import-tip">
              结构：subject_name / volumes（含 nodes 树）/ standards / links；编码可省略，系统会生成稳定编码。
            </span>
          </div>
          <textarea
            v-model="importText"
            class="cls-textarea import-area"
            rows="13"
            spellcheck="false"
            placeholder='粘贴 JSON，例如 {"subject_name":"物理","volumes":[...]}'
          ></textarea>
          <p v-if="importError" class="cls-error">{{ importError }}</p>
          <div v-if="importResult" class="import-result">
            <div class="import-counts">
              <span v-for="row in importCountRows" :key="row.label" class="import-count">
                {{ row.label }}：新增 <strong>{{ row.create }}</strong> · 更新
                <strong>{{ row.update }}</strong> · 跳过 <strong>{{ row.skip }}</strong>
              </span>
            </div>
            <ul v-if="importResult.errors.length" class="import-errors">
              <li v-for="(msg, index) in importResult.errors" :key="index">{{ msg }}</li>
            </ul>
            <div v-if="importResult.samples.length" class="import-samples">
              <div
                v-for="(item, index) in importResult.samples"
                :key="index"
                class="import-sample"
              >
                <span class="sample-action" :class="item.action">{{ actionLabel(item.action) }}</span>
                <span class="sample-kind">{{ kindLabel(item.kind) }}</span>
                <span class="sample-key">{{ item.key }}</span>
              </div>
              <p v-if="importResult.samples.length >= 16" class="import-more">仅展示前 16 条…</p>
            </div>
          </div>
        </template>

        <!-- 教材册 -->
        <template v-else-if="managerTab === 'volume'">
          <div class="form-grid">
            <label class="cls-field">
              <span>学科 *</span>
              <input
                v-model="volumeForm.subject_name"
                class="cls-input"
                placeholder="如 语文 / 物理"
              />
            </label>
            <label class="cls-field">
              <span>教材版本</span>
              <input v-model="volumeForm.edition" class="cls-input" placeholder="如 统编版" />
            </label>
            <label class="cls-field">
              <span>年级</span>
              <input v-model="volumeForm.grade_name" class="cls-input" placeholder="如 高一" />
            </label>
            <label class="cls-field">
              <span>教材册名称 *</span>
              <input v-model="volumeForm.name" class="cls-input" placeholder="如 必修第一册" />
            </label>
            <label class="cls-field">
              <span>编码（可选）</span>
              <input v-model="volumeForm.code" class="cls-input" placeholder="如 yw-b1" />
            </label>
            <label class="cls-field">
              <span>排序</span>
              <input v-model.number="volumeForm.sort_order" type="number" class="cls-input" />
            </label>
            <label class="cls-field full">
              <span>说明</span>
              <input v-model="volumeForm.note" class="cls-input" placeholder="备注（可选）" />
            </label>
          </div>
          <p v-if="formError" class="cls-error">{{ formError }}</p>
          <div class="form-actions">
            <button type="button" class="cls-btn primary" :disabled="saving" @click="submitVolume">
              保存教材册
            </button>
          </div>
          <div class="manage-list-head">
            <h3>已有教材册</h3>
            <span>删除教材册会同时移除其节点和对应链接</span>
          </div>
          <div v-if="listLoading" class="cls-loading">正在加载…</div>
          <ul v-else-if="volumes.length" class="manage-list">
            <li v-for="item in volumes" :key="item.id">
              <div class="manage-main">
                <strong>{{ item.name }}</strong>
                <span class="manage-sub">
                  {{ item.subject_name }}{{ item.edition ? ` · ${item.edition}` : '' }}{{
                    item.grade_name ? ` · ${item.grade_name}` : ''
                  }}
                </span>
                <small class="manage-code">{{ item.code }}</small>
              </div>
              <button
                type="button"
                class="cls-btn ghost small"
                :class="{ arming: armedDelete === `volume:${item.id}` }"
                @click="removeVolume(item)"
              >
                {{ armedDelete === `volume:${item.id}` ? '再点一次确认' : '删除' }}
              </button>
            </li>
          </ul>
          <p v-else class="room-empty-hint">还没有教材册，先在上方新建一册，或用「导入 JSON」批量导入。</p>
        </template>

        <!-- 节点 -->
        <template v-else-if="managerTab === 'node'">
          <div class="form-grid">
            <label class="cls-field full">
              <span>所属教材册 *</span>
              <select v-model="nodeVolumeId" class="cls-select">
                <option value="">选择教材册</option>
                <option v-for="item in volumes" :key="item.id" :value="item.id">
                  {{ item.subject_name }} · {{ item.name }}{{ item.edition ? `（${item.edition}）` : '' }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>父节点</span>
              <select v-model="nodeForm.parent_id" class="cls-select">
                <option value="">无（顶层）</option>
                <option v-for="item in nodeParentOptions" :key="item.id" :value="item.id">
                  {{ item.label }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>节点类型</span>
              <select v-model="nodeForm.node_type" class="cls-select">
                <option v-for="item in nodeTypeOptions" :key="item.value" :value="item.value">
                  {{ item.label }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>节点标题 *</span>
              <input v-model="nodeForm.title" class="cls-input" placeholder="如 函数的概念" />
            </label>
            <label class="cls-field">
              <span>编码（可选）</span>
              <input v-model="nodeForm.code" class="cls-input" placeholder="如 3.1" />
            </label>
            <label class="cls-field">
              <span>关键词</span>
              <input
                v-model="nodeForm.keywords"
                class="cls-input"
                placeholder="逗号分隔，如 函数,定义域"
              />
            </label>
            <label class="cls-field">
              <span>关联课标编号</span>
              <input
                v-model="nodeForm.standard_code"
                class="cls-input"
                placeholder="对应课标条目的 code"
              />
            </label>
            <label class="cls-field">
              <span>排序</span>
              <input v-model.number="nodeForm.sort_order" type="number" class="cls-input" />
            </label>
          </div>
          <p v-if="formError" class="cls-error">{{ formError }}</p>
          <div class="form-actions">
            <button type="button" class="cls-btn primary" :disabled="saving" @click="submitNode">
              保存节点
            </button>
          </div>
          <div class="manage-list-head">
            <h3>当前册节点</h3>
            <span>删除父节点会一并移除其子节点与节点级链接</span>
          </div>
          <div v-if="listLoading" class="cls-loading">正在加载…</div>
          <ul v-else-if="nodes.length" class="manage-list">
            <li v-for="item in nodeRows" :key="item.id">
              <div class="manage-main">
                <strong>{{ item.label }}</strong>
                <span class="manage-sub">
                  {{ nodeTypeLabel(item.node.node_type) }}
                </span>
              </div>
              <button
                type="button"
                class="cls-btn ghost small"
                :class="{ arming: armedDelete === `node:${item.id}` }"
                @click="removeNode(item.node)"
              >
                {{ armedDelete === `node:${item.id}` ? '再点一次确认' : '删除' }}
              </button>
            </li>
          </ul>
          <p v-else class="room-empty-hint">
            {{ nodeVolumeId ? '该教材册还没有节点。' : '请先选择教材册，或到「教材册」页签新建。' }}
          </p>
        </template>

        <!-- 课标 -->
        <template v-else-if="managerTab === 'standard'">
          <div class="form-grid">
            <label class="cls-field">
              <span>学科 *</span>
              <input
                v-model="standardForm.subject_name"
                class="cls-input"
                placeholder="如 物理"
              />
            </label>
            <label class="cls-field">
              <span>课标版本</span>
              <input
                v-model="standardForm.edition"
                class="cls-input"
                placeholder="如 2017年版2020年修订"
              />
            </label>
            <label class="cls-field">
              <span>编码（可选）</span>
              <input v-model="standardForm.code" class="cls-input" placeholder="如 STD-1.1" />
            </label>
            <label class="cls-field">
              <span>标题 *</span>
              <input v-model="standardForm.title" class="cls-input" placeholder="课标条目名称" />
            </label>
            <label class="cls-field">
              <span>层级</span>
              <input
                v-model="standardForm.level"
                class="cls-input"
                placeholder="如 必修 / 核心素养"
              />
            </label>
            <label class="cls-field">
              <span>排序</span>
              <input v-model.number="standardForm.sort_order" type="number" class="cls-input" />
            </label>
            <label class="cls-field full">
              <span>内容</span>
              <textarea
                v-model="standardForm.content"
                class="cls-textarea"
                rows="3"
                placeholder="课标要求原文或摘要"
              ></textarea>
            </label>
          </div>
          <p v-if="formError" class="cls-error">{{ formError }}</p>
          <div class="form-actions">
            <button type="button" class="cls-btn primary" :disabled="saving" @click="submitStandard">
              保存课标节点
            </button>
          </div>
          <div class="manage-list-head">
            <h3>已有课标节点</h3>
            <span>在课时节点里填写对应的「关联课标编号」即可自动匹配</span>
          </div>
          <ul v-if="standards.length" class="manage-list">
            <li v-for="item in standards" :key="item.id">
              <div class="manage-main">
                <strong>{{ item.title }}</strong>
                <span class="manage-sub">
                  {{ item.subject_name }}{{ item.edition ? ` · ${item.edition}` : '' }}{{
                    item.level ? ` · ${item.level}` : ''
                  }}
                </span>
                <small class="manage-code">{{ item.code }}</small>
              </div>
              <button
                type="button"
                class="cls-btn ghost small"
                :class="{ arming: armedDelete === `standard:${item.id}` }"
                @click="removeStandard(item)"
              >
                {{ armedDelete === `standard:${item.id}` ? '再点一次确认' : '删除' }}
              </button>
            </li>
          </ul>
          <p v-else class="room-empty-hint">还没有课标节点，可在上方手工新增或使用「导入 JSON」。</p>
        </template>

        <!-- 外部链接 -->
        <template v-else>
          <div class="form-grid">
            <label class="cls-field">
              <span>学科 *</span>
              <input v-model="linkForm.subject_name" class="cls-input" placeholder="如 物理" />
            </label>
            <label class="cls-field">
              <span>提供方</span>
              <select v-model="linkForm.provider" class="cls-select">
                <option v-for="item in providerOptions" :key="item.value" :value="item.value">
                  {{ item.label }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>链接标题 *</span>
              <input v-model="linkForm.title" class="cls-input" placeholder="如 电子教材入口" />
            </label>
            <label class="cls-field">
              <span>链接地址 *</span>
              <input
                v-model="linkForm.url"
                class="cls-input"
                placeholder="https://..."
              />
            </label>
            <label class="cls-field">
              <span>作用域</span>
              <select v-model="linkForm.scope" class="cls-select">
                <option v-for="item in scopeOptions" :key="item.value" :value="item.value">
                  {{ item.label }}
                </option>
              </select>
            </label>
            <label v-if="linkForm.scope !== 'global'" class="cls-field">
              <span>教材册 *</span>
              <select v-model="linkForm.volume_id" class="cls-select">
                <option value="">选择教材册</option>
                <option v-for="item in volumes" :key="item.id" :value="item.id">
                  {{ item.subject_name }} · {{ item.name }}
                </option>
              </select>
            </label>
            <label v-if="linkForm.scope === 'node'" class="cls-field">
              <span>课时节点 *</span>
              <select v-model="linkForm.node_id" class="cls-select" :disabled="!linkForm.volume_id">
                <option value="">选择节点</option>
                <option v-for="item in linkNodeOptions" :key="item.id" :value="item.id">
                  {{ item.label }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>检索关键词</span>
              <input
                v-model="linkForm.keywords"
                class="cls-input"
                placeholder="逗号分隔（可选）"
              />
            </label>
            <label class="cls-field">
              <span>离线提示</span>
              <input
                v-model="linkForm.offline_hint"
                class="cls-input"
                placeholder="离线时如何兜底（可选）"
              />
            </label>
          </div>
          <p v-if="formError" class="cls-error">{{ formError }}</p>
          <div class="form-actions">
            <button type="button" class="cls-btn primary" :disabled="saving" @click="submitLink">
              保存外部链接
            </button>
          </div>
          <div class="manage-list-head">
            <h3>已有外部链接</h3>
            <span>只存公开入口地址，不抓取、不代理外部内容</span>
          </div>
          <ul v-if="links.length" class="manage-list">
            <li v-for="item in links" :key="item.id">
              <div class="manage-main">
                <strong>{{ item.title }}</strong>
                <span class="manage-sub">
                  {{ item.subject_name }} · {{ providerLabel(item.provider) }} ·
                  {{ scopeLabel(item.scope) }}
                </span>
                <small class="manage-code">{{ item.url }}</small>
              </div>
              <button
                type="button"
                class="cls-btn ghost small"
                :class="{ arming: armedDelete === `link:${item.id}` }"
                @click="removeLink(item)"
              >
                {{ armedDelete === `link:${item.id}` ? '再点一次确认' : '删除' }}
              </button>
            </li>
          </ul>
          <p v-else class="room-empty-hint">还没有外部资源链接。</p>
        </template>
      </div>

      <footer v-if="managerTab === 'import'" class="cls-modal-foot">
        <button type="button" class="cls-btn ghost" @click="close">关闭</button>
        <button
          type="button"
          class="cls-btn secondary"
          :disabled="importBusy || !importText.trim()"
          @click="doPreview"
        >
          预览
        </button>
        <button
          type="button"
          class="cls-btn primary"
          :disabled="importBusy || !importResult?.can_commit"
          @click="doCommit"
        >
          确认导入
        </button>
      </footer>
      <footer v-else class="cls-modal-foot">
        <button type="button" class="cls-btn ghost" @click="close">关闭</button>
      </footer>
    </div>
  </div>
</template>

<style scoped>
.room-manager {
  width: min(920px, 100%);
}

.manager-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 10px 20px;
  border-bottom: 1px solid var(--color-line-soft);
  background: rgba(247, 243, 234, 0.7);
}

.manager-tab {
  padding: 7px 14px;
  border: 1px solid transparent;
  border-radius: 999px;
  background: transparent;
  color: var(--color-ink-2);
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
}

.manager-tab:hover {
  background: rgba(255, 255, 255, 0.7);
}

.manager-tab.active {
  border-color: rgba(74, 112, 98, 0.35);
  background: #fffdf8;
  color: var(--color-accent);
}

.manager-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.import-tools {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.import-tip {
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.import-area {
  width: 100%;
  min-height: 220px;
  font-family: 'Cascadia Code', Consolas, monospace;
  font-size: 13.5px;
  line-height: 1.55;
}

.import-result {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px 14px;
  border: 1px solid var(--color-line-soft);
  border-radius: 14px;
  background: rgba(255, 253, 248, 0.9);
}

.import-counts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  color: var(--color-ink-2);
  font-size: 14.5px;
}

.import-count strong {
  color: var(--color-accent);
}

.import-errors {
  margin: 0;
  padding-left: 18px;
  color: #a3472f;
  font-size: 14.5px;
  line-height: 1.6;
}

.import-samples {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.import-sample {
  display: flex;
  align-items: baseline;
  gap: 8px;
  font-size: 14px;
  line-height: 1.5;
}

.sample-action {
  flex: none;
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 700;
}

.sample-action.create {
  background: rgba(74, 112, 98, 0.14);
  color: var(--color-accent);
}

.sample-action.update {
  background: rgba(196, 140, 62, 0.16);
  color: #8a5a16;
}

.sample-action.skip {
  background: rgba(120, 120, 120, 0.12);
  color: var(--color-muted);
}

.sample-kind {
  flex: none;
  color: var(--color-muted);
  font-size: 13px;
}

.sample-key {
  color: var(--color-ink-2);
  overflow-wrap: anywhere;
}

.import-more {
  color: var(--color-muted);
  font-size: 13.5px;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 14px;
}

.form-grid .full {
  grid-column: 1 / -1;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
}

.manage-list-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 12px;
  margin-top: 4px;
}

.manage-list-head h3 {
  font-size: 16px;
}

.manage-list-head span {
  color: var(--color-muted);
  font-size: 13.5px;
}

.manage-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.manage-list li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 12px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(255, 253, 248, 0.86);
}

.manage-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.manage-main strong {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-ink);
}

.manage-sub {
  color: var(--color-muted);
  font-size: 13.5px;
}

.manage-code {
  color: var(--color-muted);
  font-size: 12.5px;
  overflow-wrap: anywhere;
}

.room-empty-hint {
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.6;
}

.cls-btn.arming {
  border-color: rgba(163, 71, 47, 0.45);
  color: #a3472f;
}

@media (max-width: 720px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>
