<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import {
  createPrintDocument,
  fetchPrintDocuments,
  updatePrintDocument,
  type PrintDocument,
  type PrintQuestion,
  type TeachingClass,
} from '../../api/teaching'
import {
  PRINT_DOC_TYPE_LABELS,
  PRINT_DOC_TYPE_OPTIONS,
  QUESTION_TYPE_LABELS,
  QUESTION_TYPE_OPTIONS,
  emptyPrintDraft,
  emptyQuestion,
  errorMessage,
  formatDate,
  printDraftFromDocument,
  printDraftPayload,
  todayIso,
  type PrintDraft,
} from './teaching-utils'

interface PaperPage {
  index: number
  questions: PrintQuestion[]
}

interface AnswerCardPageItem {
  question: PrintQuestion
  questionIndex: number
  heightMm: number
}

interface AnswerCardPage {
  index: number
  items: AnswerCardPageItem[]
}

const props = defineProps<{
  classes: TeachingClass[]
  initialDocumentId?: string | null
}>()

const emit = defineEmits<{
  (event: 'changed'): void
}>()

const message = useMessage()
const documents = ref<PrintDocument[]>([])
const loading = ref(true)
const loadError = ref('')
const selectedId = ref<string | null>(null)
const editingId = ref<string | null>(null)
const saving = ref(false)
const previewOpen = ref(false)
const pendingRemoveIndex = ref<number | null>(null)
const draft = reactive<PrintDraft>(emptyPrintDraft())

let removeTimer: number | undefined
let printStyleElement: HTMLStyleElement | null = null

const questionCount = computed(() => draft.questions.length)
const totalScore = computed(() =>
  Math.round(
    draft.questions.reduce((sum, item) => sum + (Number(item.score) || 0), 0) * 10,
  ) / 10,
)
const displayTitle = computed(() => draft.title.trim() || '未命名试卷')
const documentDateLabel = computed(() =>
  draft.exam_date ? formatDate(draft.exam_date) : '未填写日期',
)
const pageHeightMm = computed(() => (draft.orientation === 'portrait' ? 297 : 210))
const usableHeightMm = computed(() => {
  const margin = Math.min(25, Math.max(10, Number(draft.margin_mm) || 15))
  return Math.max(90, pageHeightMm.value - margin * 2 - 28)
})
const maxAnswerSpaceMm = computed(() => Math.max(30, usableHeightMm.value - 34))

const paperPages = computed<PaperPage[]>(() => {
  const questions = draft.questions
  if (!questions.length) {
    return [{ index: 1, questions: [] }]
  }
  const pages: PaperPage[] = []
  let current: PrintQuestion[] = []
  let used = 0
  for (const question of questions) {
    const estimate = estimateQuestionHeight(question)
    if (current.length > 0 && used + estimate > usableHeightMm.value) {
      pages.push({ index: pages.length + 1, questions: current })
      current = []
      used = 0
    }
    current.push(question)
    used += estimate
  }
  if (current.length) {
    pages.push({ index: pages.length + 1, questions: current })
  }
  return pages
})

const answerCardPages = computed<AnswerCardPage[]>(() => {
  if (!draft.show_answer_card) {
    return []
  }
  const questions = draft.questions
  if (!questions.length) {
    return [{ index: 1, items: [] }]
  }
  const pages: AnswerCardPage[] = []
  let current: AnswerCardPageItem[] = []
  let used = 36
  questions.forEach((question, questionIndex) => {
    const heightMm = estimateAnswerSpace(question)
    if (current.length > 0 && used + heightMm + 8 > usableHeightMm.value) {
      pages.push({ index: pages.length + 1, items: current })
      current = []
      used = 18
    }
    current.push({ question, questionIndex, heightMm })
    used += heightMm + 8
  })
  if (current.length) {
    pages.push({ index: pages.length + 1, items: current })
  }
  return pages
})

