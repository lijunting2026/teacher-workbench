<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useMessage } from 'naive-ui'

import { ApiError } from '../../api/client'
import {
  commitTimetableImport,
  previewTimetableImport,
  type ImportedSlot,
  type ParseIssue,
  type TeacherOption,
  type TimetableImportPreview,
  type TimetableImportReport,
  type TimetableMeta,
} from '../../api/timetable'
import { weekdayLabel } from './timetable-utils'

type ImportKind = 'grade' | 'teacher'
type ImportStep = 'select' | 'preview' | 'result'

const props = withDefaults(
  defineProps<{
    meta: TimetableMeta | null
    initialKind?: ImportKind
  }>(),
  { initialKind: 'grade' },
)
const emit = defineEmits<{
  (event: 'close'): void
  (event: 'imported'): void
}>()

const message = useMessage()

const importStep = ref<ImportStep>('select')
const importKind = ref<ImportKind>(props.initialKind)
const fileInput = ref<HTMLInputElement | null>(null)
const importFile = ref<File | null>(null)
const importPreview = ref<TimetableImportPreview | null>(null)
const importResult = ref<TimetableImportReport | null>(null)
const selectedTeacherBlock = ref<number | null>(null)
const committedTeacherName = ref('')
const importError = ref('')
const importBusy = ref(false)
const dragActive = ref(false)

const previousBodyOverflow = document.body.style.overflow

const teachers = computed<TeacherOption[]>(() => importPreview.value?.teachers ?? [])
const selectedTeacherName = computed(() => {
  if (!importPreview.value) {
    return ''
  }
  if (importPreview.value.selected_teacher) {
    return importPreview.value.selected_teacher
  }
  if (selectedTeacherBlock.value === null) {
    return ''
  }
  return (
    importPreview.value.teachers.find((item) => item.index === selectedTeacherBlock.value)?.name ??
    ''
  )
})

const hasTeacherSelection = computed(() => {
  if (!importPreview.value) {
    return false
  }
  return (
    importKind.value === 'grade' ||
    (selectedTeacherBlock.value !== null &&
      importPreview.value.selected_teacher_block === selectedTeacherBlock.value)
  )
})

const canCommit = computed(() => {
  if (!importPreview.value || importBusy.value) {
    return false
  }
  if (!hasTeacherSelection.value) {
    return false
  }
  return importPreview.value.summary.slot_count > 0
})

const previewStats = computed(() => {
  const summary = importPreview.value?.summary
  if (!summary) {
    return []
  }
  return [
    { label: '课程', value: summary.slot_count },
    { label: '常规', value: summary.regular_count },
    { label: '早测', value: summary.morning_test_count },
    { label: '晚修', value: summary.evening_study_count },
    { label: '班级', value: summary.class_count },
    { label: '错误', value: summary.error_count, tone: summary.error_count > 0 ? 'danger' : '' },
    { label: '警告', value: summary.warning_count, tone: summary.warning_count > 0 ? 'warn' : '' },
  ]
})

const previewIssues = computed<ParseIssue[]>(() => importPreview.value?.issues.slice(0, 30) ?? [])
const previewSlots = computed<ImportedSlot[]>(() => importPreview.value?.slots.slice(0, 10) ?? [])
const resultIssues = computed<ParseIssue[]>(() => importResult.value?.issues.slice(0, 30) ?? [])

const resultStats = computed(() => {
  const report = importResult.value
  if (!report) {
    return []
  }
  return [
    { label: '新增', value: report.created_count, tone: 'success' },
    { label: '更新', value: report.updated_count, tone: 'success' },
    { label: '跳过', value: report.skipped_count, tone: report.skipped_count > 0 ? 'muted' : '' },
    { label: '失败', value: report.failed_count, tone: report.failed_count > 0 ? 'danger' : '' },
    { label: '警告', value: report.warning_count, tone: report.warning_count > 0 ? 'warn' : '' },
    { label: '补充早测晚修', value: report.placeholders_added },
  ]
})

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : '操作失败，请稍后重试'
}

function formatFileSize(bytes: number): string {
  if (bytes >= 1024 * 1024) {
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  }
  return `${Math.max(1, Math.round(bytes / 1024))} KB`
}

function formatReportTime(value: string): string {
  return value.replace('T', ' ').slice(0, 19)
}

