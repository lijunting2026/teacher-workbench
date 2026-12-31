<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import AppIcon from '../../components/AppIcon.vue'
import AiDraftModal from '../../components/AiDraftModal.vue'
import {
  addPracticeBasketItem,
  clearPracticeBasket,
  createAiPracticeDraft,
  createPracticePrintDocument,
  createQuestionBankItem,
  deletePracticeBasketItem,
  deleteQuestionBankItem,
  fetchEvaluationAnalysis,
  fetchPracticeBasket,
  fetchQuestionBank,
  generatePracticeFromWrongQuestion,
  importExamQuestionsToBank,
  updatePracticeBasketItem,
  type EvaluationAnalysis,
  type AiPracticeDraft,
  type EvaluationWrongQuestion,
  type PracticeBasket,
  type PracticeBasketItem,
  type PracticeDifficulty,
  type QuestionBankItem,
} from '../../api/teaching'
import {
  DIFFICULTY_LABELS,
  DIFFICULTY_OPTIONS,
  PRACTICE_TYPE_LABELS,
  PRACTICE_TYPE_OPTIONS,
  errorMessage,
  parseListInput,
  todayIso,
} from './teaching-utils'
import { useAiDraft } from './ai-draft'

interface QuestionForm {
  question_type: string
  prompt: string
  optionsText: string
  answer: string
  explanation: string
  knowledgeText: string
  difficulty: string
  score: number
}

const props = defineProps<{
  examId: string
  examName: string
}>()

const emit = defineEmits<{
  (event: 'open-print', documentId: string): void
  (event: 'changed'): void
}>()

const message = useMessage()

const loading = ref(true)
const error = ref('')
const analysis = ref<EvaluationAnalysis | null>(null)
const basket = ref<PracticeBasket | null>(null)

const bank = ref<QuestionBankItem[]>([])
const bankLoading = ref(false)
const bankError = ref('')
const bankKeyword = ref('')
const bankType = ref('')

const similarCount = ref(2)
const generatingId = ref<string | null>(null)
const basketBusy = ref(false)
const lastNotes = ref<string[]>([])
const clearArmed = ref(false)
const pendingBankDeleteId = ref<string | null>(null)

const aiPracticeModalOpen = ref(false)
const aiPracticeSource = ref<EvaluationWrongQuestion | null>(null)
const aiPracticeCount = ref(3)
const aiPracticeLayerMode = ref<'layered' | 'same'>('layered')
const aiPracticeDifficulty = ref<PracticeDifficulty | ''>('')
const aiPracticeFocus = ref('')
const aiPracticeApplying = ref(false)
const aiPracticeAddedCount = ref(0)
const {
  loading: aiPracticeLoading,
  error: aiPracticeError,
  response: aiPracticeResponse,
  generate: generateAiPractice,
  parsePaste: parseAiPracticePaste,
  reset: resetAiPractice,
} = useAiDraft<AiPracticeDraft>()

const printTitle = ref('')
const printOrientation = ref('portrait')
const printShowAnswer = ref(true)
const printBusy = ref(false)

const editorModalOpen = ref(false)
const editorMode = ref<'bank' | 'variant'>('bank')
const editorSaving = ref(false)
const editorError = ref('')
const editorForm = reactive<QuestionForm>(emptyQuestionForm())

let clearTimer: number | undefined
let bankDeleteTimer: number | undefined

function emptyQuestionForm(): QuestionForm {
  return {
    question_type: 'choice',
    prompt: '',
    optionsText: '',
    answer: '',
    explanation: '',
    knowledgeText: '',
    difficulty: 'medium',
    score: 5,
  }
}

const wrongQuestions = computed<EvaluationWrongQuestion[]>(() =>
  [...(analysis.value?.by_question ?? [])]
    .filter((item) => item.wrong_count > 0)
    .sort((a, b) => b.wrong_count - a.wrong_count || b.wrong_rate - a.wrong_rate),
)

const aiPracticeDraft = computed(() => aiPracticeResponse.value?.draft ?? null)

const aiPracticeApplyLabel = computed(() => {
  if (aiPracticeApplying.value) {
    return '正在加入…'
  }
  const count = Math.max(0, (aiPracticeDraft.value?.variants.length ?? 0) - aiPracticeAddedCount.value)
  return count ? `加入练习篮（${count} 题）` : '加入练习篮'
})

const subjectName = computed(
  () =>
    wrongQuestions.value[0]?.subject_name ||
    analysis.value?.by_question[0]?.subject_name ||
    '数学',
)
const className = computed(() => wrongQuestions.value[0]?.class_name || '')
const basketItems = computed<PracticeBasketItem[]>(() => basket.value?.items ?? [])
const basketCount = computed(() => basket.value?.count ?? 0)
const basketTotalScore = computed(() => basket.value?.total_score ?? 0)
const wrongCount = computed(() => wrongQuestions.value.length)
const defaultPrintTitle = computed(() => `${props.examName} · 巩固练习`)
const bankFilterActive = computed(() => Boolean(bankKeyword.value.trim() || bankType.value))
const originalInBasketIds = computed(
  () =>
    new Set(
      basketItems.value
        .filter((item) => item.source_type === 'original' && item.source_question_id)
        .map((item) => item.source_question_id as string),
    ),
)
const bankInBasketIds = computed(
  () =>
    new Set(
      basketItems.value
        .map((item) => item.bank_item_id)
        .filter((value): value is string => Boolean(value)),
    ),
)

function isOriginalInBasket(questionId: string): boolean {
  return originalInBasketIds.value.has(questionId)
}

function isBankInBasket(itemId: string): boolean {
  return bankInBasketIds.value.has(itemId)
}