const answerPages = computed<string[]>(() => {
  if (!draft.show_answer_page) {
    return []
  }
  const content = draft.answer_content.replace(/\r\n/g, '\n')
  if (!content.trim()) {
    return ['尚未填写答案页内容。']
  }
  const lines = content.split('\n')
  const perPage = draft.orientation === 'portrait' ? 30 : 20
  const pages: string[] = []
  for (let index = 0; index < lines.length; index += perPage) {
    pages.push(lines.slice(index, index + perPage).join('\n'))
  }
  return pages.length ? pages : ['']
})

const totalPreviewPages = computed(
  () => paperPages.value.length + answerCardPages.value.length + answerPages.value.length,
)

function assignDraft(source: PrintDraft): void {
  Object.assign(draft, source, {
    questions: source.questions.map((item) => ({
      ...item,
      options: [...item.options],
    })),
  })
}

function startNewDocument(): void {
  editingId.value = null
  selectedId.value = null
  const next = emptyPrintDraft()
  next.exam_date = todayIso()
  assignDraft(next)
  pendingRemoveIndex.value = null
}

function openDocument(document: PrintDocument): void {
  editingId.value = document.id
  selectedId.value = document.id
  assignDraft(printDraftFromDocument(document))
  pendingRemoveIndex.value = null
}

async function loadDocuments(preferId?: string | null): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    documents.value = await fetchPrintDocuments()
    const targetId =
      preferId ??
      (selectedId.value && documents.value.some((item) => item.id === selectedId.value)
        ? selectedId.value
        : documents.value[0]?.id ?? null)
    const target = documents.value.find((item) => item.id === targetId)
    if (target) {
      openDocument(target)
    } else {
      startNewDocument()
    }
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

async function saveDocument(): Promise<PrintDocument | null> {
  if (saving.value) {
    return null
  }
  const title = draft.title.trim()
  if (!title) {
    message.info('请填写试卷或作业标题')
    return null
  }
  const margin = Number(draft.margin_mm)
  if (!Number.isFinite(margin) || margin < 10 || margin > 25) {
    message.info('打印页边距范围为 10—25mm')
    return null
  }
  const invalidIndex = draft.questions.findIndex((item) => (Number(item.answer_space_mm) || 0) < 0 || (Number(item.answer_space_mm) || 0) > 160)
  if (invalidIndex >= 0) {
    message.info(`第 ${invalidIndex + 1} 题答题空间需在 0—160mm 之间`)
    return null
  }

  saving.value = true
  try {
    const payload = printDraftPayload(draft)
    const saved = editingId.value
      ? await updatePrintDocument(editingId.value, payload)
      : await createPrintDocument(payload)
    await loadDocuments(saved.id)
    message.success(editingId.value ? '打印文档已更新' : '打印文档已创建')
    emit('changed')
    return saved
  } catch (error) {
    message.error(errorMessage(error))
    return null
  } finally {
    saving.value = false
  }
}

function addQuestion(): void {
  draft.questions.push(emptyQuestion(draft.questions.length + 1))
}

function removeQuestion(index: number): void {
  if (pendingRemoveIndex.value !== index) {
    pendingRemoveIndex.value = index
    if (removeTimer !== undefined) {
      window.clearTimeout(removeTimer)
    }
    removeTimer = window.setTimeout(() => {
      pendingRemoveIndex.value = null
      removeTimer = undefined
    }, 3000)
    return
  }
  draft.questions.splice(index, 1)
  pendingRemoveIndex.value = null
  if (removeTimer !== undefined) {
    window.clearTimeout(removeTimer)
    removeTimer = undefined
  }
}

function updateOptions(question: PrintQuestion, event: Event): void {
  const value = (event.target as HTMLTextAreaElement).value
  question.options = value.split('\n')
}

function estimateQuestionHeight(question: PrintQuestion): number {
  const promptLength = question.prompt.trim().length
  const promptLines = Math.max(1, Math.ceil(promptLength / 40))
  const optionsHeight = question.options.filter((option) => option.trim()).length * 6.5
  return 13 + promptLines * 6 + optionsHeight
}

