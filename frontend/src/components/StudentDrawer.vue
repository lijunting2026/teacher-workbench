<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'

import { ApiError } from '../api/client'
import {
  createTimelineRecord,
  deleteTimelineRecord,
  fetchStudentTimeline,
  type StudentTimeline,
  type TimelineRecord,
} from '../api/classroom'
import AppIcon from './AppIcon.vue'

const props = defineProps<{
  studentId: string
  classId: string
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'changed'): void
}>()

const message = useMessage()
const timeline = ref<StudentTimeline | null>(null)
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const pendingDeleteId = ref('')
const activeFilter = ref('all')

const recordType = ref('behavior')
const occurredOn = ref(todayIso())
const title = ref('')
const content = ref('')
const subjectName = ref('')
const scoreText = ref<string | number>('')

let pendingDeleteTimer: number | undefined

const typeOptions = [
  { value: 'score', label: '成绩' },
  { value: 'exam', label: '考试' },
  { value: 'behavior', label: '表现' },
  { value: 'activity', label: '活动' },
  { value: 'assignment', label: '作业' },
  { value: 'communication', label: '沟通' },
  { value: 'general', label: '其他' },
]

const typeLabels: Record<string, string> = {
  score: '成绩',
  exam: '考试',
  behavior: '表现',
  activity: '活动',
  assignment: '作业',
  communication: '沟通',
  general: '其他',
}

function todayIso(): string {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date())
  const year = parts.find((part) => part.type === 'year')?.value ?? '2026'
  const month = parts.find((part) => part.type === 'month')?.value ?? '01'
  const day = parts.find((part) => part.type === 'day')?.value ?? '01'
  return `${year}-${month}-${day}`
}

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : '操作失败，请稍后重试'
}

function formatDate(value: string): string {
  const parts = value.split('-')
  if (parts.length !== 3) {
    return value
  }
  return `${Number(parts[1])}月${Number(parts[2])}日`
}

const student = computed(() => timeline.value?.student ?? null)
const initial = computed(() => (student.value?.name ?? '学').slice(0, 1))
const showSubjectAndScore = computed(() => ['score', 'exam'].includes(recordType.value))

const filterChips = computed(() => {
  const counts = timeline.value?.counts ?? {}
  const groups = [
    { key: 'all', label: '全部', count: timeline.value?.items.length ?? 0 },
    { key: 'score', label: '成绩', count: counts.score ?? 0 },
    { key: 'exam', label: '考试', count: counts.exam ?? 0 },
    { key: 'behavior', label: '表现', count: counts.behavior ?? 0 },
    { key: 'activity', label: '活动', count: counts.activity ?? 0 },
    { key: 'assignment', label: '作业', count: counts.assignment ?? 0 },
    { key: 'communication', label: '沟通', count: counts.communication ?? 0 },
  ]
  return groups.filter((item) => item.key === 'all' || item.count > 0)
})

const filteredItems = computed(() => {
  const items = timeline.value?.items ?? []
  if (activeFilter.value === 'all') {
    return items
  }
  return items.filter((item) => item.record_type === activeFilter.value)
})

const extraEntries = computed(() =>
  Object.entries(student.value?.extra ?? {}).filter(([, value]) => Boolean(value)),
)