function questionTypeLabel(type: string, label?: string): string {
  return label || PRACTICE_TYPE_LABELS[type] || type
}

function sourceTagClass(sourceType: string): string {
  if (sourceType === 'original') {
    return 'primary'
  }
  if (sourceType === 'similar') {
    return 'accent'
  }
  return 'muted'
}

function formatScore(value: number): string {
  return String(Math.round(value * 10) / 10)
}

async function loadBank(silent = false): Promise<void> {
  if (!silent) {
    bankLoading.value = true
  }
  bankError.value = ''
  try {
    bank.value = await fetchQuestionBank({
      questionType: bankType.value || undefined,
      keyword: bankKeyword.value.trim() || undefined,
    })
  } catch (err) {
    bankError.value = errorMessage(err)
  } finally {
    bankLoading.value = false
  }
}

async function loadAll(silent = false): Promise<void> {
  if (!silent) {
    loading.value = true
  }
  error.value = ''
  try {
    const [analysisResult, basketResult] = await Promise.all([
      fetchEvaluationAnalysis({ examId: props.examId }),
      fetchPracticeBasket(),
    ])
    analysis.value = analysisResult
    basket.value = basketResult
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
  await loadBank(silent)
}

function refreshAll(): void {
  void loadAll(true)
}

function clearBankFilters(): void {
  bankKeyword.value = ''
  bankType.value = ''
  void loadBank()
}

async function generateFromWrong(item: EvaluationWrongQuestion): Promise<void> {
  if (generatingId.value) {
    return
  }
  generatingId.value = item.question_id
  try {
    const result = await generatePracticeFromWrongQuestion({
      question_id: item.question_id,
      exam_id: props.examId,
      similar_count: Number(similarCount.value) || 0,
      include_original: true,
    })
    basket.value = result.basket
    lastNotes.value = result.notes
    if (result.added_count > 0) {
      message.success(`已加入 ${result.added_count} 道题到练习篮`)
    } else if (result.notes.length) {
      message.info(result.notes[0])
    }
    emit('changed')
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    generatingId.value = null
  }
}

function openAiPractice(item: EvaluationWrongQuestion): void {
  resetAiPractice()
  aiPracticeSource.value = item
  aiPracticeCount.value = 3
  aiPracticeLayerMode.value = 'layered'
  aiPracticeDifficulty.value = ''
  aiPracticeFocus.value = ''
  aiPracticeAddedCount.value = 0
  aiPracticeModalOpen.value = true
}

function closeAiPracticeModal(): void {
  if (!aiPracticeApplying.value) {
    aiPracticeModalOpen.value = false
    aiPracticeAddedCount.value = 0
  }
}

function aiVariantDifficulty(value: string): PracticeDifficulty {
  if (value === 'easy' || value === 'hard') {
    return value
  }
  return 'medium'
}

async function handleAiPracticeGenerate(): Promise<void> {
  const source = aiPracticeSource.value
  if (!source || aiPracticeLoading.value) {
    return
  }
  aiPracticeAddedCount.value = 0
  const result = await generateAiPractice(createAiPracticeDraft, {
    question_id: source.question_id,
    exam_id: props.examId,
    count: Math.max(1, Math.min(6, Number(aiPracticeCount.value) || 3)),
    layer_mode: aiPracticeLayerMode.value,
    difficulty: aiPracticeDifficulty.value || undefined,
    focus: aiPracticeFocus.value.trim(),
  })
  if (result?.mode === 'prompt') {
    message.info('未配置 DeepSeek API，已切换为提示词复制模式')
  }
}

async function handleAiPracticeParsePaste(pasted: string): Promise<void> {
  aiPracticeAddedCount.value = 0
  const result = await parseAiPracticePaste(pasted)
  if (result?.draft?.variants.length) {
    message.success(`已解析 ${result.draft.variants.length} 道 AI 变式题，请核对后加入练习篮`)
  }
}

async function applyAiPracticeDraft(): Promise<void> {
  const draft = aiPracticeDraft.value
  if (!draft || !draft.variants.length || aiPracticeApplying.value) {
    return
  }
  const remaining = draft.variants.slice(aiPracticeAddedCount.value)
  if (!remaining.length) {
    aiPracticeModalOpen.value = false
    return
  }
  aiPracticeApplying.value = true
  aiPracticeError.value = ''
  try {
    for (const variant of remaining) {
      await addPracticeBasketItem({
        source_type: 'variant',
        subject_name: subjectName.value,
        source_label: `AI 变式 · ${variant.layer || '同类变式'}`,
        question_type: variant.question_type,
        prompt: variant.prompt,
        options: variant.options,
        answer: variant.answer,
        explanation: variant.explanation,
        knowledge_points: variant.knowledge_points,
        difficulty: aiVariantDifficulty(variant.difficulty),
        score: variant.score,
      })
      aiPracticeAddedCount.value += 1
    }
    basket.value = await fetchPracticeBasket()
    aiPracticeModalOpen.value = false
    aiPracticeAddedCount.value = 0
    message.success(`已把 ${remaining.length} 道 AI 变式题加入练习篮`)
    emit('changed')
  } catch (err) {
    aiPracticeError.value = errorMessage(err)
    message.error(errorMessage(err))
  } finally {
    aiPracticeApplying.value = false
  }
}

async function addBankToBasket(item: QuestionBankItem): Promise<void> {
  if (basketBusy.value) {
    return
  }
  basketBusy.value = true
  try {
    await addPracticeBasketItem({ bank_item_id: item.id })
    basket.value = await fetchPracticeBasket()
    message.success('已加入练习篮')
    emit('changed')
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    basketBusy.value = false
  }
}

async function moveBasketItem(item: PracticeBasketItem, delta: number): Promise<void> {
  if (basketBusy.value) {
    return
  }
  const index = basketItems.value.findIndex((candidate) => candidate.id === item.id)
  const target = index + delta
  if (index < 0 || target < 0 || target >= basketItems.value.length) {
    return
  }
  basketBusy.value = true
  try {
    await updatePracticeBasketItem(item.id, { position: target })
    basket.value = await fetchPracticeBasket()
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    basketBusy.value = false
  }
}

async function removeBasketItem(item: PracticeBasketItem): Promise<void> {
  if (basketBusy.value) {
    return
  }
  basketBusy.value = true
  try {
    await deletePracticeBasketItem(item.id)
    basket.value = await fetchPracticeBasket()
    message.success('已移出练习篮')
    emit('changed')
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    basketBusy.value = false
  }
}

async function handleClearBasket(): Promise<void> {
  if (!basketItems.value.length || basketBusy.value) {
    return
  }
  if (!clearArmed.value) {
    clearArmed.value = true
    if (clearTimer !== undefined) {
      window.clearTimeout(clearTimer)
    }
    clearTimer = window.setTimeout(() => {
      clearArmed.value = false
      clearTimer = undefined
    }, 3000)
    return
  }
  if (clearTimer !== undefined) {
    window.clearTimeout(clearTimer)
    clearTimer = undefined
  }
  clearArmed.value = false
  basketBusy.value = true
  try {
    await clearPracticeBasket()
    basket.value = await fetchPracticeBasket()
    lastNotes.value = []
    message.success('练习篮已清空')
    emit('changed')
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    basketBusy.value = false
  }
}

async function handleImportExam(): Promise<void> {
  if (bankLoading.value) {
    return
  }
  bankLoading.value = true
  bankError.value = ''
  try {
    const result = await importExamQuestionsToBank(props.examId)
    message.success(result.message)
    await loadBank(true)
    emit('changed')
  } catch (err) {
    bankError.value = errorMessage(err)
  } finally {
    bankLoading.value = false
  }
}

async function handleBankDelete(item: QuestionBankItem): Promise<void> {
  if (pendingBankDeleteId.value !== item.id) {
    pendingBankDeleteId.value = item.id
    if (bankDeleteTimer !== undefined) {
      window.clearTimeout(bankDeleteTimer)
    }
    bankDeleteTimer = window.setTimeout(() => {
      pendingBankDeleteId.value = null
      bankDeleteTimer = undefined
    }, 3000)
    return
  }
  if (bankDeleteTimer !== undefined) {
    window.clearTimeout(bankDeleteTimer)
    bankDeleteTimer = undefined
  }
  pendingBankDeleteId.value = null
  try {
    await deleteQuestionBankItem(item.id)
    await loadBank(true)
    message.success('已从题库删除')
    emit('changed')
  } catch (err) {
    message.error(errorMessage(err))
  }
}

async function handlePrint(): Promise<void> {
  if (!basketItems.value.length || printBusy.value) {
    return
  }
  printBusy.value = true
  try {
    const document = await createPracticePrintDocument({
      title: printTitle.value.trim() || defaultPrintTitle.value,
      subject_name: subjectName.value,
      class_name: className.value,
      exam_date: todayIso(),
      orientation: printOrientation.value === 'landscape' ? 'landscape' : 'portrait',
      margin_mm: 15,
      show_answer_card: false,
      show_answer_page: printShowAnswer.value,
    })
    message.success('已生成 A4 巩固练习，正在打开打印页…')
    emit('changed')
    void loadBank(true)
    emit('open-print', document.id)
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    printBusy.value = false
  }
}

function openEditor(mode: 'bank' | 'variant'): void {
  editorMode.value = mode
  editorError.value = ''
  Object.assign(editorForm, emptyQuestionForm())
  editorForm.question_type = wrongQuestions.value[0]?.question_type || 'choice'
  if (editorForm.question_type !== 'choice' && editorForm.question_type !== 'multi') {
    editorForm.score = editorForm.question_type === 'solution' ? 10 : 5
  }
  editorModalOpen.value = true
}

function closeEditor(): void {
  if (editorSaving.value) {
    return
  }
  editorModalOpen.value = false
  editorError.value = ''
}

function editorPayload(): QuestionForm & {
  options: string[]
  knowledge_points: string[]
  difficulty: PracticeDifficulty
} {
  const isChoice = ['choice', 'multi', 'judge'].includes(editorForm.question_type)
  const score = Number(editorForm.score)
  return {
    question_type: editorForm.question_type,
    prompt: editorForm.prompt.trim(),
    optionsText: editorForm.optionsText,
    options: isChoice ? parseListInput(editorForm.optionsText) : [],
    answer: editorForm.answer.trim(),
    explanation: editorForm.explanation.trim(),
    knowledgeText: editorForm.knowledgeText,
    knowledge_points: parseListInput(editorForm.knowledgeText),
    difficulty: editorForm.difficulty as PracticeDifficulty,
    score: Number.isFinite(score) ? score : 0,
  }
}

async function submitEditor(): Promise<void> {
  if (editorSaving.value) {
    return
  }
  const data = editorPayload()
  if (!data.prompt) {
    editorError.value = '请填写题目内容'
    return
  }
  if (data.score < 0 || data.score > 1000) {
    editorError.value = '分值需在 0—1000 之间'
    return
  }
  editorSaving.value = true
  editorError.value = ''
  try {
    if (editorMode.value === 'bank') {
      await createQuestionBankItem({
        subject_name: subjectName.value,
        question_type: data.question_type,
        prompt: data.prompt,
        options: data.options,
        answer: data.answer,
        explanation: data.explanation,
        knowledge_points: data.knowledge_points,
        difficulty: data.difficulty,
        score: data.score,
        source: 'manual',
      })
      editorModalOpen.value = false
      message.success('已添加到本地题库')
      await loadBank(true)
    } else {
      await addPracticeBasketItem({
        source_type: 'variant',
        subject_name: subjectName.value,
        question_type: data.question_type,
        prompt: data.prompt,
        options: data.options,
        answer: data.answer,
        explanation: data.explanation,
        knowledge_points: data.knowledge_points,
        difficulty: data.difficulty,
        score: data.score,
      })
      editorModalOpen.value = false
      basket.value = await fetchPracticeBasket()
      message.success('已添加变式题到练习篮')
    }
    emit('changed')
  } catch (err) {
    editorError.value = errorMessage(err)
  } finally {
    editorSaving.value = false
  }
}

watch(bankType, () => {
  void loadBank()
})

watch(
  () => props.examId,
  () => {
    lastNotes.value = []
    analysis.value = null
    basket.value = null
    void loadAll()
  },
)

onMounted(() => {
  void loadAll()
})

onBeforeUnmount(() => {
  if (clearTimer !== undefined) {
    window.clearTimeout(clearTimer)
  }
  if (bankDeleteTimer !== undefined) {
    window.clearTimeout(bankDeleteTimer)
  }
})
</script>

<template>
  <section class="practice-panel">
    <div class="practice-head">
      <div>
        <h4>重练与巩固练习</h4>
        <p>
          从本次正式错题生成巩固练习：原题重做 + 题库同类题 + 教师变式题；题库与练习篮默认只存本机，AI
          关闭时完整可用。
        </p>
      </div>
      <div class="practice-head-actions">
        <label class="practice-inline-field">
          <span>同类题</span>
          <select v-model.number="similarCount" class="cls-select small practice-similar-select">
            <option v-for="count in [0, 1, 2, 3, 4]" :key="count" :value="count">
              {{ count }} 道
            </option>
          </select>
        </label>
        <button type="button" class="cls-btn ghost small" :disabled="loading" @click="refreshAll">
          <AppIcon name="refresh" :size="14" />
          刷新
        </button>
      </div>
    </div>

    <p v-if="error" class="cls-error practice-error" role="alert">
      <span>{{ error }}</span>
      <button type="button" class="cls-btn ghost small" @click="loadAll()">重试</button>
    </p>

    <div v-if="loading && !analysis && !basket" class="cls-loading">正在读取错题、题库与练习篮…</div>

    <template v-else>
      <div class="practice-metrics">
        <div class="practice-metric primary">
          <small>本次正式错题</small>
          <strong>{{ wrongCount }} 题</strong>
          <span>来自批改台确认的错题记录</span>
        </div>
        <div class="practice-metric">
          <small>{{ bankFilterActive ? '题库（当前筛选）' : '本地题库' }}</small>
          <strong>{{ bank.length }} 题</strong>
          <span>同类题优先同知识点、同题型、难度相近</span>
        </div>
        <div class="practice-metric">
          <small>练习篮</small>
          <strong>{{ basketCount }} 题 · {{ formatScore(basketTotalScore) }} 分</strong>
          <span>可调整顺序后生成 A4 打印文档</span>
        </div>
      </div>

      <section class="practice-card practice-wrongs-card">
        <div class="practice-card-head">
          <div>
            <h5>本次考试错题</h5>
            <p>点击「生成巩固练习」会把原题重做与最多 {{ similarCount }} 道同类题加入练习篮。</p>
          </div>
          <span class="cls-chip danger">答错题 {{ wrongCount }}</span>
        </div>

        <ul v-if="lastNotes.length" class="practice-notes">
          <li v-for="note in lastNotes" :key="note">{{ note }}</li>
        </ul>

        <div v-if="wrongQuestions.length" class="practice-list practice-wrong-list">
          <article
            v-for="item in wrongQuestions"
            :key="item.question_id"
            class="practice-item practice-wrong-card"
            :data-question-id="item.question_id"
          >
            <div class="practice-item-head">
              <div class="practice-item-tags">
                <span class="practice-no">第 {{ item.question_no || '?' }} 题</span>
                <span class="cls-tag">{{ questionTypeLabel(item.question_type, item.question_type_label) }}</span>
                <span class="cls-chip danger">
                  答错 {{ item.wrong_count }} / {{ item.attempts }}（{{ Math.round(item.wrong_rate) }}%）
                </span>
              </div>
              <div class="practice-card-actions">
                <button
                  type="button"
                  class="cls-btn secondary small practice-ai-variant-btn"
                  :disabled="aiPracticeLoading || aiPracticeApplying"
                  @click="openAiPractice(item)"
                >
                  <AppIcon name="knowledge" :size="14" />
                  AI 变式
                </button>
                <button
                  type="button"
                  class="cls-btn primary small practice-generate-btn"
                  :class="{ skipped: isOriginalInBasket(item.question_id) }"
                  :disabled="generatingId !== null"
                  @click="generateFromWrong(item)"
                >
                  {{
                    generatingId === item.question_id
                      ? '生成中…'
                      : isOriginalInBasket(item.question_id)
                        ? '已在练习篮'
                        : '生成巩固练习'
                  }}
                </button>
              </div>
            </div>
            <p class="practice-prompt">{{ item.prompt || '（题干为空）' }}</p>
            <div class="practice-meta">
              <span v-for="point in item.knowledge_points" :key="point" class="cls-tag primary">
                {{ point }}
              </span>
              <span v-if="!item.knowledge_points.length" class="practice-muted">未标注知识点</span>
            </div>
          </article>
        </div>
        <div v-else class="cls-empty">
          <strong>本次考试还没有正式错题</strong>
          <p>请先在「批改台」录入并确认学生的错题记录，确认后会在这里出现。</p>
        </div>
      </section>

      <section class="practice-card practice-basket-card">
        <div class="practice-card-head">
          <div>
            <h5>练习篮</h5>
            <p>共 {{ basketCount }} 题、{{ formatScore(basketTotalScore) }} 分；生成打印文档后仍可在「试卷打印」中继续调整。</p>
          </div>
          <div class="practice-row-actions">
            <button
              type="button"
              class="cls-btn secondary small practice-new-variant-btn"
              @click="openEditor('variant')"
            >
              <AppIcon name="plus" :size="14" />
              添加变式题
            </button>
            <button
              type="button"
              class="cls-btn ghost small practice-clear-btn"
              :class="{ confirming: clearArmed }"
              :disabled="!basketCount || basketBusy"
              @click="handleClearBasket"
            >
              {{ clearArmed ? '再次点击确认清空' : '清空练习篮' }}
            </button>
          </div>
        </div>

        <div class="practice-print-bar">
          <label class="practice-print-field practice-print-title-field">
            <span>练习标题</span>
            <input
              v-model="printTitle"
              class="cls-input small practice-print-title-input"
              type="text"
              maxlength="160"
              :placeholder="defaultPrintTitle"
            />
          </label>
          <label class="practice-print-field">
            <span>A4 方向</span>
            <select v-model="printOrientation" class="cls-select small practice-orientation-select">
              <option value="portrait">纵向</option>
              <option value="landscape">横向</option>
            </select>
          </label>
          <label class="practice-check-field">
            <input v-model="printShowAnswer" class="practice-answer-page-check" type="checkbox" />
            <span>附答案页</span>
          </label>
          <button
            type="button"
            class="cls-btn primary practice-print-btn"
            :disabled="!basketCount || printBusy"
            @click="handlePrint"
          >
            <AppIcon name="print" :size="15" />
            {{ printBusy ? '生成中…' : '生成 A4 打印文档' }}
          </button>
        </div>

        <div v-if="basketItems.length" class="practice-list practice-basket-list">
          <article
            v-for="(item, index) in basketItems"
            :key="item.id"
            class="practice-item practice-basket-item"
            :data-source-type="item.source_type"
          >
            <div class="practice-item-head">
              <div class="practice-item-tags">
                <span class="practice-no">第 {{ index + 1 }} 题</span>
                <span class="cls-tag" :class="sourceTagClass(item.source_type)">
                  {{ item.source_type_label || '题库题' }}
                </span>
                <span class="cls-tag">{{ questionTypeLabel(item.question_type, item.question_type_label) }}</span>
                <span class="cls-tag accent">{{ DIFFICULTY_LABELS[item.difficulty] ?? item.difficulty }}</span>
                <span class="practice-muted">{{ formatScore(item.score) }} 分</span>
              </div>
              <div class="practice-row-actions">
                <button
                  type="button"
                  class="cls-btn ghost small practice-move-up-btn"
                  :disabled="index === 0 || basketBusy"
                  @click="moveBasketItem(item, -1)"
                >
                  上移
                </button>
                <button
                  type="button"
                  class="cls-btn ghost small practice-move-down-btn"
                  :disabled="index === basketItems.length - 1 || basketBusy"
                  @click="moveBasketItem(item, 1)"
                >
                  下移
                </button>
                <button
                  type="button"
                  class="cls-action-link danger practice-remove-btn"
                  :disabled="basketBusy"
                  @click="removeBasketItem(item)"
                >
                  移除
                </button>
              </div>
            </div>
            <p class="practice-prompt">{{ item.prompt }}</p>
            <p v-if="item.source_label || item.match_reason" class="practice-item-note">
              <template v-if="item.source_label">{{ item.source_label }}</template>
              <template v-if="item.source_label && item.match_reason"> · </template>
              <template v-if="item.match_reason">{{ item.match_reason }}</template>
            </p>
            <div v-if="item.knowledge_points.length" class="practice-meta">
              <span v-for="point in item.knowledge_points" :key="point" class="cls-tag primary">
                {{ point }}
              </span>
            </div>
          </article>
        </div>
        <div v-else class="cls-empty">
          <strong>练习篮是空的</strong>
          <p>从上方错题一键生成，或在下方题库中选择题目、添加变式题。</p>
        </div>
      </section>

      <section class="practice-card practice-bank-card">
        <div class="practice-card-head">
          <div>
            <h5>本地题库</h5>
            <p>题库默认只保存在本机；可导入本次试卷题目，手动添加或按关键词、题型筛选。</p>
          </div>
          <div class="practice-row-actions">
            <button
              type="button"
              class="cls-btn secondary small practice-import-btn"
              :disabled="bankLoading"
              @click="handleImportExam"
            >
              <AppIcon name="download" :size="14" />
              导入本卷题目
            </button>
            <button
              type="button"
              class="cls-btn primary small practice-new-bank-btn"
              @click="openEditor('bank')"
            >
              <AppIcon name="plus" :size="14" />
              手动添加题目
            </button>
          </div>
        </div>

        <div class="practice-bank-toolbar">
          <input
            v-model="bankKeyword"
            class="cls-input small practice-bank-search-input"
            type="search"
            placeholder="搜索题干、知识点或答案"
            @keyup.enter="loadBank()"
          />
          <select v-model="bankType" class="cls-select small practice-bank-type-select">
            <option value="">全部题型</option>
            <option v-for="item in PRACTICE_TYPE_OPTIONS" :key="item.value" :value="item.value">
              {{ item.label }}
            </option>
          </select>
          <button type="button" class="cls-btn ghost small practice-bank-search-btn" @click="loadBank()">
            搜索
          </button>
          <button
            v-if="bankFilterActive"
            type="button"
            class="cls-action-link practice-bank-clear-filter"
            @click="clearBankFilters"
          >
            清空筛选
          </button>
        </div>

        <p v-if="bankError" class="cls-error practice-bank-error" role="alert">
          <span>{{ bankError }}</span>
          <button type="button" class="cls-btn ghost small" @click="loadBank()">重试</button>
        </p>

        <div v-if="bankLoading && !bank.length" class="cls-loading">正在读取题库…</div>

        <div v-else-if="bank.length" class="practice-list practice-bank-list">
          <article v-for="item in bank" :key="item.id" class="practice-item practice-bank-item">
            <div class="practice-item-head">
              <div class="practice-item-tags">
                <span class="cls-tag">{{ questionTypeLabel(item.question_type, item.question_type_label) }}</span>
                <span class="cls-tag accent">{{ DIFFICULTY_LABELS[item.difficulty] ?? item.difficulty }}</span>
                <span class="practice-muted">{{ formatScore(item.score) }} 分 · 使用 {{ item.usage_count }} 次</span>
                <span v-if="item.source === 'exam'" class="cls-tag muted">来自试卷</span>
                <span class="practice-muted">{{ item.subject_name }}</span>
              </div>
              <div class="practice-row-actions">
                <button
                  type="button"
                  class="cls-btn secondary small practice-bank-add-btn"
                  :disabled="basketBusy || isBankInBasket(item.id)"
                  @click="addBankToBasket(item)"
                >
                  {{ isBankInBasket(item.id) ? '已在篮中' : '加入练习篮' }}
                </button>
                <button
                  type="button"
                  class="cls-action-link danger practice-bank-delete-btn"
                  :class="{ confirming: pendingBankDeleteId === item.id }"
                  @click="handleBankDelete(item)"
                >
                  {{ pendingBankDeleteId === item.id ? '再次点击确认删除' : '删除' }}
                </button>
              </div>
            </div>
            <p class="practice-prompt">{{ item.prompt }}</p>
            <div v-if="item.knowledge_points.length" class="practice-meta">
              <span v-for="point in item.knowledge_points" :key="point" class="cls-tag primary">
                {{ point }}
              </span>
            </div>
          </article>
        </div>
        <div v-else class="cls-empty">
          <strong>{{ bankFilterActive ? '没有匹配的题库题目' : '题库还是空的' }}</strong>
          <p v-if="bankFilterActive">试试更换关键词或清空筛选条件。</p>
          <p v-else>可点击「导入本卷题目」从当前考试试卷导入，或手动添加题目。</p>
        </div>
      </section>
    </template>

    <div
      v-if="editorModalOpen"
      class="cls-modal-layer practice-modal-layer"
      role="dialog"
      aria-modal="true"
      :aria-label="editorMode === 'bank' ? '手动添加题库题目' : '添加教师变式题'"
    >
      <div class="cls-modal-backdrop" @click="closeEditor"></div>
      <form
        class="cls-modal practice-editor-modal"
        :class="editorMode === 'bank' ? 'practice-bank-modal' : 'practice-variant-modal'"
        @submit.prevent="submitEditor"
      >
        <header class="cls-modal-head">
          <div>
            <h2>{{ editorMode === 'bank' ? '手动添加题库题目' : '添加教师变式题' }}</h2>
            <p>
              {{
                editorMode === 'bank'
                  ? '题目保存到本地题库，可在同类题匹配和练习篮中复用。'
                  : '变式题只加入当前练习篮，由教师手动编写，不会自动改写原题。'
              }}
            </p>
          </div>
          <button type="button" class="cls-modal-close" aria-label="关闭" @click="closeEditor">
            <AppIcon name="close" :size="17" />
          </button>
        </header>
        <div class="cls-modal-body">
          <p v-if="editorError" class="cls-error" role="alert">
            <span>{{ editorError }}</span>
          </p>
          <div class="cls-form-grid practice-form-grid">
            <label class="cls-field">
              <span>题型</span>
              <select v-model="editorForm.question_type" class="cls-select practice-type-select">
                <option v-for="item in PRACTICE_TYPE_OPTIONS" :key="item.value" :value="item.value">
                  {{ item.label }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>难度</span>
              <select v-model="editorForm.difficulty" class="cls-select practice-difficulty-select">
                <option v-for="item in DIFFICULTY_OPTIONS" :key="item.value" :value="item.value">
                  {{ item.label }}
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>分值</span>
              <input
                v-model.number="editorForm.score"
                class="cls-input practice-score-input"
                type="number"
                min="0"
                max="1000"
                step="0.5"
              />
            </label>
            <label class="cls-field field-span-2">
              <span>题目内容</span>
              <textarea
                v-model="editorForm.prompt"
                class="cls-textarea practice-prompt-input"
                rows="3"
                placeholder="请输入完整题干"
              ></textarea>
            </label>
            <label
              v-if="['choice', 'multi', 'judge'].includes(editorForm.question_type)"
              class="cls-field field-span-2"
            >
              <span>选项（每行一个，或直接用逗号分隔）</span>
              <textarea
                v-model="editorForm.optionsText"
                class="cls-textarea practice-options-input"
                rows="2"
                placeholder="A. 选项一&#10;B. 选项二&#10;C. 选项三&#10;D. 选项四"
              ></textarea>
            </label>
            <label class="cls-field field-span-2">
              <span>答案</span>
              <input
                v-model="editorForm.answer"
                class="cls-input practice-answer-input"
                type="text"
                placeholder="例如：B 或解题关键步骤"
              />
            </label>
            <label class="cls-field field-span-2">
              <span>解析</span>
              <textarea
                v-model="editorForm.explanation"
                class="cls-textarea practice-explanation-input"
                rows="2"
                placeholder="选填，打印答案页时会一并输出"
              ></textarea>
            </label>
            <label class="cls-field field-span-2">
              <span>知识点（用逗号或顿号分隔）</span>
              <input
                v-model="editorForm.knowledgeText"
                class="cls-input practice-knowledge-input"
                type="text"
                placeholder="例如：函数的单调性、导数"
              />
            </label>
          </div>
        </div>
        <footer class="cls-modal-foot">
          <button type="button" class="cls-btn ghost" @click="closeEditor">取消</button>
          <button
            type="submit"
            class="cls-btn primary practice-editor-submit-btn"
            :disabled="editorSaving"
          >
            {{ editorSaving ? '保存中…' : editorMode === 'bank' ? '保存到题库' : '加入练习篮' }}
          </button>
        </footer>
      </form>
    </div>

    <AiDraftModal
      :open="aiPracticeModalOpen"
      title="AI 变式题"
      subtitle="围绕当前错题生成分层变式或同类变式；确认后才会加入练习篮。"
      :response="aiPracticeResponse"
      :loading="aiPracticeLoading"
      :error="aiPracticeError"
      generate-label="生成变式练习"
      :apply-label="aiPracticeApplyLabel"
      :generate-disabled="!aiPracticeSource"
      @close="closeAiPracticeModal"
      @generate="handleAiPracticeGenerate"
      @parse-paste="handleAiPracticeParsePaste"
      @apply="applyAiPracticeDraft"
    >
      <template #controls>
        <div class="ai-practice-form">
          <p class="ai-practice-source">
            来源：第 {{ aiPracticeSource?.question_no || '?' }} 题 ·
            {{ aiPracticeSource?.prompt || '（题干为空）' }}
          </p>
          <div class="ai-practice-grid">
            <label class="cls-field">
              <span>题量</span>
              <select v-model.number="aiPracticeCount" class="cls-select">
                <option v-for="count in [1, 2, 3, 4, 5, 6]" :key="count" :value="count">
                  {{ count }} 道
                </option>
              </select>
            </label>
            <label class="cls-field">
              <span>生成方式</span>
              <select v-model="aiPracticeLayerMode" class="cls-select">
                <option value="layered">分层练习（基础 / 提升 / 拓展）</option>
                <option value="same">同类变式</option>
              </select>
            </label>
            <label class="cls-field">
              <span>目标难度</span>
              <select v-model="aiPracticeDifficulty" class="cls-select">
                <option value="">跟随原题</option>
                <option v-for="item in DIFFICULTY_OPTIONS" :key="item.value" :value="item.value">
                  {{ item.label }}
                </option>
              </select>
            </label>
            <label class="cls-field ai-practice-focus-field">
              <span>补充要求（选填）</span>
              <input
                v-model="aiPracticeFocus"
                class="cls-input"
                type="text"
                maxlength="300"
                placeholder="例如：加强定义域讨论，控制在两步内"
              />
            </label>
          </div>
        </div>
      </template>
      <template #draft>
        <div v-if="aiPracticeDraft" class="ai-practice-preview">
          <div v-if="aiPracticeDraft.warnings.length" class="cls-notice warning">
            <ul>
              <li v-for="warning in aiPracticeDraft.warnings" :key="warning">{{ warning }}</li>
            </ul>
          </div>
          <article
            v-for="(variant, index) in aiPracticeDraft.variants"
            :key="`${index}-${variant.prompt}`"
            class="ai-practice-variant-card"
          >
            <header class="ai-practice-variant-head">
              <div class="ai-practice-variant-tags">
                <span class="cls-tag primary">{{ variant.layer || '同类变式' }}</span>
                <span class="cls-tag muted">{{ questionTypeLabel(variant.question_type) }}</span>
                <span class="cls-tag accent">
                  {{ DIFFICULTY_LABELS[variant.difficulty] || variant.difficulty }}
                </span>
              </div>
              <strong>{{ variant.score }} 分</strong>
            </header>
            <p class="ai-practice-variant-prompt">{{ variant.prompt }}</p>
            <ul v-if="variant.options.length" class="ai-practice-variant-options">
              <li v-for="option in variant.options" :key="option">{{ option }}</li>
            </ul>
            <p v-if="variant.answer" class="ai-practice-variant-answer">
              <strong>答案：</strong>{{ variant.answer }}
            </p>
            <p v-if="variant.explanation" class="ai-practice-variant-explanation">
              <strong>解析：</strong>{{ variant.explanation }}
            </p>
            <div v-if="variant.knowledge_points.length" class="ai-practice-variant-points">
              <span v-for="point in variant.knowledge_points" :key="point" class="cls-tag">
                {{ point }}
              </span>
            </div>
          </article>
          <p v-if="aiPracticeDraft.notes.length" class="ai-practice-notes">
            <strong>使用建议：</strong>{{ aiPracticeDraft.notes.join('；') }}
          </p>
        </div>
      </template>
    </AiDraftModal>
  </section>
</template>

<style scoped>
.practice-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.practice-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 16px;
}

.practice-head h4 {
  margin: 0;
  font-size: 17px;
  line-height: 1.35;
  color: var(--color-ink);
}

.practice-head p {
  margin-top: 4px;
  max-width: 760px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.55;
}

.practice-head-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.practice-inline-field {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-ink-2);
  font-size: 14px;
  white-space: nowrap;
}

