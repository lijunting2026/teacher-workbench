<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  commitRoster,
  downloadRosterTemplate,
  previewRoster,
  type RosterMapping,
  type RosterPreview,
  type RosterPreviewRow,
} from '../../api/classroom'
import { errorMessage } from './class-utils'

const props = defineProps<{
  classId: string
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'imported'): void
}>()

const message = useMessage()
const fileInput = ref<HTMLInputElement | null>(null)
const file = ref<File | null>(null)
const preview = ref<RosterPreview | null>(null)
const sheet = ref('')
const headerRow = ref(1)
const loadingPreview = ref(false)
const committing = ref(false)
const downloading = ref(false)
const error = ref('')
const mapping = reactive<RosterMapping>({
  name: null,
  student_no: null,
  gender: null,
  note: null,
})

const mappingFields: Array<{ key: keyof RosterMapping; label: string; hint: string }> = [
  { key: 'name', label: '姓名', hint: '必选，用于识别学生' },
  { key: 'student_no', label: '学号', hint: '建议映射，便于重复检测' },
  { key: 'gender', label: '性别', hint: '选填' },
  { key: 'note', label: '备注', hint: '选填' },
]

const statusLabels: Record<string, string> = {
  new: '新增',
  duplicate: '重复',
  recycle: '回收站',
  invalid: '无效',
}

function pickFile(): void {
  fileInput.value?.click()
}

function chooseFile(nextFile: File | null | undefined): void {
  if (!nextFile) {
    return
  }
  if (!/\.xlsx$/i.test(nextFile.name)) {
    message.info('请选择 .xlsx 格式的 Excel 文件')
    return
  }
  file.value = nextFile
  preview.value = null
  error.value = ''
  sheet.value = ''
  headerRow.value = 1
  mapping.name = null
  mapping.student_no = null
  mapping.gender = null
  mapping.note = null
  void runPreview(false)
}

function handleFileChange(event: Event): void {
  const target = event.target as HTMLInputElement
  chooseFile(target.files?.[0])
}

function handleDrop(event: DragEvent): void {
  chooseFile(event.dataTransfer?.files?.[0])
}

async function runPreview(useCurrentMapping: boolean): Promise<void> {
  if (!file.value || loadingPreview.value) {
    return
  }
  loadingPreview.value = true
  error.value = ''
  try {
    const data = await previewRoster(file.value, props.classId, {
      sheet: useCurrentMapping ? sheet.value || null : null,
      headerRow: useCurrentMapping ? headerRow.value : null,
      mapping: useCurrentMapping ? { ...mapping } : null,
    })
    preview.value = data
    sheet.value = data.sheet
    headerRow.value = data.header_row
    mapping.name = data.mapping.name
    mapping.student_no = data.mapping.student_no
    mapping.gender = data.mapping.gender
    mapping.note = data.mapping.note
  } catch (caught) {
    error.value = errorMessage(caught)
  } finally {
    loadingPreview.value = false
  }
}

function handleSheetChange(event: Event): void {
  const target = event.target as HTMLSelectElement
  sheet.value = target.value
  void runPreview(false)
}

function setMapping(key: keyof RosterMapping, event: Event): void {
  const target = event.target as HTMLSelectElement
  mapping[key] = target.value === '' ? null : Number(target.value)
}

function extraText(row: RosterPreviewRow): string {
  return Object.entries(row.extra)
    .filter(([, value]) => Boolean(value))
    .map(([key, value]) => `${key}：${value}`)
    .join('；')
}

async function downloadTemplate(): Promise<void> {
  if (downloading.value) {
    return
  }
  downloading.value = true
  try {
    const filename = await downloadRosterTemplate()
    message.success(`已下载 ${filename}`)
  } catch (caught) {
    message.error(errorMessage(caught))
  } finally {
    downloading.value = false
  }
}