async function load(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    timeline.value = await fetchStudentTimeline(props.studentId)
  } catch (error) {
    loadError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

async function submitRecord(): Promise<void> {
  if (saving.value) {
    return
  }
  const cleanedTitle = title.value.trim()
  if (!cleanedTitle) {
    message.info('先填写记录标题')
    return
  }
  const rawScore = typeof scoreText.value === 'number' ? String(scoreText.value) : scoreText.value.trim()
  const parsedScore = rawScore === '' ? null : Number(rawScore)
  if (rawScore !== '' && !Number.isFinite(parsedScore)) {
    message.info('分数需要填写数字')
    return
  }
  saving.value = true
  try {
    await createTimelineRecord(props.studentId, {
      record_type: recordType.value,
      occurred_on: occurredOn.value || null,
      title: cleanedTitle,
      content: content.value.trim(),
      subject_name: showSubjectAndScore.value ? subjectName.value.trim() || null : null,
      score: showSubjectAndScore.value ? parsedScore : null,
    })
    title.value = ''
    content.value = ''
    subjectName.value = ''
    scoreText.value = ''
    await load()
    emit('changed')
    message.success('已记入学生时间轴')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

async function handleDelete(item: TimelineRecord): Promise<void> {
  if (!item.editable) {
    return
  }
  if (pendingDeleteId.value === item.id) {
    if (pendingDeleteId.value === item.id) {
      pendingDeleteId.value = ''
      if (pendingDeleteTimer !== undefined) {
        window.clearTimeout(pendingDeleteTimer)
        pendingDeleteTimer = undefined
      }
      try {
        await deleteTimelineRecord(item.id)
        await load()
        emit('changed')
        message.success('已删除记录')
      } catch (error) {
        message.error(errorMessage(error))
      }
    }
    return
  }
  pendingDeleteId.value = item.id
  if (pendingDeleteTimer !== undefined) {
    window.clearTimeout(pendingDeleteTimer)
  }
  pendingDeleteTimer = window.setTimeout(() => {
    pendingDeleteId.value = ''
    pendingDeleteTimer = undefined
  }, 3000)
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    emit('close')
  }
}

watch(
  () => props.studentId,
  () => {
    activeFilter.value = 'all'
    void load()
  },
)

onMounted(() => {
  document.addEventListener('keydown', handleKeydown)
  document.body.classList.add('has-drawer')
  void load()
})

onBeforeUnmount(() => {
  document.removeEventListener('keydown', handleKeydown)
  document.body.classList.remove('has-drawer')
  if (pendingDeleteTimer !== undefined) {
    window.clearTimeout(pendingDeleteTimer)
  }
})
</script>

<template>
  <Teleport to="body">
    <div class="drawer-layer" role="dialog" aria-modal="true" aria-label="学生详情">
      <div class="drawer-backdrop" @click="emit('close')"></div>
      <aside class="student-drawer">
        <header class="drawer-head">
          <div class="student-head">
            <span class="student-avatar" :class="student?.gender === '女' ? 'girl' : 'boy'">
              {{ initial }}
            </span>
            <div class="student-title">
              <p class="drawer-eyebrow">STUDENT · 学生档案</p>
              <h2>{{ student?.name || '学生详情' }}</h2>
              <p v-if="student" class="student-meta">
                <span v-if="student.student_no">学号 {{ student.student_no }}</span>
                <span v-if="student.seat_label">座位 {{ student.seat_label }}</span>
                <span v-if="student.gender">{{ student.gender }}</span>
              </p>
            </div>
          </div>
          <button type="button" class="close-btn" aria-label="关闭学生详情" @click="emit('close')">
            <AppIcon name="close" :size="18" />
          </button>
        </header>

        <div class="drawer-body">
          <p v-if="loadError" class="error-banner" role="alert">
            <span>{{ loadError }}</span>
            <button type="button" class="text-btn" @click="load">重试</button>
          </p>
          <div v-else-if="loading && !timeline" class="loading-block">正在读取学生档案…</div>

          <template v-else-if="timeline">
            <section class="info-card">
              <div class="info-grid">
                <div>
                  <small>学号</small>
                  <strong>{{ student?.student_no || '未填写' }}</strong>
                </div>
                <div>
                  <small>座位</small>
                  <strong>{{ student?.seat_label || '未安排' }}</strong>
                </div>
                <div>
                  <small>性别</small>
                  <strong>{{ student?.gender || '未填写' }}</strong>
                </div>
              </div>
              <p v-if="student?.note" class="note-line">备注：{{ student.note }}</p>
              <p v-if="extraEntries.length" class="extra-line">
                <span v-for="[key, value] in extraEntries" :key="key">{{ key }}：{{ value }}</span>
              </p>
            </section>

            <section class="quick-add">
              <div class="section-head">
                <h3>记一条</h3>
                <span>来自真实观察和记录，不自动判断评价</span>
              </div>
              <div class="form-row">
                <label class="field">
                  <span>类型</span>
                  <select v-model="recordType">
                    <option v-for="item in typeOptions" :key="item.value" :value="item.value">
                      {{ item.label }}
                    </option>
                  </select>
                </label>
                <label class="field">
                  <span>日期</span>
                  <input v-model="occurredOn" type="date" />
                </label>
                <label v-if="showSubjectAndScore" class="field">
                  <span>学科</span>
                  <input v-model="subjectName" type="text" placeholder="如数学" />
                </label>
                <label v-if="showSubjectAndScore" class="field score-field">
                  <span>分数</span>
                  <input v-model="scoreText" type="number" step="0.5" placeholder="选填" />
                </label>
              </div>
              <label class="field full">
                <span>标题</span>
                <input v-model="title" type="text" maxlength="160" placeholder="例如：课堂主动发言 / 单元测验反馈" />
              </label>
              <label class="field full">
                <span>内容</span>
                <textarea
                  v-model="content"
                  rows="2"
                  placeholder="简要记录事实、表现或后续跟进（选填）"
                ></textarea>
              </label>
              <div class="form-foot">
                <span class="hint">记录只保存在本机，不会自动上传或发送。</span>
                <button type="button" class="btn primary" :disabled="saving" @click="submitRecord">
                  <AppIcon name="plus" :size="15" />
                  {{ saving ? '保存中…' : '添加记录' }}
                </button>
              </div>
            </section>

            <section class="timeline-section">
              <div class="section-head">
                <h3>时间轴</h3>
                <span>共 {{ timeline.items.length }} 条记录</span>
              </div>
              <div v-if="filterChips.length > 1" class="filter-chips">
                <button
                  v-for="item in filterChips"
                  :key="item.key"
                  type="button"
                  class="filter-chip"
                  :class="{ active: activeFilter === item.key }"
                  @click="activeFilter = item.key"
                >
                  {{ item.label }} <b>{{ item.count }}</b>
                </button>
              </div>

              <ul v-if="filteredItems.length" class="timeline-list">
                <li v-for="item in filteredItems" :key="item.id" class="timeline-item">
                  <span class="timeline-dot" :class="`tone-${item.record_type}`"></span>
                  <div class="timeline-main">
                    <div class="timeline-top">
                      <span class="record-type" :class="`tone-${item.record_type}`">
                        {{ typeLabels[item.record_type] ?? item.record_type }}
                      </span>
                      <time>{{ formatDate(item.occurred_on) }}</time>
                      <span v-if="item.source === 'family_contact'" class="source-tag">家校沟通</span>
                      <span v-if="item.score !== null" class="score-tag">{{ item.score }} 分</span>
                      <span v-if="item.subject_name" class="subject-tag">{{ item.subject_name }}</span>
                    </div>
                    <strong class="record-title">{{ item.title }}</strong>
                    <p v-if="item.content" class="record-content">{{ item.content }}</p>
                    <div v-if="item.editable" class="record-actions">
                      <button
                        type="button"
                        class="delete-link"
                        :class="{ confirming: pendingDeleteId === item.id }"
                        @click="handleDelete(item)"
                      >
                        {{ pendingDeleteId === item.id ? '再点一次确认删除' : '删除' }}
                      </button>
                    </div>
                  </div>
                </li>
              </ul>
              <div v-else class="empty-block">
                <strong>还没有符合条件的记录</strong>
                <p>可以在上方记一条成绩、表现、活动或作业情况。</p>
              </div>
            </section>
          </template>
        </div>
      </aside>
    </div>
  </Teleport>
</template>

<style scoped>
.drawer-layer {
  position: fixed;
  inset: 0;
  z-index: 90;
  display: flex;
  justify-content: flex-end;
}

.drawer-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(12, 24, 21, 0.42);
  backdrop-filter: blur(3px);
  animation: drawer-fade 180ms var(--ease-out);
}

.student-drawer {
  position: relative;
  display: flex;
  flex-direction: column;
  width: min(580px, 100vw);
  height: 100%;
  background: #fbf8f1;
  border-left: 1px solid rgba(222, 215, 202, 0.9);
  box-shadow: -24px 0 64px rgba(8, 22, 19, 0.24);
  animation: drawer-slide 260ms var(--ease-out);
}

.drawer-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 18px 20px 14px;
  border-bottom: 1px solid var(--color-line-soft);
  background: linear-gradient(160deg, #fdfbf6, #f3eee3);
}

.student-head {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.student-avatar {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  border-radius: 15px;
  font-size: 19px;
  font-weight: 700;
  flex: none;
}

.student-avatar.boy {
  background: #dfeaf1;
  color: #355c76;
}

.student-avatar.girl {
  background: #f2e2de;
  color: #81483e;
}

.drawer-eyebrow {
  color: var(--color-accent);
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.student-title h2 {
  margin-top: 2px;
  font-family: var(--font-display);
  font-size: 24px;
  line-height: 1.2;
}

.student-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
  margin-top: 4px;
  color: var(--color-muted);
  font-size: 14px;
}

.close-btn {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.8);
  color: var(--color-ink-2);
  flex: none;
}

.close-btn:hover {
  background: #fff;
}

.drawer-body {
  flex: 1;
  overflow-y: auto;
  padding: 16px 20px 28px;
}

.info-card {
  padding: 12px 14px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 253, 248, 0.84);
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.info-grid small {
  display: block;
  color: var(--color-muted);
  font-size: 13px;
}

.info-grid strong {
  display: block;
  margin-top: 2px;
  font-size: 15px;
  line-height: 1.4;
}

.note-line,
.extra-line {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--color-line-soft);
  color: var(--color-ink-2);
  font-size: 15px;
  line-height: 1.55;
}