.practice-similar-select {
  width: 86px;
}

.practice-error,
.practice-bank-error {
  margin: 0;
}

.practice-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.practice-metric {
  padding: 12px 16px;
  border: 1px solid var(--color-line-soft);
  border-radius: var(--radius-md);
  background: var(--color-card);
  box-shadow: var(--shadow-soft);
}

.practice-metric.primary {
  border-color: rgba(31, 91, 82, 0.24);
  background: linear-gradient(135deg, rgba(220, 235, 229, 0.9), rgba(255, 253, 248, 0.96));
}

.practice-metric small {
  display: block;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.4;
}

.practice-metric strong {
  display: block;
  margin: 2px 0;
  color: var(--color-ink);
  font-size: 19px;
  line-height: 1.35;
  font-variant-numeric: tabular-nums;
}

.practice-metric span {
  display: block;
  color: var(--color-muted-2);
  font-size: 13.5px;
  line-height: 1.45;
}

.practice-card {
  padding: 14px 16px 16px;
  border: 1px solid var(--color-line-soft);
  border-radius: var(--radius-lg);
  background: var(--color-card);
  box-shadow: var(--shadow-card);
  min-width: 0;
}

.practice-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 14px;
  margin-bottom: 10px;
}

.practice-card-head h5 {
  margin: 0;
  color: var(--color-ink);
  font-size: 16px;
  line-height: 1.4;
}