function shortText(text: string, limit = 72): string {
  const compact = text.replace(/\s+/g, ' / ').trim()
  return compact.length > limit ? `${compact.slice(0, limit)}…` : compact
}

function importedPeriodLabel(slot: ImportedSlot): string {
  if (slot.period_type === 'morning_test') {
    return '早测'
  }
  if (slot.period_type === 'evening_study') {
    return '晚修'
  }
  return `第${slot.period_no ?? '-'}节`
}

function setKind(kind: ImportKind): void {
  if (importBusy.value || importKind.value === kind) {
    return
  }
  importKind.value = kind
  resetSelection()
}

function resetSelection(): void {
  importStep.value = 'select'
  importFile.value = null
  importPreview.value = null
  importResult.value = null
  selectedTeacherBlock.value = null
  committedTeacherName.value = ''
  importError.value = ''
  dragActive.value = false
  if (fileInput.value) {
    fileInput.value.value = ''
  }
}

function openFilePicker(): void {
  if (importBusy.value) {
    return
  }
  fileInput.value?.click()
}

function setSelectedFile(file: File | null): void {
  if (!file) {
    return
  }
  if (!/\.xlsx$/i.test(file.name)) {
    importError.value = '请选择 .xlsx 格式的 Excel 课表文件'
    return
  }
  importFile.value = file
  importPreview.value = null
  importResult.value = null
  selectedTeacherBlock.value = null
  committedTeacherName.value = ''
  importError.value = ''
  importStep.value = 'select'
}

function handleFileChange(event: Event): void {
  const input = event.target as HTMLInputElement
  setSelectedFile(input.files?.[0] ?? null)
  input.value = ''
}

function handleDrop(event: DragEvent): void {
  dragActive.value = false
  setSelectedFile(event.dataTransfer?.files?.[0] ?? null)
}

async function runPreview(block: number | null): Promise<TimetableImportPreview | null> {
  if (!importFile.value) {
    importError.value = '请选择 .xlsx 课表文件'
    return null
  }
  importBusy.value = true
  importError.value = ''
  try {
    const preview = await previewTimetableImport(importFile.value, importKind.value, {
      teacherBlock: importKind.value === 'teacher' ? block : null,
    })
    importPreview.value = preview
    importStep.value = 'preview'
    return preview
  } catch (error) {
    importError.value = errorMessage(error)
    return null
  } finally {
    importBusy.value = false
  }
}

async function handlePreview(): Promise<void> {
  const first = await runPreview(null)
  if (!first || importKind.value !== 'teacher' || first.teachers.length === 0) {
    return
  }
  if (first.selected_teacher_block !== null) {
    selectedTeacherBlock.value = first.selected_teacher_block
    return
  }
  const myName = props.meta?.my_teacher_name ?? ''
  const preferred =
    first.teachers.find((item) => item.name === myName) ??
    (first.teachers.length === 1 ? first.teachers[0] : null)
  if (preferred) {
    selectedTeacherBlock.value = preferred.index
    await runPreview(preferred.index)
  }
}

async function handleTeacherChange(): Promise<void> {
  if (selectedTeacherBlock.value === null) {
    return
  }
  await runPreview(selectedTeacherBlock.value)
}

async function handleCommit(): Promise<void> {
  if (!importFile.value || !importPreview.value) {
    return
  }
  if (!hasTeacherSelection.value) {
    importError.value = '请选择要导入的教师，并等待预览完成'
    return
  }
  importBusy.value = true
  importError.value = ''
  try {
    const report = await commitTimetableImport(importFile.value, importKind.value, {
      semesterId: props.meta?.active_semester?.id ?? null,
      teacherBlock: importKind.value === 'teacher' ? selectedTeacherBlock.value : null,
    })
    importResult.value = report
    committedTeacherName.value = selectedTeacherName.value
    importStep.value = 'result'
    emit('imported')
    if (report.failed_count > 0) {
      message.warning(report.message)
    } else if (report.success_count === 0 && report.skipped_count > 0) {
      message.info(report.message)
    } else {
      message.success(report.message)
    }
  } catch (error) {
    importError.value = errorMessage(error)
  } finally {
    importBusy.value = false
  }
}