function optionLetters(question: PrintQuestion): string[] {
  const options = question.options.map((item) => item.trim()).filter(Boolean)
  const letters: string[] = []
  options.forEach((option, index) => {
    const match = option.match(/^([A-Ha-h])(?:[.、:：\s]|$)/)
    const letter = match ? match[1].toUpperCase() : String.fromCharCode(65 + index)
    if (!letters.includes(letter)) {
      letters.push(letter)
    }
  })
  if (!letters.length) {
    return ['A', 'B', 'C', 'D']
  }
  return letters
}

function estimateAnswerSpace(question: PrintQuestion): number {
  if (question.question_type === 'choice') {
    const rows = Math.max(1, Math.ceil(optionLetters(question).length / 5))
    return 14 + rows * 7
  }
  const requested = Number(question.answer_space_mm) || (question.question_type === 'fill' ? 20 : 35)
  const minimum = question.question_type === 'fill' ? 14 : 24
  return Math.max(minimum, Math.min(maxAnswerSpaceMm.value, requested))
}

function answerAreaMm(question: PrintQuestion): number {
  if (question.question_type === 'choice') {
    return 0
  }
  const requested = Number(question.answer_space_mm) || (question.question_type === 'fill' ? 20 : 35)
  return Math.max(12, Math.min(maxAnswerSpaceMm.value, requested))
}

function questionTypeLabel(type: string): string {
  return QUESTION_TYPE_LABELS[type] ?? type
}

function docTypeLabel(type: string): string {
  return PRINT_DOC_TYPE_LABELS[type] ?? type
}

function ensurePrintStyle(): HTMLStyleElement {
  if (!printStyleElement) {
    printStyleElement = document.createElement('style')
    printStyleElement.id = 'teaching-print-page-style'
    document.head.appendChild(printStyleElement)
  }
  return printStyleElement
}

function updatePrintPageStyle(orientation: string): void {
  const style = ensurePrintStyle()
  style.textContent = `@page { size: A4 ${orientation === 'landscape' ? 'landscape' : 'portrait'}; margin: 0; }`
}

function openPreview(): void {
  pendingRemoveIndex.value = null
  previewOpen.value = true
  updatePrintPageStyle(draft.orientation)
}

function closePreview(): void {
  previewOpen.value = false
  if (printStyleElement) {
    printStyleElement.textContent = ''
  }
}

function setPreviewOrientation(orientation: 'portrait' | 'landscape'): void {
  draft.orientation = orientation
  updatePrintPageStyle(orientation)
}

function printDocument(): void {
  updatePrintPageStyle(draft.orientation)
  window.print()
}

watch(
  () => draft.orientation,
  (orientation) => {
    if (previewOpen.value) {
      updatePrintPageStyle(orientation)
    }
  },
)

watch(
  () => props.initialDocumentId,
  (documentId) => {
    if (documentId) {
      void loadDocuments(documentId)
    }
  },
)

onMounted(() => {
  void loadDocuments(props.initialDocumentId ?? undefined)
})

onBeforeUnmount(() => {
  if (removeTimer !== undefined) {
    window.clearTimeout(removeTimer)
  }
  if (printStyleElement) {
    printStyleElement.remove()
    printStyleElement = null
  }
})
</script>