.extra-line {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  color: var(--color-muted);
}

.quick-add {
  margin-top: 14px;
  padding: 14px;
  border: 1px solid #d9c8a9;
  border-radius: var(--radius-md);
  background: linear-gradient(160deg, rgba(255, 252, 245, 0.96), rgba(246, 236, 218, 0.72));
}

.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.section-head h3 {
  font-size: 16.5px;
  font-weight: 700;
}

.section-head span {
  color: var(--color-muted);
  font-size: 13px;
}

.form-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 9px;
  margin-bottom: 9px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.field.full {
  margin-bottom: 9px;
}

.field span {
  color: var(--color-muted);
  font-size: 13px;
  font-weight: 600;
}

.field input,
.field select,
.field textarea {
  width: 100%;
  min-height: 36px;
  padding: 6px 9px;
  border: 1px solid #d3c6b1;
  border-radius: 9px;
  background: #fffdf8;
  color: var(--color-ink);
  font-size: 15px;
  line-height: 1.45;
  resize: vertical;
}

.form-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.hint {
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.45;
}

.btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 36px;
  padding: 6px 12px;
  border: 1px solid var(--color-line);
  border-radius: 9px;
  background: rgba(255, 253, 248, 0.92);
  color: var(--color-ink-2);
  font-size: 14px;
  font-weight: 600;
  white-space: nowrap;
}