function csvCell(value: string | number): string {
  const text = String(value)
  if (/[",\r\n]/.test(text)) {
    return `"${text.replace(/"/g, '""')}"`
  }
  return text
}

function exportReport(): void {
  const report = importResult.value
  if (!report) {
    return
  }
  const lines: Array<Array<string | number>> = [
    ['教师工作台 · 课表导入报告'],
    ['批次编号', report.batch_id],
    ['导入类型', report.kind === 'grade' ? '年级/班级课表' : '教师课表'],
    ['导入文件', report.filename],
    ['导入教师', committedTeacherName.value || '全体/不适用'],
    ['学期', report.semester.name],
    ['提交时间', formatReportTime(report.created_at)],
    ['总记录数', report.total_count],
    ['成功', report.success_count],
    ['新增', report.created_count],
    ['更新', report.updated_count],
    ['跳过', report.skipped_count],
    ['失败', report.failed_count],
    ['警告', report.warning_count],
    ['补充早测晚修占位', report.placeholders_added],
    [],
    ['工作表', '单元格', '级别', '原因', '原文'],
  ]
  for (const issue of report.issues) {
    lines.push([
      issue.sheet,
      issue.cell,
      issue.severity === 'warning' ? '警告' : '错误',
      issue.reason,
      issue.raw_text,
    ])
  }
  const csv = `\ufeff${lines.map((row) => row.map(csvCell).join(',')).join('\r\n')}`
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `课表导入报告-${report.kind === 'grade' ? '年级' : '教师'}-${formatReportTime(report.created_at).slice(0, 10)}.csv`
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function requestClose(): void {
  if (!importBusy.value) {
    emit('close')
  }
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    requestClose()
  }
}

onMounted(() => {
  document.body.style.overflow = 'hidden'
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  document.body.style.overflow = previousBodyOverflow
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<template>
  <div class="modal-overlay" @click.self="requestClose">
    <section
      class="modal-card"
      role="dialog"
      aria-modal="true"
      aria-labelledby="import-modal-title"
    >
      <header class="modal-head">
        <div>
          <p class="modal-eyebrow">TIMETABLE IMPORT · 课表导入</p>
          <h2 id="import-modal-title">导入课表</h2>
        </div>
        <button
          type="button"
          class="close-btn"
          aria-label="关闭导入窗口"
          :disabled="importBusy"
          @click="requestClose"
        >
          ×
        </button>
      </header>

      <ol class="import-steps" aria-label="导入步骤">
        <li :class="{ active: importStep === 'select', done: importStep !== 'select' }">
          <span>1</span>选择文件
        </li>
        <li :class="{ active: importStep === 'preview', done: importStep === 'result' }">
          <span>2</span>解析预览
        </li>
        <li :class="{ active: importStep === 'result' }">
          <span>3</span>导入结果
        </li>
      </ol>

      <div class="modal-body">
        <p v-if="importError" class="import-error" role="alert">{{ importError }}</p>

        <template v-if="importStep === 'select'">
          <div class="kind-grid">
            <button
              type="button"
              class="kind-option"
              :class="{ active: importKind === 'grade' }"
              :aria-pressed="importKind === 'grade'"
              @click="setKind('grade')"
            >
              <strong>年级 / 班级课表</strong>
              <span>每班一个工作表，一次导入多个班；提交时自动补齐早测、晚修占位。</span>
              <small>样例：高三年级课表20250208新.xlsx</small>
            </button>
            <button
              type="button"
              class="kind-option"
              :class="{ active: importKind === 'teacher' }"
              :aria-pressed="importKind === 'teacher'"
              @click="setKind('teacher')"
            >
              <strong>教师课表</strong>
              <span>按“教师课表 姓名”分块，只导入所选教师；不会覆盖其他教师。</span>
              <small>样例：教师课表分表.xlsx</small>
            </button>
          </div>

          <div
            class="file-drop"
            :class="{ 'is-dragging': dragActive, 'has-file': Boolean(importFile) }"
            @dragover.prevent="dragActive = true"
            @dragleave.prevent="dragActive = false"
            @drop.prevent="handleDrop"
          >
            <input
              ref="fileInput"
              class="sr-only"
              type="file"
              accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              @change="handleFileChange"
            />
            <div v-if="importFile" class="file-chosen">
              <span class="file-icon">XLSX</span>
              <div>
                <strong>{{ importFile.name }}</strong>
                <small>{{ formatFileSize(importFile.size) }} · 点击右侧按钮更换文件</small>
              </div>
              <button type="button" class="btn ghost" @click="openFilePicker">更换文件</button>
            </div>
            <template v-else>
              <strong>把课表 Excel 拖到这里</strong>
              <span>支持 `.xlsx` 文件，导入前会先解析预览，不会直接写入。</span>
              <button type="button" class="btn secondary" @click="openFilePicker">
                选择 Excel 文件
              </button>
            </template>
          </div>

          <ul class="import-notes">
            <li>早测固定为 07:10—07:50，周一至周五；晚修固定为 19:00—20:30，周一至周五和周日。</li>
            <li>导入只写入课表数据，不包含成绩、题目，也不改动其他模块。</li>
            <li v-if="importKind === 'teacher'">教师课表导入后会补全班级课表中的任课教师；重复导入会自动跳过。</li>
            <li v-else>年级课表导入后，教师姓名可在下一步选择“教师课表”导入补全。</li>
          </ul>
        </template>

        <template v-else-if="importStep === 'preview' && importPreview">
          <div class="file-summary">
            <div>
              <span class="summary-kind">
                {{ importKind === 'grade' ? '年级 / 班级课表' : '教师课表' }}
              </span>
              <strong>{{ importPreview.filename }}</strong>
            </div>
            <button type="button" class="btn ghost" :disabled="importBusy" @click="resetSelection">
              重新选择
            </button>
          </div>

          <div v-if="importKind === 'teacher' && teachers.length" class="teacher-picker">
            <label for="teacher-block-select">选择要导入的教师</label>
            <select
              id="teacher-block-select"
              v-model.number="selectedTeacherBlock"
              class="field-select"
              :disabled="importBusy"
              @change="handleTeacherChange"
            >
              <option :value="null" disabled>请选择教师</option>
              <option v-for="teacher in teachers" :key="teacher.index" :value="teacher.index">
                {{ teacher.name }}（{{ teacher.slot_count }} 节{{
                  teacher.issue_count ? ` / ${teacher.issue_count} 个问题` : ''
                }}）
              </option>
            </select>
            <p v-if="selectedTeacherName" class="picker-note">
              当前解析：<strong>{{ selectedTeacherName }}</strong>
            </p>
            <p v-else class="picker-note">
              文件中识别到 {{ teachers.length }} 位教师。请选择本人姓名，再查看解析结果。
            </p>
          </div>

          <template v-if="hasTeacherSelection">
            <div class="preview-stats">
              <div
                v-for="stat in previewStats"
                :key="stat.label"
                class="stat-card"
                :class="stat.tone ? `tone-${stat.tone}` : ''"
              >
                <span>{{ stat.label }}</span>
                <strong>{{ stat.value }}</strong>
              </div>
            </div>

            <div v-if="importPreview.classes.length" class="class-chips">
              <span class="section-label">涉及班级</span>
              <div class="chip-list">
                <span v-for="item in importPreview.classes" :key="item.name" class="chip">
                  {{ item.name }} · {{ item.slot_count }} 节
                </span>
              </div>
            </div>

            <div v-if="importPreview.summary.slot_count === 0" class="empty-preview">
              未解析到可导入的课程，请检查文件格式或重新选择教师。
            </div>

            <section v-if="importPreview.issues.length" class="issue-panel">
              <header>
                <strong>解析问题</strong>
                <span>
                  错误 {{ importPreview.summary.error_count }} · 警告
                  {{ importPreview.summary.warning_count }}
                </span>
              </header>
              <ul class="issue-list">
                <li v-for="(issue, index) in previewIssues" :key="`${issue.cell}-${index}`">
                  <span class="issue-badge" :class="issue.severity">
                    {{ issue.severity === 'warning' ? '警告' : '错误' }}
                  </span>
                  <span class="issue-loc">{{ issue.sheet }}!{{ issue.cell }}</span>
                  <span class="issue-reason">{{ issue.reason }}</span>
                  <span v-if="issue.raw_text" class="issue-raw" :title="issue.raw_text">
                    {{ shortText(issue.raw_text) }}
                  </span>
                </li>
              </ul>
              <p v-if="importPreview.issues.length > previewIssues.length" class="issue-more">
                仅显示前 {{ previewIssues.length }} 条，完整列表会随导入报告导出。
              </p>
            </section>
            <p v-else-if="importPreview.summary.slot_count > 0" class="no-issues">
              未发现解析问题。提交前请快速核对下方课程样例。
            </p>

            <details v-if="previewSlots.length" class="preview-details" open>
              <summary>
                解析样例（前 {{ previewSlots.length }} / {{ importPreview.slots.length }} 条）
              </summary>
              <div class="table-wrap">
                <table class="preview-table">
                  <thead>
                    <tr>
                      <th>星期</th>
                      <th>节次</th>
                      <th>班级</th>
                      <th>学科</th>
                      <th>教师</th>
                      <th>教室</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(slot, index) in previewSlots" :key="index">
                      <td>{{ weekdayLabel(slot.weekday) }}</td>
                      <td>{{ importedPeriodLabel(slot) }}</td>
                      <td>{{ slot.class_name }}</td>
                      <td>{{ slot.subject_name }}</td>
                      <td>{{ slot.teacher_name || '—' }}</td>
                      <td>{{ slot.room || '—' }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </details>

            <p class="commit-hint">
              确认导入后会写入当前学期课表；重复课程会跳过，不会生成重复记录。
            </p>
          </template>
        </template>

        <template v-else-if="importStep === 'result' && importResult">
          <div
            class="result-banner"
            :class="{ 'has-failures': importResult.failed_count > 0 }"
          >
            <p class="result-eyebrow">导入完成</p>
            <h3>{{ importResult.message }}</h3>
            <p>
              {{ importResult.filename }} · {{ importResult.semester.name }}
              <template v-if="committedTeacherName"> · {{ committedTeacherName }}</template>
            </p>
          </div>

          <div class="result-stats">
            <div
              v-for="stat in resultStats"
              :key="stat.label"
              class="stat-card"
              :class="stat.tone ? `tone-${stat.tone}` : ''"
            >
              <span>{{ stat.label }}</span>
              <strong>{{ stat.value }}</strong>
            </div>
          </div>

          <p v-if="importResult.skipped_count > 0" class="result-note">
            已存在或重复的 {{ importResult.skipped_count }} 条课程已跳过，没有产生重复记录。
          </p>
          <p v-if="importResult.placeholders_added > 0" class="result-note">
            已为涉及班级自动补齐 {{ importResult.placeholders_added }} 个早测 / 晚修占位。
          </p>
          <p v-if="importResult.failed_count > 0" class="result-note is-danger">
            有 {{ importResult.failed_count }} 条课程未写入，原因见下方问题列表。
          </p>

          <section v-if="resultIssues.length" class="issue-panel">
            <header>
              <strong>导入问题</strong>
              <span>共 {{ importResult.issues.length }} 条</span>
            </header>
            <ul class="issue-list">
              <li v-for="(issue, index) in resultIssues" :key="`${issue.cell}-${index}`">
                <span class="issue-badge" :class="issue.severity">
                  {{ issue.severity === 'warning' ? '警告' : '错误' }}
                </span>
                <span class="issue-loc">{{ issue.sheet }}!{{ issue.cell }}</span>
                <span class="issue-reason">{{ issue.reason }}</span>
                <span v-if="issue.raw_text" class="issue-raw" :title="issue.raw_text">
                  {{ shortText(issue.raw_text) }}
                </span>
              </li>
            </ul>
            <p v-if="importResult.issues.length > resultIssues.length" class="issue-more">
              仅显示前 {{ resultIssues.length }} 条，完整列表可通过“导出报告”查看。
            </p>
          </section>

          <p class="commit-hint">
            批次编号：{{ importResult.batch_id }} · 提交时间：
            {{ formatReportTime(importResult.created_at) }}
          </p>
        </template>
      </div>

      <footer class="modal-footer">
        <template v-if="importStep === 'select'">
          <button type="button" class="btn ghost" :disabled="importBusy" @click="requestClose">
            取消
          </button>
          <button
            type="button"
            class="btn primary"
            :disabled="!importFile || importBusy"
            @click="handlePreview"
          >
            {{ importBusy ? '正在解析…' : '解析并预览' }}
          </button>
        </template>
        <template v-else-if="importStep === 'preview'">
          <button type="button" class="btn ghost" :disabled="importBusy" @click="resetSelection">
            重新选择
          </button>
          <button
            type="button"
            class="btn primary"
            :disabled="!canCommit"
            @click="handleCommit"
          >
            {{ importBusy ? '正在导入…' : '确认导入' }}
          </button>
        </template>
        <template v-else>
          <button type="button" class="btn ghost" @click="resetSelection">继续导入</button>
          <button type="button" class="btn secondary" @click="exportReport">导出报告</button>
          <button type="button" class="btn primary" @click="requestClose">完成</button>
        </template>
      </footer>
    </section>
  </div>
</template>

<style scoped>
.modal-overlay {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(9, 24, 21, 0.56);
  backdrop-filter: blur(6px);
  animation: modal-fade 0.2s var(--ease-out) both;
}

.modal-card {
  display: flex;
  flex-direction: column;
  width: min(940px, 100%);
  max-height: min(88vh, 900px);
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.35);
  border-radius: 20px;
  background: var(--color-card);
  box-shadow: 0 32px 90px rgba(7, 22, 19, 0.35);
  animation: modal-rise 0.24s var(--ease-out) both;
}

.modal-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 22px 10px;
}

.modal-eyebrow {
  color: var(--color-accent);
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: 0.14em;
}

.modal-head h2 {
  margin-top: 4px;
  font-family: var(--font-display);
  font-size: 24px;
  line-height: 1.25;
}

.close-btn {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  padding: 0;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.8);
  color: var(--color-muted);
  font-size: 22px;
  line-height: 1;
}

.close-btn:hover:not(:disabled) {
  border-color: #c9bda9;
  color: var(--color-ink);
}

.close-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.import-steps {
  display: flex;
  gap: 8px;
  margin: 0 22px;
  padding: 0 0 12px;
  border-bottom: 1px solid var(--color-line-soft);
  list-style: none;
}

.import-steps li {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  color: var(--color-muted-2);
  font-size: 13px;
  line-height: 1.5;
}

.import-steps li span {
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #ece6db;
  font-size: 12px;
  font-weight: 700;
}

.import-steps li.active {
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-weight: 700;
}

.import-steps li.active span {
  background: var(--color-primary);
  color: #fff;
}

.import-steps li.done {
  color: var(--color-muted);
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 16px 22px 18px;
}

.import-error {
  margin-bottom: 12px;
  padding: 9px 12px;
  border: 1px solid #e5c4bd;
  border-radius: 10px;
  background: var(--color-danger-soft);
  color: #7f3a31;
  font-size: 14px;
  line-height: 1.5;
}

.kind-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.kind-option {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 5px;
  padding: 13px 15px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 253, 248, 0.72);
  color: var(--color-ink);
  text-align: left;
  transition:
    border-color var(--motion-fast) var(--ease-out),
    background var(--motion-fast) var(--ease-out),
    box-shadow var(--motion-fast) var(--ease-out);
}