async function commit(): Promise<void> {
  const current = preview.value
  if (!file.value || !current || committing.value) {
    return
  }
  if (current.summary.importable_count <= 0) {
    message.info('没有可导入的新增或可恢复学生')
    return
  }
  committing.value = true
  error.value = ''
  try {
    const result = await commitRoster(file.value, props.classId, {
      sheet: sheet.value || null,
      headerRow: headerRow.value,
      mapping: { ...mapping },
    })
    const detail = `新增 ${result.created_count} 人，恢复 ${result.restored_count} 人，跳过 ${result.skipped_count} 行，失败 ${result.failed_count} 行`
    message.success(result.message || detail)
    emit('imported')
    emit('close')
  } catch (caught) {
    error.value = errorMessage(caught)
  } finally {
    committing.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div class="cls-modal-layer" role="dialog" aria-modal="true" aria-label="导入学生名册">
      <div class="cls-modal-backdrop" @click="emit('close')"></div>
      <section class="cls-modal wide roster-import-modal">
        <header class="cls-modal-head">
          <div>
            <h2>导入学生名册</h2>
            <p>先预览字段映射与重复检测，确认后再写入。原始文件只在本机读取。</p>
          </div>
          <button type="button" class="cls-modal-close" aria-label="关闭" @click="emit('close')">
            <AppIcon name="close" :size="17" />
          </button>
        </header>

        <div class="cls-modal-body">
          <div class="pick-row">
            <div
              class="file-picker"
              :class="{ 'has-file': Boolean(file) }"
              role="button"
              tabindex="0"
              @click="pickFile"
              @keydown.enter="pickFile"
              @keydown.space.prevent="pickFile"
              @dragover.prevent
              @drop.prevent="handleDrop"
            >
              <input
                ref="fileInput"
                class="file-input"
                type="file"
                accept=".xlsx"
                @change="handleFileChange"
              />
              <span class="file-icon"><AppIcon name="class" :size="20" /></span>
              <div class="file-copy">
                <strong>{{ file ? file.name : '选择或拖入 Excel 名册（.xlsx）' }}</strong>
                <small>支持自动识别“姓名 / 学号 / 性别 / 备注”，也支持手动映射其他表头。</small>
              </div>
              <button type="button" class="cls-btn secondary small" @click.stop="pickFile">
                {{ file ? '更换文件' : '选择文件' }}
              </button>
            </div>
            <button type="button" class="cls-btn ghost" :disabled="downloading" @click="downloadTemplate">
              <AppIcon name="download" :size="16" />
              {{ downloading ? '下载中…' : '下载名册模板' }}
            </button>
          </div>

          <p v-if="error" class="cls-error" role="alert">
            <span>{{ error }}</span>
          </p>

          <div v-if="loadingPreview" class="cls-loading">正在解析 Excel 并检测重复学生…</div>

          <template v-else-if="preview">
            <div class="preview-summary">
              <span class="cls-chip">总行数 <strong>{{ preview.summary.total_rows }}</strong></span>
              <span class="cls-chip primary">可导入 <strong>{{ preview.summary.importable_count }}</strong></span>
              <span class="cls-chip">新增 <strong>{{ preview.summary.new_count }}</strong></span>
              <span class="cls-chip">重复 <strong>{{ preview.summary.duplicate_count }}</strong></span>
              <span class="cls-chip accent">回收站 <strong>{{ preview.summary.recycle_count }}</strong></span>
              <span class="cls-chip danger">无效 <strong>{{ preview.summary.invalid_count }}</strong></span>
              <span class="cls-chip">工作表 <strong>{{ preview.sheet }}</strong></span>
            </div>

            <div v-if="preview.issues.length" class="issue-box">
              <strong>解析提示</strong>
              <ul>
                <li v-for="issue in preview.issues" :key="issue">{{ issue }}</li>
              </ul>
            </div>

            <section class="mapping-card">
              <div class="mapping-head">
                <div>
                  <h3>字段映射与表头</h3>
                  <p>系统已自动识别，如有偏差可手动调整，再按当前映射重新预览。</p>
                </div>
                <div class="mapping-controls">
                  <label class="inline-field">
                    <span>工作表</span>
                    <select class="cls-select small" :value="sheet" @change="handleSheetChange">
                      <option v-for="name in preview.sheets" :key="name" :value="name">{{ name }}</option>
                    </select>
                  </label>
                  <label class="inline-field">
                    <span>表头行</span>
                    <input v-model.number="headerRow" class="cls-input small header-input" type="number" min="1" max="50" />
                  </label>
                  <button
                    type="button"
                    class="cls-btn small"
                    :disabled="loadingPreview"
                    @click="runPreview(false)"
                  >
                    自动识别
                  </button>
                  <button
                    type="button"
                    class="cls-btn small primary"
                    :disabled="loadingPreview"
                    @click="runPreview(true)"
                  >
                    按当前映射预览
                  </button>
                </div>
              </div>

              <div class="mapping-grid">
                <label v-for="field in mappingFields" :key="field.key" class="cls-field">
                  <span>{{ field.label }}</span>
                  <select
                    class="cls-select"
                    :value="mapping[field.key] ?? ''"
                    @change="setMapping(field.key, $event)"
                  >
                    <option value="">不映射</option>
                    <option v-for="column in preview.columns" :key="column.index" :value="column.index">
                      {{ column.letter }} 列 · {{ column.label || '未命名' }}
                      {{ column.samples.length ? `（${column.samples.slice(0, 2).join(' / ')}）` : '' }}
                    </option>
                  </select>
                  <small>{{ field.hint }}</small>
                </label>
              </div>
            </section>

            <section class="preview-table-section">
              <div class="preview-table-head">
                <h3>解析预览</h3>
                <span>共 {{ preview.rows.length }} 行；仅写入“新增”和“回收站恢复”的行</span>
              </div>
              <div class="cls-table-wrap preview-table-wrap">
                <table class="cls-table">
                  <thead>
                    <tr>
                      <th>行号</th>
                      <th>状态</th>
                      <th>姓名</th>
                      <th>学号</th>
                      <th>性别</th>
                      <th>备注 / 其他列</th>
                      <th>提示</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="row in preview.rows" :key="row.row_no">
                      <td class="num muted">{{ row.row_no }}</td>
                      <td>
                        <span class="cls-tag" :class="row.status === 'new' ? 'primary' : row.status === 'recycle' ? 'accent' : row.status === 'invalid' ? 'danger' : 'muted'">
                          {{ statusLabels[row.status] ?? row.status }}
                        </span>
                      </td>
                      <td><strong>{{ row.name || '—' }}</strong></td>
                      <td class="num">{{ row.student_no || '—' }}</td>
                      <td>{{ row.gender || '—' }}</td>
                      <td class="muted">
                        {{ [row.note, extraText(row)].filter(Boolean).join('；') || '—' }}
                      </td>
                      <td class="message-cell">{{ row.message || '可导入' }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </section>
          </template>

          <div v-else class="cls-empty">
            <strong>还没有选择名册文件</strong>
            <p>选择 .xlsx 文件后，这里会显示工作表、字段映射、重复检测与每行导入状态。</p>
          </div>
        </div>

        <footer class="cls-modal-foot">
          <span class="foot-hint">不会修改原始 Excel；导入后可编辑，删除会进入回收站。</span>
          <button type="button" class="cls-btn ghost" :disabled="committing" @click="emit('close')">
            取消
          </button>
          <button
            type="button"
            class="cls-btn primary commit-btn"
            :disabled="!preview || preview.summary.importable_count <= 0 || committing"
            @click="commit"
          >
            {{ committing ? '正在导入…' : `确认导入${preview ? `（${preview.summary.importable_count} 人）` : ''}` }}
          </button>
        </footer>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.roster-import-modal {
  height: min(86vh, 860px);
}

.pick-row {
  display: flex;
  align-items: stretch;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 13px;
}

.file-picker {
  position: relative;
  display: flex;
  align-items: center;
  gap: 11px;
  flex: 1 1 520px;
  min-width: 0;
  padding: 12px 13px;
  border: 1.5px dashed #c9bca7;
  border-radius: 14px;
  background: rgba(255, 253, 248, 0.72);
  transition:
    border-color var(--motion-fast) var(--ease-out),
    background var(--motion-fast) var(--ease-out);
}

.file-picker:hover,
.file-picker.has-file {
  border-color: var(--color-primary-2);
  background: rgba(233, 243, 239, 0.58);
}

.file-input {
  position: absolute;
  width: 1px;
  height: 1px;
  opacity: 0;
  pointer-events: none;
}

.file-icon {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 11px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  flex: none;
}

.file-copy {
  min-width: 0;
  flex: 1;
}

.file-copy strong {
  display: block;
  overflow: hidden;
  font-size: 15px;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-copy small {
  display: block;
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.preview-summary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  margin-bottom: 12px;
}

.issue-box {
  margin-bottom: 12px;
  padding: 10px 13px;
  border: 1px solid #e5d2b0;
  border-radius: 11px;
  background: #fbf3e4;
  color: #7a5723;
  font-size: 14.5px;
  line-height: 1.55;
}

.issue-box strong {
  display: block;
  margin-bottom: 3px;
}

.issue-box ul {
  margin: 0;
  padding-left: 18px;
}

.mapping-card {
  margin-bottom: 14px;
  padding: 14px;
  border: 1px solid #d9cdb9;
  border-radius: 14px;
  background: rgba(247, 242, 233, 0.65);
}

.mapping-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 14px;
  margin-bottom: 11px;
}

.mapping-head h3,
.preview-table-head h3 {
  font-size: 16.5px;
  line-height: 1.35;
}

.mapping-head p,
.preview-table-head span {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.mapping-controls {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: 7px;
}

.inline-field {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.inline-field > span {
  color: var(--color-muted);
  font-size: 13px;
  font-weight: 600;
}

.inline-field .cls-select {
  width: 150px;
}

.header-input {
  width: 74px;
}

.mapping-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 11px;
}

.preview-table-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 5px 12px;
  margin-bottom: 7px;
}

.preview-table-wrap {
  max-height: 280px;
  overflow: auto;
}

.preview-table-wrap .cls-table {
  min-width: 840px;
  font-size: 14.5px;
}

.message-cell {
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.foot-hint {
  margin-right: auto;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

@media (max-width: 720px) {
  .foot-hint {
    width: 100%;
    margin-right: 0;
  }
}
</style>