.practice-card-head p {
  margin-top: 3px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.5;
}

.practice-row-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.practice-notes {
  margin: 0 0 10px;
  padding: 8px 12px 8px 26px;
  border-radius: var(--radius-sm);
  background: var(--color-accent-soft);
  color: var(--color-ink-2);
  font-size: 14px;
  line-height: 1.5;
}

.practice-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 420px;
  overflow: auto;
  padding-right: 2px;
}

.practice-item {
  padding: 10px 12px;
  border: 1px solid var(--color-line-soft);
  border-radius: var(--radius-md);
  background: rgba(255, 253, 248, 0.72);
  min-width: 0;
  transition: border-color var(--motion-fast) var(--ease-out);
}

.practice-item:hover {
  border-color: rgba(31, 91, 82, 0.28);
}

.practice-item-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 12px;
}

.practice-item-tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  min-width: 0;
}

.practice-no {
  color: var(--color-primary);
  font-size: 14px;
  font-weight: 700;
  white-space: nowrap;
}

.practice-prompt {
  margin: 6px 0 0;
  color: var(--color-ink);
  font-size: 14.5px;
  line-height: 1.6;
  overflow-wrap: anywhere;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.practice-item-note {
  margin: 4px 0 0;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.practice-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 6px;
}

.practice-muted {
  color: var(--color-muted);
  font-size: 13.5px;
}

.practice-generate-btn.skipped {
  border-color: var(--color-line);
  background: var(--color-paper-2);
  color: var(--color-ink-2);
}

.practice-clear-btn.confirming,
.practice-bank-delete-btn.confirming {
  font-weight: 700;
}

.practice-print-bar {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: 10px 12px;
  margin-bottom: 10px;
  padding: 10px 12px;
  border: 1px solid var(--color-line-soft);
  border-radius: var(--radius-md);
  background: rgba(233, 228, 217, 0.4);
}

.practice-print-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  color: var(--color-muted);
  font-size: 13.5px;
}