.kind-option:hover {
  border-color: #c8bca8;
  background: #fff;
}

.kind-option.active {
  border-color: #c7ad7c;
  background: linear-gradient(160deg, #fffaf0, #f5e8ce);
  box-shadow: inset 3px 0 0 var(--color-accent);
}

.kind-option strong {
  font-size: 16px;
  line-height: 1.4;
}

.kind-option span {
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.55;
}

.kind-option small {
  color: var(--color-muted-2);
  font-size: 12.5px;
  line-height: 1.4;
}

.file-drop {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 132px;
  margin-top: 14px;
  padding: 16px;
  border: 1.5px dashed #cfc4b0;
  border-radius: var(--radius-md);
  background: rgba(247, 243, 234, 0.48);
  color: var(--color-ink-2);
  text-align: center;
  transition:
    border-color var(--motion-fast) var(--ease-out),
    background var(--motion-fast) var(--ease-out);
}

.file-drop.is-dragging {
  border-color: var(--color-primary-2);
  background: var(--color-primary-soft);
}

.file-drop.has-file {
  min-height: 0;
  align-items: stretch;
  text-align: left;
  border-style: solid;
  background: rgba(255, 253, 248, 0.78);
}

.file-drop > strong {
  font-size: 16px;
}

.file-drop > span {
  max-width: 560px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.55;
}

.file-chosen {
  display: flex;
  align-items: center;
  gap: 12px;
}

.file-icon {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 11px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-size: 12px;
  font-weight: 800;
  flex: none;
}

.file-chosen > div {
  min-width: 0;
  flex: 1;
}

.file-chosen strong {
  display: block;
  overflow: hidden;
  font-size: 15px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-chosen small {
  display: block;
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

.import-notes {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin: 12px 0 0;
  padding-left: 19px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.55;
}

.file-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 10px 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(247, 243, 234, 0.58);
}

.file-summary > div {
  min-width: 0;
}

.summary-kind {
  display: inline-block;
  margin-right: 8px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-size: 12.5px;
  font-weight: 700;
}

.file-summary strong {
  font-size: 14.5px;
  word-break: break-all;
}

.teacher-picker {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 14px;
}

.teacher-picker label {
  color: var(--color-ink-2);
  font-size: 14px;
  font-weight: 700;
}

.field-select {
  width: min(430px, 100%);
  min-height: 40px;
  padding: 7px 10px;
  border: 1px solid #cfc4b0;
  border-radius: 10px;
  background: #fffdf8;
  color: var(--color-ink);
  font-size: 15px;
}

.picker-note {
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

.picker-note strong {
  color: var(--color-primary);
}

.preview-stats,
.result-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(98px, 1fr));
  gap: 8px;
  margin-top: 14px;
}

.stat-card {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 9px 11px;
  border: 1px solid var(--color-line);
  border-radius: 11px;
  background: rgba(255, 253, 248, 0.82);
}

.stat-card span {
  color: var(--color-muted);
  font-size: 12.5px;
  line-height: 1.4;
}

.stat-card strong {
  color: var(--color-ink);
  font-size: 21px;
  line-height: 1.25;
  font-variant-numeric: tabular-nums;
}

.stat-card.tone-danger {
  border-color: #e5c4bd;
  background: var(--color-danger-soft);
}

.stat-card.tone-danger strong {
  color: #843d32;
}

.stat-card.tone-warn {
  border-color: #e6d3b3;
  background: #fcf4e5;
}

.stat-card.tone-warn strong {
  color: #835b22;
}

.stat-card.tone-success strong {
  color: var(--color-primary);
}

.stat-card.tone-muted strong {
  color: var(--color-muted);
}

.class-chips {
  margin-top: 12px;
}

.section-label {
  display: block;
  margin-bottom: 6px;
  color: var(--color-muted);
  font-size: 13px;
  font-weight: 700;
}

.chip-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.chip {
  padding: 3px 9px;
  border: 1px solid var(--color-line);
  border-radius: 999px;
  background: rgba(255, 253, 248, 0.72);
  color: var(--color-ink-2);
  font-size: 13px;
  line-height: 1.5;
}

.empty-preview {
  margin-top: 14px;
  padding: 16px;
  border: 1px dashed var(--color-line);
  border-radius: var(--radius-md);
  color: var(--color-muted);
  font-size: 15px;
  text-align: center;
}

.issue-panel {
  margin-top: 14px;
  border: 1px solid #e6d5bd;
  border-radius: var(--radius-md);
  background: rgba(253, 247, 237, 0.76);
  overflow: hidden;
}

.issue-panel header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 12px;
  border-bottom: 1px solid #eadbc5;
  color: #79531e;
  font-size: 13.5px;
}