.btn.primary {
  border-color: var(--color-primary);
  background: var(--color-primary);
  color: #fff;
}

.btn.primary:hover:not(:disabled) {
  background: var(--color-primary-2);
}

.btn:disabled {
  opacity: 0.6;
  cursor: wait;
}

.timeline-section {
  margin-top: 18px;
}

.filter-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
}

.filter-chip {
  min-height: 30px;
  padding: 3px 10px;
  border: 1px solid var(--color-line);
  border-radius: 999px;
  background: rgba(255, 253, 248, 0.76);
  color: var(--color-ink-2);
  font-size: 13px;
  font-weight: 600;
  line-height: 1.4;
}

.filter-chip b {
  margin-left: 3px;
  color: var(--color-muted);
  font-weight: 700;
}

.filter-chip.active {
  border-color: var(--color-primary);
  background: var(--color-primary-soft);
  color: var(--color-primary-deep);
}

.timeline-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.timeline-item {
  position: relative;
  display: flex;
  gap: 11px;
  padding-bottom: 14px;
}

.timeline-item::before {
  content: '';
  position: absolute;
  left: 5px;
  top: 13px;
  bottom: 0;
  width: 1.5px;
  background: var(--color-line);
}

.timeline-item:last-child::before {
  display: none;
}

.timeline-dot {
  position: relative;
  z-index: 1;
  width: 11px;
  height: 11px;
  margin-top: 6px;
  border: 2px solid #fbf8f1;
  border-radius: 50%;
  background: var(--color-muted-2);
  box-shadow: 0 0 0 1px var(--color-line);
  flex: none;
}