<template>
  <section class="cls-page print-panel">
    <div class="cls-notice info">
      <AppIcon name="print" :size="17" />
      <span>
        A4 支持纵向 / 横向和多页输出；“试卷打印”默认包含学生答题卡，参考答案可单独开关。
      </span>
    </div>

    <div class="cls-card cls-card-pad">
      <div class="cls-panel-head">
        <div>
          <h2>试卷与答题卡打印</h2>
          <p>按题号整理试卷内容，自动生成学生答题卡和独立答案页；文档默认只保存在本机。</p>
        </div>
        <button type="button" class="cls-btn primary new-print-btn" @click="startNewDocument">
          <AppIcon name="plus" :size="16" />
          新建打印文档
        </button>
      </div>

      <p v-if="loadError" class="cls-error" role="alert">
        <span>{{ loadError }}</span>
        <button type="button" class="cls-btn ghost small" @click="loadDocuments()">重试</button>
      </p>

      <div v-if="loading && !documents.length" class="cls-loading">正在加载打印文档…</div>

      <div v-else class="print-layout">
        <aside class="print-list" aria-label="打印文档列表">
          <article
            v-for="item in documents"
            :key="item.id"
            class="print-doc-item"
            :class="{ active: selectedId === item.id }"
            role="button"
            tabindex="0"
            @click="openDocument(item)"
            @keydown.enter="openDocument(item)"
          >
            <div class="print-doc-head">
              <h3>{{ item.title }}</h3>
              <span class="cls-tag" :class="item.show_answer_card ? 'primary' : 'muted'">
                {{ item.show_answer_card ? '含答题卡' : '无答题卡' }}
              </span>
            </div>
            <p>
              {{ docTypeLabel(item.doc_type) }} · {{ item.subject_name }} · {{ item.question_count }} 题 ·
              {{ item.total_score }} 分
            </p>
            <small>
              {{ item.orientation === 'landscape' ? 'A4 横向' : 'A4 纵向' }}
              <template v-if="item.class_name"> · {{ item.class_name }}</template>
              <template v-if="item.exam_date"> · {{ formatDate(item.exam_date) }}</template>
            </small>
          </article>

          <div v-if="!documents.length" class="cls-empty">
            <strong>还没有打印文档</strong>
            <p>新建试卷或作业，添加题目后可预览并打印。</p>
          </div>
        </aside>

        <form class="print-editor cls-card" @submit.prevent="saveDocument">
          <div class="editor-head">
            <div>
              <h3>{{ editingId ? '编辑打印文档' : '新建打印文档' }}</h3>
              <p>修改后请保存；预览会按当前编辑内容生成多页 A4 版面。</p>
            </div>
            <div class="editor-chips">
              <span class="cls-chip">{{ questionCount }} 题</span>
              <span class="cls-chip accent">{{ totalScore }} 分</span>
              <span class="cls-chip primary">
                {{ draft.orientation === 'landscape' ? 'A4 横向' : 'A4 纵向' }}
              </span>
            </div>
          </div>

          <div class="cls-form-grid">
            <label class="cls-field field-span-2">
              <span>文档标题</span>
              <input
                v-model="draft.title"
                class="cls-input print-title-input"
                type="text"
                maxlength="160"
                placeholder="例如：高二数学 10 月月考试卷"
              />
            </label>
            <label class="cls-field">
              <span>文档类型</span>
              <select v-model="draft.doc_type" class="cls-select print-doc-type-select">
                <option v-for="item in PRINT_DOC_TYPE_OPTIONS" :key="item.value" :value="item.value">
                  {{ item.label }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>学科</span>
              <input v-model="draft.subject_name" class="cls-input print-subject-input" type="text" maxlength="80" />
            </label>
            <label class="cls-field">
              <span>班级</span>
              <input
                v-model="draft.class_name"
                class="cls-input print-class-input"
                type="text"
                maxlength="80"
                list="print-class-options"
                placeholder="选填，可手填或选择已有班级"
              />
              <datalist id="print-class-options">
                <option v-for="item in classes" :key="item.id" :value="item.name"></option>
              </datalist>
            </label>
            <label class="cls-field">
              <span>考试日期</span>
              <input v-model="draft.exam_date" class="cls-input print-date-input" type="date" />
            </label>
            <label class="cls-field">
              <span>考试时长（分钟）</span>
              <input
                v-model.number="draft.duration_minutes"
                class="cls-input print-duration-input"
                type="number"
                min="1"
                max="600"
                placeholder="例如：120"
              />
            </label>
            <label class="cls-field">
              <span>A4 方向</span>
              <select v-model="draft.orientation" class="cls-select print-orientation-select">
                <option value="portrait">纵向</option>
                <option value="landscape">横向</option>
              </select>
            </label>
            <label class="cls-field">
              <span>页边距（10—25mm）</span>
              <input
                v-model.number="draft.margin_mm"
                class="cls-input print-margin-input"
                type="number"
                min="10"
                max="25"
              />
            </label>
            <label class="cls-field">
              <span>页眉文字</span>
              <input
                v-model="draft.header_text"
                class="cls-input print-header-input"
                type="text"
                maxlength="240"
                placeholder="例如：2026 年秋季学期 · 高二数学"
              />
            </label>
            <label class="cls-field">
              <span>页脚文字</span>
              <input
                v-model="draft.footer_text"
                class="cls-input print-footer-input"
                type="text"
                maxlength="240"
                placeholder="例如：命题人：数学备课组"
              />
            </label>
          </div>

          <section class="answer-card-section">
            <div class="answer-section-head">
              <label class="toggle-row">
                <input
                  v-model="draft.show_answer_card"
                  class="show-answer-card-check"
                  type="checkbox"
                />
                <span>
                  <strong>包含学生答题卡</strong>
                  <small>试卷打印默认包含答题卡；选择题生成填涂区，填空与解答题按答题空间预留。</small>
                </span>
              </label>
              <span class="cls-tag primary">建议开启</span>
            </div>
            <label v-if="draft.show_answer_card" class="cls-field">
              <span>答题卡说明</span>
              <textarea
                v-model="draft.answer_card_content"
                class="cls-textarea print-answer-card-content"
                rows="2"
                placeholder="例如：选择题请用 2B 铅笔填涂；主观题请在对应答题区域作答。"
              ></textarea>
            </label>
          </section>

          <section class="answer-section">
            <div class="answer-section-head">
              <label class="toggle-row">
                <input
                  v-model="draft.show_answer_page"
                  class="show-answer-page-check"
                  type="checkbox"
                />
                <span>
                  <strong>附独立参考答案页</strong>
                  <small>答案页可单独关闭；关闭后仅打印试卷与学生答题卡。</small>
                </span>
              </label>
              <span class="cls-chip accent">{{ draft.show_answer_page ? '将输出答案页' : '不输出答案页' }}</span>
            </div>
            <label v-if="draft.show_answer_page" class="cls-field">
              <span>参考答案内容</span>
              <textarea
                v-model="draft.answer_content"
                class="cls-textarea print-answer-content"
                rows="5"
                placeholder="可按题号填写答案、解析与评分要点"
              ></textarea>
            </label>
          </section>

          <section class="question-section">
            <div class="question-section-head">
              <div>
                <h4>试卷题目</h4>
                <p>题号、题型、分值与答题空间可逐题调整；选择题选项每行填写一个。</p>
              </div>
              <div class="question-head-actions">
                <span class="cls-chip">共 {{ questionCount }} 题 · {{ totalScore }} 分</span>
                <button type="button" class="cls-btn secondary small add-question-btn" @click="addQuestion">
                  <AppIcon name="plus" :size="14" />
                  添加题目
                </button>
              </div>
            </div>

            <div v-if="draft.questions.length" class="question-list">
              <article
                v-for="(question, index) in draft.questions"
                :key="index"
                class="print-question-item"
              >
                <header class="question-item-head">
                  <strong>第 {{ index + 1 }} 题</strong>
                  <button
                    type="button"
                    class="cls-action-link danger question-remove-btn"
                    :class="{ confirming: pendingRemoveIndex === index }"
                    @click="removeQuestion(index)"
                  >
                    {{ pendingRemoveIndex === index ? '确认移除' : '移除' }}
                  </button>
                </header>

                <div class="question-fields">
                  <label class="cls-field">
                    <span>题号</span>
                    <input
                      v-model="question.number"
                      class="cls-input question-number-input"
                      type="text"
                      maxlength="20"
                    />
                  </label>
                  <label class="cls-field">
                    <span>题型</span>
                    <select v-model="question.question_type" class="cls-select question-type-select">
                      <option v-for="item in QUESTION_TYPE_OPTIONS" :key="item.value" :value="item.value">
                        {{ item.label }}
                      </option>
                    </select>
                  </label>
                  <label class="cls-field">
                    <span>分值</span>
                    <input
                      v-model.number="question.score"
                      class="cls-input question-score-input"
                      type="number"
                      min="0"
                      step="0.5"
                    />
                  </label>
                  <label class="cls-field">
                    <span>{{ question.question_type === 'choice' ? '额外空间（mm）' : '答题空间（mm）' }}</span>
                    <input
                      v-model.number="question.answer_space_mm"
                      class="cls-input question-space-input"
                      type="number"
                      min="0"
                      max="160"
                      :disabled="question.question_type === 'choice'"
                    />
                  </label>
                </div>

                <label class="cls-field question-prompt-field">
                  <span>题干</span>
                  <textarea
                    v-model="question.prompt"
                    class="cls-textarea question-prompt-input"
                    rows="3"
                    placeholder="输入题目内容"
                  ></textarea>
                </label>

                <label v-if="question.question_type === 'choice'" class="cls-field question-options-field">
                  <span>选项（每行一个）</span>
                  <textarea
                    class="cls-textarea question-options-input"
                    rows="4"
                    placeholder="A. 选项一&#10;B. 选项二&#10;C. 选项三&#10;D. 选项四"
                    :value="question.options.join('\n')"
                    @input="updateOptions(question, $event)"
                  ></textarea>
                </label>
              </article>
            </div>

            <div v-else class="cls-empty">
              <strong>还没有题目</strong>
              <p>点击“添加题目”开始编排；预览会根据题目自动分页。</p>
            </div>
          </section>

          <footer class="editor-foot">
            <span class="editor-hint">考试与作业数据默认只保存在本机，打印不会自动上传。</span>
            <div class="editor-actions">
              <button type="button" class="cls-btn secondary print-preview-btn" @click="openPreview">
                <AppIcon name="print" :size="15" />
                预览与打印
              </button>
              <button type="submit" class="cls-btn primary save-print-btn" :disabled="saving">
                {{ saving ? '保存中…' : editingId ? '保存文档' : '保存新文档' }}
              </button>
            </div>
          </footer>
        </form>
      </div>
    </div>

    <Teleport to="body">
      <div
        v-if="previewOpen"
        class="teaching-print-layer"
        role="dialog"
        aria-modal="true"
        aria-label="A4 打印预览"
      >
        <header class="teaching-print-toolbar">
          <div class="teaching-print-title">
            <strong>{{ displayTitle }}</strong>
            <span>
              A4 {{ draft.orientation === 'landscape' ? '横向' : '纵向' }} ·
              共 {{ totalPreviewPages }} 页
              <template v-if="draft.show_answer_card"> · 含学生答题卡</template>
              <template v-if="draft.show_answer_page"> · 含答案页</template>
            </span>
          </div>
          <div class="teaching-print-actions">
            <div class="teaching-orientation-switch" role="group" aria-label="纸张方向">
              <button
                type="button"
                class="preview-orientation-portrait"
                :class="{ active: draft.orientation === 'portrait' }"
                @click="setPreviewOrientation('portrait')"
              >
                纵向
              </button>
              <button
                type="button"
                class="preview-orientation-landscape"
                :class="{ active: draft.orientation === 'landscape' }"
                @click="setPreviewOrientation('landscape')"
              >
                横向
              </button>
            </div>
            <button type="button" class="teaching-print-close" @click="closePreview">关闭</button>
            <button type="button" class="teaching-print-btn" @click="printDocument">
              打印 / 另存为 PDF
            </button>
          </div>
        </header>

        <div class="teaching-print-pages">
          <!-- 试卷页 -->
          <article
            v-for="(page, pageIndex) in paperPages"
            :key="`paper-${page.index}`"
            class="teaching-print-page teaching-paper-page"
            :class="draft.orientation"
            :style="{ padding: `${draft.margin_mm}mm` }"
            data-page-type="paper"
          >
            <header class="teaching-paper-header">
              <span v-if="draft.header_text" class="paper-header-text">{{ draft.header_text }}</span>
              <div v-if="pageIndex === 0" class="paper-title-block">
                <p class="paper-subject-line">
                  {{ draft.subject_name }}
                  <template v-if="draft.class_name"> · {{ draft.class_name }}</template>
                </p>
                <h1>{{ displayTitle }}</h1>
                <p class="paper-meta-line">
                  满分 {{ totalScore }} 分
                  <template v-if="draft.duration_minutes"> · 考试时间 {{ draft.duration_minutes }} 分钟</template>
                  <template v-if="draft.exam_date"> · {{ documentDateLabel }}</template>
                </p>
                <p class="paper-identity-line" v-if="draft.doc_type === 'exam'">
                  班级：__________ 姓名：__________ 学号：__________
                </p>
              </div>
              <div v-else class="paper-continued">
                {{ displayTitle }}（续）
              </div>
            </header>

            <main class="teaching-paper-body">
              <div v-if="page.questions.length" class="paper-questions">
                <section
                  v-for="question in page.questions"
                  :key="`${question.number}-${question.prompt.slice(0, 12)}`"
                  class="paper-question"
                >
                  <div class="paper-question-head">
                    <strong>{{ question.number }}.</strong>
                    <span>{{ questionTypeLabel(question.question_type) }}</span>
                    <em>{{ Number(question.score) || 0 }} 分</em>
                  </div>
                  <p class="paper-question-prompt">{{ question.prompt || '（题干待补充）' }}</p>
                  <div
                    v-if="question.question_type === 'choice' && question.options.filter((item) => item.trim()).length"
                    class="paper-question-options"
                  >
                    <span
                      v-for="(option, optionIndex) in question.options.filter((item) => item.trim())"
                      :key="optionIndex"
                    >
                      {{ option }}
                    </span>
                  </div>
                </section>
              </div>
              <div v-else class="paper-empty">尚未添加题目。</div>
            </main>

            <footer class="teaching-paper-footer">
              <span>{{ draft.footer_text }}</span>
              <span>第 {{ pageIndex + 1 }} / {{ paperPages.length }} 页</span>
            </footer>
          </article>

          <!-- 学生答题卡 -->
          <article
            v-for="(page, pageIndex) in answerCardPages"
            :key="`answer-card-${page.index}`"
            class="teaching-print-page teaching-answer-card-page"
            :class="draft.orientation"
            :style="{ padding: `${draft.margin_mm}mm` }"
            data-page-type="answer-card"
          >
            <header class="answer-card-header">
              <div class="answer-card-title-row">
                <div>
                  <p>{{ draft.subject_name }} · 学生答题卡</p>
                  <h1>{{ displayTitle }}</h1>
                </div>
                <strong>答题卡</strong>
              </div>
              <p class="answer-card-identity">
                班级：__________ 姓名：__________ 学号：__________
                <template v-if="draft.class_name">（{{ draft.class_name }}）</template>
              </p>
              <p v-if="pageIndex === 0 && draft.answer_card_content" class="answer-card-instructions">
                {{ draft.answer_card_content }}
              </p>
            </header>

            <main class="answer-card-body">
              <div v-if="page.items.length" class="answer-card-items">
                <section
                  v-for="item in page.items"
                  :key="`${item.question.number}-${item.questionIndex}`"
                  class="answer-card-item"
                >
                  <div class="answer-card-question-line">
                    <strong>{{ item.question.number }}.</strong>
                    <span>{{ questionTypeLabel(item.question.question_type) }}</span>
                    <em>{{ Number(item.question.score) || 0 }} 分</em>
                  </div>

                  <div v-if="item.question.question_type === 'choice'" class="choice-bubbles">
                    <span
                      v-for="letter in optionLetters(item.question)"
                      :key="letter"
                      class="choice-bubble"
                    >
                      {{ letter }}
                    </span>
                  </div>

                  <div
                    v-else
                    class="answer-writing-area"
                    :class="item.question.question_type"
                    :style="{ height: `${answerAreaMm(item.question)}mm` }"
                  >
                    <span v-if="item.question.question_type === 'fill'">填空作答区</span>
                    <span v-else>解答题作答区</span>
                  </div>
                </section>
              </div>
              <div v-else class="paper-empty">添加题目后自动生成学生答题卡。</div>
            </main>

            <footer class="teaching-paper-footer">
              <span>{{ draft.footer_text }}</span>
              <span>答题卡 · 第 {{ pageIndex + 1 }} / {{ answerCardPages.length }} 页</span>
            </footer>
          </article>

          <!-- 独立答案页 -->
          <article
            v-for="(content, pageIndex) in answerPages"
            :key="`answer-${pageIndex}`"
            class="teaching-print-page teaching-answer-page"
            :class="draft.orientation"
            :style="{ padding: `${draft.margin_mm}mm` }"
            data-page-type="answer"
          >
            <header class="answer-page-header">
              <span v-if="draft.header_text" class="paper-header-text">{{ draft.header_text }}</span>
              <div>
                <p>{{ draft.subject_name }} · 参考答案</p>
                <h1>{{ displayTitle }}</h1>
              </div>
            </header>
            <main class="teaching-answer-body">{{ content }}</main>
            <footer class="teaching-paper-footer">
              <span>{{ draft.footer_text }}</span>
              <span>答案页 · 第 {{ pageIndex + 1 }} / {{ answerPages.length }} 页</span>
            </footer>
          </article>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.print-panel {
  min-width: 0;
}

.print-layout {
  display: grid;
  grid-template-columns: minmax(230px, 0.62fr) minmax(0, 1.65fr);
  gap: 14px;
  align-items: start;
  min-width: 0;
}

.print-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.print-doc-item {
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

.print-doc-item:hover {
  border-color: #cbbda5;
  background: rgba(255, 253, 248, 0.96);
}

.print-doc-item.active {
  border-color: var(--color-primary-2);
  background: linear-gradient(150deg, #fffdf8, var(--color-primary-soft));
  box-shadow: 0 5px 16px rgba(23, 34, 31, 0.07);
}

.print-doc-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 7px;
}

.print-doc-head h3 {
  min-width: 0;
  font-size: 15.5px;
  line-height: 1.4;
}

.print-doc-item p {
  margin-top: 5px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.print-doc-item small {
  display: block;
  margin-top: 4px;
  color: var(--color-muted-2);
  font-size: 13px;
  line-height: 1.4;
}

.print-editor {
  padding: 16px;
  min-width: 0;
}

.editor-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 14px;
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

.editor-chips {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.field-span-2 {
  grid-column: span 2;
}

.answer-card-section,
.answer-section {
  margin-top: 15px;
  padding: 13px;
  border: 1px solid #dac5a2;
  border-radius: 13px;
  background: rgba(246, 236, 218, 0.46);
}

.answer-section {
  border-color: var(--color-line);
  background: rgba(238, 234, 225, 0.45);
}

.answer-section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.toggle-row {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  min-width: 0;
  cursor: pointer;
}

.toggle-row input {
  width: 18px;
  height: 18px;
  margin-top: 2px;
  accent-color: var(--color-primary);
  flex: none;
}

.toggle-row strong,
.toggle-row small {
  display: block;
}

.toggle-row strong {
  font-size: 15.5px;
  line-height: 1.4;
}

.toggle-row small {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.question-section {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--color-line-soft);
}

.question-section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 10px;
}

.question-section-head h4 {
  margin: 0;
  font-size: 16px;
  line-height: 1.4;
}

.question-section-head p {
  margin-top: 2px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.45;
}

.question-head-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
}

.question-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.print-question-item {
  padding: 12px;
  border: 1px solid var(--color-line-soft);
  border-radius: 12px;
  background: rgba(255, 253, 248, 0.78);
}

.question-item-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.question-item-head strong {
  color: var(--color-primary);
  font-size: 14.5px;
}

.question-fields {
  display: grid;
  grid-template-columns: 0.65fr 1fr 0.7fr 0.95fr;
  gap: 9px;
}

.question-prompt-field,
.question-options-field {
  margin-top: 9px;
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

.editor-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

@media (max-width: 1000px) {
  .print-layout {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 720px) {
  .field-span-2 {
    grid-column: auto;
  }
  .question-fields {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .answer-section-head {
    flex-direction: column;
  }
}

@media (max-width: 520px) {
  .question-fields {
    grid-template-columns: 1fr;
  }
}
</style>