.issue-panel header strong {
  font-size: 14.5px;
}

.issue-list {
  max-height: 190px;
  margin: 0;
  padding: 0;
  overflow-y: auto;
  list-style: none;
}

.issue-list li {
  display: grid;
  grid-template-columns: auto auto minmax(0, 1fr);
  gap: 4px 8px;
  align-items: baseline;
  padding: 8px 12px;
  border-bottom: 1px solid rgba(234, 219, 197, 0.7);
  font-size: 13.5px;
  line-height: 1.5;
}

.issue-list li:last-child {
  border-bottom: 0;
}

.issue-badge {
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}

.issue-badge.warning {
  background: #f0dfbf;
  color: #7d561d;
}

.issue-badge.error {
  background: var(--color-danger-soft);
  color: #843d32;
}

.issue-loc {
  color: var(--color-muted);
  font-size: 12.5px;
  white-space: nowrap;
}

.issue-reason {
  color: var(--color-ink-2);
}

.issue-raw {
  grid-column: 2 / -1;
  overflow: hidden;
  color: var(--color-muted-2);
  font-size: 12.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.issue-more {
  padding: 7px 12px;
  border-top: 1px solid #eadbc5;
  color: var(--color-muted);
  font-size: 12.5px;
}

.no-issues {
  margin-top: 12px;
  padding: 8px 11px;
  border: 1px solid #c6ddd4;
  border-radius: 10px;
  background: rgba(220, 235, 229, 0.5);
  color: #245f54;
  font-size: 13.5px;
}

.preview-details {
  margin-top: 14px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 253, 248, 0.68);
}