.timeline-dot.tone-score,
.timeline-dot.tone-exam {
  background: #4d7f9f;
}
.timeline-dot.tone-behavior {
  background: var(--color-primary);
}
.timeline-dot.tone-activity {
  background: var(--color-accent);
}
.timeline-dot.tone-assignment {
  background: #8a6fa8;
}
.timeline-dot.tone-communication {
  background: #b06b5e;
}

.timeline-main {
  min-width: 0;
  flex: 1;
  padding: 10px 12px;
  border: 1px solid var(--color-line);
  border-radius: 11px;
  background: rgba(255, 253, 248, 0.84);
}

.timeline-top {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px 8px;
  color: var(--color-muted);
  font-size: 12.5px;
}

.record-type,
.source-tag,
.score-tag,
.subject-tag {
  padding: 1px 7px;
  border-radius: 999px;
  background: #ece6da;
  color: #655d50;
  font-size: 12.5px;
  font-weight: 700;
  line-height: 1.5;
}

.record-type.tone-score,
.record-type.tone-exam {
  background: #e1ebf2;
  color: #355c76;
}
.record-type.tone-behavior {
  background: var(--color-primary-soft);
  color: var(--color-primary);
}
.record-type.tone-activity {
  background: var(--color-accent-soft);
  color: #7c551f;
}
.record-type.tone-assignment {
  background: #ebe3f2;
  color: #614a7c;
}
.record-type.tone-communication {
  background: #f2e1dc;
  color: #864a3f;
}

.source-tag {
  background: #f2e1dc;
  color: #864a3f;
}

.score-tag {
  background: #e1ebf2;
  color: #355c76;
}

.record-title {
  display: block;
  margin-top: 5px;
  color: var(--color-ink);
  font-size: 15px;
  line-height: 1.45;
}

.record-content {
  margin-top: 3px;
  color: var(--color-muted);
  font-size: 15px;
  line-height: 1.55;
  white-space: pre-wrap;
  word-break: break-word;
}

.record-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 4px;
}

.delete-link {
  padding: 2px 4px;
  border: 0;
  background: transparent;
  color: var(--color-muted-2);
  font-size: 12.5px;
  font-weight: 600;
}

.delete-link:hover {
  color: var(--color-danger);
}

.delete-link.confirming {
  padding: 2px 8px;
  border-radius: 7px;
  background: var(--color-danger-soft);
  color: #843d32;
}

.empty-block,
.loading-block {
  padding: 18px;
  border: 1px dashed var(--color-line);
  border-radius: var(--radius-md);
  color: var(--color-muted);
  font-size: 15px;
  text-align: center;
}

.empty-block strong {
  display: block;
  color: var(--color-ink-2);
  font-size: 15px;
}

.empty-block p {
  margin-top: 4px;
}

.error-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid #e5c4bd;
  border-radius: 10px;
  background: var(--color-danger-soft);
  color: #7f3a31;
  font-size: 15px;
}

.text-btn {
  border: 0;
  background: transparent;
  color: var(--color-primary);
  font-weight: 700;
}

@keyframes drawer-fade {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes drawer-slide {
  from {
    opacity: 0;
    transform: translateX(26px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .drawer-backdrop,
  .student-drawer {
    animation: none;
  }
}
</style>