.practice-print-title-field {
  flex: 1 1 260px;
  min-width: 200px;
}

.practice-print-field .cls-select {
  width: 96px;
}

.practice-check-field {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 34px;
  color: var(--color-ink-2);
  font-size: 14px;
  white-space: nowrap;
}

.practice-print-btn {
  margin-left: auto;
}

.practice-bank-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}

.practice-bank-search-input {
  flex: 1 1 220px;
  min-width: 180px;
}

.practice-bank-type-select {
  width: 122px;
}

.practice-bank-clear-filter {
  background: transparent;
  border: 0;
  padding: 0 4px;
}

.field-span-2 {
  grid-column: 1 / -1;
}

.practice-editor-modal {
  width: min(680px, calc(100vw - 32px));
}

.practice-form-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

@media (max-width: 900px) {
  .practice-metrics {
    grid-template-columns: 1fr;
  }
  .practice-print-btn {
    margin-left: 0;
  }
}
.practice-card-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 6px;
}

.practice-ai-variant-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.ai-practice-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-practice-source {
  margin: 0;
  padding: 8px 11px;
  border-radius: 10px;
  background: rgba(236, 231, 220, 0.6);
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

.ai-practice-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.ai-practice-focus-field {
  grid-column: 1 / -1;
}

.ai-practice-preview {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-practice-variant-card {
  padding: 12px 14px;
  border: 1px solid var(--color-line-soft);
  border-radius: 14px;
  background: rgba(255, 253, 248, 0.78);
}

.ai-practice-variant-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 8px;
}

.ai-practice-variant-tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
}

.ai-practice-variant-head strong {
  color: var(--color-ink-2);
  font-size: 14px;
  white-space: nowrap;
}

.ai-practice-variant-prompt {
  margin: 0;
  color: var(--color-ink);
  font-size: 14.5px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.ai-practice-variant-options {
  margin: 8px 0 0;
  padding-left: 20px;
  color: var(--color-ink-2);
  font-size: 14px;
  line-height: 1.6;
}

.ai-practice-variant-answer,
.ai-practice-variant-explanation {
  margin: 8px 0 0;
  color: var(--color-ink-2);
  font-size: 13.5px;
  line-height: 1.55;
  white-space: pre-wrap;
}

.ai-practice-variant-points {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 8px;
}

.ai-practice-notes {
  margin: 0;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

.cls-notice.warning ul {
  margin: 0;
  padding-left: 18px;
}

@media (max-width: 720px) {
  .ai-practice-grid {
    grid-template-columns: 1fr;
  }

  .practice-card-actions {
    justify-content: flex-start;
  }
}

</style>