.preview-details summary {
  padding: 9px 12px;
  color: var(--color-ink-2);
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
}

.table-wrap {
  overflow-x: auto;
  border-top: 1px solid var(--color-line-soft);
}

.preview-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
  white-space: nowrap;
}

.preview-table th,
.preview-table td {
  padding: 7px 10px;
  border-bottom: 1px solid var(--color-line-soft);
  text-align: left;
}

.preview-table th {
  background: rgba(240, 235, 225, 0.66);
  color: var(--color-muted);
  font-size: 12.5px;
  font-weight: 700;
}

.preview-table tr:last-child td {
  border-bottom: 0;
}

.commit-hint {
  margin-top: 12px;
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.5;
}

.result-banner {
  padding: 16px 18px;
  border: 1px solid #c6ddd4;
  border-radius: var(--radius-md);
  background: linear-gradient(150deg, #f4faf7, #e5f0eb);
}

.result-banner.has-failures {
  border-color: #e6d3b3;
  background: linear-gradient(150deg, #fdf8ee, #f6ead4);
}

.result-eyebrow {
  color: var(--color-primary);
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.result-banner h3 {
  margin-top: 4px;
  color: var(--color-ink);
  font-size: 19px;
  line-height: 1.4;
}

.result-banner > p:last-child {
  margin-top: 5px;
  color: var(--color-muted);
  font-size: 13.5px;
}

.result-note {
  margin-top: 10px;
  padding: 8px 11px;
  border-radius: 9px;
  background: rgba(240, 235, 225, 0.66);
  color: var(--color-ink-2);
  font-size: 13.5px;
  line-height: 1.5;
}

.result-note.is-danger {
  background: var(--color-danger-soft);
  color: #7f3a31;
}

.modal-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  padding: 12px 22px;
  border-top: 1px solid var(--color-line-soft);
  background: rgba(252, 249, 242, 0.92);
}

.btn {
  min-height: 38px;
  padding: 7px 14px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.9);
  color: var(--color-ink-2);
  font-size: 14.5px;
  font-weight: 600;
  line-height: 1.4;
  white-space: nowrap;
  transition:
    background var(--motion-fast) var(--ease-out),
    border-color var(--motion-fast) var(--ease-out),
    color var(--motion-fast) var(--ease-out);
}

.btn:hover:not(:disabled) {
  border-color: #c5b9a5;
  background: #fff;
}

.btn.primary {
  border-color: var(--color-primary);
  background: var(--color-primary);
  color: #fff;
}

.btn.primary:hover:not(:disabled) {
  border-color: var(--color-primary-2);
  background: var(--color-primary-2);
}

.btn.secondary {
  border-color: #cbb58b;
  background: #f7ecd8;
  color: #79531e;
}

.btn.secondary:hover:not(:disabled) {
  background: #f0dfc0;
}

.btn.ghost {
  background: transparent;
}

.btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

@keyframes modal-fade {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes modal-rise {
  from {
    opacity: 0;
    transform: translateY(10px) scale(0.985);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

@media (max-width: 680px) {
  .modal-overlay {
    padding: 0;
  }
  .modal-card {
    width: 100%;
    height: 100vh;
    max-height: 100vh;
    border-radius: 0;
  }
  .kind-grid {
    grid-template-columns: 1fr;
  }
  .modal-head,
  .modal-body,
  .modal-footer {
    padding-left: 16px;
    padding-right: 16px;
  }
  .import-steps {
    margin-left: 16px;
    margin-right: 16px;
  }
  .file-summary {
    align-items: flex-start;
    flex-direction: column;
  }
  .file-chosen {
    align-items: flex-start;
    flex-wrap: wrap;
  }
  .issue-list li {
    grid-template-columns: auto minmax(0, 1fr);
  }
  .issue-raw {
    grid-column: 1 / -1;
  }
}
</style>
